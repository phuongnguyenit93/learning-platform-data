# Embedded and Client–Server Systems: Execution Location and Access Patterns

> **Chapter:** Database Architecture  
> **Scope:** `DATABASE_FUNDAMENTALS` — foundations of database management systems, relational and non-relational models, tables, keys and integrity constraints, normalization, SQL, transactions, concurrent access, indexing, along with principles for choosing, connecting to, and operating data warehouses.

## 1. Same Database Concept, Why Do Deployments Differ?

Consider two task-management applications:

- **A note-taking app on a laptop:** the user installs the app and can still open their task list offline. Every change is saved on the user's machine.
- **An enterprise task-management app:** employees across many machines open shared tasks, assign work, and update statuses. One person's changes need to appear for others according to system rules.

Both need structured data, queries, transactions, and constraints. However, **where the database management software runs** and **how applications access it** are very different.

Two foundational models explain this difference:

1. **Embedded database:** the database engine is integrated directly into the application process, typically reading and writing local data files. A classic example is SQLite.
2. **Client–server database:** the DBMS engine runs as a separate service/process; clients connect over a protocol, usually TCP/IP or a local socket. Classic examples are PostgreSQL and MySQL Server.

These are **two ways of organizing and accessing a DBMS**. They are not synonymous with two types of data models. SQLite is a **relational** database using SQL that runs in an embedded model; PostgreSQL is also a relational system using SQL that runs in a client–server model.

### Learning Objectives

After this lesson, you can:

1. Trace the path of a read/write operation in both embedded and client–server models.
2. Identify which machine holds the data, who owns the data files, and which machine's failure affects the application.
3. Distinguish connecting to a database file from connecting to a DBMS via an endpoint, port, and account.
4. Explain the implications for concurrency, networking, security, backups, availability, and operational cost.
5. Select an architecture for real-world scenarios, including hybrid combinations of an embedded database with a central service.

## 2. First, Distinguish the Components

**Application** contains the user interface and business logic. It issues requests to create tasks, change statuses, query lists, or generate reports.

**DBMS (Database Management System)** is the software that receives data operations, executes queries and transactions, enforces constraints, coordinates access, and manages storage. A DBMS can be an embedded library inside an application or a standalone service.

**Database** is the collection of data managed by the DBMS. Data can be stored in one or more files, in memory, or on storage controlled by the DBMS. A database's name does not necessarily match the host server's name.

**Process** is a running program managed by the operating system. Two applications on the same machine can be two distinct processes. Process boundaries matter greatly: an embedded system runs DBMS code inside the application process; a client–server system has a dedicated DBMS process.

**Client** is a program that sends requests to a DBMS or another service. In a client–server system, a client can be a backend server, a CLI tool, a desktop app, or another service. Client is not synonymous with an end user's device.

| Question | Typical Embedded System | Typical Client–Server System |
|---|---|---|
| Where does the DBMS run? | Inside the application process | In a separate service/process |
| How does the application access it? | Calls the DBMS library API | Uses a driver/client and connection protocol |
| Where does data usually reside? | Local application file(s), or memory | Storage managed by the DBMS service |
| Is a network required to query? | No, if the data is on the same device | Not necessarily: local sockets can be used; remote access typically requires a network |
| Who starts the DBMS? | Usually the application loads the library at runtime | The DBMS service is started and managed separately |
| How do multiple applications access it? | Can share a file if the DBMS and filesystem support coordination | Multiple clients connect to the service subject to server permissions and limits |
| Examples | SQLite, DuckDB in embedded mode | PostgreSQL, MySQL Server, SQL Server |

The rows above describe common architectures; they do not imply every embedded or client–server DBMS shares identical technical limits.

## 3. Embedded Systems: The DBMS Runs Inside the Application

In an embedded system, the application uses a DBMS library to interact with data. For example, a Python app imports `sqlite3`; a mobile app integrates SQLite through platform APIs. When the application executes a query, DBMS code executes in the **same application process**.

