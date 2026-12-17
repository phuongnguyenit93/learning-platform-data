# Database Servers, Running Instances, and Internal Databases

> **Chapter:** Database Management Systems  
> **Scope:** DATABASE_FUNDAMENTALS — foundations of database management systems, relational and non-relational models, table structures, keys, integrity constraints, normalization, SQL, transactions, concurrent access, indexes, and data operations.

## 1. One Server Address Can Host Multiple Databases

Suppose an online store deploys PostgreSQL to serve its e-commerce application. The development team receives connection details:

```text
Host: db.shop.internal
Port: 5432
Database: shop
Username: shop_app
Password: (provisioned via secret channel)
```

A team member asks: "Is this server the `shop` database itself? If we want to add a `reporting` database, do we need to rent another server? My laptop has PostgreSQL 16 installed, so does that mean the server is running version 16 too?"

These questions touch different layers of a database system. To connect, deploy, or troubleshoot properly, you need to distinguish:

- **Server / host:** the physical machine, virtual machine, container, or infrastructure service where the database software runs. In conversation, "database server" also commonly refers to the DBMS service listening for connections.
- **Database Management System (DBMS):** software such as PostgreSQL, MySQL, or Microsoft SQL Server that provides storage, querying, and data management capabilities.
- **Running instance:** a started DBMS process/service using its configuration and resources to accept connections, execute queries, and manage data. Exact definitions of *instance* vary by product.
- **Database:** a collection of data managed inside the DBMS, with its own name and logical scope according to the DBMS's model.
- **Schemas and objects:** namespaces and components such as tables, views, functions, indexes, and sequences. Where schemas sit in the hierarchy depends on the DBMS.

One host can run multiple independent DBMS instances; one running instance typically manages multiple databases; each database can contain multiple schemas and objects. However, exact limits and structural layouts depend on the product and deployment architecture.

### Learning Objectives

After this lesson, you will be able to:

1. Explain how servers, DBMS software, instances, databases, schemas, and tables differ.
2. Read connection details and identify which service, instance, and database an application connects to.
3. Distinguish client tool versions, running DBMS versions, and database compatibility levels.
4. Recognize how PostgreSQL, MySQL, and SQL Server organize components while avoiding blindly applying one system's terminology to another.
5. Choose an appropriate separation boundary when deploying multiple applications or environments.

## 2. Viewing the System Layer by Layer

The high-level diagram below illustrates a common organization in relational DBMSs:

```mermaid
flowchart TD
    H[Physical machine / VM / cloud service] --> I[Running DBMS instance]
    I --> D1[(Database: shop)]
    I --> D2[(Database: reporting)]
    I --> D3[(Database: inventory)]
    D1 --> S1[Schema: public]
    D1 --> S2[Schema: billing]
    S1 --> T1[Tables, views, indexes, functions]
    S2 --> T2[Tables, views, indexes, functions]
    C[Application / SQL tool] -->|Connects to endpoint and selects database| I
```

This diagram is a conceptual model. Across products, boundaries or names differ: for instance, MySQL commonly treats `database` and `schema` as equivalent terms, whereas PostgreSQL and SQL Server place schemas inside a database.

### Host and Endpoint

The host provides compute, memory, storage, and network resources. It may be a data-center server, a VM, a container, or a cloud managed DBMS service. Applications rarely need to know where the physical hardware resides; they need an **endpoint** to locate and connect to the service.

An endpoint typically includes:

- **Hostname or IP address:** e.g., `db.shop.internal` or `10.20.0.15`.
- **Port:** the network port the service listens on—e.g., PostgreSQL defaults to `5432`, MySQL defaults to `3306`. This can be configured differently.
- **Protocol and security options:** connection protocol, TLS, certificates, or authentication methods depending on the environment.
- **Credentials:** username, password, or other authentication tokens. Secrets must be provisioned and stored via secure mechanisms.

A hostname is not a database name. One endpoint can serve multiple databases. Conversely, one database may be reachable via multiple endpoints in architectures with read replicas, proxies, or failover setups.

### DBMS Software

The DBMS is the program that manages data. It parses queries, verifies permissions, coordinates concurrent operations, manages buffers, writes data to storage, and provides backup/recovery capabilities according to product features.

A DBMS is usually installed as an OS service or run inside a container. On cloud managed services, the provider may abstract away the OS and process management; users still interact with a provisioned DBMS service, endpoint, version, and databases.

### Running Instance

In many DBMS docs, an **instance** refers to an active DBMS runtime environment consisting of a process or group of processes, memory regions, background workers, and runtime configuration. The instance accepts connections, executes commands, and accesses the data area it manages.

