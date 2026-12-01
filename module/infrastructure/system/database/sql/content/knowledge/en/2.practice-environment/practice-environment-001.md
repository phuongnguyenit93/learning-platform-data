# Choosing a Practice DBMS and Recording Its Version

When starting to learn **Database SQL**, you need to clearly identify which database management system (DBMS) and which version you will practice on. SQL has a common foundation, but syntax, data types, functions, transaction handling, and features differ across DBMSs. Recording your environment from the start helps you rerun examples, discuss errors, and compare results reliably.

## 1. Distinguishing Commonly Confused Components

A practice session typically involves the following components:

| Component | Role | Example |
| --- | --- | --- |
| **Database Management System (DBMS)** | Executes SQL statements, manages data, transactions, and access privileges | PostgreSQL, MySQL, SQL Server, Oracle Database; SQLite is an embedded database library |
| **Database** | A collection of data managed by a DBMS; specific organization varies by system | `sql_lab` in PostgreSQL, a `.db` file in SQLite |
| **Client application (client)** | Sends statements and displays results; does not determine all syntax supported by the server | `psql`, `mysql`, `sqlcmd`, DBeaver, DataGrip |
| **Runtime environment** | Where the DBMS is installed or deployed | Installed directly on the machine, Docker, networked server, cloud service |
| **Driver** | Library for an application to connect to the DBMS | JDBC PostgreSQL Driver, MySQL Connector/J |

For example: opening DBeaver and connecting to PostgreSQL means using **DBeaver as the client and PostgreSQL as the DBMS**. The DBeaver version is different from the PostgreSQL version processing the statements. If a machine has multiple PostgreSQL instances, the connection port also determines which instance you are querying.

With SQLite, the application loads the SQLite library and operates directly on the data file; typically **there is no separate SQLite server**. Therefore, when recording the SQLite version, pay attention to the version of the library actually executing the query.

## 2. Choosing a Primary DBMS for Practice

You do not need to install every DBMS from the beginning. Choose **one primary DBMS** that fits your learning goal, and only use another DBMS when you need to compare syntax or features.

| Option | Suitable when | What to know before choosing |
| --- | --- | --- |
| **PostgreSQL** | Learning general SQL, primary/foreign keys, `JOIN`, aggregate queries, transactions, and relational features | Has a server; easy to run with Docker; some PostgreSQL-specific syntax and data types |
| **MySQL / MariaDB** | Learning on a system already used by an application or company | MySQL and MariaDB are two different products; record the exact name, version, and relevant SQL modes |
| **SQLite** | Wanting a quick start, offline practice with a single data file, no server administration needed | Some limitations on data types, schema alterations, concurrent writes, and foreign key behavior differ from server-based DBMSs |
| **Microsoft SQL Server** | Needing to practice T-SQL, a Microsoft environment, or systems using SQL Server | Many specific syntaxes such as `TOP`, `IDENTITY`; need to check the database's `compatibility_level` |
| **Oracle Database** | A course, project, or enterprise environment requires Oracle SQL/PL/SQL | Distinct syntax and tools; need to verify distribution, access permissions, and licensing terms |

**Default recommendation for a general SQL learning path:** choose **PostgreSQL** because it supports comprehensive relational database concepts, is widely used, and allows creating a consistent local environment. If you only need to practice `SELECT`, `WHERE`, and `ORDER BY` immediately on a machine without Docker/a server, you can use **SQLite** and then switch to a server-based DBMS when studying access privileges, multi-connection transactions, or administration in depth.

If a curriculum or project specifies a DBMS, prioritize **the exact required product and version branch**. For example, T-SQL exercises must be practiced on SQL Server; do not default to PostgreSQL and expect every example to run unchanged.

### Criteria to Finalize Before Installation

1. **Goal:** learning foundational SQL or learning the syntax/features of a specific system?
2. **Deployment feasibility:** do you have installation permissions, Docker, machine resources, network access, and appropriate client tools?
3. **Reproducibility:** can you keep the same version when studying in a group, submitting assignments, and debugging?
4. **Compatibility:** do examples depend on specific functions, data types, collations, or compatibility modes?
5. **Terms of use:** are the free edition, evaluation edition, cloud account, and resource quotas suitable?

Write a short decision statement, for example: *"Use PostgreSQL 17.x on Docker to learn general relational SQL; use `psql` as the client; any DBMS-specific examples will be noted."* The number `17.x` here only illustrates the **chosen version branch**, and does not assert the latest version.

## 3. Creating a Sample Environment with PostgreSQL and Docker

This example uses PostgreSQL as the primary DBMS. Your machine needs Docker installed and the Docker Engine running before executing commands. Check Docker from the terminal:

```bash
docker --version
docker info
```

Create a PostgreSQL container, a database for practice, and a volume to store data:

```bash
docker run -d --name sql-lab-postgres -e POSTGRES_USER=labuser -e POSTGRES_PASSWORD=lab-local-password -e POSTGRES_DB=sql_lab -p 127.0.0.1:5433:5432 -v sql-lab-postgres-data:/var/lib/postgresql/data postgres:17
```

In the command above:

- `postgres:17` selects the major 17 branch of the official image. **A major tag does not pin the patch version**: a later image pull may receive a new minor/patch release. When exact reproducibility is required, pin a specific patch tag or image digest and record that value.
- `sql_lab` is the database name; `labuser` is the account created for the learning environment.
- `127.0.0.1:5433:5432` allows connecting from **the same machine running Docker** on port `5433`, forwarded to PostgreSQL port `5432` inside the container. `5433` is chosen to reduce the chance of colliding with another PostgreSQL instance using port `5432`.
- `sql-lab-postgres-data` is a Docker volume. Data remains in the volume when stopping or removing only the container; if you reuse an old volume, the variables `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB` will not recreate the account/database as they did during initial initialization.
- `lab-local-password` is only an example password for a local personal environment; **do not use this password in real systems**.

Verify the container has started and connect using the `psql` client pre-installed in the image:

```bash
docker ps --filter name=sql-lab-postgres
docker exec -it sql-lab-postgres psql -U labuser -d sql_lab
```

Inside the `psql` prompt, try querying:

```sql
SELECT current_database() AS database_name,
       current_user AS login_role,
       current_setting('server_version') AS server_version,
       current_setting('server_version_num') AS server_version_num;

SELECT version() AS server_build_information;
```

The result should show that you are connected to the `sql_lab` database, the `labuser` role, and the **actual PostgreSQL server version**. `server_version` is human-readable; `server_version_num` is useful for programmatic version comparisons. `version()` provides additional build/platform information. Use `\q` to exit `psql`.

If you connect too early right as the container is starting, check the logs and try again once PostgreSQL is ready:

```bash
docker logs sql-lab-postgres
```

You can also connect using DBeaver or `psql` installed on the host machine with parameters `127.0.0.1`, port `5433`, database `sql_lab`, user `labuser`, and the chosen password. If running Docker on a remote machine, the connection address must be determined according to the actual network configuration.

**Note on data:** `docker stop sql-lab-postgres` stops the server, and `docker start sql-lab-postgres` starts it again; the volume preserves data. Removing the volume is a separate operation and can permanently delete all practice data.

## 4. Recording Versions Accurately: Server, Client, and Runtime Environment

A command like `psql --version` only returns the **`psql` client** version. It does not prove the server you are connecting to is the same version. Similarly, the DBeaver version is not the DBMS version, and a Docker image name is not sufficient to prove the running patch version if the tag can change.

For the PostgreSQL environment above, record the details with the following commands:

```bash
# Version of the psql client inside the container
docker exec sql-lab-postgres psql --version

# Image reference when the container was created (for example, postgres:17)
docker inspect --format '{{.Config.Image}}' sql-lab-postgres

# Exact Image ID attached to the container
docker inspect --format '{{.Image}}' sql-lab-postgres
```

Retrieve additional settings that can affect query behavior:

```sql
SHOW server_encoding;
SHOW lc_collate;
SHOW TimeZone;
```

**Minimum required information to save** includes the DBMS name, DBMS version obtained from a query on the active connection, database name, deployment environment, and verification timestamp. For others to reproduce the setup accurately, also include client version, image tag + image ID/digest or installer source, connection port, encoding, collation, time zone, and any compatibility modes affecting the lesson. Do not include passwords or secret credentials in submitted files.

### Environment Record Template

Copy the template below into a separate file such as `sql-lab-environment.md`, then **replace the placeholders in curly braces with actual results**:

```markdown
# Database SQL Practice Environment

- Date recorded: {YYYY-MM-DD}
- Goal: Learn general relational SQL
- DBMS: PostgreSQL
- Server version: {output of current_setting('server_version')}
- Client version: {output of psql --version}
- Deployment method: Docker
- Image reference: {output of docker inspect .Config.Image}
- Image ID or digest: {output of docker inspect .Image}
- Database: sql_lab
- Connection address: 127.0.0.1:5433
- Connection account: labuser (do not record password)
- Encoding: {output of SHOW server_encoding}
- Collation: {output of SHOW lc_collate}
- Time zone: {output of SHOW TimeZone}
- Version verification command: SELECT current_setting('server_version');
- Other notes: {custom configuration, if any}
```