```mermaid
flowchart TD
    subgraph Device["User's Device"]
        subgraph App["Application Process"]
            Logic["UI and business logic"] -->|"Call API / run SQL"| Engine["Embedded DBMS library"]
        end
        Engine -->|"Read, write, lock via DBMS mechanisms"| File[("Local data file: tasks.db")]
    end
```

Typical path when adding a task:

1. The user clicks **Add Task**.
2. Application code calls the database library API within the same process.
3. The DBMS engine validates SQL, constraints, and transactions, and updates the data file.
4. The API returns the result so the application can update the UI.

The application does not need to go through a database server on another machine to read/write local data. Because it has minimal dependence on networks and separate services, embedded systems fit desktop apps, mobile apps, field devices, offline-capable software, small tools, and certain analytical workloads.

### 3.1. The Data File Is Not the Entire DBMS

With SQLite, the software handling SQL, transactions, B-trees, locking, and recovery resides in the SQLite library used by the application. The file `tasks.db` is just where persistent data is stored. Depending on configuration and state, SQLite may create additional journal files or `-wal` and `-shm` files. Never assume an active database is always a single file.

SQLite also supports in-memory databases:

```python
import sqlite3

connection = sqlite3.connect(":memory:")
# Data for this connection is stored in memory, not a persistent file.
connection.close()
```

This example shows that "embedded" refers to where the **DBMS engine** runs; storing data in a file or RAM is a separate choice.

### 3.2. A Runnable Local SQLite Example

The following Python snippet creates a local database and inserts a task. The path is anchored to the directory containing the source file, avoiding accidentally creating a database elsewhere if the working directory changes.

```python
from contextlib import closing
from pathlib import Path
import sqlite3

data_dir = Path(__file__).resolve().parent / "data"
data_dir.mkdir(parents=True, exist_ok=True)
db_path = data_dir / "tasks.db"

with closing(sqlite3.connect(db_path)) as connection:
    connection.execute("PRAGMA foreign_keys = ON")
    with connection:  # COMMIT on success, ROLLBACK on error
        connection.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY,
                title TEXT NOT NULL,
                done INTEGER NOT NULL DEFAULT 0
                    CHECK (done IN (0, 1))
            )
        """)
        connection.execute(
            "INSERT INTO tasks (title, done) VALUES (?, ?)",
            ("Prepare report", 0),
        )

    rows = connection.execute(
        "SELECT id, title, done FROM tasks ORDER BY id"
    ).fetchall()
    print(rows)
```

Key observations:

- `sqlite3.connect(db_path)` opens **a database file**; if it does not exist, SQLite can create it when the path and permissions allow.
- `connection.execute(...)` runs SQL directly through the embedded library.
- The `?` placeholder is a query parameter; it avoids concatenating user input directly into SQL strings.
- Transactions ensure a group of writes commits or rolls back together. Here, the `with connection` context manager manages the transaction, while `closing(...)` ensures the connection is closed afterward.
- No hostname, port, database server account, or network connection is required for this example.

If multiple OS accounts access the file, permissions depend on **OS file/directory permissions** and any protections added by the application. Standard SQLite files do not provide a network user/role account system like PostgreSQL. If users can read or modify the file directly, assess the risk of copying or altering data outside the application flow.

### 3.3. Embedded Does Not Mean Single-User Only

A local SQLite database can be opened by **multiple connections and multiple processes** if the OS, filesystem, and locking mechanisms support it. SQLite provides transactions and concurrency coordination; for instance, in WAL mode, multiple connections can read while one connection writes, though typically only **one writer at a time** is allowed.

This is different from people on different machines each opening their own copy of `tasks.db`. Each copy holds an independent state. Sharing an active SQLite file directly over network drives/NFS/SMB also carries file-locking and compatibility risks, especially with WAL. Do not treat that as a multi-device sync solution without verifying the exact SQLite and filesystem support conditions.

An embedded system can serve many users **through an intermediary application**: a single web service opens SQLite on a server, and users call the web service. In that setup, from the DBMS perspective SQLite is still an embedded library; from end users' perspective, the application still serves a network API.

## 4. Client–Server Systems: The DBMS Is a Separate Service