An instance has its own lifecycle: started, running, stopped, restarted, or placed in recovery/maintenance mode. Installing DBMS software on a machine does not mean an instance is running. Similarly, a running process does not guarantee applications can connect successfully: ports may be blocked, authentication may fail, or the target database might not be ready.

One host can run multiple independent instances. They typically need separate configurations, separate ports or sockets, separate data directories, and dedicated resource allocations as supported by the product. Running multiple instances on the same host still means they share CPU, RAM, disk, and single-host failure risk.

### Database, Schema, and Table

A database is a logical boundary holding data and objects managed by the DBMS. Inside it can be tables, views, indexes, functions, procedures, data types, and other objects. Databases are typically created, granted permissions on, backed up, and restored using DBMS mechanisms.

A schema is a namespace used to group objects. For example, a `billing` schema might hold `invoices` and `payments`; an `inventory` schema might hold `products` and `stock_movements`. Grouping helps organize names, permissions, and administration. A schema does not necessarily correspond to a separate server or separate process.

A table stores data in rows and columns in the relational model. A table belongs to a database and schema according to product rules. For instance, `billing.invoices` is not a separate database; it is an object inside a database.

## 3. Terminology Varies by DBMS

Products do not use identical terminology. Understanding specific hierarchies prevents mistakes when reading docs, configuring systems, and running admin commands.

| DBMS | Common Hierarchy | Key Takeaway |
|---|---|---|
| PostgreSQL | One server instance manages one PostgreSQL cluster (data directory), containing multiple databases; each database contains multiple schemas. | In PostgreSQL terminology, a *cluster* usually means the collection of databases managed by one instance, not necessarily a multi-node distributed cluster. |
| MySQL | One MySQL server instance manages multiple databases/schemas; each database holds tables and related objects. | MySQL documentation often uses `database` and `schema` interchangeably. |
| Microsoft SQL Server | One machine can host multiple SQL Server instances; each instance manages multiple databases; each database can have multiple schemas. | Has default instances and named instances; the instance name participates in identifying the connection target. |

### PostgreSQL Example

PostgreSQL uses the term *database cluster* for the set of databases managed by a single server instance. A PostgreSQL cluster is typically initialized with a data directory. When the server starts against that data directory, it manages the databases inside the cluster. Each database has its own schemas; the `public` schema is typically present by default, though permissions and usage depend on version and configuration.

```text
Host db01
└── PostgreSQL server instance (running, port 5432)
    └── PostgreSQL cluster / data directory
        ├── database: shop
        │   ├── schema: public
        │   │   ├── customers
        │   │   └── orders
        │   └── schema: billing
        │       └── invoices
        ├── database: reporting
        │   └── schema: public
        │       └── daily_sales
        └── database: postgres
```

Important point: a PostgreSQL connection always operates within the context of a single database at a time. To access another database, an application normally opens a new connection or switches connections as supported by the driver; you cannot treat multiple databases in the same cluster as schemas that can be freely joined using standard syntax.

### MySQL Example

A MySQL server instance can manage multiple databases. In MySQL, `SCHEMA` is a synonym for `DATABASE` in many statements and docs. Thus the conceptual layout can be pictured as:

```text
Host db02
└── MySQL server instance (running, default port 3306)
    ├── database/schema: shop
    │   ├── customers
    │   └── orders
    └── database/schema: reporting
        └── daily_sales
```

Applications choose a default database on connect or switch databases using `USE`. Do not impose PostgreSQL or SQL Server's "schemas always live inside a database" assumption onto MySQL terminology.

### SQL Server Example

SQL Server distinguishes host, instance, database, and schema. One machine can run a default instance and one or more named instances. Each instance can manage multiple databases. Within a database, schemas group objects such as tables and views.

```text
Host sql01
├── SQL Server instance: MSSQLSERVER (default)
│   ├── database: Shop
│   │   ├── schema: Sales
│   │   │   └── Orders
│   │   └── schema: Billing
│   │       └── Invoices
│   └── database: Reporting
└── SQL Server instance: ANALYTICS (named)
    └── database: Warehouse
```

When connecting to a named instance, clients may use hostname plus instance name, or a specific endpoint/port depending on network configuration. Default instances and named instances follow different addressing rules.

## 4. Which Version Are We Talking About?

When someone says "the system is running version 16," ask which component that version refers to. An environment can simultaneously have:

1. **Client version:** the tool on the calling machine—for example, `psql`, `mysql`, a JDBC/ODBC driver, or an admin GUI.
2. **Server/DBMS version:** the software version of the instance accepting and processing connections.
3. **Database version or compatibility level:** some DBMSs have per-database compatibility level settings that affect SQL interpretation or backward-compatible behavior.
4. **Extension, driver, and auxiliary versions:** plugins, extensions, connectors, or libraries each have their own version lifecycles.

These versions do not have to match. For example, a developer's laptop may have a newer `psql` client than the staging PostgreSQL server. Client and server can still communicate when protocols and features are compatible; however, never infer compatibility from version numbers alone.

### Distinguishing Installed Binaries from the Running Version

On a server, multiple DBMS installations or binaries may exist. A running service may still be executing an older binary until upgraded and restarted properly. Therefore:

- Running a client version command only reports the client version.
- Querying over an active connection reports the server actually answering that connection.
- Service managers or OS tools help verify which instance is running, which binary/config it uses, and which endpoints are open.

PostgreSQL example:

```bash
# Run on a machine with psql installed: this is the client version.
psql --version

# After connecting: this queries the server version actually responding.
psql -h db.shop.internal -p 5432 -U shop_app -d shop
```

Inside the `psql` session:

```sql
SELECT version();
SHOW server_version;

SELECT
    current_database() AS database_name,
    current_user AS login_role,
    inet_server_addr() AS server_address,
    inet_server_port() AS server_port;
```

`psql --version` does not prove the server at `db.shop.internal` is running that same version. The two outputs come from two different components.

### DBMS Version Is Not the Same as Data Format Version

Upgrading DBMS software can involve internal catalogs, storage formats, extensions, SQL behavior, and compatibility changes. Some systems have per-database compatibility levels; others require format conversions or dedicated data-upgrade procedures.

Therefore, before upgrading, identify clearly:

- Source and target **server** versions.
- Which databases and extensions will be affected.
- Compatibility of applications, drivers, and SQL syntax.
- How internal data/structures are upgraded according to product documentation.
- Verified backups and a rollback or recovery plan.
- Maintenance windows, expected downtime, and post-upgrade verification steps.

Never assume simply installing a new binary automatically and safely converts all databases. Upgrade procedures depend on the specific DBMS and version.

## 5. Connecting to the Right Instance and Database

A connection string usually specifies where the service listens and which database the application wants to use. Conceptual form:

```text
protocol://username@hostname:port/database
```

This is a conceptual notation; actual syntax varies by driver. An application configuration may contain host, port, database, username, TLS options, and a secret reference for the password. Never hardcode passwords in source code, committed config files, or logs.

The connection lifecycle can be visualized as:

```mermaid
sequenceDiagram
    participant App as Application
    participant Net as Network / endpoint
    participant DB as DBMS instance
    participant Data as Target database
    App->>Net: Connect to hostname and port
    Net->>DB: Route connection to service
    DB->>DB: Authenticate and verify permissions
    DB->>Data: Open requested database
    Data-->>App: Connection ready
    App->>Data: Send query
    Data-->>App: Return results
```

Connections can fail at multiple layers: hostname does not resolve, network or firewall blocks the port, service is stopped, TLS fails, credentials are wrong, database does not exist, or account lacks connect privilege. Saying "cannot reach the database" is not enough to pinpoint the cause.

### Checking with PostgreSQL

Connect to the `shop` database on the configured endpoint:

```bash
psql -h db.shop.internal -p 5432 -U shop_app -d shop
```

Inside `psql`, useful commands include:

```sql
-- View current database and current user.
SELECT current_database(), current_user;

-- List databases visible to the account.
SELECT datname
FROM pg_database
WHERE datistemplate = false
ORDER BY datname;

-- View schemas and tables in the current database.
SELECT schemaname, tablename
FROM pg_tables
WHERE schemaname NOT IN ('pg_catalog', 'information_schema')
ORDER BY schemaname, tablename;
```

Catalog queries can be restricted by permissions. Not seeing an object does not prove it does not exist; check permissions and query filters.

### Checking with MySQL

```bash
mysql -h db.shop.internal -P 3306 -u shop_app -p shop
```

After connecting:

```sql
SELECT VERSION() AS server_version,
       DATABASE() AS current_database,
       CURRENT_USER() AS authenticated_account;

SHOW DATABASES;
SHOW TABLES;
```

`-p` prompts interactively for the password; never pass the password directly on the command line to avoid exposing it in shell history or process lists. `SHOW DATABASES` may list only databases the account is permitted to see.

### Checking with SQL Server

