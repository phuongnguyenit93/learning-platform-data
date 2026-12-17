# Command-Line Tools, Admin Interfaces, and Connection Verification

> **Chapter:** Basic Operations  
> **Module:** `DATABASE_FUNDAMENTALS` — builds a foundation in database management systems, relational and non-relational models, table structures, keys, integrity constraints, normalization, SQL, transactions, concurrency, indexes, connectivity, and data warehouse operations.  
> **Illustrative DBMS:** PostgreSQL; the illustrative GUI tool is pgAdmin 4.

When operating a database, engineers need to know how to connect, check status, run SQL statements, inspect object structures, read errors, and perform basic administrative tasks. PostgreSQL provides command-line tools such as `psql`, `pg_isready`, `pg_dump`, and `pg_restore`. pgAdmin provides a graphical interface to register servers, browse schemas, run queries, and monitor activity.

A successful connection does not prove an application can perform every operation. The server might be running while the password is wrong; authentication might succeed while the role lacks schema privileges; a connection might open while queries time out or wait on locks. Therefore, verification must proceed layer by layer: configuration → DNS/network → TCP → TLS → authentication → database/schema/object privileges → actual SQL statement.

This lesson walks through using tools, verifying connections, and troubleshooting along a repeatable workflow. Examples use a hypothetical database `shopdb` and schema `app`; substitute your practice environment details.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish client tools, PostgreSQL server, and admin interfaces.
2. Connect to a database with `psql` using host, port, database, and role.
3. Use `pg_isready` to check whether the server is accepting connections.
4. Distinguish readiness from authentication and authorization.
5. Use `psql` meta-commands to inspect databases, schemas, tables, roles, and privileges.
6. Execute SQL files with controlled error handling, timing, and transactions.
7. Export/import data with `\copy` and understand how it differs from SQL `COPY`.
8. Create logical backups with `pg_dump` and inspect/restore them with `pg_restore`.
9. Register a PostgreSQL server in pgAdmin and use the Query Tool.
10. Monitor sessions, connections, queries, and database state using SQL.
11. Diagnose errors across DNS, TCP, TLS, authentication, privileges, and query layers.
12. Identify what information to collect when escalating an error to a DBA or infrastructure team.
13. Perform administrative actions safely, avoiding accidental deletion or credential exposure.
14. Build a checklist for connection verification and basic operations.

## 2. PostgreSQL Toolset: Client and Server

| Tool | Role | Where It Usually Runs |
|---|---|---|
| `psql` | Command-line client for running SQL and meta-commands | Developer machine, app host, or admin machine |
| `pg_isready` | Checks whether the server is accepting connections | Client/monitoring machine |
| `pg_dump` | Logical backup of a single database | Machine with PostgreSQL client tools |
| `pg_restore` | Restores an archive created by `pg_dump` | Machine with PostgreSQL client tools |
| `pg_dumpall` | Dumps a cluster as SQL, optionally including globals | Admin/backup machine |
| `pgAdmin 4` | Graphical administration interface for PostgreSQL | Desktop or web |
| `pg_ctl` | Manages a server instance on a self-managed host | Database server machine |
| `pg_basebackup` | Physical base backup | Admin/replica machine as configured |

### 2.1. Client Tools Do Not Need to Run on the Database Server

You can install PostgreSQL client tools on a laptop and connect to a database server on another machine. In that setup, `psql` runs on the laptop, SQL executes on the server, and results return to the client. File paths used by `\copy` belong to the client machine; file paths in SQL `COPY` belong to the server environment.

### 2.2. Checking Tool Versions

~~~bash
psql --version
pg_isready --version
pg_dump --version
pg_restore --version
~~~

These programs can be installed via the PostgreSQL installer, a package manager, or client tool bundles provided by your service provider. For `pg_dump`, use a client version with the same major version or newer than the server within PostgreSQL's supported range. Do not use a `pg_dump` older than the server's major version to dump a newer server; check the compatibility matrix for your running version.

### 2.3. Admin Tools Are Not the Database Engine

Having pgAdmin or `psql` installed does not mean a PostgreSQL server is installed and running on that machine. Conversely, the database server may run in a container or cloud service while your machine only needs client tools.

## 3. Preparing Information Before Connecting

| Information | Illustrative Example | Purpose |
|---|---|---|
| Host | `db.example.internal` | DNS name/IP of the server or proxy |
| Port | `5432` | PostgreSQL port, which may have been changed |
| Database | `shopdb` | Target database to connect to |
| Username | `app_reader` | Role used for authentication |
| Password/credential | Retrieved from secret manager | Authentication |
| TLS mode | `verify-full` | Encryption and server verification |
| CA certificate | Trusted CA path | Certificate verification |
| Application name | `manual-check` | Session identification in monitoring |

Do not guess host, port, database, or role from the project name. Use the configuration issued for the specific environment.

### 3.1. Do Not Put Passwords Directly in Commands

Avoid writing passwords in URIs, scripts, SQL files, Git, or commands saved in shell history. Some operating systems and tools expose command lines in process listings or save command history.

You can let `psql` prompt for the password:

~~~bash
psql -h db.example.internal -p 5432 -U app_reader -d shopdb -W
~~~

In production, prefer a secret manager, service file, or credential mechanism approved by the organization.