In the client–server model, the DBMS is a separate process or group of processes started as a service. Applications and the DBMS communicate over a protocol provided by the DBMS. They may run on the **same machine** or on **different machines**.

```mermaid
flowchart LR
    subgraph ClientHost["Application Host"]
        App["Application / Backend"] --> Driver["Driver / connection pool"]
    end
    Driver -->|"DBMS protocol over TCP or socket"| Server
    subgraph DatabaseHost["Database Host or Service"]
        Server["Running DBMS server"] --> Store[("Storage managed by DBMS")]
    end
```

Typical workflow when adding a task:

1. The application uses the corresponding driver, e.g., a PostgreSQL driver.
2. The driver opens or borrows an existing connection to the service address.
3. The DBMS authenticates, checks permissions, and receives and executes commands in the target database context.
4. The DBMS manages transactions, concurrency, caching, and storage, returning the result to the application.

Unlike embedded systems, clients do not directly open the internal data files of PostgreSQL or MySQL. **Only the DBMS server** manages storage formats and storage-level access. Users and programs send controlled requests through the connection protocol.

### 4.1. Endpoint, Database, Account, and Driver

A typical PostgreSQL connection consists of:

```text
Host:      db.company.internal
Port:      5432
Database:  tasks
Username:  tasks_app
TLS:       per environment policy
Password:  retrieved from a secrets manager
```

- **Host** specifies where to find the DBMS service; **port** specifies the communication port. Default ports need not be kept unchanged.
- **Database** is the logical database selected within the DBMS instance. One server instance can manage multiple databases.
- **Username and authentication mechanism** identify the caller; **privileges** determine which objects can be viewed or modified.
- **Driver** (JDBC, ODBC, Python, Go, Node.js drivers, etc.) translates application API calls into the DBMS protocol.
- **TLS** protects the transport channel when properly configured and verified.

Example using PostgreSQL's `psql` tool:

```bash
# Run on a machine that has psql installed and is allowed to reach the DBMS:
psql -h db.company.internal -p 5432 -U tasks_app -d tasks
```

Once connected:

```sql
SELECT current_database() AS database_name,
       current_user AS database_user,
       inet_server_addr() AS server_address,
       inet_server_port() AS server_port;
```

This query inspects the current connection context. For Unix socket connections, network address/port functions may return `NULL`. The configured hostname may also point to a proxy, load balancer, or failover endpoint, so returned addresses must be interpreted according to the actual architecture.

In production systems, applications typically use a **connection pool** to reuse connections and cap concurrency. Each connection consumes DBMS resources; opening a new connection for every operation without lifecycle management can exhaust server connections.

### 4.2. Must They Be on Two Different Machines?

**No.** A laptop can run both an application and a PostgreSQL server. The application connects to `localhost:5432`, yet the DBMS remains a **separate process**. Using `localhost` merely indicates that client and server share a host; it does not turn PostgreSQL into an embedded database.

Conversely, a web application running on a server can use SQLite in-process and serve remote users. Thus, **"accessed over a network" does not automatically mean client–server DBMS**: examine whether the network protocol connects to the DBMS or to the application's API.

### 4.3. Browsers Usually Do Not Connect Directly to the DBMS

In most web applications, users go through a backend/API layer:

```mermaid
sequenceDiagram
    participant U as Browser / Mobile App
    participant API as Backend / API
    participant DB as DBMS server
    U->>API: HTTPS POST /tasks
    API->>API: Authenticate and validate business rules
    API->>DB: Transaction + parameterized INSERT
    DB-->>API: Result / error
    API-->>U: HTTP response
```

The browser only knows the API and the user's **application** credentials; the backend keeps DBMS credentials in a secret store, enforces business authorization, and sends parameterized SQL commands. This reduces the risk of exposing DBMS credentials, enables fine-grained access limits, and enforces data changes through application rules.

Some platforms provide managed gateways or specialized protocols allowing clients to access data via provider-managed APIs. Even then, authentication, row/resource-level authorization, and data protection must be evaluated; direct access must never be assumed safe by default.

## 5. What Happens When Data Needs to Be Shared?

Let us revisit the task-management app from the beginning.