```sql
SELECT
    @@SERVERNAME AS server_name,
    SERVERPROPERTY('ProductVersion') AS product_version,
    SERVERPROPERTY('Edition') AS edition,
    DB_NAME() AS current_database,
    ORIGINAL_LOGIN() AS original_login;

SELECT name
FROM sys.databases
ORDER BY name;
```

This shows the server name, product version, and current connection database. Listing databases also depends on metadata visibility permissions.

## 6. Multiple Databases in One Instance: When Should You Separate?

Suppose a store has an e-commerce app, an inventory management system, and internal reporting. There are several ways to organize them:

- **One database, multiple schemas:** object groups share one database, separated by namespace and permissions per schema. Convenient when cross-table queries within the same database are needed and administrative lifecycles are shared.
- **Multiple databases in one instance:** separates data by application or purpose, allowing database-level permissions and certain backup/restore operations depending on the system. Databases still share instance and host resources.
- **Multiple instances:** separates DBMS configurations, ports, data directories, maintenance schedules, or resource settings. If hosted on the same physical machine, they still share that machine's hardware and failure domain.
- **Multiple hosts or independent services:** increases resource and fault isolation, aids scaling, or meets differing operational requirements; in exchange, cost, network complexity, and operational overhead increase.

| Criterion | Multiple Schemas in One Database | Multiple Databases in One Instance | Multiple Instances or Hosts |
|---|---|---|---|
| Logical organization | Groups objects within one database | Separates databases | Separates DBMS services or infrastructure |
| Resource sharing | Shares database and instance | Shares instance and host | Configurations can be separated; hardware is isolated only across separate hosts |
| Authorization | Grants by schema/object | Grants by database and object | More isolated admin scopes, accounts, and configurations |
| Backup/restore | Usually per database or DBMS-supported scope | Can operate on individual databases | Can maintain independent schedules and policies per instance/host |
| Complexity | Lower | Moderate | Higher; requires managing more connections, monitoring, and operations |

No single option is automatically best. Consider these questions:

1. Do the applications need `JOIN`s or transactions spanning each other's data?
2. Do they require different permission scopes, backups, restores, or maintenance windows?
3. Could one application consume excessive CPU, RAM, connections, or I/O and degrade another?
4. Do compliance rules mandate separate administrative domains or encryption keys?
5. Do you need to upgrade one component without impacting the other?
6. Does the operations team have the capacity to monitor and recover multiple services?

### Logical Separation Is Not Resource Isolation

Creating another database on the same instance helps with permissions and data organization, but it does not give the new database dedicated CPU, RAM, or disk. A heavy query in the reporting database can still consume shared resources and slow down the e-commerce app.

Similarly, running two instances on the same host separates configurations and processes, yet if the host runs out of RAM or its disk fails, both can be affected. To isolate hardware failure domains, consider deploying on separate hosts or independent services with appropriate recovery architectures.

## 7. A Running Instance Does Not Mean Every Database Is Ready

A DBMS instance may be up and running while a specific database still cannot serve application requests. For example, the database might be undergoing recovery, set to read-only, locked for maintenance, or missing grants for the application account. Exact states and representations vary by product.

When diagnosing issues, work from the outside in:

| Check Layer | Question | Example Causes |
|---|---|---|
| Identity | Is the application using the right hostname/endpoint? | Config accidentally pointing to test environment |
| Network | Does the hostname resolve and is the port reachable? | DNS, routing, firewall, security group |
| Service | Is the instance running and listening? | Service stopped, wrong port, bound to wrong address |
| Connection security | Do TLS and authentication succeed? | Expired certificate, wrong password, wrong auth method |
| Database | Does the requested database exist and is it ready? | Typo in database name, database in recovery or maintenance |
| Permissions | Does the account have connect and operation privileges? | Missing CONNECT, SELECT, INSERT, or schema grants |
| Resources | Does the instance have sufficient capacity? | Max connections reached, disk full, memory or I/O saturated |

Checks should prioritize observation and status queries using authorized accounts. Never test by logging in with the highest-privilege admin account or changing production configs just to "see if it works."

## 8. Versions and Deployment Environments

An application typically has multiple environments: development, test/staging, and production. Each environment may have its own endpoint, instance, database, credentials, and DBMS version. Having the same database name does not mean they are the same place.

Example:

| Environment | Endpoint | Database | Purpose |
|---|---|---|---|
| Development | `localhost:5432` | `shop_dev` | Local development on a personal machine |
| Staging | `db-staging.internal:5432` | `shop_stage` | Testing close to production configuration |
| Production | `db-prod.internal:5432` | `shop` | Serving real users |