### 3.2. Service Files and Password Files

Libpq supports service definitions to group connection details in a configuration file, typically `.pg_service.conf` in the home directory (on Windows usually at `%APPDATA%\postgresql\.pg_service.conf`):

~~~ini
[shopdb_readonly]
host=db.example.internal
port=5432
dbname=shopdb
user=app_reader
sslmode=verify-full
application_name=manual-check
~~~

Connect using the service name:

~~~bash
psql "service=shopdb_readonly" -W
~~~

Passwords can be supplied via a secret manager or a password file using libpq's protection mechanism. On Windows, the default password file is usually `%APPDATA%\postgresql\pgpass.conf`; on Unix-like systems, usually `~/.pgpass` with restricted file permissions. Do not store passwords in shared service files or repositories. You can specify an alternate service file location via the `PGSERVICEFILE` environment variable.

### 3.3. Connection URI

A URI without secrets:

~~~text
postgresql://app_reader@db.example.internal:5432/shopdb?sslmode=verify-full&application_name=manual-check
~~~

If a password contains special characters and is included in a URI, it must be properly percent-encoded; it is best not to embed passwords into stored or shared URIs.

## 4. Connecting with psql

General syntax:

~~~bash
psql -h HOST -p PORT -U USER -d DATABASE
~~~

Example:

~~~bash
psql -h db.example.internal -p 5432 -U app_reader -d shopdb -W
~~~

Commonly used options:

| Option | Meaning |
|---|---|
| `-h` | Host |
| `-p` | Port |
| `-U` | Role/user |
| `-d` | Database |
| `-W` | Force password prompt |
| `-X` | Do not read personal `psqlrc` file on startup |
| `-c` | Execute a single command and exit |
| `-f` | Execute commands from a file |
| `-v` | Assign a `psql` variable |
| `-At` | Unaligned, tuples-only output, suitable for scripts |
| `-P pager=off` | Disable pager for output |

### 4.1. Local Connections

If PostgreSQL runs on the same machine and uses the default port:

~~~bash
psql -U postgres -d postgres
~~~

On Unix-like systems, connections over a Unix-domain socket may not require `-h`. On Windows, local connections typically use TCP loopback or the configured mechanism.

### 4.2. Specifying TLS

For servers with valid certificates and a trusted CA:

~~~bash
psql "host=db.example.internal port=5432 dbname=shopdb user=app_reader sslmode=verify-full application_name=manual-check" -W
~~~

`sslmode=verify-full` requires the client to verify both the certificate chain and hostname. Configure the appropriate CA, for example via `sslrootcert` or environment variables/client config. Never downgrade TLS verification just to bypass a certificate error; inspect the hostname, certificate expiry, CA chain, and endpoint.

### 4.3. Verifying the Active Connection

Once inside `psql`:

~~~sql
\conninfo
~~~

This command displays current connection details known to `psql`, such as database, user, host, and port. Do not post output containing internal infrastructure details to public channels if organizational policy restricts infrastructure disclosure.

## 5. Checking Server Readiness with pg_isready

`pg_isready` checks the response status of a PostgreSQL server:

~~~bash
pg_isready -h db.example.internal -p 5432 -d shopdb -U app_reader
~~~

Common exit codes:

| Exit Code | Meaning |
|---:|---|
| 0 | Server is accepting connections |
| 1 | Server is rejecting connections, e.g., starting up |
| 2 | No response received |
| 3 | No attempt made, e.g., invalid parameters |

`pg_isready` is not a full test for passwords or access privileges. It can report that the server is accepting connections even when the supplied user/database details are insufficient for an actual login session to succeed.

**Rule:** use `pg_isready` to check readiness; use an actual `psql` login to check authentication; run the required SQL statement to verify authorization and functionality.

### 5.1. Readiness Differs from Business Health Checks

A server accepting PostgreSQL connections does not mean all queries are fast or the application is healthy. The database might be running out of disk space, waiting on locks, experiencing replication lag, or have an inaccessible critical table.

A good health check separates:
- Liveness: the process is still running.
- Readiness: able to accept connections.
- Functional check: the role can access required objects and a minimal business query succeeds.

## 6. Browsing Databases and Objects with psql

Commands starting with a backslash are **psql meta-commands**, not SQL sent directly to PostgreSQL.

| Meta-command | Effect |
|---|---|
| `\?` | Help for meta-commands |
| `\h` | Help for SQL syntax |
| `\l` or `\list` | List databases |
| `\c shopdb` | Connect/switch database |
| `\dn` | List schemas |
| `\dt` | List tables |
| `\dv` | List views |
| `\di` | List indexes |
| `\ds` | List sequences |
| `\df` | List functions |
| `\du` | List roles |
| `\dp` | View table/sequence privileges |
| `\d app.customers` | View object structure |
| `\d+ app.customers` | View more detailed structure |
| `\conninfo` | View connection information |
| `\timing on` | Enable client-side execution timing |
| `\x auto` | Expanded display when needed |
| `\q` | Quit `psql` |

Example inspection pass:

~~~sql
\conninfo
\l
\c shopdb
\dn
\dt app.*
\d+ app.customers
\du
\dp app.*
~~~

### 6.1. Meta-Commands Are Not SQL