### Case A: Each Person Has a Local Database

Mai stores `tasks.db` on laptop A; An has `tasks.db` on laptop B. Even if both files share the same name and schema, their contents do not automatically synchronize. If Mai marks task `#12` complete, An will not see the change unless the application implements synchronization.

This is **not a SQLite bug**. Two independent databases have no "shared source of truth" for the same tasks.

### Case B: Multiple Clients Access the Same DBMS Server

Both Mai and An use the app, and the backend sends changes to a central database. Transactions target a single DBMS managing the data. Updates are coordinated through the DBMS's transaction, locking/MVCC, and isolation mechanisms. The application must still handle **business conflicts**, such as two people editing the title or claiming the same task concurrently.

### Case C: Local Data Synchronized with a Central Server

A mobile app stores local data in SQLite for offline use. When connectivity returns, it synchronizes changes over an API with a central system that might use PostgreSQL. This is a **hybrid architecture**, not a single database file being "automatically shared."

A sync system must clearly define:

- How records maintain stable identifiers across devices.
- Which changes are unsent, sent-but-unacknowledged, or accepted by the server.
- How conflicts are resolved if two devices edit the same field while offline.
- How event ordering, duplicate requests, and retries over flaky networks are handled.
- What local data may remain on a device when a user signs out or loses access.

Merely copying and overwriting SQLite files across devices fails to answer these questions and risks losing updates.

## 6. Transactions and Concurrent Access in Both Models

A common misconception is that only client–server DBMSs support transactions. In reality, **SQLite also supports ACID** and data constraints; PostgreSQL supports ACID too. The two architectures differ mainly in how responsibilities, resources, and multi-client coordination are distributed.

| Aspect | Embedded SQLite (example) | PostgreSQL Server (example) |
|---|---|---|
| Transactions | Has `BEGIN`, `COMMIT`, `ROLLBACK`, and recovery mechanisms | Has transactions and multiple isolation levels per system capabilities |
| Concurrent access | Many readers; one writer at a time is a key SQLite characteristic | Many connections/transactions; MVCC and locking coordinate concurrent access |
| Constraints | `PRIMARY KEY`, `UNIQUE`, `CHECK`, `FOREIGN KEY` per capabilities/settings | Rich integrity constraints and privilege management |
| Sharing across machines | Via application/API or custom sync mechanisms | Clients connect to the DBMS server over a protocol |
| Performance limits | Depends on queries, local I/O, and write contention | Depends on CPU, RAM, I/O, connection count, configuration, and network load |

### 6.1. Write Contention Example in SQLite

Two processes updating a SQLite database on the same machine may encounter `SQLITE_BUSY` or locking errors if writes overlap. The application can set a **busy timeout**, keep write transactions short, and implement appropriate retries:

```sql
PRAGMA busy_timeout = 5000;
```

This sets a roughly 5,000-millisecond lock wait timeout for the connection; it does not guarantee every write will succeed. If the workload involves continuous concurrent writers, benchmark to choose a suitable architecture.

SQLite's WAL (Write-Ahead Logging) mode helps readers and writers coordinate better in many cases:

```sql
PRAGMA journal_mode = WAL;
```

However, WAL does not turn SQLite into a multi-writer concurrent engine and requires a compatible file/locking environment. Do not enable it merely because multiple devices exist; understand where the file actually resides and how it is accessed.

### 6.2. Update Contention Example on a Server

Suppose two users order the last item left in stock. With a DBMS server, two requests hitting the same data source can be handled using a transaction and a conditional update:

```sql
BEGIN;

UPDATE products
SET stock = stock - 1
WHERE product_id = 42 AND stock >= 1;

-- Application checks whether exactly 1 row was updated.
-- Success: proceed to create the order in the same transaction, then COMMIT.
-- 0 rows: ROLLBACK and report out of stock.

COMMIT;
```

This pattern demonstrates **putting the check condition directly into the update operation**, rather than reading stock first and updating afterward without contention protection. Order creation and error handling must be fully implemented in the application; `COMMIT` here simply concludes the success branch.