These values are illustrative only. Endpoints and secrets must be managed separately per environment so a test app never accidentally writes to production data. Keeping versions aligned across environments reduces surprises, though production still requires upgrades following tested plans.

When operating DBMS instances, engineering teams should maintain a minimal inventory containing:

- DBMS product, major/minor version, and edition if applicable.
- Host or cloud service, endpoint, port, and environment.
- Running instances and managed databases.
- Driver/client versions and critical extensions.
- Responsible owner/team, backup schedule, upgrade plan, and version support status.

With managed DBMS services, the provider may handle OS patching and some infrastructure operations; application owners still remain responsible for DBMS versions, maintenance windows, driver compatibility, backups, access controls, and upgrade impacts.

## 9. Process for Creating a New Database

Suppose a PostgreSQL instance is running and the team wants to create an `inventory` database. A controlled process can include:

1. Clarify why a new database needs to be separated: lifecycle, permissions, backup, query load, or organizational requirements.
2. Check the target instance, version, capacity, naming conventions, and governance policies.
3. Create the database using an account with appropriate administrative privileges.
4. Create a dedicated application role and grant least-privilege access on the required database/schemas/objects.
5. Run migrations to create schemas, tables, keys, constraints, and indexes.
6. Configure application connectivity using secure secrets; verify endpoint, database, role, and TLS.
7. Set up backups, monitoring, storage alerts, and recovery procedures.

Illustrative PostgreSQL example:

```sql
-- Executed by an account with database creation privileges.
CREATE DATABASE inventory;

-- Create a dedicated login role; password should be set through
-- the environment's secret management tool/process.
CREATE ROLE inventory_app LOGIN;

GRANT CONNECT ON DATABASE inventory TO inventory_app;
```

Next, connect to `inventory` to create schemas and grant object-level permissions. `GRANT CONNECT` only allows connecting to the database; it does not automatically grant read/write access to tables. Permissions must be granted according to actual needs, accounting for schema and table privileges.

SQL statements for creating databases and roles are conceptual examples. Privileges, syntax, password handling, and default grants vary across DBMSs; follow documentation matching the running version.

## 10. Common Misconceptions

**"The hostname is the database name."** A hostname identifies where to find the service; a database is a logical dataset inside the DBMS. One endpoint can often serve multiple databases.

**"Installing the DBMS means an instance is running."** Installation sets up software and baseline configuration. An instance only runs once the service/process is started and ready to accept connections.

**"One instance holds only one database."** Many DBMSs allow one instance to manage multiple databases. However, exact organization and limits depend on the product.

**"Database and schema are always two separate levels."** True in standard PostgreSQL and SQL Server models; in MySQL, the two terms are commonly synonymous.

**"If my laptop has client version 16, the server is also version 16."** Client and server are separate components. Query the version over a connection to determine what server is responding.

**"Creating a separate database gives it dedicated resources."** A separate database creates a logical and administrative boundary. It still shares instance and host resources if deployed there.

**"If the instance is running, every database is connectable."** A database may not be ready, may be read-only, may be in maintenance, or the account may lack privileges.

## 11. Self-Check

**Scenario A.** Your laptop has a recent `psql` client. You connect to the company's PostgreSQL server and run `SELECT version();`. Do `psql --version` and `SELECT version();` necessarily return the same version?  
*Hint:* No. The first reports the client; the query reports the server answering the connection.

**Scenario B.** One PostgreSQL instance serves `shop` and `reporting`. The reporting team runs a full-table scan that slows down the e-commerce app. Did creating a separate `reporting` database isolate resources?  
*Hint:* No. Both databases still share instance/host resources. Consider query optimization, indexing, read replicas, or separating resources based on workload and operational requirements.

**Scenario C.** An application reports "database does not exist." What should you check before creating a new database?  
*Hint:* Verify endpoint, port, database name, environment, instance, and metadata visibility permissions. The app might be pointing to the wrong server or misconfigured name; rushing to create a new database can mask a configuration bug.

**Scenario D.** The team installs a new DBMS binary version on the server without restarting the service. Can you conclude the instance is running the new version?  
*Hint:* No. Verify which binary the process is executing, service status, and the server version returned over a connection; then follow the product's proper upgrade procedure.

### Key Takeaway

The host provides infrastructure and endpoints; the DBMS is the data management software; the instance is the running DBMS environment; a database is a logical dataset managed by the instance; schemas and tables organize objects inside according to product rules. Client version, running server version, and database compatibility level are distinct pieces of information. When connecting or operating systems, identify each layer accurately before changing configs, creating databases, or upgrading.