You may attach the text output of the executed queries. When switching machines, changing images, connecting to a different database, or upgrading the server, **re-record the version** instead of reusing an old record.

## 5. Retrieving the Version When Choosing Another DBMS

Run the query **on the exact connection used for practice**. The following table provides starting points for common systems:

| DBMS | Version check query | Notes |
| --- | --- | --- |
| PostgreSQL | `SELECT current_setting('server_version');` or `SELECT version();` | Returns the server version serving the connection |
| MySQL | `SELECT VERSION();` and `SELECT @@version_comment;` | `@@version_comment` helps identify the distribution |
| MariaDB | `SELECT VERSION();` | Record **MariaDB** as a separate product, even though it uses a protocol/client similar to MySQL |
| SQLite | `SELECT sqlite_version();` | Version of the SQLite library executing the SQL; no separate server in typical usage |
| SQL Server | `SELECT SERVERPROPERTY('ProductVersion');` | Also record edition and `compatibility_level` if exercises use level-dependent features |
| Oracle Database | `SELECT banner FROM v$version;` | May require privileges to query the view; record edition/patch if provided by the environment |

Some additional configurations to check:

**SQL Server — database compatibility level:**

```sql
SELECT name, compatibility_level
FROM sys.databases
WHERE name = DB_NAME();
```

A SQL Server instance may be upgraded while a database still uses an older `compatibility_level`. Therefore, `ProductVersion` alone is not enough to explain every behavioral difference.

**MySQL — SQL mode and time zone:**

```sql
SELECT VERSION() AS server_version,
       @@sql_mode AS sql_mode,
       @@session.time_zone AS session_time_zone;
```

**SQLite — library and connection foreign key setting:**

```bash
sqlite3 sql-lab.db "SELECT sqlite_version(); PRAGMA foreign_keys;"
```

SQLite automatically creates `sql-lab.db` if the file does not exist. The `PRAGMA foreign_keys` state applies **per connection**, so it must be recorded or enabled as required when working on exercises with foreign key constraints. If the machine does not have the `sqlite3` command, you can use another SQLite-compatible tool, but you must still run `SELECT sqlite_version()` on the connection used for practice.

For cloud-managed databases, SQL queries still help determine the engine version; you should also record the service name, region/instance, compatibility configuration, and provider-imposed limits. Do not infer the version solely from a product name or an admin console screenshot.

## 6. Why Keep Versions Consistent While Learning SQL?

For example, the following two queries serve nearly the same purpose but do not share the same syntax across all systems:

```sql
-- PostgreSQL, MySQL, SQLite: limit the number of returned rows
SELECT id, name FROM students ORDER BY id LIMIT 5;
```

```sql
-- SQL Server: equivalent T-SQL syntax
SELECT TOP (5) id, name FROM students ORDER BY id;
```

The `students` table is only an illustrative name and has not been created in this lesson. Similar differences also appear with auto-increment columns, string concatenation, date/time types, JSON, upserts, case sensitivity, and transaction handling. Even within the same DBMS, different versions or compatibility modes may support different features.

When an example reports an error, proceed step by step:

1. Confirm the **connected DBMS**, database name, host, and port to avoid running against the wrong instance.
2. Rerun the command to retrieve the **server version** on the exact connection that failed.
3. Compare the version and the syntax required in the lesson; check related configurations such as `sql_mode` or `compatibility_level` if applicable.
4. Record the executed SQL, error message, version query output, and connection method; only then choose the corresponding syntax.

Do not simply write "I'm using SQL": SQL is a language, whereas actual errors depend on the engine, version, settings, and data.

## 7. Practice Exercise: Finalize and Save Your Own Environment

**Requirement:** choose a DBMS and create a record that others can use to reproduce your learning environment.

1. Choose a product from the table in section 2 and write 1–2 sentences explaining why it fits your learning goal.
2. Connect to the database you will use long-term for SQL exercises. You can deploy PostgreSQL as in section 3 or use a pre-installed system.
3. Run the command to get the **DBMS version from the connection** according to section 4 or 5. Make sure you connect to the exact database you intend to study on.
4. Record the product name, version, deployment method, database name, address/port (if any), client, verification timestamp, and configurations that affect behavior. Do not include passwords in the record.
5. Save the file `sql-lab-environment.md` along with a snippet of SQL output as evidence. If using Docker, also record the image reference and image ID/digest.

**Self-check:** someone reading the record must be able to answer *"Which DBMS was this lesson run on?", "What is the actual engine version?", "Which command retrieved it?", "Which database was connected?", "Is there enough information to reproduce or explain syntax differences?"* If any cannot be answered, add the missing environment details before moving on to the next SQL lesson.
