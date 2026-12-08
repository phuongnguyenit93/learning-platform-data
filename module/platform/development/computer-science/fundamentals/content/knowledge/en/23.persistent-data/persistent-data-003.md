# Storing Directly in Files, Using a Database Management System, and Selection Criteria

A learning application needs to save user notes. At first, each note is saved as a JSON file: easy to read, easy to copy, no extra service to install. Several months later, the app has tens of thousands of notes, multiple concurrent editors, needs searches by creation date, access permissions, and recovery after machine failures. At that point, "just add another file" is no longer an obvious decision. Yet moving everything onto a database server is not always necessary either: a simple CLI tool may work well with a handful of files, and a desktop app can use **SQLite** without running a separate DB server.

The right question is not **"files or databases—which is always better?"** but rather: **under what contract and conditions must data be protected, accessed, updated, and operated?**

This lesson belongs to the **Persistent Data** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** module. It connects information modeling and algorithmic thinking to how programs use memory, operating systems, files, databases, networks, concurrency, and practical requirements such as performance, safety, backups, and recovery.

## Learning Objectives

After this lesson, you can:

1. Explain how **persistent data** differs from variables in RAM and why a successful `write()` does not mean data is safe against every failure.
2. Distinguish **application-managed files**, **embedded file DBs**, **DB servers**, and **object storage**.
3. Evaluate JSON, CSV, JSON Lines, and binary formats by structure, updates, compatibility, and queryability.
4. Recognize the risks of **file overwrites**, **read–modify–write** cycles, lost updates, and crash corruption.
5. Explain the **write temp file then atomic replace** pattern, limits of `rename/replace`, `flush`, `fsync`, and durability.
6. Describe **append-only logs**, replay, snapshots, compaction, and synchronization challenges.
7. Distinguish **file APIs** from a **database management system (DBMS)**, including schemas, keys, indexes, queries, constraints, and transactions.
8. Use a Python + SQLite example for a problem with **data invariants**, transaction handling, and testability.
9. Understand **ACID** properties, isolation levels, WAL, crash recovery, and consistency limits.
10. Build selection criteria covering scale, access patterns, writer count, concurrency, query needs, latency, RPO/RTO, backups, security, scalability, and operational cost.
11. Choose sensible solutions for scenarios: configurations, logs, personal notes, offline tasks, class enrollment, analytics, image/video files, and multi-machine systems.
12. Plan a **gradual migration** from files to a DB as needs evolve without confusing switching storage with guaranteeing business correctness.

## 1. What Does "Persistent" Mean?

While a program runs, it uses **RAM** to hold variables, objects, the stack, and caches. RAM generally does not retain program state after the process exits or the machine loses power. **Persistent data** is stored using a mechanism capable of surviving beyond the process's lifecycle, such as files on a storage device or a DB.

~~~text
Running application
    |
    +--- RAM: variables, objects, caches, buffers
    |
    +--- Persistent storage: files, SQLite, DB server, object storage
              |
              +--- Read back after the application restarts
~~~

Data described as "saved" can carry **very different levels of commitment**:

- Stored inside **application memory**.
- Passed into **operating system buffers**.
- Requested from the OS for the device to **sync down to storage**.
- Recorded **durably by the storage system under its contract**.
- **Replicated/backed up** sufficiently to withstand certain failure classes.

These levels are not automatically equivalent. A `write` call returning the byte count written under the API **is not a universal promise against power loss**.

### 1.1. Failure Classes Must Be Stated Explicitly

| Failure | Example | Possible consequence |
| --- | --- | --- |
| Process crash | Process killed, runtime error | Buffers living only in the process may be lost |
| OS crash | Kernel panic | Data still in page cache may not yet be durable |
| Power loss | Sudden shutdown | Writes not durably acknowledged by the device may be lost |
| Hardware failure | Total SSD/HDD failure | Even fsynced data may be lost without redundant copies |
| Logic bug | Accidental delete, bad update | Storage may still durably persist **wrong data** |
| Attack / ransomware | Modified/deleted data within app permissions | Locks/transactions do not automatically create safe backups |
| Zone/datacenter outage | Host or full region lost | Requires replicas/recovery matching requirements |

**Persistence is a contract with a failure scope**, not a blanket label of "never loses data."

### 1.2. Correctness and Durability Are Different

Suppose an application durably writes:

~~~json
{"available": 0, "confirmed_orders": 2, "initial_stock": 1}
~~~

These bytes may survive restarts yet **violate the invariant** that a seat may only be confirmed once. Durability cannot fix race conditions or business bugs.

## 2. Storing in Files and Using a DBMS Are Not Two Totally Separate Worlds

A **file** is a storage object that programs read/write via OS or storage-service APIs. A **DBMS** is software managing data, offering interfaces and mechanisms such as queries, transactions, indexes, constraints, or access control depending on type.

Many DBMSs **also store data pages and logs inside files** on disk or another storage layer. The key distinction is **who is responsible for managing structure, queries, concurrency, and recovery**:

- **Application files:** the programmer directly manages encoding, formatting, search, updates, locking, and recovery.
- **Embedded DB:** a DBMS library lives inside the application process and manages structures/transactions/indexes; e.g., **SQLite**, usually using one main DB file plus auxiliary files depending on mode.
- **DB server:** an independent service managing multiple connections/clients; e.g., relational systems like **PostgreSQL**, or other DBMS families with their own contracts.
- **Object storage:** offers APIs for objects/blobs and metadata, without necessarily supporting relational queries or multi-object transactions like an RDBMS.

~~~mermaid
flowchart TD
    A["Application needs to store data"] --> B{"Who manages structure and transactions?"}
    B -->|"Application manages directly"| F["JSON/CSV/JSONL/binary files"]
    B -->|"Embedded DB library"| E["SQLite and local DB engines"]
    B -->|"DBMS server"| D["PostgreSQL or DB server"]
    B -->|"Object service"| O["Object storage: images, videos, blobs"]
    F --> L["Durable storage per FS/OS contract"]
    E --> L
    D --> S["Storage managed by DB server"]
    O --> C["Service storage, APIs, and own policies"]
~~~

### 2.1. Do Not Equate "SQLite Is a File" with "Directly Editing the SQLite File"

SQLite uses a DB file format while providing **SQL, transactions, indexes, concurrency control, and recovery mechanisms**. Applications should go through the **SQLite API**, never arbitrarily edit bytes inside a `.db` file like editing JSON.

### 2.2. Do Not Equate "DBMS" with "SQL Server"

Beyond relational DBs exist key–value, document, graph, time-series, columnar/analytics stores, and more. Each brings different **trade-offs in transactions, querying, consistency, and operations**.

In this lesson, SQLite/PostgreSQL commonly illustrate **relational DBs**; check every concept against your **specific DBMS and configuration**.

## 3. Before Choosing Storage: Write a Data Contract

Instead of starting with "install PostgreSQL or write JSON?", ask:

1. What is the **unit of data**? A student record, a log event, an image, or a snapshot?
2. **Lifecycle:** must it outlive one run, last years, or have a deletion policy?
3. **Read path:** usually read in full, or look up one record by key?
4. **Write path:** continuous append, small field updates, whole-file replacement, or deletes?
5. **Writers:** one process, multiple threads, multiple processes, or multiple servers?
6. **Invariants:** which pieces of data must update as a single unit?
7. **Acceptable data loss:** can a few seconds of logs be lost, or must an acknowledged transaction never be dropped per contract?
8. **Recovery:** within what time, from which source, and how is it verified?
9. **Queries:** lookup, filtering, joins, aggregation, full-text, or analytics?
10. **Permissions:** who reads/writes, and are auditing and encryption required?
11. **Deployment:** offline on one laptop, one server, or distributed over the Internet?
12. **Costs:** development time, RAM/CPU, storage space, operational services, and on-call effort?

### 3.1. Two Problems Both Called "Saving Notes," Yet Different

| Requirement | Single-user notes on one machine | Collaborative notes on a web service |
| --- | --- | --- |
| Concurrent editors | Typically one | Many users and multiple API instances |
| Offline support | Important | May need multi-device synchronization |
| Read pattern | Reading small file sets | Query by user, permissions, tags, timestamps |
| Consistency | Managed by one process | Coordinate transactions and conflicts |
| Recovery | User's backup copy | Verified operational restore procedures |
| Suggested choice | Files or SQLite | Suitable DBMS, possibly paired with object storage |

**Identical business names do not lead to identical technical answers.**

## 4. Common Formats When Storing Directly in Files

| Format | Strengths | Areas to manage |
| --- | --- | --- |
| **Plain text** | Readable; fits configs/notes | Encoding, escaping rules, lacks strict structure |
| **JSON** | Objects/lists; ubiquitous over APIs | No native datetime/decimal; updating one field often rewrites the structure |
| **CSV** | Flat tabular data; import/export | Delimiters, quoting, newlines, schema/types, and encoding |
| **JSON Lines / NDJSON** | One JSON value per line; easy event append | Must handle newlines, partial lines, replay/dedup |
| **Custom binary** | Compact/fast for fitting workloads | Endianness, versions, parsers, compatibility |
| **Parquet/columnar files** | Great for columnar scans and compression | Not ideal by default for tiny transactional edits |
| **SQLite database file** | SQL/indexes/transactions; simple local deploy | Never edit raw bytes directly; use proper backup APIs and config |

### 4.1. JSON for Small Snapshots

~~~json
{
  "schema_version": 1,
  "student_id": "SV001",
  "name": "An",
  "completed_lessons": ["intro", "variables"],
  "last_opened_at": "2026-11-29T08:00:00Z"
}
~~~

JSON fits when an object can be **read and written as a unit**, counts are modest, or reading the whole file is inexpensive.

Notes:

- Timestamp strings are an **application convention**, not a standard JSON datetime type.
- Currency decimals should not casually pass through binary floating-point JSON numbers when exact precision is needed.
- `null` and an absent field can mean different things in a schema.
- Parsers must enforce size/depth limits on untrusted inputs.

### 4.2. CSV for Flat Tabular Data

~~~csv
student_id,course_id,completed
SV001,CS101,true
SV002,CS101,false
~~~

CSV works well for export/import. Still, software must agree on **headers, dialects, quoting, separators, newlines, encoding, and type mapping**. Never assume the string `"true"` turns into a Boolean across every tool.