A client–server architecture provides a central point to coordinate transactions; the DBMS does not automatically fix application logic bugs. Isolation levels, locking, retry strategies, and interactions with external services still require careful design.

## 7. Networking, Latency, and Offline Capability

### 7.1. Access Costs Differ

Embedded systems make DBMS calls within the same process, avoiding per-query network round-trips. Even so, execution time still depends on CPU, disk, indexes, data volume, and query structure.

Client–server systems communicate over a protocol. When the DBMS is on another machine, each round-trip incurs network latency. An application issuing thousands of tiny sequential queries can suffer heavily from round-trip overhead even if each query executes quickly.

Reducing round-trips via better queries, batching, prepared statements, and connection pooling can yield greater gains than simply upgrading server CPU. Still, cramming too many responsibilities into one complex query can hurt maintainability; measure actual latency.

### 7.2. How Network Outages Affect Each Model

| Scenario | Embedded System Stored on Device | App Using Remote DBMS Server |
|---|---|---|
| Device loses internet | Usually continues reading/writing local data | Usually cannot execute queries against the remote server |
| Device powers off | Data on that device is temporarily inaccessible | Other users can still access the server if it is up |
| Central server fails | Standalone embedded apps may be unaffected | Multiple clients may lose service simultaneously |
| User switches devices | Needs data transfer or synchronization | Can log into an app backed by central data |

This table covers typical cases. Client–server apps can implement caching/offline modes; embedded apps may still depend on remote authentication or licensing services.

### 7.3. Availability Is Not Determined by DBMS Choice Alone

Simple embedded systems avoid many infrastructure components, yet if data exists on only one device, hardware failure can lose user data. Server systems let many users share one data source, while introducing requirements for service monitoring, redundancy, and network-fault handling.

A single central DBMS service remains a single point of failure without backups, monitoring, and a recovery plan. Conversely, multiple server replicas do not guarantee safety if bad data or accidental deletions replicate across every copy.

## 8. Security: Who Can Touch the Data?

### Embedded Systems

Data typically resides on the device or in a file path accessible to the application. Therefore consider:

- OS file and directory read/write permissions.
- Device protection, disk encryption, or application/solution-level data encryption when needed.
- How data is handled during backups, file sharing, sign-out, or app uninstallation.
- **Application-layer** authentication and authorization if multiple people share the app.
- The risk of users with file access modifying data directly, bypassing UI checks.

Standard SQLite has no server accepting SQL logins over a network; it relies heavily on file permissions and the application layer. Consequently, putting a SQLite file on a server for everyone to download is not equivalent to a database service with centralized access control.

### Client–Server Systems

DBMS servers typically offer authentication, user/role management, database and object-level permissions, logging/auditing depending on the product, network access restrictions, and encrypted transport.

In production deployments, you should:

1. Use dedicated application accounts with least-privilege permissions.
2. Keep DBMS ports inside trusted networks, exposing them only to clients that truly need access.
3. Configure TLS and certificate verification according to security requirements.
4. Manage passwords, tokens, and certificates via a secrets manager or secure mechanism.
5. Use parameterized queries and enforce business authorization in the API.
6. Monitor privileges, anomalous access, security patches, and account lifecycles.

A DBMS server does not automatically make data secure. Overly broad privileges, exposing the service directly to the internet, or concatenating user input into SQL strings can still cause incidents.

## 9. Backup and Recovery Depend on Where Data Lives

**For embedded databases:** the application must know where files reside and how to back them up consistently while transactions occur. For example, SQLite provides a **backup API** and the `.backup` CLI command. Avoid arbitrarily copying only `tasks.db` while transactions or WAL mode are active without understanding the backup mechanism, because data may still reside in companion files.

Example in the SQLite CLI:

```text
sqlite3 tasks.db
sqlite> .backup 'tasks-backup.db'
sqlite> .quit
```

This creates a consistent copy through SQLite's backup mechanism. The backup must be stored appropriately; keeping it on the same drive as the original does not protect against total drive failure. Test restores to verify backups are actually usable.