`\dt` is a `psql` command. If you send that string through JDBC, Node.js, or a Python driver as a regular SQL statement, the server will report a syntax error. In applications, query catalog/system views with SQL or use the driver's API.

### 6.2. Finding Objects by Pattern

~~~sql
\dt app.*
\df app.*
\di app.*
~~~

If an object does not appear, verify the database, schema, visibility privileges, and pattern. A role may lack access to data even if it knows the table name.

## 7. Running SQL Directly in psql

An SQL query:

~~~sql
SELECT
    customer_id,
    display_name,
    created_at
FROM app.customers
ORDER BY customer_id
LIMIT 10;
~~~

Enable timing:

~~~sql
\timing on
~~~

Display in record format:

~~~sql
\x auto
SELECT * FROM app.customers LIMIT 3;
~~~

Disable expanded mode:

~~~sql
\x off
~~~

### 7.1. Single Command vs. Multiple Commands

Use `-c` for a quick single query:

~~~bash
psql "service=shopdb_readonly" -c "SELECT current_database(), current_user;"
~~~

Use `-f` for an SQL file:

~~~bash
psql "service=shopdb_readonly" -X -v ON_ERROR_STOP=1 -f inspect.sql
~~~

`ON_ERROR_STOP` tells `psql` to stop executing the script if any SQL statement or meta-command fails. This is useful for automated verification scripts.

### 7.2. Running a File in a Transaction

If the file contains only commands permitted inside a transaction, you can use:

~~~bash
psql "service=shopdb_admin" -X -v ON_ERROR_STOP=1 --single-transaction -f migration.sql
~~~

The `--single-transaction` option wraps the entire file in a single transaction. Do not use it if the file contains commands disallowed inside a transaction block or manages `BEGIN`/`COMMIT` itself in conflicting ways. Read and inspect the file before running it.

### 7.3. psql Variables

Example script using a variable:

~~~sql
SELECT :'customer_code' AS customer_code;
~~~

Run:

~~~bash
psql "service=shopdb_readonly" -v customer_code=CUS-00042 -f lookup.sql
~~~

For user-supplied data, prefer parameter binding in application drivers. Never concatenate SQL strings manually due to SQL injection risks and escaping errors.

### 7.4. Controlling Output

~~~sql
\pset pager off
\pset border 2
\pset null '(NULL)'
\o query-result.txt
SELECT current_database(), current_user;
\o
~~~

`\o` redirects `psql` output to a client-side file; use carefully as results may contain sensitive data.

## 8. Exporting and Importing Data: COPY and \copy

PostgreSQL supports server-side `COPY` and client-side `\copy`.

### 8.1. COPY

~~~sql
COPY app.customers
TO '/var/lib/postgresql/export/customers.csv'
WITH (FORMAT CSV, HEADER TRUE);
~~~

File paths are interpreted from the **database server** perspective. The PostgreSQL server process must have filesystem access to the file; special database privileges may also be required.

### 8.2. \copy

~~~sql
\copy app.customers TO 'customers.csv' WITH (FORMAT CSV, HEADER TRUE)
~~~

`\copy` is a `psql` meta-command. It streams data over the connection and reads/writes files on the **machine running psql**. This is usually convenient for developers without access to the server filesystem.

Importing CSV:

~~~sql
\copy app.customers(customer_id, display_name) FROM 'customers.csv' WITH (FORMAT CSV, HEADER TRUE)
~~~

Ensure columns, order, data types, and constraints match the file. Test imports in a lab environment first; malformed data can fail the statement or insert unintended data if the schema permits it.

### 8.3. Windows Paths

~~~sql
\copy app.customers TO 'C:/temp/customers.csv' WITH (FORMAT CSV, HEADER TRUE)
~~~

Using `/` in paths generally helps avoid backslash escaping issues. The directory must exist, and the Windows account running `psql` must have write permissions.

### 8.4. Protecting Exported Data

CSV exports may contain personal information or sensitive data. Select only needed columns, restrict file permissions, encrypt in transit/at rest, and delete temporary copies per retention policy. Do not export an entire table just because `SELECT *` is convenient.

## 9. Logical Backups with pg_dump and pg_restore

`pg_dump` creates a logical backup of a single database. The custom format is suitable when you need to inspect archive contents and perform selective restores with `pg_restore`.

Create a custom backup:

~~~bash
pg_dump -h db.example.internal -p 5432 -U backup_role -d shopdb -Fc -f shopdb_backup.dump
~~~

Inspect the archive table of contents:

~~~bash
pg_restore --list shopdb_backup.dump
~~~

Restore into a new lab database:

~~~bash
createdb -h db-lab.example.internal -U restore_role shopdb_restore_lab
pg_restore -h db-lab.example.internal -U restore_role -d shopdb_restore_lab shopdb_backup.dump
~~~

This is an illustrative workflow. Before restoring, check the target database, privileges, version, extensions, and disk space. Never overwrite a production database based merely on a filename.

### 9.1. pg_dump Does Not Back Up the Whole Cluster

`pg_dump` backs up one database. Roles and cluster-wide objects are not completely included in a single-database dump. You may need to back up globals separately with `pg_dumpall --globals-only` per policy:

~~~bash
pg_dumpall -h db.example.internal -U backup_admin --globals-only -f globals.sql
~~~

The globals file may contain sensitive role/privilege information. Protect its access permissions and store it securely.

### 9.2. Restoring Is the Test of a Backup

The existence of a dump file does not prove it can be restored. Perform a test restore into an isolated environment, verify table counts, constraints, sample data, extensions, and business queries. Record restore duration and any errors.

### 9.3. Caution with Destructive Options

Options such as `--clean` and `--if-exists` can drop target objects before restoring. Use them only after confirming the target, backup, privileges, and rollback plan. This lesson does not ask you to run those options on real data.

## 10. pgAdmin 4: Registering a PostgreSQL Server

pgAdmin is a graphical management interface. It does not replace the database server; pgAdmin connects to PostgreSQL through its own driver/client components.

Server registration steps:

1. Open pgAdmin 4.
2. In the Browser tree, select Servers and choose Register → Server.
3. General tab: set a recognizable name, e.g., `ShopDB - Development`.
4. Connection tab: enter hostname/address, port, maintenance database, and username.
5. Configure password handling according to the environment's security policy; do not save passwords on unprotected devices.
6. SSL tab: select the TLS mode and CA/client certificates required by the server.
7. Save and connect.
8. Expand Databases → shopdb → Schemas → app → Tables to browse objects.

The server name on the General tab is only a display label in pgAdmin, not necessarily the actual hostname.

### 10.1. Maintenance Database

pgAdmin needs an initial database to connect to. Typically `postgres` or any database the role has CONNECT privilege on can be used. If the role is only allowed to connect to `shopdb`, specify `shopdb` instead of the default `postgres`.

### 10.2. Password Storage

If you choose to save passwords, pgAdmin stores credentials using its own application protection mechanism. Enable this only on protected devices and in accordance with internal policy. Do not share configuration files containing secrets or the master password.

### 10.3. Connecting via SSH Tunnel or Proxy

Some environments do not expose PostgreSQL directly to client networks. You may need a VPN, bastion, SSH tunnel, or private endpoint per infrastructure guidelines. Do not open firewalls or expose database ports to the Internet just to "test quickly."

## 11. Browsing Data and Structure in pgAdmin

In the Browser tree:

- Databases: list of databases visible to the role.
- Schemas: namespaces inside the current database.
- Tables: tables.
- Views/Materialized Views: views and materialized views.
- Sequences: sequences.
- Functions/Procedures: routines.
- Login/Group Roles: roles and permission groups.

Right-clicking an object opens a menu for Properties, Scripts, Query Tool, or other actions. Exact menu items depend on the pgAdmin version and current privileges.

### 11.1. Properties and SQL Definitions

Use Properties to inspect names, owners, columns, constraints, and settings. The Scripts submenu can generate SQL to create/modify objects; read generated scripts carefully before executing them.

Never click Save/Drop/Truncate just to "take a look." GUI actions can execute real changes on the server.

### 11.2. Query Tool

The Query Tool lets you write SQL, run statements, and view results. You can use it to check `SELECT current_database(), current_user`, inspect tables and sample data, run `EXPLAIN`, check privileges, or execute DDL/DML in a lab environment.

Confirm the exact selected server and database before running UPDATE, DELETE, ALTER, or DROP.

## 12. Query Tool: Quick Checks with SQL

Query to identify the current session:

~~~sql
SELECT
    version() AS server_version,
    current_database() AS database_name,
    session_user,
    current_user,
    current_schema(),
    inet_server_addr() AS server_address,
    inet_server_port() AS server_port,
    pg_backend_pid() AS backend_pid,
    now() AS transaction_time;
~~~

`inet_server_addr()` can return NULL when connected over a Unix-domain socket. `now()` returns the transaction timestamp, not the commit timestamp.

Check session timezone:

~~~sql
SHOW TimeZone;
~~~

Check search path:

~~~sql
SHOW search_path;
~~~

Checking the client version is not the same as the server version: `psql --version` shows the client version, whereas `SELECT version()` shows the server version.

## 13. Checking Connection and Object Privileges

Being able to connect to a database does not guarantee you can query tables.

~~~sql
SELECT
    has_database_privilege(
        current_user, current_database(), 'CONNECT'
    ) AS can_connect,
    has_schema_privilege(
        current_user, 'app', 'USAGE'
    ) AS can_use_schema,
    has_table_privilege(
        current_user, 'app.customers', 'SELECT'
    ) AS can_read_customers,
    has_table_privilege(
        current_user, 'app.customers', 'INSERT'
    ) AS can_insert_customers,
    has_table_privilege(
        current_user, 'app.customers', 'UPDATE'
    ) AS can_update_customers;
~~~

The `true`/`false` output shows whether the current role holds the effective privilege. Privileges may come directly, through role membership, or via PUBLIC; privilege check functions reflect the combined result.

### 13.1. Inspecting Privileges in psql and pgAdmin

In `psql`:

~~~sql
\dp app.*
\dn+
\du+
~~~

In pgAdmin, you can open Properties → Privileges or view the corresponding SQL script. Tab names and layout vary across versions.

### 13.2. Do Not Grant Superuser to Bypass Errors

If a query fails with `permission denied`, check in this order:

1. Are you connected to the right database?
2. Who is the current role (`current_user`)?
3. Does it have `USAGE` on the schema?
4. Does it have the privilege on the table/view/function?
5. Does it have the needed sequence privileges?
6. Do privileges come via membership or PUBLIC?
7. Is an RLS policy filtering rows?

Grant only the least privileges needed to the appropriate role. Never use superuser as the application account.

## 14. Checking Server and Connection Status

### 14.1. Listing Current Sessions

~~~sql
SELECT
    pid,
    usename,
    datname,
    application_name,
    client_addr,
    state,
    backend_start,
    xact_start,
    query_start,
    wait_event_type,
    wait_event
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY backend_start;
~~~

Common states include `active`, `idle`, `idle in transaction`, and various wait states. Not every role can see the full query text of other sessions; visibility depends on configuration and role privileges.

### 14.2. Counting Connections by State

~~~sql
SELECT
    state,
    count(*) AS connection_count
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state
ORDER BY connection_count DESC;
~~~

### 14.3. Checking Connection Limits

~~~sql
SHOW max_connections;

SELECT count(*) AS current_connections
FROM pg_stat_activity;
~~~

Counting across the whole cluster differs from counting only the current database. When reconciling numbers, filter the right scope and include connections from monitoring, DBAs, workers, poolers, and applications.

### 14.4. Observing Long-Running Transactions

~~~sql
SELECT
    pid,
    usename,
    application_name,
    state,
    now() - xact_start AS transaction_age,
    wait_event_type,
    wait_event,
    left(query, 160) AS query_text
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
~~~

Long-lived `idle in transaction` sessions can hold locks/snapshots and block vacuum. Do not terminate a backend solely based on transaction age; verify the owner, impact, and handling procedure first.

## 15. Inspecting Server Logs and Errors

Client-side error messages are often only part of the picture. Server logs can reveal which role/database was rejected, which authentication rule matched, whether a query was canceled due to timeout, whether a backend was terminated, server restarts/failovers, disk/checkpoint/recovery errors, deadlocks, or lock timeouts.

Log paths and access methods depend on PostgreSQL configuration, the OS, containers, or cloud providers. On managed services, view logs through the provider's console/monitoring rather than looking for files on the client machine.

### 15.1. Useful Information in Logs

A log line may contain timestamp, PID, user, database, `application_name`, client address, SQLSTATE, and message. The `log_line_prefix` setting controls which fields appear.

Do not indiscriminately enable logging of all queries and parameters: queries may contain personal data, tokens, or secrets.

### 15.2. SQLSTATE

PostgreSQL provides SQLSTATE codes so applications can classify errors:

| SQLSTATE | Meaning |
|---|---|
| `28P01` | Password authentication failed |
| `3D000` | Invalid catalog name / database does not exist |
| `42501` | Insufficient privilege |
| `42P01` | Undefined table |
| `57014` | Query canceled, often due to cancellation or statement timeout |
| `53300` | Too many connections |
| `40001` | Serialization failure |
| `40P01` | Deadlock detected |

Text messages can change across versions/locales; application error handling should rely on SQLSTATE and context.

## 16. Layered Connection Diagnostic Workflow

When unable to connect, do not change multiple settings at once. Work from lower layers to higher layers to isolate the cause.

~~~mermaid
flowchart TD
    A["Verify configuration"] --> B{"DNS resolves?"}
    B -->|No| C["Check hostname, DNS, VPN"]
    B -->|Yes| D{"TCP port reachable?"}
    D -->|No| E["Check listener, route, firewall"]
    D -->|Yes| F["pg_isready: server accepting?"]
    F --> G["psql: TLS and authentication"]
    G --> H{"Login succeeded?"}
    H -->|No| I["Check CA, credentials, pg_hba.conf"]
    H -->|Yes| J["Check CONNECT, schema, and object privileges"]
    J --> K["Run minimal query and inspect logs/pg_stat_activity"]
~~~

### Step 1 — Verify Configuration

Check host, port, database, username, TLS mode, CA, and service name. Confirm the right dev/staging/production environment.

### Step 2 — Check DNS

On Windows PowerShell:

~~~powershell
Resolve-DnsName db.example.internal
~~~

On Linux/macOS:

~~~bash
nslookup db.example.internal
~~~

If the hostname does not resolve, check DNS/VPN/private network settings and the issued endpoint name.

### Step 3 — Check TCP

On Windows:

~~~powershell
Test-NetConnection db.example.internal -Port 5432
~~~

On Linux you can use `nc -vz host port` if available. TCP failure can be caused by the server not listening, firewalls, routing, security groups, or the wrong port.

### Step 4 — Check PostgreSQL Readiness

~~~bash
pg_isready -h db.example.internal -p 5432 -d shopdb -U app_reader
~~~

If the server rejects or does not respond, check server status, port, listener, proxy, and logs.

### Step 5 — Check Real TLS and Authentication

~~~bash
psql "host=db.example.internal port=5432 dbname=shopdb user=app_reader sslmode=verify-full" -W
~~~

If `pg_isready` reports accepting connections but `psql` cannot log in, focus on credentials, TLS, `pg_hba.conf`, or `CONNECT` privilege.

### Step 6 — Check SQL and Privileges

After logging in:

~~~sql
SELECT current_database(), current_user, current_schema();
SELECT 1;
~~~

Then run `has_schema_privilege`, `has_table_privilege`, or a minimal business query.

### Step 7 — Check Load and Server State

If connections succeed but queries are slow, check `pg_stat_activity`, wait events, transaction age, locks, CPU/I/O, and logs. Do not assume every slow issue is a network problem.

## 17. Common Connection Errors and Troubleshooting Directions

| Message/Symptom | Likely Failing Layer | Next Check |
|---|---|---|
| `could not translate host name` | DNS | Hostname, DNS, VPN |
| `connection refused` | TCP/listener | Service, port, firewall, proxy |
| `timeout expired` | DNS/network/TCP/pool | Route, security group, pool wait, server load |
| `no route to host` | Network | Route, VPN, firewall |
| `server does not support SSL` | TLS/endpoint config | Endpoint, `sslmode`, proxy |
| `certificate verify failed` | TLS trust/hostname | CA, expiry, SAN, hostname |
| `password authentication failed` | Authentication | Secret, username, auth config |
| `no pg_hba.conf entry` | Server auth rule | Client address, database, user, SSL mode |
| `database does not exist` | Database selection | Database name, environment |
| `role does not exist` | Identity | Username/cluster |
| `permission denied for schema` | Authorization | `USAGE`/`CREATE` on schema |
| `permission denied for table` | Authorization | Table/column privileges, membership |
| `too many clients already` | Capacity | Pool budget, leaked connections, `max_connections` |
| Query hangs indefinitely | Query/lock/resource | `EXPLAIN`, wait event, timeout, server load |

### 17.1. Authentication Failed

Never send passwords in chat or tickets. Check the secret manager, username, and environment; if a credential reset is needed, follow the security procedure. Server logs help distinguish wrong passwords from mismatched `pg_hba` rules.

### 17.2. No pg_hba.conf Entry

`pg_hba.conf` controls which clients can authenticate to which databases using which methods. PostgreSQL evaluates lines in order; the first matching line applies. Have a DBA check address, database, role, SSL, and auth method.

Do not add permissive rules like `0.0.0.0/0` just to make a connection succeed. Restrict CIDR ranges and enforce TLS per policy.

### 17.3. Too Many Connections

Check pool totals across all application replicas, connection leaks, background jobs, and admin connections. Do not blindly increase `max_connections` without evaluating memory and capacity.

### 17.4. Permission Denied

Identify `current_user`, the fully qualified `schema.table` object, the intended action, and the missing privilege. Check RLS if SELECT succeeds without error yet returns fewer rows than expected.

## 18. Checking Server Configuration with Administrative Privileges

The following queries require appropriate privileges and should only be run in authorized environments.

### 18.1. Which Addresses/Ports Is the Server Listening On?

~~~sql
SHOW listen_addresses;
SHOW port;
~~~

`listen_addresses` determines which addresses the server listens on. Change it only when you understand the network scope and firewall rules; changing this parameter typically requires restarting PostgreSQL.

### 18.2. Checking Server-Side TLS

~~~sql
SHOW ssl;
SHOW ssl_min_protocol_version;
~~~

Available parameters and visibility depend on version/configuration. Do not infer TLS state for a specific connection from `SHOW ssl` alone; check connection details in `pg_stat_ssl` if you have privileges:

~~~sql
SELECT
    a.pid,
    a.usename,
    a.application_name,
    s.ssl,
    s.version,
    s.cipher
FROM pg_stat_activity AS a
LEFT JOIN pg_stat_ssl AS s USING (pid)
WHERE a.pid = pg_backend_pid();
~~~

### 18.3. Reloading Configuration

Some PostgreSQL configuration changes can be applied via reload; others require a restart. On a self-managed server, a DBA can use the service manager or the appropriate SQL function:

~~~sql
SELECT pg_reload_conf();
~~~

This command requires appropriate privileges and only reloads parameters that support reload. It does not replace a restart for parameters requiring restart.

## 19. Basic PostgreSQL Service Management

Process management depends on the operating system and installation method.

### 19.1. Windows

On Windows, check services:

~~~powershell
Get-Service *postgres*
~~~

Service status may be Running, Stopped, or transitional states. The service name depends on version/installer. Starting/stopping/restarting may require Windows administrator privileges.

Do not stop a shared database service without a scheduled maintenance window and approval.

### 19.2. Linux with systemd

On some distributions:

~~~bash
sudo systemctl status postgresql
~~~

Unit names may differ by package/cluster, e.g., units with a version suffix. Use the command matching your OS and installation.

### 19.3. pg_ctl on Self-Managed Servers

`pg_ctl` can start/stop/check status of a PostgreSQL server instance when run under the proper OS account and data directory:

~~~bash
pg_ctl status -D /path/to/data
~~~

Do not run `pg_ctl` on a client machine to control a remote server. Managed/cloud services generally do not grant direct OS/service manager access; use the provider's control plane.

### 19.4. Restart vs. Reload

- Reload rereads reloadable settings without stopping backends.
- Restart stops and starts the server, disconnecting active connections.
- Some parameters only take effect after a restart.

Check the `context` column in PostgreSQL's parameter documentation for your version before changing settings.

## 20. Inspecting Queries and Execution Plans