### 4.3. JSON Lines for Appends

~~~jsonl
{"event_id":"e1","type":"lesson_completed","student":"SV001"}
{"event_id":"e2","type":"lesson_completed","student":"SV002"}
{"event_id":"e3","type":"badge_issued","student":"SV001"}
~~~

Each line is one record. When software only **appends new events**, JSONL avoids re-reading/rewriting a huge JSON array per event; in return, plan for **partial trailing lines, multiple writers, duplicate events, replay, and compaction**.

## 5. How Programs Read and Write Files

Conceptually, the typical pipeline:

~~~text
object in RAM
    -> serialize to bytes
    -> write() through runtime/OS
    -> OS or device buffers
    -> storage

reading back:
storage
    -> read() returns bytes
    -> decode and parse
    -> validate
    -> object in RAM
~~~

### 5.1. Encoding Is Not Serialization

- **Encoding** (like UTF-8) converts characters into bytes under a standard.
- **Serialization** (like JSON) converts a data structure into a rule-governed representation, which can then be UTF-8 encoded.

Not every byte sequence is valid UTF-8; not every valid UTF-8 string is valid JSON; and not every valid JSON satisfies the business schema.

### 5.2. Choosing the Right Open Mode

In Python:

~~~python
# Read text with explicit encoding.
with open("settings.json", "r", encoding="utf-8") as file:
    text = file.read()

# Overwrite entire file content.
with open("settings.json", "w", encoding="utf-8") as file:
    file.write('{"theme":"dark"}')

# Append in text mode.
with open("events.jsonl", "a", encoding="utf-8") as file:
    file.write('{"event_id":"e1"}\n')
~~~

`open(..., "w")` can **truncate the file immediately upon opening**. If the process crashes mid-write, the file may **lose the old version and hold only part of the new one**. For critical data, never treat `"w"` as an atomic write.

### 5.3. File Handles Are Resources Requiring Closure

`with open(...)` closes the file handle upon exiting the block, even on exceptions. Yet **closing a file** and **durable commit** are two different concepts. Crash/power-loss guarantees require evaluating `flush`, `fsync`, journaling/transactions, or matching APIs.

## 6. Where Is Overwriting Files Dangerous?

Initial file:

~~~json
{"credits": 100, "history": []}
~~~

Application wants to write:

~~~json
{"credits": 90, "history": [{"spent": 10}]}
~~~

If opened with `"w"`, the old file can be truncated. Notable crash points:

~~~text
t0: Complete old version
t1: File opened for writing, possibly truncated
t2: Only 18 bytes of new JSON written
t3: Process crashes
t4: On restart, file fails to parse
~~~

For a toy demo, rewriting and losing a few characters might be acceptable. For financial balances or recoverable learning progress, it is a severe hazard.

### 6.1. Approach: Write a Temporary File and Replace

A common pattern:

~~~mermaid
flowchart TD
    O["Current data.json"] --> T["Write new snapshot to temp file in same directory"]
    T --> F["Flush and request content synchronization"]
    F --> R["Replace target path atomically if FS supports it"]
    R --> D["Sync directory/metadata when needed and supported by API"]
    D --> N["New reads observe either old version or new version"]
~~~

The goal is preventing ordinary readers from seeing a **half-written** target file within the limits the OS/filesystem provides.

### 6.2. Atomic Replacement Differs from Durability

A replace/rename operation can guarantee **atomicity of swapping the name** under right conditions, yet **does not automatically ensure** data and filename survive power loss. Achieving durability contracts may require syncing **both file contents and the parent directory**, depending on OS/filesystem/hardware.

Never claim `os.replace` protects against **all failures**, every network filesystem, or every storage device.

## 7. Python Example: Writing a JSON Snapshot via a Temporary File

The example below focuses on a **single writer** saving a complete snapshot on a filesystem supporting proper filename replacement. It is not a universal solution for multi-writers, DB transactions, or all hardware failures.

~~~python
import json
import os
import tempfile
from pathlib import Path


def write_json_snapshot(path: Path, value: object) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    # Serialize before touching the target to catch encoding errors early.
    payload = (
        json.dumps(
            value,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        )
        + "\n"
    ).encode("utf-8")

    temporary_path = None
    try:
        # Temp file in the SAME directory to avoid cross-filesystem rename errors.
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as tmp:
            temporary_path = Path(tmp.name)
            tmp.write(payload)
            tmp.flush()
            os.fsync(tmp.fileno())

        # Replace target namespace entry; does not coordinate multiple writers.
        os.replace(temporary_path, path)
        temporary_path = None
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink()
            except FileNotFoundError:
                pass
~~~

### 7.1. Step-by-Step Explanation

1. **Serialize first** before writing so an un-serializable object never harms the existing file.
2. Create the **temp file in the same directory**, avoiding cross-filesystem renames with different semantics.
3. Write the **entire payload** via binary file operations.
4. `flush()` pushes Python's buffer downward; `os.fsync()` asks the OS to sync file contents per platform capabilities.
5. `os.replace` swaps in the temp file once complete.
6. If any step before replace fails, preserve the old file and try cleaning up the temp file.

### 7.2. This Example Is Not Enough for Strict Crash Durability

Some POSIX systems/filesystems require **directory `fsync` after rename** to strengthen survival of the new filename after power loss. Opening and fsyncing directories is not portable across all OSes; implement and test for your target platform or use proven libraries.

In addition:

- If `os.replace` errors after uncertain state changes, the caller must inspect state.
- Hardware storage may not honor every physical flush contract software assumes.
- Readers still holding an old open file handle may continue reading the old version on some systems.
- Permissions/ACLs on the new file may differ from the old file; handle intentionally.
- `path.parent.mkdir` also modifies directory metadata with its own durability considerations.

**This pattern illustrates snapshot replacement atomicity**, not a complete durability sign-off across every platform.

### 7.3. Limitations Under Multiple Writers

Suppose A and B both read snapshot version=1; A writes version=2A via replace; B writes version=2B via replace. Both replacements succeed cleanly, yet **A's result is overwritten by B**. This is a **lost update** with zero corrupt JSON files.

Solving it requires **writer ownership, OS-appropriate file locking, or version/CAS checks at the storage tier**; a single `os.replace` does not turn read–modify–write into a multi-writer transaction.

## 8. Append-Only Log: Not Rewriting the Snapshot Every Time

Instead of rewriting a large file, an application can **append events**:

~~~jsonl
{"id":"e1","type":"course_created","course":"CS101"}
{"id":"e2","type":"student_enrolled","course":"CS101","student":"SV001"}
{"id":"e3","type":"student_enrolled","course":"CS101","student":"SV002"}
~~~

On restart, the application can **replay** events to rebuild state:

~~~text
initial state = empty
  apply e1 -> CS101 exists
  apply e2 -> SV001 enrolled
  apply e3 -> SV002 enrolled
~~~

### 8.1. Line-by-Line Append Pattern

~~~python
import json


def append_event(file_path: str, event: dict) -> None:
    line = json.dumps(
        event, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ) + "\n"
    with open(file_path, "a", encoding="utf-8", newline="\n") as file:
        file.write(line)
        file.flush()
        # If stronger durability is needed, apply an appropriate fsync policy.
~~~

**Never assume appending a JSON line via a text stream is atomic across multiple writers/processes.** Lines can interleave, truncate, or linger in OS caches depending on filesystem, open flags, and buffering.

### 8.2. Partial Records and Recovery

If the file ends with:

~~~text
{"id":"e1","type":"created"}
{"id":"e2","type":"enrol
~~~

The final record is **incomplete**. Recovery policy must determine:

- Safely truncate the uncommitted tail?
- Refuse startup and demand recovery?
- Validate via checksums/lengths/transaction markers?
- Cross-check against a snapshot or another source of truth?

**Never silently ignore all malformed lines**: a corrupt line in the middle of the file signals corruption, not a truncated tail.

### 8.3. Snapshots and Compaction

Replaying a million events can take too long. A design can:

1. Write a state **snapshot** at event sequence N.
2. Append logs after N.
3. On startup: load the snapshot, then replay subsequent logs.
4. **Compact** older logs to save space while obeying rules preserving events required for auditing or recovery.

Never delete old logs before the snapshot is durably written/committed per contract; crashing mid-compaction destroys the ability to rebuild state.

## 9. Reading Files Correctly Is More Than Parsing Successfully

A JSON file can be syntactically valid yet hold **schema violations, out-of-range values, or missing keys**:

~~~json
{"student_id": "", "score": -900, "completed": "yes"}
~~~

Parsing JSON into a `dict` does not prove `score >= 0`, `student_id` is valid, or `completed` is Boolean.

### 9.1. Validating Schemas at Boundaries

~~~python
def validate_progress(record: object) -> dict:
    if not isinstance(record, dict):
        raise ValueError("Record must be an object")
    student_id = record.get("student_id")
    score = record.get("score")
    completed = record.get("completed")
    if not isinstance(student_id, str) or not student_id:
        raise ValueError("Invalid student_id")
    if type(score) is not int or not (0 <= score <= 100):
        raise ValueError("score must be an integer from 0 to 100")
    if type(completed) is not bool:
        raise ValueError("completed must be Boolean")
    return record
~~~

Using `type(score) is int` is deliberate because `bool` subclasses `int` in Python; `True` must not pass as `score=1` under this contract.

### 9.2. Versioning Formats

~~~json
{
  "schema_version": 2,
  "student_id": "SV001",
  "score_points": 92,
  "completed": true
}
~~~

If older versions used `score` while newer ones use `score_points`, the program needs a **migration and compatibility** strategy. Never rename a field in code assuming everyone's saved files magically update themselves.

### 9.3. Reading Untrusted Data

Never **unpickle** untrusted inputs using Python's `pickle` or formats capable of constructing arbitrary objects or executing unsafe code. Even for JSON, enforce size/depth limits and validate inputs.

## 10. Updating Files and Querying: Complexity Can Become Cost

Suppose N students are saved in a JSON array file. To look up by `student_id`:

~~~python
def find_student(students: list[dict], target: str):
    for student in students:
        if student.get("student_id") == target:
            return student
    return None
~~~

In this implementation, linear search costs **O(N)** record inspections in the worst case. Updating one record and rewriting the entire JSON array incurs read/write costs **proportional to total file size**, plus parsing/serialization overhead.

### 10.1. Files Are Not Always O(N)

Binary files with **custom offsets/indexes**, key–value stores, or log + index layouts can reduce search cost. However, once an application builds its own **indexes, transactions, locks, and recovery**, it is reinventing the machinery a DBMS was built to provide.

### 10.2. Indexes Also Have Costs

An index speeds up certain queries, yet:

- Consumes extra storage.
- Must be maintained whenever data changes.
- May not accelerate queries misaligned with the index's key order.
- Adds maintenance and write overhead.

Never assume "the DB has an index so every query is O(1)." B-tree indexes have tree-height characteristics, while end-to-end latency depends on data distribution, query shape, caches, I/O, and concurrency.

## 11. What Capabilities Does a DBMS Provide?

A DBMS can manage:

- **Schemas:** table/document structures and type rules.
- **Query engine:** filtering, sorting, aggregation, joins, or other queries by DB type.
- **Indexes:** structures accelerating common access paths.
- **Constraints:** primary keys, unique constraints, foreign keys, checks... per engine.
- **Transactions:** grouping one or more operations under atomicity and isolation contracts.
- **Concurrency control:** allowing concurrent reads/writes while upholding chosen guarantees.
- **Logging/recovery:** supporting crash recovery per storage architecture.
- **Backup/restore:** tools and procedures restoring consistent states at valid points.
- **Administration/observability:** permissions, monitoring, replication, or HA depending on the DBMS.

### 11.1. A DBMS Does Not Automatically Know Every Business Invariant

A DB can forbid negative `available` via `CHECK`, yet if two requests reserve "seat A12," you need a **unique constraint or transaction** in the right place. The DB cannot guess "a student may enroll at most once per class" if the application never declared it.

### 11.2. Databases Also Have Resource Limits

DBMSs use RAM for caches, CPU for query processing, disk for data/WAL/indexes, network for client/server traffic, and enforce connection/transaction limits. "Moving to a DB" does not excuse ignoring query design, indexing, schema design, or load management.

## 12. Relational DBs: Tables, Keys, and Relationships

In the relational model, data can be structured as tables:

~~~text
students(student_id, display_name)
courses(course_id, title, capacity)
enrollments(student_id, course_id, enrolled_at)
~~~

Typical constraints:

- `student_id` is the primary key in `students`.
- `course_id` is the primary key in `courses`.
- `enrollments(student_id, course_id)` forms a composite unique key if each student may enroll only once per course.
- Foreign keys prevent enrollments referencing nonexistent students or courses per system rules.
- `capacity >= 0`, paired with a **transaction protocol** so total enrollments never exceed capacity.

### 12.1. Illustrative Schema SQL

~~~sql
CREATE TABLE students (
    student_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL
);

CREATE TABLE courses (
    course_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity >= 0)
);

CREATE TABLE enrollments (
    student_id TEXT NOT NULL REFERENCES students(student_id),
    course_id TEXT NOT NULL REFERENCES courses(course_id),
    enrolled_at TEXT NOT NULL,
    PRIMARY KEY (student_id, course_id)
);
~~~

This is an **illustrative schema**, not a complete anti-overbooking system by itself. Some DBMSs require enabling foreign keys per configuration; in SQLite, consider `PRAGMA foreign_keys = ON` per connection.

### 12.2. JOIN for a Common Query

~~~sql
SELECT s.student_id, s.display_name, c.title
FROM enrollments AS e
JOIN students AS s ON s.student_id = e.student_id
JOIN courses AS c ON c.course_id = e.course_id
WHERE c.course_id = ?;
~~~

If the same data sat in three separate CSV files, the application would have to **read, match keys, join, and handle missing references** manually. A DBMS provides a query engine to express and optimize those operations.

## 13. Transactions: Updating Multiple Things as One Unit

Suppose someone enrolls in a class with one remaining seat:

1. Check if seats remain.
2. Decrement `available` by 1.
3. Insert an `enrollments` record.
4. Return enrollment result.

If step 2 succeeds and step 3 fails, the app **must not lose a seat for nothing**. If two people race for the last seat, both must not be confirmed.

A **transaction** groups changes under a defined commit/rollback and isolation contract.

~~~mermaid
flowchart TD
    A["BEGIN transaction"] --> B["Check and update seat count"]
    B --> C{"Seats remain and data valid?"}
    C -- "No" --> R["ROLLBACK / failure result"]
    C -- "Yes" --> D["Insert enrollment and check constraints"]
    D --> E{"All operations succeed?"}
    E -- "No" --> R
    E -- "Yes" --> F["COMMIT"]
    F --> G["Confirm committed state"]
~~~

**Not every DB offers multi-record transactions with identical promises**, and simply writing `BEGIN` does not erase all concurrency bugs. Read your DBMS's contract, isolation levels, and constraints.

### 13.1. A Transaction Is Not an In-Memory Mutex

A `threading.Lock` coordinates only threads sharing **that exact lock object**. Across three API servers, each server holds its own lock, so all three can still race against the shared DB.

DB transactions/constraints enforced **where all writers meet** protect shared data much more broadly.

### 13.2. Commit Does Not Automatically Send an Email Successfully

Suppose a transaction commits an enrollment and then the app sends a confirmation email. If sending the email fails, the DB **cannot automatically roll back the email or external side effects** via a local DB transaction.

Multi-system workflows require patterns like **outbox, idempotency, retries, or sagas/compensation** depending on complexity.

## 14. ACID: Four Properties to Understand Accurately

ACID is the acronym commonly used for transaction properties:

| Property | Conceptual meaning | Example |
| --- | --- | --- |
| **Atomicity** | Transaction finishes as one unit, or none of its changes commit | Seat decrement and enrollment insert succeed together |
| **Consistency** | Transaction respects designed data constraints and contracts | No `available < 0`, no duplicate keys |
| **Isolation** | Concurrent transactions observe guarantees per isolation level | Prevents certain harmful interleavings |
| **Durability** | Once commit is acknowledged per config, data survives promised failures | Transactions survive an application process restart |

### 14.1. ACID Consistency Does Not Mean the DB Knows Every Business Rule

Without declaring `UNIQUE(student_id, course_id)`, a DB can store duplicate enrollments **without violating any constraint it knows**. Having "ACID" will not make the DB invent an undeclared rule that a student may enroll only once.

### 14.2. Isolation Has Multiple Levels

Common concepts include:

- **Read Committed:** reads committed data per system guarantees, though engines may still exhibit other concurrency anomalies.
- **Repeatable Read:** strengthens repeat-read guarantees within a transaction as defined by the DBMS.
- **Serializable:** aims for effects equivalent to some serial execution order, potentially requiring **abort/retry** on conflicts.

Identical isolation level names **do not guarantee two DBMSs handle every anomaly identically**. Check engine documentation and query behavior.

### 14.3. Durability Depends on Configuration

DBMSs often expose sync knobs trading safety assumptions for throughput. Altering log synchronization to physical devices changes the **failure scope covered by commit**.

Never take a benchmark-only setting from a test lab and apply it blindly to critical data.

## 15. WAL, Journaling, and Crash Recovery

A DBMS must handle this scenario:

~~~text
Transaction is modifying multiple data pages
    -> process/OS crashes midway
    -> restart
    -> data must rest in a valid state per contract
~~~

**Write-Ahead Logging (WAL)** is a family of techniques writing recovery records to a log **before** applying or publishing related changes per engine rules. On restart, the DBMS uses logs and metadata to **redo/undo or recover** a consistent state.

### 15.1. DB Logs Differ from Application Event Logs

| Log type | Primary purpose | Should you delete it manually? |
| --- | --- | --- |
| **Application event log** | Record business-meaningful events | Follow retention, snapshot, and audit contracts |
| **DB WAL/journal** | Maintain internal transactions and recovery | **No**, use only official DBMS APIs/tools |
| **Operational log** | Debugging, monitoring, diagnostics | Follow security, retention, and separate backup policies |

An application-appended JSON Lines log **does not automatically inherit** the recovery guarantees of a DBMS WAL.

### 15.2. SQLite and WAL Mode

SQLite supports **WAL journaling mode** in appropriate setups; it generally lets readers and a single writer proceed concurrently better in many local workloads than older journal modes.

However:

- SQLite still enforces write-concurrency limits under its locking model.
- Auxiliary files like WAL/shared-memory have **lifecycles managed by SQLite**.
- Arbitrarily copying only the `.db` file while the DB is active may fail to capture a consistent snapshot.
- Use the **SQLite backup API**, supported snapshot workflows, or clean shutdown procedures.
- Filesystem and multi-host constraints apply; **never assume** placing SQLite WAL on a network filesystem shared across multiple writer hosts is safe or supported.

### 15.3. Recovery Does Not Replace Backups

WAL lets a DB recover from **specific crash types**, yet if the drive physically dies, a user drops an entire table by mistake, or ransomware encrypts data, WAL is not an independent safe backup.

## 16. SQLite Example: Enforcing Constraints on Class Enrollment

We use **SQLite in a local file** with Python's standard library to illustrate the middle ground between hand-rolled JSON files and a DB server. Goals:

- Course `CS101` starts with **2 seats**.
- Each request carries a unique `request_id` to identify retries.
- Never let `available` go negative.
- Never double-record the same request.
- Decrementing a seat and inserting a reservation belong to **one transaction**.

This is an instructional example; do not assume it has been executed or production-hardened.

### 16.1. Initializing the Schema

~~~python
import sqlite3
from contextlib import closing
from pathlib import Path

DB_PATH = Path("enrollment_demo.sqlite3")