**For DBMS servers:** backups are typically performed by the DBMS and operations team at the database/instance or storage level using supported tools. For example, PostgreSQL offers `pg_dump` for logical backups and physical/PITR mechanisms suited for point-in-time recovery. Directly copying internal data files while the server is running does not generally produce a consistent backup unless following a DBMS-supported procedure.

In both models, ask:

- Who is responsible for backups and monitoring backup failures?
- What is the maximum acceptable data loss (**RPO**)?
- How quickly must service be restored (**RTO**)?
- Are backups encrypted, access-controlled, and stored separately from primary data?
- Has the restore process been tested and documented?

Embedded systems often shift backup responsibility to the user's app or device; server systems centralize responsibility in an operations team or service provider. Ownership must be explicit, not assumed from a technology name.

## 10. Operations, Cost, and Scalability

### Common Advantages of Embedded Systems

- Compact deployment: no separate DBMS service to operate per application.
- Works well offline with low local query latency.
- Suited for device-installed apps, internal utilities, per-user data, or local analytics.
- SQLite supports transactions and SQL with relatively simple operational setup.

### Considerations for Embedded Systems

- Across multiple devices, sharing or synchronization must be explicitly designed.
- Heavy concurrent writes to the same file can hit engine contention limits.
- Centralized authorization, cross-machine monitoring, and system-wide automated backups usually must be built in the application or surrounding infrastructure.
- Multi-machine scalability cannot be achieved simply by duplicating files.

### Common Advantages of Client–Server Systems

- Multiple services and users can access one shared data source.
- The DBMS provides mechanisms to coordinate connections, transactions, authorization, and centralized administration.
- Rich options exist for resource tuning, replication, redundancy, monitoring, and scaling by product.
- Server-hosted data fits web applications, enterprise systems, and inter-service integration.

### Considerations for Client–Server Systems

- Requires operating services, storage, networking, accounts, backups, upgrades, and performance monitoring.
- Introduces network/protocol latency and risks of connection drops, connection pool exhaustion, or server limits.
- A central server can become a single point of failure or bottleneck without redundancy and load control.
- High scale does not happen automatically just by picking PostgreSQL or MySQL; schema design, indexes, queries, transactions, and infrastructure still matter.

**Never conclude that "SQLite is only for small data" or "PostgreSQL is always faster."** An embedded database can be highly effective for large datasets with local queries, whereas a poorly configured DBMS server can be slow. Choose based on access patterns, writer concurrency, user locations, sync needs, and operational capacity.

## 11. Decisions by Scenario

| Problem | Suggested Architecture | Primary Reason |
|---|---|---|
| Personal note-taking app on a laptop, needs offline use | Embedded SQLite | Local data, simple deployment and querying |
| Field inventory app with unstable connectivity | Local SQLite + sync API to server | Operates offline, syncs when connected |
| Web backend for a small team, read-heavy with low write contention | SQLite inside the backend can fit | Single process managing the file; must benchmark load, backups, and scaling needs |
| Ticketing system with many staff and services writing concurrently | Server DBMS such as PostgreSQL | Shared data source and multi-client transaction control |
| Multi-machine, multi-department app accessing shared data | Server DBMS + API | Centralized access control and state |
| Tool analyzing a large file on a personal workstation | Embedded analytical DBMS like DuckDB | Efficient local querying and aggregation depending on workload |
| Large-scale reporting across multiple source systems | Appropriate data warehouse / analytical engine | Separates analytical load from transactional systems and centralizes sources |

There is no fixed row-count or user-count threshold for switching from embedded to server. Far more important are write concurrency, transactional needs, network availability, sync requirements, access control, and data-loss risk.

### Six Questions Before Choosing

1. **Who uses the data, and from which devices?** One machine, multiple processes on one host, or many devices across a network?
2. **Must it work offline?** If so, what local data is read/written and how does it sync later?
3. **How much write contention exists?** Occasional edits by one person differ from many services updating orders concurrently.
4. **Who is allowed to read/write what?** Are file permissions enough, or are database accounts and table/object-level privileges needed?
5. **If data is lost, how is it recovered?** Who backs it up, where, and how fast must it be restored?
6. **Who operates the solution?** Can the team manage a database server, or do they need minimal operational components?