When connections succeed but queries are slow, use `EXPLAIN` to inspect the plan:

~~~sql
EXPLAIN
SELECT customer_id, display_name
FROM app.customers
WHERE customer_id = 42;
~~~

In a lab environment, you can measure actual execution:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT customer_id, display_name
FROM app.customers
WHERE customer_id = 42;
~~~

`EXPLAIN ANALYZE` executes the statement. With SELECT, it runs the query; with DML, it actually modifies data. Never run `EXPLAIN ANALYZE` on a production UPDATE/DELETE just to "take a look" without proper transaction/rollback handling and impact assessment.

pgAdmin can display graphical plans for queries. Inspect estimated rows, actual rows, buffers, and scan nodes; do not look solely at total execution time from a single run.

## 21. Safe Operations in CLI and GUI

Operational principles:

1. Verify server name, database, role, and environment before running DDL/DML.
2. Use a least-privilege role; never use superuser for everyday queries.
3. Use parameterized queries in applications.
4. For important UPDATE/DELETE statements, run a SELECT check with the same condition first.
5. Use transactions when grouping multiple changes into an atomic unit.
6. Verify the number of affected rows.
7. Back up and verify restore capability before major changes.
8. Never run scripts you have not read or whose effects you do not understand.
9. Never use DROP/TRUNCATE/`--clean` just to experiment.
10. Never write passwords, tokens, or sensitive data into logs.
11. Record commands, timestamps, environment, and results per change management procedures.
12. Stop and ask a DBA when an operation exceeds your privileges or could impact service.

### 21.1. Using Transactions for Rollbackable Operations

~~~sql
BEGIN;

UPDATE app.customers
SET display_name = 'Lan Nguyen'
WHERE customer_id = 42;

SELECT customer_id, display_name
FROM app.customers
WHERE customer_id = 42;

-- If the result is correct:
COMMIT;

-- If the result is wrong, replace COMMIT with ROLLBACK.
~~~

Transactions do not protect against consequences outside the database; for instance, sending an email or calling an API while a transaction is open cannot be rolled back automatically.

### 21.2. Inspecting Before Running Scripts

Read the file contents, identify DDL/DML statements, transaction boundaries, required privileges, target database, and idempotency. For migration scripts, verify backups and the rollback plan.

## 22. Lab: Diagnosing a PostgreSQL Connection

Perform this in a lab environment or an assigned database.

### Step 1 — Verify Client Tools

~~~bash
psql --version
pg_isready --version
~~~

### Step 2 — Check Readiness

~~~bash
pg_isready -h db-lab.example.internal -p 5432 -d shopdb -U lab_reader
~~~

Record the exit code and message.

### Step 3 — Connect for Real

~~~bash
psql -h db-lab.example.internal -p 5432 -U lab_reader -d shopdb -W
~~~

Provide credentials through the prompt or the lab's secret mechanism.

### Step 4 — Confirm Identity and Endpoint

~~~sql
\conninfo

SELECT
    current_database(),
    session_user,
    current_user,
    inet_server_addr(),
    inet_server_port(),
    pg_backend_pid();
~~~

### Step 5 — Check Privileges

~~~sql
SELECT
    has_database_privilege(current_user, current_database(), 'CONNECT'),
    has_schema_privilege(current_user, 'app', 'USAGE'),
    has_table_privilege(current_user, 'app.customers', 'SELECT');
~~~

### Step 6 — Run a Minimal Business Query

~~~sql
SELECT customer_id, display_name
FROM app.customers
ORDER BY customer_id
LIMIT 5;
~~~

If an error occurs, record the SQLSTATE, sanitized message (with secrets stripped), and denied object.

### Step 7 — Observe the Session

~~~sql
SELECT
    pid,
    usename,
    application_name,
    state,
    wait_event_type,
    wait_event
FROM pg_stat_activity
WHERE pid = pg_backend_pid();
~~~

### Step 8 — Exit and Record Findings

~~~sql
\q
~~~

Record: whether `pg_isready` detected the server; whether `psql` authenticated successfully; whether SQL identity matches the target environment; whether the role has schema/table privileges; and whether the minimal query succeeded.

## 23. Connection Verification and Basic Operations Checklist

1. Have host, port, database, and username been verified?
2. Are client tool versions compatible?
3. Does DNS resolve the hostname?
4. Is the TCP port reachable from the client machine?
5. Does `pg_isready` report the server as accepting connections?
6. Does TLS verify both the CA and hostname properly?
7. Does actual login via `psql`/pgAdmin succeed?
8. Do `current_database()` and `current_user` match the intended environment?
9. Does the role have `CONNECT`, schema `USAGE`, and required object privileges?
10. Does a minimal query execute successfully?
11. Are `psql` meta-commands and SQL properly distinguished?
12. Do scripts use `ON_ERROR_STOP` or appropriate error handling?
13. Are `COPY`/`\copy` using the right server/client filesystem?
14. Are backups created, verified, and restore-tested?
15. Is pgAdmin connected to the intended server/database before modifying operations?
16. Are pools/sessions/connections monitored?
17. Do logs contain sufficient diagnostic detail without exposing secrets?
18. Are slow queries inspected using wait events and `EXPLAIN`?
19. Do service reloads/restarts follow authorization and maintenance windows?
20. Are DDL/DML actions reviewed, backed up, and impact-controlled?