def open_db():
    conn = sqlite3.connect(DB_PATH, timeout=5.0)
    # Enable FK constraints on this connection.
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def initialize_db() -> None:
    with closing(open_db()) as conn:
        with conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS courses (
                    course_id TEXT PRIMARY KEY,
                    available INTEGER NOT NULL
                        CHECK (available >= 0)
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS reservations (
                    request_id TEXT PRIMARY KEY,
                    course_id TEXT NOT NULL
                        REFERENCES courses(course_id),
                    student_id TEXT NOT NULL
                )
            """)
            conn.execute("""
                INSERT INTO courses(course_id, available)
                VALUES (?, ?)
                ON CONFLICT(course_id) DO NOTHING
            """, ("CS101", 2))
~~~

**Important:** `ON CONFLICT ... DO NOTHING` does not reset seat counts on re-runs. If the DB file already holds data from a prior run, later illustrative `assert`s may mismatch stale state. When practicing, use a **fresh test DB** or reset state **deliberately in a test environment**, never touching production DBs.

### 16.2. Reservation Transaction

~~~python
def reserve(
    course_id: str,
    student_id: str,
    request_id: str,
) -> bool:
    if not course_id or not student_id or not request_id:
        raise ValueError("Missing identifier")

    with closing(open_db()) as conn:
        with conn:
            # In SQLite, BEGIN IMMEDIATE actively acquires write-intent
            # locking when starting the transaction.
            conn.execute("BEGIN IMMEDIATE")

            prior = conn.execute(
                "SELECT course_id, student_id "
                "FROM reservations WHERE request_id = ?",
                (request_id,),
            ).fetchone()
            if prior is not None:
                if prior != (course_id, student_id):
                    raise ValueError(
                        "request_id already used with different payload"
                    )
                return True  # Retry of same request: return prior result.

            updated = conn.execute("""
                UPDATE courses
                SET available = available - 1
                WHERE course_id = ? AND available > 0
            """, (course_id,))
            if updated.rowcount != 1:
                return False  # No seats left or course does not exist.

            conn.execute("""
                INSERT INTO reservations(request_id, course_id, student_id)
                VALUES (?, ?, ?)
            """, (request_id, course_id, student_id))
            return True
~~~

### 16.3. Why `BEGIN IMMEDIATE` in This Example?

In a local SQLite file on a supported filesystem, `BEGIN IMMEDIATE` **serializes write intent before the `SELECT` checking `request_id`**, rather than letting two transactions both read "ID absent" and collide when writing. Other writers may wait or fail with **database is locked** if the timeout expires.

This is a **demo choice**, not a mandate that every transaction in every SQLite app use `BEGIN IMMEDIATE`. Read-only transactions should not needlessly block writers, and DB servers use different protocols. Consider versions, journal mode, transaction duration, load, and real error codes.

### 16.4. Why Do Both Operations Share One Commit?

If `UPDATE` decrements seats yet `INSERT` violates a constraint or raises an exception, Python `sqlite3`'s `with conn:` block **rolls back the transaction** upon exception exit, and `closing` closes the connection.

If both succeed, the block commits both together. If `updated.rowcount != 1`, the function returns `False`; no rows changed and the transaction ends cleanly without business effect.

**Python note:** `sqlite3.Connection`'s context manager commits or rolls back on block exit, **not closing the connection**. Hence this example pairs it with `contextlib.closing` for deterministic cleanup.

### 16.5. Querying the State

~~~python
def snapshot():
    with closing(open_db()) as conn:
        available = conn.execute(
            "SELECT available FROM courses WHERE course_id = ?",
            ("CS101",),
        ).fetchone()
        count = conn.execute(
            "SELECT COUNT(*) FROM reservations WHERE course_id = ?",
            ("CS101",),
        ).fetchone()
        return available[0], count[0]


# On a FRESH TEST DB:
# initialize_db()
# assert reserve("CS101", "SV001", "req-1")
# assert reserve("CS101", "SV001", "req-1")  # Idempotent retry
# assert reserve("CS101", "SV002", "req-2")
# assert not reserve("CS101", "SV003", "req-3")
# assert snapshot() == (0, 2)
~~~

**Limitation of `snapshot()`:** two separate `SELECT`s without an explicit read transaction can observe **two different points in time** if another writer commits in between. To read a **consistent snapshot** under concurrency, wrap both `SELECT`s inside a proper read transaction or combine them into a single consistent query per engine semantics.

### 16.6. Distinguishing Idempotency from Student Uniqueness

The demo schema only enforces `UNIQUE(request_id)`. Using **two different `request_id`s**, one student could book **two seats** if capacity allowed. If business logic demands **at most one seat per student per course**, add a constraint such as `UNIQUE(course_id, student_id)` and handle constraint violations explicitly.

**A transaction only enforces invariants that schemas and code actually specify.**

## 17. Concurrent Updates: How Files and DBs Solve the Problem Differently

Suppose `available=1` and two requests A and B arrive concurrently.

### 17.1. Unlocked Read–Modify–Write on a File

~~~text
A reads: available = 1
B reads: available = 1
A writes snapshot: available = 0 and reports OK
B writes snapshot: available = 0 and reports OK
~~~

The file ends holding non-negative `0`, yet **two confirmations succeeded for one seat**. Two complete file writes fail to maintain `confirmed + available = initial`.

### 17.2. Can File Locks Solve This?

An inter-process locking protocol can help if **every writer honors the lock**, the lock matches filesystem semantics, and the critical section covers the full **read–check–write–commit** sequence.

Still, the application would have to implement:

- Distributed locking across hosts.
- Crash recovery while holding/modifying the file.
- File metadata and versioning.
- Consistent snapshots for readers.
- Backups and recovery.
- Storage errors, permissions, and partial writes.

That work quickly turns custom file management into **rebuilding a miniature data engine**.

### 17.3. Conditional `UPDATE` in a DB

~~~sql
UPDATE courses
SET available = available - 1
WHERE course_id = 'CS101' AND available > 0;
~~~

In a suitable DBMS, condition checking and row updating occur under the **engine's concurrency control**. The app checks rows updated to confirm success, then performs related changes in the **same transaction**.

**Never execute a separate `SELECT` then `UPDATE` pretending those two statements form one atomic step.**

## 18. Indexes, Queries, and Data Structures

A DBMS must organize data to avoid full scans every time. Common structures:

- **B-tree/B+ tree:** supports key lookups and ordered range scans with shallow tree height across many workloads.
- **Hash-based index:** fits certain equality lookups depending on the engine, without supporting sorting/ranges like B-trees.
- **Inverted index:** supports term lookups in documents/full-text search.
- **Column-oriented layout:** optimizes scanning subsets of columns in analytical queries.

### 18.1. Query Example

~~~sql
CREATE INDEX idx_enrollments_course
ON enrollments(course_id);

SELECT student_id
FROM enrollments
WHERE course_id = ?
ORDER BY student_id;
~~~

An index helps when the query planner can leverage it given table layout and data statistics. Yet indexes consume extra storage and impose **update costs on INSERT/UPDATE/DELETE**.

### 18.2. Never Assume "SQL Is Always Faster Than Reading Any File"

If an app merely reads a 2 KB JSON file **once at startup**, running a DB server, opening connections, and querying brings negligible benefit. For workloads **filtering and joining across millions of records**, a DB with indexes drastically eases development and operations.

Choose by **access pattern**, not data size alone.

## 19. What Else Does a DB Server Solve?

When multiple clients/processes/machines read and write shared data, a DB server typically adds:

- Network connection protocols and client authentication.
- Multi-session and transaction management.
- User/role and schema/table authorization.
- Centralized buffer caches and monitoring tools.
- Backup, replication, and failover features per product/config.
- Concurrency control engineered for many writers.

~~~mermaid
flowchart LR
    A["Web instance A"] --> P["Connection pool"]
    B["Web instance B"] --> P
    C["Background worker"] --> P
    P --> D["DB server"]
    D --> S["Data + logs + indexes"]
~~~

### 19.1. Using a DB Server Does Not Automatically Give High Availability

A single DB server on one machine remains a **single point of failure**. Replication and failover must be configured, correctness-tested, and operated—increasing cost and complexity.

### 19.2. Network Connections Add Latency

A networked DB query can experience:

\[
T_{\mathrm{query}}\approx
T_{\mathrm{network}}+
T_{\mathrm{queue}}+
T_{\mathrm{DB\ CPU/I/O}}+
T_{\mathrm{return}}.
\]

This is a **conceptual decomposition** with possible overlap. Embedded SQLite avoids external server round-trips yet still incurs I/O, locking, query processing, and resource limits.

### 19.3. Connection Pools Do Not Replace Transactions

Pools reuse connections and cap concurrency, yet do not prevent lost updates. Begin, commit, and roll back transactions cleanly per scope, especially when connections return to a pool between requests.

## 20. Large File Data and Object Storage

Images, videos, PDFs, or zip archives follow different access paths from relational rows. A common architecture:

~~~text
DBMS: metadata
    document_id, owner_id, mime_type, byte_size, object_key, checksum

Object storage:
    image/video/large file bytes
~~~

**Object storage** typically exposes operations like creating/getting/deleting objects, metadata, permissions, and storage classes per provider. Never treat it as "a POSIX directory you can `os.open`" unless the service explicitly guarantees those semantics.

### 20.1. When Do BLOBs in the DB Make Sense?

BLOBs inside a DB can make sense when:

- Sizes are relatively small and require atomic transactions with metadata.
- File counts are low and unified DB backups simplify administration.
- Access is tightly bound to a single row.

For huge files, high download traffic, CDNs, and custom lifecycle policies, object storage usually fits better. **No universal byte threshold** applies to every DB or app.

### 20.2. DB Metadata and Objects Can Diverge

If object upload succeeds yet inserting DB metadata fails, an **orphan object** remains. If metadata commits before upload completes, users see broken files.

Designs must specify **upload states, publication gates, cleanup/reconciliation, retries, and checksum checks**, since a DB transaction does not span object storage.

### 20.3. Choosing Storage Tiers

Many object stores offer hot/cold tiers, lifecycle rules, and varying retrieval fees. Weigh **read frequency, restore latency, capacity, and request/egress fees**—not merely per-GB storage price.

## 21. Scalability: Record Count Is Not the Only Metric

Two systems may both hold 1 million records yet face very different bottlenecks:

| System | Characteristics | Key challenge |
| --- | --- | --- |
| Monthly report import | Write once, bulk analytical reads | Scan throughput, compression, batching |
| Student quizzes | Many small updates, uniqueness rules | Transactions, concurrency, indexes |
| Media library | Large objects, heavy download traffic | Bandwidth, CDN, metadata, retention |
| Telemetry | High-frequency appends, short retention | Ingestion, compaction, lifecycle rules |
| Desktop notes | Single user, offline, moderate data | Simplicity, future sync, backups |

### 21.1. Scaling Along Which Dimension?

- **Storage volume** (GB/TB).
- **Record count**.
- **Writes/sec** and write size.
- **Queries/sec**, query complexity, concurrent users.
- **Independent writers**.
- **Regions/devices sharing data**.
- **Response-time SLAs** such as p95/p99.
- **Backup/restore volume** and acceptable downtime.

One large file read sequentially may perform wonderfully; one tiny file fought over by hundreds of concurrent writers can become an operational nightmare.

## 22. Choosing by Access and Mutation Patterns

Core operations:

| Access pattern | Application files | DBMS |
| --- | --- | --- |
| Read full config at startup | Great when small and single-writer | Often unnecessary |
| Occasional snapshot writes | Fits with atomic replace/backups | Fits if querying or transactions are needed |
| Continuous log appends | Works with append-only + clear recovery | Fits when complex indexes/queries/retention matter |
| Lookup by key | Hand-roll indexes or scan | Typically offers built-in indexes and query engine |
| Multi-field filtering queries | Substantial custom read/parse code | SQL/query engine helps significantly |
| Multi-record atomic updates | Hard to hand-roll transactions/recovery | Built-in transactions and constraints help |
| Many independent writers | Locking and conflict resolution get complex | Purpose-built concurrency control |
| Multi-server sharing | Network file sharing semantics are tricky | DB server/distributed store usually fits better |
| Large images/videos | File/object storage natural fit | DB metadata + object storage works well |
| Bulk columnar analytics | CSV/Parquet can excel | OLAP/columnar DB or suitable query engine |

### 22.1. One Architecture Can Mix Multiple Storage Tiers

Example learning platform:

- `config.toml` or JSON files for deployment config.
- SQLite for local **offline progress**.
- PostgreSQL for server-side users, courses, and enrollments.
- Object storage for videos and assignment uploads.
- JSON Lines or telemetry log pipelines for operational events.

**Never force every piece of data into one technology.** Define the **source of truth** per data type and clear synchronization mechanisms.

## 23. Consistency Criteria: Single Writer or Multiple Writers?

### 23.1. Single Writer, Multiple Readers

For a config file updated by one process via snapshots, atomic replace can suffice under matching conditions. Readers opening the file see **either old or new**, never half-written bytes, if the OS/filesystem upholds that contract.

However, readers holding open handles may keep reading old content, and OS caches affect visibility; set versioning/refresh rules if timely visibility matters.

### 23.2. Multiple Writers on One Machine

Files require **inter-process locks** with right scoping and semantics—not just intra-process thread locks—plus crash recovery and permission control.

SQLite can simplify multi-process local apps **on supported local filesystems**, provided you tune journal modes, timeouts, short transactions, and contention.

### 23.3. Multiple Writers Across Multiple Machines

When multiple servers update shared state, use a DB server, distributed storage, or dedicated coordination protocol. Sharing a file over a network filesystem **does not create distributed transactions**, even if the file carries the same path on every machine.

### 23.4. Data Ownership Reduces Contention

Designs can assign **one owner writer per record/shard**, routing other requests through queues. This reduces lock contention while still requiring **durability, retries, failover, and ordering** on owners and queues.

## 24. Failure Models: "Readable After Restart" Is Not Enough

Ask concrete questions:

1. If the process dies **before** fsync/commit, which states are valid?
2. If it dies **after returning success**, what was promised to the user?
3. If power fails right after rename/commit, can the update be lost under current settings?
4. If the host drive fails, where is an **independent copy**?
5. If someone accidentally deletes data yesterday, can we restore to the exact right point?
6. While the DB is restoring, can the system still serve traffic?
7. After a restore, can IDs and events safely replay/retry?

Never choose storage just because "writing to a file worked"; **design recoverability before incidents happen**.

### 24.1. RPO and RTO

- **RPO (Recovery Point Objective):** target for **maximum acceptable data loss**, often expressed as the time window between recovery point and failure.
- **RTO (Recovery Time Objective):** target **duration to restore service** after an incident.

Example:

~~~text
RPO = 5 minutes: at most 5 minutes of recent data loss acceptable.
RTO = 30 minutes: service restored within 30 minutes.
~~~

These are **design targets**, not automatic guarantees just by writing numbers into docs.

### 24.2. Never Confuse RPO=0 with "Impossible to Lose Anything"

Achieving RPO=0 in a strict architecture requires verifying exact failure classes and commit/replication contracts. It still does not protect against **valid mistaken deletes** or corrupted edits replicated across all nodes.

## 25. Backup, Restore, and Versioning

A storage system is only as reliable as its ability to **restore**, not its "backup" checkbox.

### 25.1. Backup Approaches

| Need | Approach |
| --- | --- |
| Few config files | Versioned copies/snapshots with checksums and permission checks |
| Frequently modified files | Consistent snapshots or coordinated write-quiesce procedures |
| Live SQLite | SQLite backup API or officially supported snapshot flows |
| PostgreSQL/DB servers | Logical/physical backups and DBMS recovery procedures |
| Object storage | Versioning/replication/lifecycle and provider recovery workflows |

**Never assume copying an active DB file yields a valid backup.** Verify against the engine and journal mode.

### 25.2. Backups Must Be Verified by Restoring

Minimum workflow:

1. Schedule backups with defined retention.
2. Isolate copies in separate **failure domains and credential scopes**.
3. Record compatible schema and application versions.
4. Test **restoring into an isolated environment**, never overwriting production.
5. Verify record counts, checksums, invariants, and access permissions.
6. Measure real restore time against **RTO**.
7. Verify real data loss against **RPO**.

Without periodic restore drills, there is no solid evidence backups will save you during a real outage.

### 25.3. Retention and Deletion Rights

Not all data should stay forever. Policy, privacy rules, or storage costs may mandate deletion. Backups, logs, caches, and object versions must obey **retention and deletion rules**; keeping many copies complicates complete erasure.

## 26. Security and Data Access Control

Persistent data often stores student names, grades, emails, tokens, or transactions. Choosing files versus a DBMS never removes responsibility for **authorization, secret protection, and lifecycle governance**.

### 26.1. Operating-System Permissions

For files, the OS/filesystem enforces read/write bits, ACLs, owners/groups, and disk/file encryption. Writing a config file holding **API secrets** into a world-readable directory makes neither JSON nor YAML secure. Keep credentials out of logs, repos, and unguarded exports.

### 26.2. Permissions Inside a DBMS

DB servers add **users/roles, schema/table grants, auditing**, and engine security features—sometimes row-level security—all requiring proper configuration and testing.

**Never conclude** "we use a DB server so every row is secured." Using an overly privileged DB connection lets one API bug compromise all data.

### 26.3. Encryption in Transit and at Rest

- **At rest:** encrypt drives, files, volumes, or storage tiers as required.
- **In transit:** encrypt channels between apps and DB/servers/object storage using TLS where appropriate.
- **In use:** decrypted data resides in RAM, requiring process isolation and least-privilege access.

Encryption does not prevent mistaken deletions or broken application authorization checks.

### 26.4. SQL Injection and Parameterization

Never concatenate user input into SQL strings:

~~~python
# UNSAFE: string-concatenated SQL.
# query = "SELECT * FROM students WHERE id='" + user_id + "'"
~~~

Use parameterized queries instead:

~~~python
row = conn.execute(
    "SELECT student_id, display_name "
    "FROM students WHERE student_id = ?",
    (user_id,),
).fetchone()
~~~

Parameterization separates **data values** from SQL structure, yet never replaces **authorization, input validation, or query limits**.

### 26.5. Files and Path Traversal

If an app saves notes under user-provided filenames, never concatenate untrusted input into file paths directly. Strings like **`../secrets`** let callers read/write outside the intended directory. Map via **internal IDs** and use filesystem APIs safely guarding paths and symlinks.

## 27. Consistency Across DBs, Caches, and Files

Applications often maintain multiple copies of state:

~~~mermaid
flowchart LR
    A["API"] --> C["In-RAM cache"]
    A --> D["Authoritative DB"]
    D --> O["Object storage / exports"]
    D --> E["Events and analytics"]
~~~

### 27.1. Caches Can Go Stale

Suppose the DB updates a score from 80 to 90 while the cache still holds 80. Reading from cache serves **stale data** even though the DB transaction committed.

Define a **cache consistency contract**: how stale can reads be? Is read-your-writes required? What happens if invalidation fails?

### 27.2. Single Source of Truth

When the DB is the **source of truth**, exports, caches, and search indexes are **derived data**. They need clear update, rebuild, and reconciliation mechanisms. Avoid letting two independent stores accept uncoordinated writes with no conflict rules.

### 27.3. Dual Writes Are Risky

~~~text
1. INSERT to DB succeeds
2. Writing export file fails
~~~

The reverse order can fail mid-way too. Remedies:

- Designate **one source of truth**, making the other rebuildable.
- Use a **transactional outbox** for post-commit event publishing where fitting.
- Implement **retries/idempotency**.
- Run **reconciliation jobs** to detect and repair drift.

Never treat two separate I/O calls as an atomic transaction merely because they sit in one function.

### 27.4. Search Indexes Lag Behind DBs

When pairing a primary DB with a search index, search results can **lag** behind committed rows. Communicate eventual behavior clearly and re-check the authoritative DB before committing consistency-sensitive actions.

## 28. Schema Evolution and Migrations

App v1 stored:

~~~json
{"student_id":"SV001","full_name":"Nguyễn An"}
~~~

v2 wants:

~~~json
{
  "schema_version": 2,
  "student_id": "SV001",
  "given_name": "An",
  "family_name": "Nguyễn"
}
~~~

Splitting a full name into components is **not uniquely deterministic across all languages and cultures**. Migration may require manual review or a more flexible name model.

### 28.1. File Migrations

1. Enumerate in-scope files.
2. Read schema versions and validate old records.
3. Transform data.
4. Write new versions using crash-safe file replacement.
5. Keep backups/versions or rollback plans.
6. Reconcile IDs, checksums, file counts, and invariants.

Never batch-rewrite production files without tracking **which files succeeded** if the job crashes midway.

### 28.2. DB Migrations

~~~sql
ALTER TABLE students ADD COLUMN display_name TEXT;
~~~

Adding a column is only step one. Follow up with backfilling, updating code, rolling out compatible readers/writers, testing on realistic data, and dropping legacy columns safely later. Transactional DDL support varies by DBMS.

### 28.3. Expand–Migrate–Contract

1. **Expand:** add new fields/columns while keeping old structures supported.
2. **Migrate:** backfill historical records gradually while monitoring progress.
3. **Contract:** drop old fields once consumers have transitioned, keeping a rollback plan.

Never assume schemas change atomically across **all clients, workers, caches, and exports** at once.

## 29. Compatibility and Interchange Formats

| Data type | Critical considerations |
| --- | --- |
| Private config files | Human readability, defaults, upgrades |
| JSON exports | Documented schemas, encoding, compatibility |
| CSV for external tools | Locale, quoting, separators, column names |
| Internal DB schemas | Migrations, constraints, and queries |
| Multi-consumer events | Versioning, ordering, deduplication, contracts |
| Long-lived binary files | Endianness, checksums, versions, parsers |

### 29.1. Files Can Be APIs

If external teams depend on a JSON export, renaming a field breaks their pipelines. **Version and document exports** just like APIs.

### 29.2. DBs Still Need Migrations

Adding a non-null column when existing rows lack values breaks deployments unless prepared with defaults/backfills, tested migrations, and older-app compatibility checks.

## 30. Verifying Integrity with Checksums and Manifests

**Checksums/hashes** detect accidental byte changes yet do not manage access control or business correctness.

### 30.1. Chunked File Hashing Example

~~~python
import hashlib


def sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
~~~

This avoids loading the entire file into RAM. Hashes verify byte matches, yet **an attacker who can modify both file and manifest** can forge both; use signatures/HMACs and key management to prevent tampering.

### 30.2. Manifests

~~~json
{
  "format_version": 1,
  "created_at": "2026-11-29T00:00:00Z",
  "files": [
    {
      "path": "records/part-0001.jsonl",
      "bytes": 1048576,
      "sha256": "example-digest-placeholder"
    }
  ]
}
~~~

This illustrates structure; the placeholder string **is not a computed digest**. Committing a **manifest alongside its data files** as one consistent snapshot also requires an explicit protocol.

### 30.3. Hashes Do Not Replace Validation

A checksum-valid file can still carry negative balances or duplicate IDs. Validate schemas, unique constraints, and invariants **separately from byte integrity**.

## 31. Performance: Measure Access Patterns Instead of Repeating Slogans

Execution paths differ:

~~~text
File write: serialize -> OS file cache -> storage
File read: read -> parse -> search in app code

SQLite: SQL/API -> query engine/cache/index -> file storage

DB server: client -> network -> query engine/cache/index -> storage
~~~

### 31.1. Essential Measurements

| Metric | Meaning |
| --- | --- |
| Full snapshot read time | Fits configs or batch jobs |
| p50/p95/p99 latency | Latency distribution including tail behavior |
| Writes/sec with 1 vs. many writers | Contention behavior |
| `fsync`/commit duration | Cost of durability |
| Index/storage size | Footprint and write amplification |
| Parse/serialize CPU | Application overhead |
| Peak memory | Risk of full-file loads and concurrency |
| Startup/replay duration | Recovery time on launch |
| Backup/restore duration | Feasibility of meeting RTO |
| Transaction retries/conflicts | Cost of concurrency |

### 31.2. Fair Benchmarks

1. Use **identical data** and business operations.
2. Specify warm vs. cold page cache.
3. Compare **equal durability contracts**: never pit non-fsynced file writes against synced DB commits.
4. Match realistic read/write ratios and writer counts.
5. Test across multiple dataset sizes and multiple runs.
6. Measure p95/p99 beyond averages.
7. Record runtime/OS/filesystem/hardware versions.

### 31.3. Small Datasets Can Still Need a DB

An app with just 1,000 seats yet **hundreds of concurrent booking requests** needs transactions more than a 50 GB sequentially read file does. **Byte count is never the sole criterion.**

## 32. Development and Operational Cost

Total cost roughly splits into:

\[
\begin{aligned}
\text{Total cost} \approx\;&
\text{development}+\text{infrastructure}\\
&+\text{operations}+\text{recovery/risk}+\text{migration}.
\end{aligned}
\]

This is a qualitative breakdown, not an exact financial formula.

### 32.1. Files Start Simple Yet Can Grow Expensive Later

For configs, files take minimal code and ops. Once you manually implement **indexes, multi-writer locks, WAL/recovery, schema migrations, backups, and replication**, total cost often exceeds adopting a DBMS.

### 32.2. DB Servers Carry Ongoing Operational Overhead

Running a DB server requires monitoring, backup/restore drills, upgrades, migrations, connection/CPU/RAM/storage limits, index tuning, security, and incident response.

For small, offline, single-writer apps, **SQLite** or files dramatically reduce that burden.

### 32.3. Managed Services Still Need Sound Design

Managed DBs ease infrastructure chores yet **do not enforce business invariants, query logic, authorization, retention, or idempotency** automatically. SLAs and restore workflows still require verification.

## 33. Case Study 1: Local Config and Notes

A CLI tool has a few settings:

~~~json
{
  "theme": "dark",
  "output_directory": "./results",
  "max_parallel_jobs": 4
}
~~~

Characteristics: one writer, tiny data, read whole file on startup, no JOINs or complex queries.

**Justified choice:** JSON/TOML/YAML file supported by the app, paired with validation and atomic replace/backups as needed.

### 33.1. When to Move to SQLite?

Once the app tracks **thousands of notes, filters by tags/dates, updates subsets, or serves multiple windows/processes**, SQLite brings schemas, indexes, and transactions without deploying a DB server.

### 33.2. Configuration Is Not User Data

If users create millions of notes, do not cram them into one config file merely because the app started with JSON. **Separate configuration from business data** so each gets matching lifecycles and backups.

## 34. Case Study 2: Single-Device Offline Learning App

A desktop app stores:

~~~text
courses
lessons
progress(user_id, lesson_id, score, completed_at)
bookmarks
~~~

Characteristics:

- Needs offline support; no DB server desired.
- Multiple tables and relationships.
- Queries by course, date, and completion status.
- Completing a lesson must update progress and badges consistently.

**Justified choice:** SQLite with appropriate schemas, indexes, transactions, and backup APIs.

### 34.1. Multi-Device Sync Adds Complexity

Syncing across laptops/phones introduces concurrent offline edits, skewed clocks, write conflicts, and retried requests.

SQLite **does not automatically merge multiple DB files over a network** just by copying them. Sync protocols, versioning/conflict resolution, and authoritative state or distributed models are needed.

### 34.2. Backing Up Live SQLite

Never simply copy an open DB file ignoring journal/WAL mode. Use the SQLite backup API or supported snapshot workflows, then **test restores**.

## 35. Case Study 3: Class Enrollment Across Multiple API Servers

A service runs:

- 5 API instances.
- Many students racing for the final seat.
- Queries for students by course and date.
- Rules forbidding duplicate enrollment and overbooking.
- Backups, auditing, and role-based permissions.

**Justified choice:** a DBMS server with suitable transactions, constraints, and concurrency control; optionally paired with caches/object storage elsewhere.

### 35.1. Invariants Before Technology

\[
0\le\text{available},\qquad
\text{available}+\text{confirmed}=\text{initial capacity}.
\]

This model assumes no added seats, cancellations, or transfers. If the domain includes those events, **extend the invariant** across all states.

### 35.2. Transaction Workflow

1. Receive request and **idempotency key**.
2. Return stored prior result if it is a retry.
3. **Conditionally** decrement available seats if any remain.
4. Insert enrollment and check unique constraints.
5. Commit together and return the outcome.

On pre-commit failure, roll back. If a client times out after commit, retries receive the stored outcome instead of consuming another seat.

### 35.3. Why Is a Shared File Unattractive Here?

Managing a shared file across five servers demands distributed locking, crash recovery, consistent snapshots, and conflict handling—effectively **re-implementing major pieces of a DBMS** without strong reason.

## 36. Case Study 4: Submissions, Images, and Videos

A learning platform accepts 200 KB avatars, 5 MB PDF submissions, and multi-GB lecture videos. Metadata tracks users, courses, timestamps, view permissions, and checksums.

**Justified choice:** store metadata/relationships in a DB; store binary payloads in object storage or suitable file storage depending on scale and deployment.

### 36.1. Stateful Uploads

~~~text
PENDING -> UPLOADING -> VERIFIED -> PUBLISHED
                |
                +----> FAILED / EXPIRED
~~~

Incomplete or checksum-failing uploads **must never be published** as valid files. Metadata and object bytes need reconciliation when steps fail.

### 36.2. Securing File Downloads

Never rely on hard-to-guess object names as the sole security control. Enforce ACLs, time-limited signed URLs/tokens, authentication, or controlled download endpoints.

## 37. Case Study 5: Logs and Analytical Data

An app emits millions of append-mostly events daily; reports scan by date and event type.

Choices depend on goals:

- JSON Lines/CSV for simple import/export.
- Parquet/columnar files for batch analytics.
- Message queues/log ingestion plus time-series/analytics engines where fitting.
- Relational DB if query shapes and write load fit comfortably.

### 37.1. Metrics Differ from Booking Systems

Analytics cares about:

- Ingest bytes/sec.
- Monthly storage/query cost.
- Multi-day scan duration.
- Data freshness and retention.
- Partitioning, compression, and file sizing.

Dashboards rarely require every event to appear instantaneously if contracts permit slight lag. Yet for **critical audit logs**, integrity and tamper-resistance requirements become much stricter.

### 37.2. Do Not Choke the Transactional DB with Telemetry

Writing every operational event into the main transactional DB without accounting for write amplification, indexes, and retention slows user transactions. Measure load and evaluate a **separate telemetry storage pipeline**.

## 38. Storage Selection Decision Tree

~~~mermaid
flowchart TD
    A["Need data to survive restarts"] --> B{"Mostly storing large files/blobs?"}
    B -- "Yes" --> O["File/object storage + metadata when needed"]
    B -- "No" --> C{"Small, single writer, read whole snapshot?"}
    C -- "Yes" --> F["Files with validation, atomic replace, backups"]
    C -- "No" --> D{"Local offline and needs queries/transactions?"}
    D -- "Yes" --> S["SQLite / embedded DB"]
    D -- "No" --> E{"Multiple clients/servers, shared transactions?"}
    E -- "Yes" --> R["Suitable DBMS server"]
    E -- "No or append analytics" --> L["Consider event files, columnar, key-value, or specialized systems"]
~~~

This is a **decision aid**, not a rigid algorithm. Every branch still depends on security, latency, failure modes, RPO/RTO, cost, operational capability, and future needs.

### 38.1. Torn Between Files and SQLite

SQLite is a **practical middle step** when you want indexes/SQL/transactions without running a DB server. For a few KB of single-writer config, files stay simpler.

### 38.2. Torn Between SQLite and a DB Server

Ask **who writes concurrently and from where**. A local app often suits SQLite; networked multi-instance APIs typically call for a DB server or shared transactional data store.

### 38.3. Torn Between a DB and Object Storage

For large immutable files, heavy downloads, and CDN delivery, object storage shines while metadata, permissions, and relationships live cleanly in a DB. **Hybrid architectures** are usually cleaner than forcing one store to fit every pattern.

## 39. Weighted Selection Matrix

Criteria often conflict on real projects. Assigning **weights to priorities and scoring under documented assumptions** clarifies team trade-offs. Scores **are not objective truth**; they capture priorities when the decision was made.

Suppose you build a **single-machine offline learning app** with multiple progress tables and transactional needs, without multi-machine writers. Score from 1 (poor fit) to 5 (strong fit):

| Criterion | Weight | Self-managed JSON files | SQLite | Dedicated DB server |
| --- | ---: | ---: | ---: | ---: |
| Ease of initial deployment | 4 | 5 | 4 | 2 |
| Structured queries | 3 | 2 | 5 | 5 |
| Standalone offline execution | 5 | 5 | 5 | 2 |
| Low operational overhead | 3 | 5 | 4 | 1 |
| Multi-record transactions | 4 | 2 | 5 | 5 |

Weighted sum:

\[
\text{score}(X)=\sum_i w_i s_{i,X}.
\]

Computed for the example:

\[
\begin{aligned}
\text{File}&=4\cdot5+3\cdot2+5\cdot5+3\cdot5+4\cdot2=74,\\
\text{SQLite}&=4\cdot4+3\cdot5+5\cdot5+3\cdot4+4\cdot5=88,\\
\text{DB server}&=4\cdot2+3\cdot5+5\cdot2+3\cdot1+4\cdot5=56.
\end{aligned}
\]

Under these **subjective ratings and assumptions**, SQLite scores favorably. That does not mean SQLite wins for every application.

### 39.1. What Happens When Requirements Change?

A year later with **20 API servers** and shared concurrent writers, "offline standalone" drops in weight while "networked concurrent access, permissions, and HA" surge. A DB server then becomes the stronger fit.

Never cling to an old choice just because last year's scorecard fit last year's requirements.

### 39.2. Hard Constraints Before Scoring

Some requirements are **non-negotiable gates**, never tradable via weighted sums:

- Data must stay inside a specific geographic jurisdiction.
- Must run completely offline.
- Multiple hosts must execute shared transactions concurrently.
- Strict embedded hardware limits.
- Must recover within a committed RTO or RPO.
- Must use technologies approved/supported by the organization.

Any option **failing a hard constraint** must be eliminated before scoring soft preferences.

### 39.3. Recording Decisions in Architecture Docs

An *architecture decision record* might read:

~~~text
Context:
    Desktop app, 1 user, offline, 20,000 notes.

Decision:
    SQLite for notes; JSON file solely for config.

Reason:
    Needs tag/date queries and transactions without managing a DB server.

Tradeoffs:
    Requires schema migrations and proper SQLite backup API usage.

Revisit when:
    Multiple devices edit concurrently, server sync is added, or write rate shifts sharply.
~~~

The goal is not bureaucracy—it is preserving the **rationale and triggers for revisiting the choice**.

## 40. From Files to DB: Staged Migration and Testing

Suppose the current app stores:

~~~text
data/
  SV001.json
  SV002.json
  SV003.json
~~~

Each file stores scores and progress; the next version migrates to SQLite or a DB server.

### 40.1. Phase 1 — Inventory and Source-of-Truth Definition

1. Count files, sizes, encodings, and format/schema versions.
2. Spot missing fields, duplicate IDs, out-of-range values, or corrupt files.
3. Define the current **source of truth**: files or another service?
4. Specify exactly which records must exist post-migration.
5. Take backups/snapshots or recovery points beforehand.

Without knowing how many valid records exist, never declare migration complete merely because an import script exited without errors.

### 40.2. Phase 2 — Schema Design and DB Invariants

Example:

~~~sql
CREATE TABLE progress (
    student_id TEXT NOT NULL,
    lesson_id TEXT NOT NULL,
    score INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100),
    completed INTEGER NOT NULL CHECK (completed IN (0, 1)),
    PRIMARY KEY (student_id, lesson_id)
);
~~~

Business rules:

- No duplicate progress records for the same student/lesson pair.
- Score between 0 and 100.
- Completed restricted to 0 or 1 under this demo schema.
- Validate every input record before importing.

### 40.3. Phase 3 — Checkpointed Imports

A migration runner can:

- Iterate files in deterministic order.
- Parse and validate each file.
- Map old fields to new fields.
- Insert **batches** inside transactions.
- Persist checkpoints **after** each batch commits, never before.
- Log malformed files for separate resolution.
- Guarantee **idempotent re-runs** via keys and appropriate upsert policies.

Never treat an in-RAM checkpoint as proof a batch committed durably; commit and checkpoint ordering must align.

### 40.4. Phase 4 — Reconciliation

| Check item | Verification |
| --- | --- |
| Record count | Valid source files vs. newly inserted rows |
| Keys | No missing/duplicate `student_id` and `lesson_id` |
| Values | Scores, completion flags, timestamps converted accurately |
| Relationships | Valid foreign keys/references |
| Constraints | CHECK/UNIQUE and business invariants |
| Permissions | Only authorized users read/modify |
| Backups | Imported DB restores cleanly |
| Performance | Queries/transactions meet targets under test load |

Reconcile against **real dataset metrics**, never just eyeballing the first few rows.

### 40.5. Phase 5 — Cutover

Options include:

- **Maintenance window:** pause file writes, sync remaining deltas, verify, switch app to DB.
- **Single write target:** app writes only to DB; legacy files become read-only exports.
- **Gradual user-partitioned cutover:** track explicitly which users migrated so no record has two active sources of truth.

Running **long-term parallel dual-writes** between files and DB is risky without recovery/reconciliation tooling. Handle partial failures explicitly whenever one side succeeds and the other fails.

### 40.6. Phase 6 — Rollback and Decommissioning Legacy Files

Define rollback rules **before cutover**:

- Can old code read newly migrated data?
- Once the DB takes fresh writes, does rolling back to old files lose data?
- Do you export back or only roll back app code while keeping the DB as source of truth?
- When is it safe to delete legacy files?

Never delete legacy data merely because the new system passed one smoke test. Follow retention, backups, and sign-off criteria.

### 40.7. Testing Critical Failures and Interleavings

Test in an **isolated test environment**:

1. Crash between writing temp snapshot and replace.
2. Crash after replace before platform metadata sync.
3. Two writers modifying the same file concurrently.
4. One writer alongside a reader observing snapshots.
5. Malformed input files, missing fields, or duplicate IDs.
6. DB transaction failing after UPDATE before INSERT.
7. Two transactions racing for the last seat.
8. Client retrying after server commit when the response was lost.
9. Backing up an active DB and restoring into another environment.
10. Disk full, permission denied, and storage unavailability.
11. New schema encountered by older app binaries.
12. Batch importer crashing midway after committing partial batches.

### 40.8. One Crash Test Does Not Prove Universal Crash Correctness

Killing a process once does not exercise every filesystem flush/commit ordering. Pair **protocol reasoning**, OS/DBMS documentation, targeted fault-injection tests, and restore drills. A "PASS" in a toy simulation **is not a durability certificate**.

## 41. Practice Exercises

### Exercise 1 — Memory vs. Persistent Data

A program holds a student list in RAM and exits. Reopening the app shows an empty list. Why? Name two persistent storage options and one failure mode each does not protect against automatically.

### Exercise 2 — What Does Successful `write()` Mean?

A process writes JSON via Python's `file.write()` right before sudden power loss. Can you guarantee the data sits safely on disk? Distinguish Python buffers, OS page cache, and device synchronization.

### Exercise 3 — Atomicity vs. Durability

A file is replaced via `os.replace` cleanly. Why are **atomic replacement** and **power-loss durability** separate requirements? What extra step might the filesystem need?

### Exercise 4 — Mid-Write Crash

`settings.json` starts valid; the app opens `"w"` and writes half the new payload before crashing. What state can the file end up in? Propose a lower-risk snapshot-writing protocol.

### Exercise 5 — Two Writers

A and B both read snapshot version 1, compute distinct updates, and sequentially call `os.replace`. Can a **lost update** occur even though each replace is atomic? Why?

### Exercise 6 — JSON vs. JSON Lines

An app records 100,000 new events daily. Compare:

- Rewriting one huge JSON array after every event.
- Appending one line per event in JSON Lines.

List append benefits alongside risks of partial lines, replay, duplicate events, and multiple writers.

### Exercise 7 — Schema Versions

File v1 uses `full_name`; v2 uses `given_name` and `family_name`. Why isn't schema evolution just renaming a field? Outline a migration strategy.

### Exercise 8 — CSV

A field contains commas, double quotes, and newlines. Why avoid building CSV by joining fields with commas? What rules must be enforced?

### Exercise 9 — Lookup Complexity

An app stores 1 million records in a JSON array and scans from the start. What is the lookup complexity in record count? How do indexes change lookup, and why do indexes add write cost?

### Exercise 10 — Is SQLite "Just a File"?

Contrast:

1. Writing JSON with `open(..., "w")`.
2. Running `sqlite3.execute("UPDATE ...")` through SQLite.
3. Manually editing raw bytes inside a SQLite file.

Why is the third option dangerous?

### Exercise 11 — Primary Keys and `UNIQUE`

A student can retry a lesson many times, yet every `attempt_id` must be unique. Choose an appropriate primary key, describe columns, and propose one useful constraint.

### Exercise 12 — JOIN

Given tables `students`, `courses`, and `enrollments`, write SQL fetching each student's name and enrolled course titles. With three CSV files instead, what data-structure steps must application code perform manually?

### Exercise 13 — Booking Transaction

One seat remains; two requests arrive concurrently. Trace an interleaving where **separate `SELECT` then `UPDATE`** falsely confirms both. Propose a conditional `UPDATE` and transaction preventing overbooking.

### Exercise 14 — Rollback

Inside a transaction, `UPDATE` decrements seats cleanly, then `INSERT reservations` violates `UNIQUE`. What should happen to `available`? Why must partial transactions never commit?

### Exercise 15 — Retry After Timeout

The server committed an enrollment, then the client lost the response. The client retries with the same request ID. Describe how to return the prior outcome without taking another seat, and name the required constraint.

### Exercise 16 — SQLite `BEGIN IMMEDIATE`

In the lesson's example, why did the transaction issue `BEGIN IMMEDIATE` before `SELECT`ing `request_id`? How does that coordinate competing SQLite writers? Why shouldn't read-only queries use it by default?

### Exercise 17 — Consistent Snapshot Reads

`snapshot()` runs two separate `SELECT`s: one reads seats left, one runs `COUNT` on reservations. If another writer commits between them, can the pair diverge? Propose a consistent read transaction or unified query.

### Exercise 18 — ACID

Explain all four ACID letters through a **course enrollment example**. Why can an ACID DB still store duplicate enrollments if the application omitted declaring the invariant?

### Exercise 19 — WAL

A DB crashes mid-commit. What role does the WAL play during recovery conceptually? Why must you never manually delete an active WAL file?

### Exercise 20 — Backing Up SQLite

A SQLite DB runs in WAL mode with active writers. Why is casually copying only the `.db` file not guaranteed consistent? Propose a supported backup method and restore test.

### Exercise 21 — RPO/RTO

A service sets RPO = 5 minutes and RTO = 30 minutes. What do those numbers mean? With backups every 24 hours taking 4 hours to restore, do you meet both targets?

### Exercise 22 — Object Storage

An app stores 100,000 lecture videos and viewing-permission metadata. Why pair object storage for bytes with a DB for metadata? How can those two stores fall out of sync?

### Exercise 23 — Incomplete Uploads

The app inserted DB metadata, then the object upload dropped at 70%. How do you avoid displaying the file as ready? Design `PENDING/UPLOADING/VERIFIED/PUBLISHED` states and cleanup.

### Exercise 24 — Analytical Queries

A system appends millions of events and runs column-wide scans. When does JSON Lines fit, and when do Parquet/columnar files or an analytics DB make more sense?

### Exercise 25 — Huge File, Rare Writers

A 40 GB Parquet file is generated daily and queried read-only afterward. Must it be migrated into PostgreSQL? Analyze the access pattern and query engines.

### Exercise 26 — Tiny Dataset, High Write Concurrency

A table has only 100 seats yet 10,000 concurrent buyers. Why doesn't low byte size make a self-managed JSON file simple? Name at least three concurrency/recovery requirements.

### Exercise 27 — Unfair Optimization Benchmark

Someone benchmarks non-fsynced JSON writes against high-durability DB commits and claims JSON is "100x faster." Point out the flawed comparison and design a fairer benchmark.

### Exercise 28 — SQL Injection

Explain why concatenating `user_id` into SQL strings is hazardous and how parameterized queries help. Which security checks remain necessary afterward?

### Exercise 29 — File Permissions

A config file holding an API secret sits in a world-readable folder. Does converting JSON to YAML reduce risk? Which permission layers must be audited?

### Exercise 30 — Dual Writes

An app writes to the DB cleanly then fails writing a JSON export. If both are treated as sources of truth, what breaks? Propose a single source of truth, outbox/retries, or reconciliation.

### Exercise 31 — Migrating 1,000 Files

Design a workflow migrating 1,000 JSON files to a DB covering validation, unique IDs, batched transactions, checkpoints, idempotency, reconciliation, and rollback. If the job crashes after committing a batch before saving its checkpoint, how do you handle it?

### Exercise 32 — Weighted Matrix

Adjust the weights from section 39 for a service with **20 API servers**, multi-writer transactions, and zero offline requirement. Explain why a DB server wins and which hard constraints come before scoring.

### Exercise 33 — Hybrid Architecture

Architect a learning app covering configs, learning progress, videos, login history, and analytics. Choose storage for each, identify sources of truth, and explain backup strategies.

### Exercise 34 — Crashes vs. Bad Data

Two engineers take clean backups of a DB already holding two confirmations for a single seat. Is that backup "correct"? Distinguish **durable byte recovery** from **business-invariant correctness**.

### Exercise 35 — Evolving Storage as Needs Grow

A desktop app begins with JSON, later adding search, multi-device sync, and shared notes. Outline **two architectural stages** moving through SQLite then a DB server, listing triggers to revisit each choice.

### Exercise 36 — Fault Practice

In a sandboxed environment, build a JSON snapshot writer using temp file + replace. Simulate serialization failures, disk full, permission errors, dual writers, and crashes. Document which behaviors are **guaranteed by APIs** versus merely observed in one run.

### Exercise 37 — Verifiable Backup Design

Given RPO = 1 hour and RTO = 15 minutes, design backup/restore mechanisms, periodic drill steps, timing measurements, and recovery from accidental valid deletions.

### Exercise 38 — Final Judgment Call

You have a two-person team, tiny ops budget, and one month to ship an MVP. Initial load has a single writer and simple queries; in a year, multiple organizations may join. Pick an initial storage solution and state explicit migration triggers instead of claiming "we'll definitely scale huge" prematurely without evidence.

## 42. Decision and Design Review Checklist

1. **What is the data unit?** Record, snapshot, event, or blob?
2. **Which failures must data survive?** Process crash, OS crash, power loss, host failure?
3. **Are business invariants written down?** Do not merely check parseability.
4. **Who writes?** Single thread/process, multiple processes, or multiple servers?
5. **What is the read pattern?** Full load, key lookup, filter/aggregate/join, full-text?
6. **What is the write pattern?** Append, snapshot replace, multi-field/multi-row edits?
7. **Are file formats and schema versions explicit?** Encoding, nulls, timestamps, decimals, migrations?
8. **If writing files, are truncations/partial writes prevented?** Is atomic replace needed?
9. **Did you separate atomic rename from durability?** Check platform fsync semantics.
10. **With multiple writers, are lost updates prevented?** Proper locks/versions/CAS/transactions?
11. **If using JSONL, are partial lines and replay handled?**
12. **If using SQLite, do you access via DB APIs and supported backups?**
13. **If using a DB, are primary keys, UNIQUE, FK, and CHECK defined?**
14. **Are isolation levels/transactions suited to invariants?**
15. **Have mid-transaction failures/rollbacks been tested?**
16. **Are client retries and idempotency handled?**
17. **Across multiple stores, where is the source of truth?** Is reconciliation implemented?
18. **Are caches or search indexes used?** Is the staleness contract clear?
19. **Is offline usage required?** Does a DB server fit deployment constraints?
20. **Should large files separate metadata from object bytes?**
21. **Are per-user access controls needed?** File ACLs, DB roles, application authorization?
22. **Do sensitive records need encryption and retention rules?**
23. **Are RPO/RTO quantified?** Have restores been timed in drills?
24. **Do backups take consistent snapshots?** Never arbitrarily copy active DB files.
25. **Are accidental deletes and ransomware mitigated?** Isolated replicas/backups and tight permissions?
26. **Have p95/p99 latency, throughput, CPU, RAM, I/O, and storage been measured?**
27. **Do benchmarks match workloads, durability modes, and configurations?**
28. **Does operational overhead fit team capacity?**
29. **Are replication and failover needed?** Have failover drills run, not just config edits?
30. **Are schema migrations, backfills, and rollback plans ready?**
31. **Do decisions specify revisit triggers?** Avoid picking technology "forever."
32. **Are toy simulation observations distinguished from production guarantees?**

## Remember

- **Persistent data** must outlive a program's run under a **defined failure scope**. A successful `write()` alone never proves resistance to power loss or disk failure.
- **Files and DBMSs are not strict opposites:** DBMSs also build on files, adding **managed structure, transactions, indexes, queries, concurrency control, and recovery**.
- **JSON/CSV/JSONL** fit configs, exports, snapshots, or conditional appends; app-managed files leave **framing, schemas, partial writes, versioning, and multi-writer sync** to you.
- **Writing temp files then replacing** reduces half-written snapshot visibility, yet **atomic replacement differs from durability** and **never stops lost updates** from two concurrent writers.
- **Append-only logs** aid sequential event recording yet require **replay, partial-record recovery, snapshots, compaction, and idempotency** to act as a source of truth.
- **SQLite** is an embedded file-backed DBMS great for **offline SQL/indexes/transactions** without a server. Never edit DB bytes directly or back up live DBs ignoring journals/WAL.
- **DB servers** fit multiple processes/machines sharing transactions, while demanding proper operations, security, backups, pooling, and query tuning.
- **ACID and constraints** enforce what you specify; DBs never guess undeclared business invariants or automatically make requests idempotent.
- **Object storage and DBs complement each other:** large blobs in object stores, metadata/relations in DBs. Spanning both requires **consistency and recovery protocols**.
- **Backups matter only when restorable** within verified RPO/RTO. Replication, WAL, and backups are **distinct tools**.
- Storage decisions must weigh **access patterns, writer count, failure requirements, schemas, security, queries, scalability, and total cost**—never raw megabytes or a single microbenchmark alone.

**Self-check question:** A learning platform begins with a few JSON files, then grows to 5 API servers, 30,000 users, massive lecture videos, strict no-duplicate-enrollment rules, and tight post-outage recovery SLAs. Which storage options (**files, SQLite, DB server, object storage**) would you pick for each data kind? Write down the core invariants, transaction boundaries, backup/restore policies, RPO/RTO targets, duplicate-retry defenses, and the assumptions that could overturn your choices later.