### A Path from Embedded to Server

An application starting on SQLite can migrate to a server DBMS when requirements change, but **this is an architecture migration project**, not simply changing a file extension.

1. Inventory schemas, data types, keys, constraints, indexes, triggers, and SQL used by the application.
2. Select a server DBMS suited to transaction, network, operational, and ecosystem needs.
3. Design authentication, authorization, TLS, secret management, and connection pooling.
4. Check differences in SQL dialects, data types, auto-increment keys, time handling, isolation levels, and transaction behavior.
5. Write migrations, transfer data, and reconcile row counts, foreign keys, and computed results.
6. Test concurrent load, network failures, rollbacks, retries, backups, and restores.
7. Cut over the application to the new endpoint using a plan that avoids data loss or duplicate writes.

If users still need offline mode after migrating to a server, you must retain a local data layer and proper sync mechanism. A server alone does not eliminate offline requirements.

## 12. Common Misconceptions

**"Embedded means no SQL, transactions, or indexes."** SQLite is an embedded relational DBMS with all these core features. Execution architecture does not dictate whether a DBMS is relational.

**"Client–server means two physical machines."** The application and DBMS can run as two processes on the same machine, communicating via `localhost` or a local socket.

**"A web app serving users over the network must have a client–server DBMS."** A web backend can use embedded SQLite; browsers connect to the **backend's API**, not directly to SQLite.

**"Putting a shared SQLite file on a network folder automatically gives multiple machines consistent data."** Sharing a file over a network filesystem is not the same as a DBMS coordinating clients over a protocol. Check locking support, WAL constraints, network reliability, sync, and recovery; usually share data via an application/API instead.

**"Moving the database to a server automatically fixes all concurrency bugs."** The DBMS provides transactions and locking tools; the application still needs conflict-handling rules, conditional updates, and safe retries.

**"Embedded is always faster than a server."** Local access has less network overhead, but final performance depends on workload type, data model, write concurrency, indexes, and resources.

**"A database server automatically provides safe backups."** Both models require intentional backup design and restore verification. Good authorization, backups, and monitoring are what build reliable systems.

## 13. Scenario-Based Self-Check

**Scenario A.** A desktop app calls `sqlite3.connect("tasks.db")`. The user loses internet connectivity yet can still create tasks. Where is the DBMS, and how do SQL commands execute?  
*Hint:* The SQLite DBMS lives inside the application process and opens a local file; queries do not require a database service over the network.

**Scenario B.** Python and PostgreSQL both run on a laptop. Python connects to `127.0.0.1:5432`. Is this embedded or client–server?  
*Hint:* Client–server, because the PostgreSQL server is an independent process. Both processes simply happen to reside on the same host.

**Scenario C.** A team wants 20 employees on 20 laptops to simultaneously edit a SQLite file placed in a network share folder. What needs to be clarified?  
*Hint:* Clarify concurrency needs, filesystem lock support, WAL behavior, network drops, backups, and edit coordination. Usually evaluate an intermediary API or a server DBMS instead of opening the same file directly from every machine.

**Scenario D.** A field app must work offline, while management wants a centralized dashboard. Which model fits?  
*Hint:* SQLite on devices combined with an API and central server DBMS; design stable identifiers, sync queues, and conflict resolution.

**Scenario E.** A web service uses SQLite stored on the server's disk. Users access the website over HTTPS. If someone asks, "Is this database client–server?", how should you answer?  
*Hint:* Distinguish the two connections: browser–web service is client–server at the web tier; web service–SQLite is embedded inside the backend process.

### Key Takeaway

To distinguish **embedded** from **client–server** systems, look at **which process runs the DBMS, how the application invokes the DBMS, and who manages data state**. Embedded systems place the DBMS inside the application, usually reading local files—making them compact and offline-friendly. Client–server systems run the DBMS as a dedicated service accessed by clients via endpoints and protocols—ideal for shared data and centralized administration. Both can support SQL, constraints, and transactions; the right choice depends on where data must live, access patterns, concurrency, security, recovery, and operational capacity.