## 24. Self-Practice Exercises with Answers

### Exercise 1 — psql

Which tool allows running interactive SQL from a PostgreSQL terminal?

**Answer:** `psql`, a command-line client that connects to a PostgreSQL server.

### Exercise 2 — pg_isready

`pg_isready` returns exit code 0. Does that prove the password is correct?

**Answer:** No. It checks whether the server is accepting connections; an actual `psql` login is needed to verify authentication.

### Exercise 3 — Authentication and Authorization

`psql` logs in successfully, but selecting a table returns `permission denied`. Which layer is failing?

**Answer:** Authorization. Connection and authentication succeeded, but the role lacks required privileges on the schema/table/column or is restricted by a policy.

### Exercise 4 — psql Meta-Commands

Is `\dt` an SQL statement sent to the server?

**Answer:** No. It is a meta-command handled by `psql`. Application drivers cannot send it as regular SQL.

### Exercise 5 — Switching Databases

In `psql`, which command switches to the `shopdb` database?

**Answer:** `\c shopdb`.

### Exercise 6 — Checking Identity

Which SQL statement shows the current database and role?

**Answer:** `SELECT current_database(), current_user;`.

### Exercise 7 — COPY and \copy

From which machine does `\copy` read files?

**Answer:** The machine running `psql`. SQL `COPY` uses the database server's filesystem.

### Exercise 8 — TLS

What does `sslmode=verify-full` verify?

**Answer:** The server's certificate chain against the configured trusted CA and the server hostname.

### Exercise 9 — pgAdmin

Is the server name in pgAdmin's General tab the actual hostname?

**Answer:** No. It is a display label; the actual hostname is specified in the connection details.

### Exercise 10 — Backups

Does a normal `pg_dump` back up one database or the entire cluster?

**Answer:** One database. Roles and global objects must be backed up separately per policy, e.g., `pg_dumpall --globals-only`.

### Exercise 11 — Restores

Does having a dump file guarantee the backup can be restored?

**Answer:** No. You must inspect the archive and perform a test restore in an isolated environment, verifying schemas, data, and queries.

### Exercise 12 — Too Many Connections

An application reports too many connections. Should you immediately increase `max_connections`?

**Answer:** No. First inspect total pool sizes across all instances, connection leaks, workers, monitoring, and server capacity.

### Exercise 13 — pg_stat_activity

Which view shows currently connected backends/sessions?

**Answer:** `pg_stat_activity`.

### Exercise 14 — Permission Denied for Schema

A role has `SELECT` on a table but lacks `USAGE` on the schema. Will querying the table succeed?

**Answer:** Generally no. The role needs `USAGE` on the schema in addition to the privilege on the table.

### Exercise 15 — Connection Refused

DNS resolves, but the TCP connection is refused. What should you check?

**Answer:** PostgreSQL listener, port, service status, firewall, proxy, and endpoint.

### Exercise 16 — Certificate Verify Failed

Should you immediately disable TLS verification just to get connected?

**Answer:** No. Check the CA, certificate expiry, hostname/SAN, and endpoint configuration; maintain verification per security policy.

### Exercise 17 — SQLSTATE

What does SQLSTATE `42501` typically indicate?

**Answer:** Insufficient privilege — the role lacks permission to perform the operation.

### Exercise 18 — Service Reload

Does `pg_reload_conf()` replace a restart for all parameters?

**Answer:** No. Only reload-capable parameters take effect; parameters requiring restart still need a restart per operational procedures.

### Exercise 19 — EXPLAIN ANALYZE

Does `EXPLAIN ANALYZE` execute the statement?

**Answer:** Yes. For DML, it can modify real data. Use it only after assessing impact and with appropriate transaction/rollback wrapping in a lab.

### Exercise 20 — Diagnostic Workflow

State a sensible order of checks when `psql` fails to connect.

**Answer:** Verify configuration → DNS → TCP → `pg_isready` → TLS/authentication with `psql` → database/schema/object privileges → actual query → server logs and system load.

## 25. Core Takeaways

**Command-line tools and admin interfaces help observe, query, and operate PostgreSQL; they do not replace understanding connection layers and access privileges.**

Remember:

- `psql` runs SQL and meta-commands; `pg_isready` only checks readiness.
- A successful connection does not prove the role can read/write data.
- pgAdmin helps browse objects and run the Query Tool, but GUI actions can still modify real data.
- `\copy` uses client-side files; `COPY` uses server-side files.
- `pg_dump` is a logical backup for a single database; verify and test-restore backups.
- Diagnose connectivity layer by layer: DNS → TCP → TLS → authentication → authorization → query.
- Use `pg_stat_activity`, server logs, and SQLSTATE for diagnosis.
- Never share passwords, open network access arbitrarily, or use superuser for routine tasks.
- Verify the target environment, database, and role before running DDL/DML or destructive operations.
- Monitor, back up, test restores, and document changes per operational procedures.

A sound operational workflow enables engineers to **identify the right server, authenticate with the right identity, understand active privileges, inspect state, and troubleshoot based on evidence**. This is the foundation for safe, consistent database connectivity and administration throughout the system lifecycle.
