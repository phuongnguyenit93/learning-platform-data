# Transient Data, Persistent Data, and Lifecycles Beyond the Process

> **Chapter:** Persistent Data  
> **Orientation:** Distinguish data that exists only while a program is running from data that must still be preserved, retrieved, and used correctly after a process exits, a machine restarts, or a service deploys a new version. This lesson connects memory, operating systems, files, databases, networks, and program correctness.

A library management application has a variable `borrowed_books = []`. When a user borrows a book, the program appends a receipt to the list. Everything works until the server restarts: the list is empty again. If the application tells the user that the loan receipt has been recorded while storing it only in the process's memory, it has failed to keep its business promise.

The issue is not simply "RAM versus disk." A program may call `write()` when the data is only in the operating system's buffer; a database may have acknowledged a transaction before its backup replica has updated; a file may still sit on disk without anyone knowing its path or format to read it; a backup may exist without ever having been tested for recovery.

**Persistent data** is data that a system **maintains across defined lifecycle boundaries**, such as process termination or service restarts, based on an appropriate contract for storage, write completion, recovery, and protection. No storage mechanism automatically guarantees that data will exist forever across every possible failure.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **transient data**, **process state**, and **data requiring persistence** according to business requirements.
2. Explain the differences between **variable scope**, **object reachability**, **process lifetime**, and **record retention period**.
3. Trace data across the layers **application memory → runtime/OS buffer → filesystem/DB → storage device**.
4. Distinguish **writing to a file**, **flushing buffers**, and the steps required to synchronize data down to the storage layer according to a contract.
5. Understand that **closing a file**, **atomic file renaming**, and **committing a transaction** provide different guarantees.
6. Identify risks during process crashes, power loss, disk failure, data corruption, or lost DB connections.
7. Choose among **in-memory variables, caches, files, SQLite, DBMSs, object storage, or distributed systems** based on requirements.
8. Explain **transaction, atomicity, consistency, isolation, durability**, logs, checkpoints, and recovery at an introductory level.
9. Distinguish **persistent data** from **always-available data** and **backed-up, recoverable data**.
10. Design identifiers, schemas, versioning, access permissions, and data retention lifecycles beyond a single program run.
11. Analyze containers, volumes, temporary files, crash recovery, backups, and connection loss during commit.
12. Write simple Python examples, test restarts/crashes against a contract, and identify the remaining limits to handle in production environments.

## 2. Three Types of Lifecycles: Variables, Processes, and Business Data

Consider:

```python
def borrow_book(book_id: str) -> dict[str, str]:
    receipt = {"book_id": book_id, "status": "BORROWED"}
    return receipt


borrowed = borrow_book("BK-127")
assert borrowed["status"] == "BORROWED"
```

There are at least three questions here:

- How long does the local name `receipt` exist within **function scope**?
- How long does the dict object remain referenced and alive in **process memory**?
- Until when must the loan receipt with ID `BK-127` remain **recorded by the system**?

These are not three identical answers. After the function returns, the name `receipt` goes out of scope, yet the dict is still referenced by the variable `borrowed`. When the Python process terminates, memory state owned by the process is normally no longer directly reusable by the next run. However, business requirements may dictate that the loan receipt must continue to exist for many months.

### 2.1. Four Different Timelines

```text
Local name scope:
     |--- function call ---|

Object lifetime in process:
     |--------- still reachable ---------|

Process runtime:
|------------------ process A ------------------| terminates

Loan receipt retention period:
|-------- created --------|---- process B ----|----- storage / lookup ----->
```

A **persistent** design must have a way to transfer and maintain information across the **process A → process B boundary**; it cannot merely hold pointers or global variables inside A.

### 2.2. Transient Data Is Not "Unimportant" Data

*Temporary/transient/ephemeral data* may include:

- Intermediate computation variables.
- A buffer receiving an HTTP request.
- Unconfirmed sorting results.
- A cache that can be regenerated from an authoritative source.
- A temporary processing session for a single run.

A buffer may contain tokens or sensitive data even if it exists only for a brief moment. **Transient does not mean free from security protection or correctness requirements**.

### 2.3. Not Everything "Written to Disk" Needs to Be Kept Forever

Temporary files may be stored on a physical device while being deleted by a periodic cleanup policy; memory may be mapped to a file; a cache may be stored on an SSD yet still be allowed to be cleared and rebuilt.

Distinguish:

- **Medium:** RAM, SSD, HDD, flash memory, object storage services...
- **Persistence contract:** must it survive a restart? a crash? a power loss? for how long?
- **Ownership and deletion point:** who decides when the data is no longer needed?

## 3. Transient Data vs. Persistent Data: Comparison Table

| Attribute | Transient state in a process | Persistent data under a contract |
| --- | --- | --- |
| Examples | Local variables, objects on the heap, temporary buffers. | Report files, DB records, stored objects. |
| Goal | Support current execution. | Reuse across defined lifecycle boundaries. |
| Retrieval after restart | Not automatic. | Requires an identifier, path/key/query. |
| Managing entity | Runtime/process. | Application, filesystem, DB, or storage service. |
| When process dies | Private RAM state is usually lost from direct reuse. | Data saved under the contract can be reopened. |
| When machine loses power | Volatile memory loses state. | Depends on sync protocol and hardware/storage layer. |
| When code changes version | Old variables are not automatically converted. | May require migrations/schema compatibility. |
| Business deletion | Usually when references/work end. | Has retention policies, delete rules, and backups. |
| Primary risks | Losing state on stop, races, exhausting RAM. | Missing/corrupted data, partial writes, lost backups, schema errors, unauthorized access. |

A well-designed system usually needs **both**: keeping transient state for fast computation while maintaining a persistent data source for information that must survive long term.

### 3.1. A Cache Is Not Defaultly the Source of Truth

Suppose a cache holds book titles and stock read from a DB. When the cache is cleared or the process restarts, the system can re-read the DB to rebuild the cache.

In that design:

\[
\text{The DB is the source of truth} \quad \text{and} \quad \text{the cache is a rebuildable copy}.
\]

But if the application receives a new loan receipt and **only** updates the cache without the data entering the authoritative source, one cannot say the loan receipt was recorded persistently under the contract.

### 3.2. "Persistence" Is a Property of a Specific Promise

For example:

> After the API returns "borrowed successfully," a service restart must not lose the confirmed loan receipt.

This is a **testable requirement**. It differs from unrealistic broad promises like "nothing can ever make the data disappear."

A stronger requirement might specify the number of replicas, storage locations, how power loss is handled, and disaster recovery targets. The system must choose mechanisms that meet the **committed level of guarantee**.

## 4. RAM, Heap, Stack, and Process Boundaries

A program uses multiple types of memory within the process's virtual address space:

- **Stack:** typically holds function call frames and execution-convention data; details are decided by the runtime/ABI.
- **Heap:** typically holds objects or dynamically allocated regions.
- **Other mapped regions:** program code, libraries, global data segments, memory mappings, and OS-managed shared regions.

These regions serve execution; **being a global variable does not make it automatically persistent across restarts**.

### 4.1. Example of a Global Variable Living Only in the Process

```python
BORROWED: list[str] = []


def borrow(book_id: str) -> None:
    BORROWED.append(book_id)


borrow("BK-127")
assert BORROWED == ["BK-127"]
```

In a new Python run, module initialization can create a fresh, empty `BORROWED` list. There is no mechanism that automatically retrieves the list from the previous run's memory.

### 4.2. Garbage Collection Is Not Persistence

A garbage collector (if the runtime has one) manages **the reclaimability of object memory** within the scope the runtime manages. It does not automatically turn every reachable object into a record on a storage drive.

Conversely, a file saved under a proper contract can still remain after the Python object holding the file path has been reclaimed by GC.

### 4.3. A Pointer Is Not a Persistent Data Identifier

A memory address such as `0x...` only has meaning within a specific address space and execution lifecycle. When a new process starts, you must not assume an old pointer still points to the same business entity.

To find a loan receipt after a restart, use a **persistent key** such as `loan_id` and a storage system queryable by that key.

### 4.4. Shared Memory Is Not Automatically Persistent

Two processes can share a memory region through OS mechanisms, but that data does not by default survive every OS restart or power loss. Some memory-mapped file APIs help save data back; you must check whether **the mapping is private, shared, or file-backed** and follow the API's flush/sync rules.

## 5. A Single Program Run Is Only One Phase of the System

A web application can start, handle requests, process data, and stop many times:

```mermaid
flowchart LR
    A["Deploy A: process starts"] --> B["Receive loan receipt"]
    B --> C["Write to persistent data source"]
    C --> D["Process A stops"]
    D --> E["Deploy B: new process"]
    E --> F["Read receipt back by key"]
```

If information is stored only in `BORROWED` on process A's heap, step F has no independent way to recover it. If information is written to storage whose lifecycle is decoupled from A, process B has the opportunity to load and continue using it.

### 5.1. Distinguishing Three Types of "Restart"

1. **Process restart:** the old process exits and a new process launches; the OS/machine might not restart.
2. **Machine/VM restart:** the operating system reboots; volatile memory and runtime state are typically reinitialized.
3. **Recovery from device/zone failure:** one or more drives/hosts/infrastructure zones may be lost, requiring replicas/backups by design.

A file can survive (1) and (2) yet **fail to survive (3)** if it exists only on a single failed drive.

### 5.2. Finishing the Program and Closing a File Is Not Yet a Complete Contract

When a process exits normally, the runtime/OS may perform certain resource cleanup steps; however, **crashes, forced kills, power loss, and different device types** behave differently. A design must clearly define the **write-success acknowledgment point** and **which failures fall within the guarantee scope**.

### 5.3. Existing Data Must Remain Understandable and Accessible

Process B must know:

- Where is the data stored?
- What is the format/schema?
- Is the data version still compatible?
- Which identifier locates a given record?
- Which permissions allow opening/decrypting the data?
- Are any records partially written or in need of recovery?

**Byte-level existence** is a necessary condition, not a sufficient one, for **data usability after restart**.

## 6. From Objects to Bytes: Serialization and Encoding

To save data beyond a process, an application typically converts data structures into a **readable/writable representation**: text, binary formats, or schema-governed records.

```text
Object in process
       |
       | encode / serialize
       v
Byte stream or schema-governed record
       |
       | store via file/DB/object store API
       v
Data on storage
       |
       | read, decode / deserialize
       v
Object in new process
```

### 6.1. JSON Is a Representation, Not a Persistence Mechanism

```python
import json


receipt = {"loan_id": "LN-001", "book_id": "BK-127", "status": "OPEN"}
payload = json.dumps(receipt, ensure_ascii=False)
restored = json.loads(payload)

assert restored == receipt
```

This snippet only converts dict ↔ JSON string **in memory**. Not a single action to save data after the process exits has occurred.

### 6.2. Serialization Must Have a Schema and Data Rules

For example:

```json
{
  "schema_version": 1,
  "loan_id": "LN-001",
  "book_id": "BK-127",
  "borrower_id": "MB-009",
  "status": "OPEN"
}
```

Having `schema_version` helps future readers identify the structural version. The system also needs rules specifying:

- Which fields are required, and whether they can be `null`?
- Are IDs unique?
- Which timezone and format do timestamps use?
- What units do numeric values have?
- How are old records missing new fields handled?

### 6.3. Binary Formats Are Not Automatically Better Than JSON in Every Respect

Binary formats can be more compact or faster for certain workloads; JSON is human-readable and convenient across many languages. **Data durability** depends on the storage layer and write/recovery protocol, not on whether there are curly braces.

### 6.4. Do Not Arbitrarily Deserialize Untrusted Data

Some serialization formats can embed instructions that cause deserialization to **execute code or construct dangerous objects** depending on the runtime. For example, Python's `pickle` **is not suitable for data from untrusted sources**.

For data coming from clients or external systems, choose a format and parsing pipeline with schema validation, permission checks, and appropriate resource limits.

## 7. Files as a Model for Storing Data Beyond Process Lifetime

One of the simplest ways is to write content to a **file stored in a filesystem** and read it back from another process.

### 7.1. Writing and Reading Text

```python
from pathlib import Path


def save_message(path: Path, message: str) -> None:
    with path.open("w", encoding="utf-8") as stream:
        stream.write(message)


def load_message(path: Path) -> str:
    with path.open("r", encoding="utf-8") as stream:
        return stream.read()
```

The two functions above are **application examples**, not executed automatically when reading this document. If you call `save_message` to write to an appropriate filesystem, a subsequent program run can open the same path with `load_message`.

**Important conditions:** the file resides on surviving storage, the path is accessible, permissions are appropriate, and the content was not lost/corrupted due to a failure beyond the guarantee level.

### 7.2. File Open Modes Govern Replacement/Appending Behavior

In Python:

| Mode | Basic meaning | Risks to know |
| --- | --- | --- |
| `"r"` | Read an existing file. | File does not exist or lacks permission. |
| `"w"` | Open for writing, typically truncating an existing file to empty. | May **lose old content before finishing writing new content**. |
| `"a"` | Append to the end of the file under the corresponding protocol. | May produce incomplete or interleaved records with multiple writers. |
| `"x"` | Create new, failing if the file already exists. | Useful to avoid unintended overwrites; does not solve multi-file transactions. |
| `"rb"/"wb"` | Read/write binary bytes. | The programmer manages encoding and byte layout directly. |

An application that needs to **replace an entire configuration file while keeping the old version if writing fails** should not naively open the target file with `"w"` and write piece by piece.

### 7.3. The Path Name Is Also Part of the Storage Contract

```text
data/loans.json
```

If `data/` is a **relative path**, the file's location depends on the current working directory. When run from a service manager, container, or different deployment directory, the file may be created in an unintended place.

In real systems, configure explicit paths, access permissions, capacity, mount locations, and backup policies. Never let users supply arbitrary paths and concatenate them directly into the application's private data area.

### 7.4. Closing a File Is a Resource Management Step

`with` closes the file according to protocol when exiting the block normally or via exception under the corresponding rules. However, **closing on time** and **guaranteeing data survives power loss** are two different requirements.

We need to inspect the buffering layers as well.

## 8. Which Buffers Can a `write` Call Pass Through?

When a program writes data, the conceptual path may look like this:

```mermaid
flowchart TB
    A["Object / string in application"] --> B["Runtime or library buffer"]
    B --> C["Write system call / kernel"]
    C --> D["OS page cache or buffer"]
    D --> E["Filesystem / block layer"]
    E --> F["Device controller / cache"]
    F --> G["Storage medium"]
```

Depending on configuration, hardware, and APIs, other paths may exist or layers may be bypassed. This diagram illustrates **boundaries**, not a promise that every machine operates in a single rigid synchronous sequence.

### 8.1. Runtime Buffer

A `stream.write(...)` call may write into Python's buffer before sending all bytes to the kernel. Calling `flush()` on the stream attempts to push data from the **stream-layer buffer** down to the underlying layer per the API contract.

```python
def write_with_flush(path: str, content: str) -> None:
    with open(path, "w", encoding="utf-8") as stream:
        stream.write(content)
        stream.flush()
```

**`flush()` is not a general promise that bytes have been durably written to the physical medium**. They may have only been accepted by the kernel or still sit in other buffers.

### 8.2. OS Page Cache

Operating systems commonly use memory to cache file contents, improving read/write speed. A successful write call may mean the kernel accepted the bytes under the API, not yet that every byte has passed through every required cache layer to withstand power loss.

This does not mean "the OS is lying": the API has **specific semantic contracts**. It simply means the programmer must request the level of guarantee actually needed rather than guessing from the name `write`.

### 8.3. Synchronizing to Storage with `fsync`

In Python on supported platforms, you can request:

```python
import os


def write_and_request_sync(path: str, content: str) -> None:
    with open(path, "w", encoding="utf-8") as stream:
        stream.write(content)
        stream.flush()          # Push Python's buffer to the underlying layer.
        os.fsync(stream.fileno())  # Request OS synchronization per the API.
```

`os.fsync` requests synchronizing the necessary data/metadata according to the OS/filesystem contract. **This is not an absolute guarantee against every hardware fault**: it still depends on the controller, whether the device honors flush requests, the filesystem, power supply, and latent faults.

The snippet also **does not solve atomic writes**: the target file may already have been truncated by `"w"` mode before the new content is completely written.

### 8.4. File Synchronization and Directory Metadata

When creating, renaming, or moving a file, the associated **directory entry** can be an important part of durability. On certain platforms/filesystems, making a file-replacement operation crash-consistent to the proper level may require syncing **both the new file and its containing directory** per the OS protocol.

Do not assume `fsync(file)` always synchronizes every rename operation that just occurred. Conversely, how you `fsync` a directory is **neither available nor identical across all OSes and filesystems**. Consult platform documentation and test the specific recovery mechanism.

### 8.5. Durability Has a Cost

Forcing storage synchronization on every individual record can introduce latency. Databases typically use logs, batching, group commit, and buffer-management techniques to balance **throughput, latency, and guarantee level**.

Do not "optimize" by stripping away all sync steps when the business requires crash survival; equally, do not use the heaviest sync mode for a completely rebuildable cache.

## 9. Crash Consistency: A Process Can Stop at Any Step

Suppose the program needs to replace `loans.json`, which holds old content, with new content.

### 9.1. Direct Overwriting Is Risky

```text
Initial file:  [Valid JSON version A]

Step 1:       open file with "w" -> file is truncated to empty
Step 2:       write half of JSON version B
Step 3:       process crashes

Possible outcome: empty file or incomplete JSON
```

Even though the programmer intends to "save a new JSON version," physical and OS operations can execute in multiple steps. **A single application-level write is not automatically an atomic transaction**.

### 9.2. Write a Temporary File, Then Replace the Name

A common pattern:

1. Create a temporary file **in the same appropriate directory/filesystem**.
2. Write the complete new content.
3. Flush and sync the temporary file if durability is required.
4. Use a name-replacement operation like `os.replace` per the OS contract.
5. Sync directory metadata when required by the platform/filesystem and guarantee level.

```text
Before:
  loans.json  -> version A

Preparation phase:
  loans.json  -> version A
  .tmp-abc    -> completed version B

After replacement:
  loans.json  -> version B
  .tmp-abc    -> old name gone or cleaned up
```

### 9.3. Atomic Replacement and Durability Are Not Synonymous

**Atomic replacement:** readers observe the file state across the boundary of the replacement operation, avoiding certain forms of "reading a half-written new file" depending on filesystem/API conditions.

**Durability:** after the program acknowledges completion, the new data and filename can be recovered across failures within the committed guarantee scope.

Rename/replace can be atomic when conditions hold, yet **does not automatically guarantee all data/metadata have been synced to the storage medium**. Nor can you assume all remote/cloud-mounted filesystems share local filesystem semantics.

### 9.4. Python Code Illustrating the File-Replacement Pattern

```python
import json
import os
import tempfile
from pathlib import Path


def save_json_snapshot(path: Path, value: object) -> None:
    """Snapshot replacement pattern; crash durability depends on OS/filesystem."""
    path = Path(path)
    payload = json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8")
    temporary_name: str | None = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=path.parent,
            prefix=".snapshot-",
            suffix=".tmp",
            delete=False,
        ) as stream:
            temporary_name = stream.name
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())

        os.replace(temporary_name, path)
        temporary_name = None
        # For stronger crash durability guarantees, consult the documentation
        # on syncing directory metadata for the specific OS/filesystem.
    finally:
        if temporary_name is not None:
            try:
                os.unlink(temporary_name)
            except FileNotFoundError:
                pass
```

This example has **no concurrency control, input validation, backups, or file-permission protection**. If two processes write snapshots simultaneously, each can overwrite the entire snapshot with its own version. This pattern does not prevent "lost updates" with multiple writers.

Creating the `NamedTemporaryFile` in the target file's parent directory increases the likelihood that the replace operation stays on the same filesystem; atomicity still depends on the specific OS/filesystem contract.

### 9.5. Leftover Temporary Files After a Crash

If the program dies before the replace step, temporary files may remain. The application needs a **safe temporary-file cleanup** rule that does not delete files actively used by another process or snapshots that should be preserved.

A stricter design may use unique names, metadata/locks, timestamp checks, or separate per-write directories.

### 9.6. Atomic File Replacement Is Not a Multi-File Transaction

If business logic needs to update `books.json` and `loans.json` together, two separate `os.replace` calls **do not form an atomic transaction across both files**. A crash between the two calls can leave one file at the new version and the other at the old version.

For invariants spanning multiple records, structures, or files, **a transactional database** is usually more appropriate than hand-rolling multi-file coordination.

## 10. Snapshots, Append-Only Logs, and Recovery Differences

Two common storage approaches:

### 10.1. Snapshot: Storing the Current State

```json
{
  "loans": [
    {"loan_id": "LN-001", "book_id": "BK-127", "status": "OPEN"},
    {"loan_id": "LN-002", "book_id": "BK-009", "status": "RETURNED"}
  ]
}
```

Advantage: easy to open/read the near-current state. Disadvantage: when state grows large, rewriting the whole snapshot can be resource-heavy; concurrent updates and crash consistency must be designed.

### 10.2. Append-Only Log: Storing Changes

```text
{"seq":1,"event":"LOAN_CREATED","loan_id":"LN-001","book_id":"BK-127"}
{"seq":2,"event":"LOAN_CREATED","loan_id":"LN-002","book_id":"BK-009"}
{"seq":3,"event":"LOAN_RETURNED","loan_id":"LN-002"}
```

Each line is an event in the **JSON Lines** format. You can replay from the beginning to reconstruct state according to event-handling rules.

However, you must determine:

- At what boundary is a record considered **complete**?
- If a crash happens mid-write, how is a **truncated trailing line** handled?
- With two writers, how are ordering and non-interleaved records guaranteed?
- If the same event is replayed twice, does it cause duplicate side effects?
- How is a growing log checkpointed, compacted, and backed up?

### 10.3. "Append" Is Not an All-Powerful Transaction

`"a"` and `O_APPEND` have write-position update guarantees on certain OSes/filesystems, but you must not assume **an arbitrary JSON line of arbitrary size** is guaranteed to be written completely, never torn, needing no sync, and ordered across multiple processes by business sequence.

To use a log as a source of truth, design appropriate **framing, checksums, sequence numbers, recovery, locking, and a durability contract**.

### 10.4. Combining Snapshots with Logs

A system can:

1. Write changes to a log using a reliable protocol.
2. Periodically create a snapshot of the confirmed state.
3. On restart, load the snapshot and replay the log starting from an appropriate sequence number.

```text
Snapshot at seq=100
        |
        v
Replay log seq=101 ... seq=127
        |
        v
Recovered state after restart
```

These ideas relate to write-ahead logs, event sourcing, and DB recovery, yet **not every append-only text log automatically has the guarantees of a database WAL**.

## 11. Safe File Writing Requires Accounting for Permissions, Errors, and Capacity

Even a simple file operation can fail:

- Insufficient read/write permissions or a missing path.
- Storage full, quota exceeded, or inode exhaustion.
- Device detached from the system.
- I/O error during write, flush, sync, or close.
- Multiple processes writing/replacing concurrently.
- Data incompatible with the format or encoding.
- Application writing to the wrong non-persistent volume.

### 11.1. Do Not Report Success Before Knowing the Write Step Completed

For instance, an API returning "Report saved" before writing actually finishes will easily break its contract if the subsequent write fails.

The acknowledgment point must be defined **based on operations that succeeded at the required guarantee level**, not merely because data was placed into an in-RAM queue.

### 11.2. Error Codes Can Appear During Close/Flush

Some errors are detected **later than the first `write` call**. Therefore, pay attention to flush/sync/close steps and their corresponding exceptions when data reliability matters.

Never handle errors with `except Exception: pass` and still return "saved" to the user.

### 11.3. File Locking and Write Contention

Two processes modifying the same file concurrently can cause a **lost update**:

```text
Process A reads version 1
Process B reads version 1
Process A writes version 2 (adds receipt A)
Process B writes version 2 (adds receipt B, missing receipt A)
```

Writing a temporary file and replacing does not solve this case. You need a **single-writer** mechanism, OS file locks, compare-and-swap/version checks, or a DB designed for concurrent updates.

### 11.4. Data and Path Permissions

When files contain borrower information:

- Restrict the permissions of the service account.
- Do not place tokens/secrets into public files.
- Protect backup directories and temporary copies.
- Validate input paths to prevent path traversal.
- Apply an appropriate encryption policy if data is sensitive.

**Persistence increases how long data exists**, which can also extend the timeframe during which sensitive information must be protected.

## 12. Databases: Storing Structured Records and Querying Them Back

A **database** is a way of organizing and managing data under a defined data model and access protocol. A **DBMS** (database management system) can provide:

- Tables, indexes, and queries.
- Type/value/key constraints per the model.
- Transactions and coordination across multiple writers.
- Crash-recovery mechanisms per configuration.
- Tools for backups, authorization, monitoring, and administration.

This is well suited when data must be queried by multiple conditions and updated concurrently by different requests.

### 12.1. Files and Databases Are Not Two Disjoint Physical Media

A DBMS may store data in **files on a filesystem**, block devices, or object storage depending on its architecture. The major difference lies in the **abstractions and guarantees** the DB provides, not "files sit on SSD while databases sit somewhere else."

### 12.2. A Table of Loan Records

```sql
CREATE TABLE loans (
    loan_id TEXT PRIMARY KEY,
    book_id TEXT NOT NULL,
    borrower_id TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('OPEN', 'RETURNED')),
    created_at TEXT NOT NULL
);
```

This example uses SQL syntax close to SQLite. Another DBMS may support different datetime types, identity columns, or constraints.

**Benefits:** `loan_id` enables finding a receipt again after restart; `PRIMARY KEY` helps prevent duplicate IDs; `CHECK` expresses the valid set of statuses.

### 12.3. Tables Are Persistent State, While Query Results Are Transient in RAM

```text
DB: loans table with record LN-001
      |
      | SELECT ...
      v
Python: result list/dict in RAM
      |
      | process exits
      v
Old dict is gone; DB record can still be SELECTed again
```

Do not conflate an **object representing a query result** with the **authoritative record in storage**. Modifying a dict received from a DB does not automatically update the record unless the application executes a write operation acknowledged by the DB via its API.

### 12.4. A Database Does Not Automatically Fix a Broken Data Model

If a schema allows two loan receipts to exceed stock without proper transactions/constraints, the system can still record bad data even though the DB engine never crashed.

**A DB is a tool for expressing and enforcing invariants**, not a promise to infer every business rule the developer has not described.

## 13. SQLite: Example of a File Database Surviving Restarts

**SQLite** is an embedded DBMS that typically stores data in a single file along with auxiliary files depending on journal mode and operational state.

It is useful for seeing the relationship between **processes, files, connections, and transactions** without installing a separate DB server for examples.

### 13.1. Creating the DB and Writing a Record

```python
import sqlite3
from contextlib import closing
from pathlib import Path


def initialize_database(db_path: Path) -> None:
    with closing(sqlite3.connect(db_path)) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS loans (
                loan_id TEXT PRIMARY KEY,
                book_id TEXT NOT NULL,
                status TEXT NOT NULL
                    CHECK (status IN ('OPEN', 'RETURNED'))
            )
            """
        )
        connection.commit()


def create_loan(db_path: Path, loan_id: str, book_id: str) -> None:
    with closing(sqlite3.connect(db_path)) as connection:
        with connection:
            connection.execute(
                """
                INSERT INTO loans (loan_id, book_id, status)
                VALUES (?, ?, ?)
                """,
                (loan_id, book_id, "OPEN"),
            )
```

Note:

- `sqlite3.connect(db_path)` opens the DB at the location specified by `db_path`.
- `CREATE TABLE IF NOT EXISTS` prevents the example from failing on duplicate table creation on restart, but **is not a migration system** for arbitrary schema changes.
- `?` and parameter tuples use **parameter binding**, avoiding string concatenation of user data into SQL.
- `with connection:` in the `sqlite3` module manages **ending the transaction** according to its corresponding behavior when exiting the context; it **does not automatically close the connection**.
- Only the outer `closing(...)` calls `connection.close()` when leaving the block.

### 13.2. Reading in a Subsequent Run

```python
import sqlite3
from contextlib import closing
from pathlib import Path


def find_loan(db_path: Path, loan_id: str):
    with closing(sqlite3.connect(db_path)) as connection:
        row = connection.execute(
            "SELECT loan_id, book_id, status FROM loans WHERE loan_id = ?",
            (loan_id,),
        ).fetchone()
        return row
```

Suppose run A called `initialize_database(path)` and `create_loan(path,"LN-001","BK-127")` successfully with the DB on surviving storage. Run B can call `find_loan(path,"LN-001")` to retrieve the data **without needing process A to still be running**.

### 13.3. Do Not Arbitrarily Copy a DB File While Writing Is Active

Depending on journal mode and DB activity, transactional state may involve journal or WAL files in addition to the main DB file. Simply copying **an actively changing file** with a normal copy command may fail to produce a consistent snapshot.

With SQLite, use **the backup API/snapshot procedures documented by SQLite**, or a procedure ensuring no writers are active and related files are in an appropriate state.

### 13.4. A DB on an Ephemeral Volume Can Still Be Lost

If `db_path` sits in a container writable layer that gets deleted or in ephemeral storage that is not preserved, even though SQLite committed successfully, the data may **be gone on a new deployment**. Persistence must be understood **together with the location and lifecycle of the storage medium**.

### 13.5. SQLite Supports Multiple Readers Yet Still Needs a Writer Policy

SQLite uses transactions and locks to coordinate connections according to journal mode/configuration; do not assume "because it's a file DB, all writers can write simultaneously without limits." For high write-contention workloads or multiple machines accessing over a network, a server DB may be more suitable.

## 14. Transactions and ACID

A transaction is a boundary grouping operations into a logical unit under DB rules, moving the system from one valid state to another valid state.

**ACID** is a set of properties commonly used to describe transactions:

| Letter | Property | Core question |
| --- | --- | --- |
| **A – Atomicity** | Atomicity. | Is the group of operations recorded or undone as a whole at the transaction boundary? |
| **C – Consistency** | Consistency. | Are expressed invariants/constraints preserved when a valid transaction finishes? |
| **I – Isolation** | Isolation. | How do concurrent transactions see and affect one another under a given isolation level? |
| **D – Durability** | Durability. | After a transaction is acknowledged as committed, across which contractually covered faults do results survive? |

These are **related yet distinct properties**; "ACID" should not be treated as an unconditional absolute label.

### 14.1. Atomicity: Do Not Keep Half of a Business Operation

Suppose borrowing a book requires:

1. Decrementing available stock.
2. Creating a loan receipt.

If only step 1 runs and then the application crashes, the DB must not retain a state of "one copy subtracted with no receipt" under the business model being enforced.

```text
BEGIN TRANSACTION
    UPDATE stock ... WHERE available >= 1
    if no row updated: ROLLBACK
    INSERT INTO loans (...)
COMMIT
```

If INSERT fails before COMMIT, the transaction must be rolled back per rules so the stock deduction is not kept.

### 14.2. Consistency: Constraints Must Be Specified

For example:

\[
\text{available}\ge0
\]

and `loan_id` is unique. A DB can support `CHECK`, `PRIMARY KEY`, `UNIQUE`, foreign keys, and transactions to protect declared/implemented invariants.

If business logic demands "each member may borrow at most 5 books" yet the program never checks it and the schema never enforces it, the DB **cannot infer this rule automatically** merely from table names.

### 14.3. Isolation: Multiple Concurrent Writers

Two transactions both read `available=1` and want to create a receipt. Depending on the isolation mechanism and SQL operations, they can cause lost updates, write conflicts, or be serialized per engine rules.

**Transactions do not mean serializable isolation by default**. You must know the DB's isolation level, how conditional writes work, and which concurrency anomalies can occur.

### 14.4. Durability: Commit Is a Boundary of Responsibility

Once the DB returns commit success under its durability configuration, the application can rely on the corresponding guarantee **within the failure model published by the DB/OS/storage**.

Do not say "commit means data lasts forever even if every drive and infrastructure region is destroyed." Nor should you casually disable sync/log mechanisms for speed while still promising users the old safety level.

### 14.5. ACID Does Not Replace Backups and Access Control

A valid transaction can still be:

- Undone by an authorized user running a mistaken `DELETE`.
- Destroyed by malware wiping the DB files.
- Lost because a physical drive fails with no copy.
- Exposed because a DB account has overly broad privileges.

Those are **backup/recovery, authorization, monitoring, and operational** concerns that enabling transactions alone cannot solve.

## 15. SQLite Transactions with Stock and Loan Receipts

A fuller example updates two tables within **one transaction**. The syntax below matches SQLite.

### 15.1. Setting Up Two Tables

```sql
CREATE TABLE book_stock (
    book_id TEXT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE loans (
    loan_id TEXT PRIMARY KEY,
    book_id TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('OPEN', 'RETURNED'))
);
```

### 15.2. Conditional Update

```sql
UPDATE book_stock
SET available = available - 1
WHERE book_id = ? AND available >= 1;
```

If no row was updated, the loan lacks available stock or the book was not found. Never create a "successful" receipt while ignoring the update result.

### 15.3. Python Code Coordinating the Transaction

```python
import sqlite3
from contextlib import closing
from pathlib import Path


class OutOfStock(Exception):
    pass


def borrow_one(db_path: Path, loan_id: str, book_id: str) -> None:
    with closing(sqlite3.connect(db_path, isolation_level=None)) as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            cursor = conn.execute(
                """
                UPDATE book_stock
                SET available = available - 1
                WHERE book_id = ? AND available >= 1
                """,
                (book_id,),
            )
            if cursor.rowcount != 1:
                raise OutOfStock("No copies available")

            conn.execute(
                """
                INSERT INTO loans (loan_id, book_id, status)
                VALUES (?, ?, 'OPEN')
                """,
                (loan_id, book_id),
            )
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
```

Explanation of limits:

- `isolation_level=None` uses manual transaction management in the classic `sqlite3` API; the example explicitly issues `BEGIN IMMEDIATE`, `commit`, and `rollback`. Newer Python versions add autocommit controls; check version contracts when using newer APIs.
- `BEGIN IMMEDIATE` acquires writer intent under SQLite's locking model; when a competing writer is active, it may **wait up to a timeout or raise a database-locked error**. There is no guarantee every call succeeds immediately.
- If INSERT hits a duplicate `loan_id` or another error, the transaction is rolled back on the exception path in this example.
- If an error occurs **inside `BEGIN IMMEDIATE` itself** before entering `try`, no transaction has been successfully started along this path; the connection is still closed by `closing`.
- The example omits retries, migrations, error metrics, interrupt/power-loss handling, and real-world durability configuration.

**Key takeaway:** data is protected at the **shared database**, not via an in-process `Lock` in one web worker. Preserving the stock invariant still depends on properly designed transactions and schemas.

### 15.4. Testing Across a Restart

An integration test can:

1. Create a DB in a dedicated test directory.
2. Initialize a book with `available=1`.
3. Call `borrow_one` successfully.
4. Close the connection and terminate the program run.
5. Start another process, open the **same DB file**, and verify `available=0` and that the receipt exists.
6. Attempt to borrow again, verifying no additional receipt is created and stock does not go negative.

**Re-reading after restart** verifies an important persistence boundary, yet **is not enough** to prove survival under power loss, device faults, or all concurrent schedules.

## 16. Write-Ahead Log (WAL), Journals, and Recovery

Many DBs use logging or journaling techniques to recover after crashes. A central idea of **write-ahead logging** is writing the necessary recovery information in the right order **before** corresponding changes become difficult to recover in the main data area.

### 16.1. High-Level Model

```text
Transaction starts
      |
      v
Create/write log records for redo/undo or corresponding recovery mechanism
      |
      v
Sync log per DB commit/durability requirements
      |
      v
Report commit per contract
      |
      v
Data pages can be flushed to main storage at another time
```

Different engines use **redo logs, undo logs, rollback journals, WAL, MVCC**, and checkpoints in various combinations. No single algorithm applies unchanged to every DB.

### 16.2. Why Not Write Every Data Page Immediately?

A DB can batch changes to write more efficiently. If logs and write ordering are managed correctly, upon restart it can use the recorded information to **complete or undo** inconsistent states according to the DB's mechanism.

This balances performance and recovery, though it does not guarantee data outside the configured fault scope and durability settings.

### 16.3. Checkpoints

A **checkpoint** is a step that writes/records state and log positions to reduce the amount of work needed on replay or manage log size under a specific mechanism.

Never treat "deleting the WAL file to save space" as valid administration while a DB is running: auxiliary files can contain state required for active transactions/recovery.

### 16.4. SQLite WAL Is Not "Just Any Log File"

SQLite has a **WAL journal mode** with specific semantics. It can create `-wal` and `-shm` files under corresponding conditions. Moving/backing up the DB and auxiliary files must follow SQLite's API/guidelines; do not treat WAL like a text log that can be deleted arbitrarily.

### 16.5. Durability Mode Is an Operational Choice

Some DBMSs allow tuning sync timing, replication acknowledgements, or batching. Faster modes may trade off **the possibility of losing some recently confirmed transactions** in certain failure scenarios.

To protect the business, state explicitly:

> "Which crash types and which DB/OS/storage configurations has durability been tested against?"

Do not say "committed" without checking **which mode commit returns under and with what limits**.

## 17. Lost Connection During Commit: "Unknown Outcome" Differs from "Definitely Failed"

This is a critical scenario in networked programs.

### 17.1. Scenario

```text
Web server              Database server
    |                         |
    |---- BEGIN/UPDATE ------>|
    |---- COMMIT ------------>|
    |                         | DB may have committed
    |<--- connection lost ----X
    |
    | Client gets timeout
```

The web server did not receive an answer from the DB. There are at least two possibilities:

1. COMMIT was never executed or failed.
2. COMMIT succeeded, but the response/connection was lost.

**A timeout does not prove the transaction rolled back.**

### 17.2. Blind Retries Can Create Duplicate Receipts

If an HTTP handler catches a timeout and immediately generates a new receipt with a fresh ID, it may accidentally record **the same borrow intent twice**.

One strategy is using an **idempotency key** generated by the client or system for a business request and storing the outcome record within an appropriate transaction.

```text
Request idempotency_key = REQ-202
     |
     v
DB checks whether key was processed?
     |
     +-- Yes: return recorded result
     |
     +-- No: execute transaction and store key/outcome state
```

Working correctly when concurrent requests hit the same key requires a **unique constraint or synchronization at the storage source**; using a dict in a web process alone will not protect requests across restarts or multiple servers.

### 17.3. Recording Outcomes Atomically with the Transaction

A pattern:

```sql
CREATE TABLE request_results (
    request_key TEXT PRIMARY KEY,
    outcome TEXT NOT NULL,
    loan_id TEXT
);
```

If a request succeeds, the `request_key` record and outcome should be written within a **consistent boundary** alongside the business change; saving the key arbitrarily before or after can produce inconsistent state on crash.

### 17.4. Idempotency Does Not Mean Single Physical Delivery

A system may **receive and re-process the same message** multiple times while guaranteeing the **final business effect** corresponds to one request through keys, transactions, and state checks.

Do not claim "the system sends exactly one packet" or "the callback runs only once." "Exactly-once" must be defined clearly **at which layer of effect** and on top of which protocol.

## 18. Durability, Availability, and Recoverability Are Three Distinct Goals

### 18.1. Durability: Committed Data Is Preserved

A system with suitable durability can recover acknowledged transactions under the defined failure model.

**It does not mean** the application can always read it immediately at every moment.

### 18.2. Availability: Able to Serve Requests When Needed

If a DB stores data safely on intact disks while the service is down for 30 minutes, the data may **still be durable** while the service is **unavailable**.

### 18.3. Recoverability: Having a Usable Path to Restore

If thousands of records are deleted by mistake and only the current database exists, new transactions may be very durable, yet the deleted records cannot be recovered without valid backups/history.

**Backup/restore** solves part of recoverability; **replication** typically serves a different goal, though it can assist recovery.

### 18.4. Consistency Is Also Separate

A record can be stored very durably yet **violate business logic** (for example, stock of -1 if schema/logic fails to protect it). Durability does not prove consistency.

| Scenario | Durability | Availability | Consistency/recovery |
| --- | --- | --- | --- |
| DB under maintenance; data files intact. | May still hold. | Currently unavailable. | Needs restart plan. |
| Committed a wrong monetary amount. | May be durable. | May be available. | Needs business fix/audit/recovery. |
| A replica lags behind. | Depends on ack policy. | May still serve reads. | May return stale data per consistency model. |
| Backups exist without restore tests. | Copies exist. | Unknown. | Recoverability is unproven. |

### 18.5. Operational Targets Are Not a Boolean Flag `"persistent=true"`

When choosing a storage solution, set concrete targets:

- May power loss on one machine lose acknowledged transactions?
- How quickly must the service recover?
- Is losing uncommitted changes acceptable?
- Must the system survive losing one disk, one host, or one geographic region?
- Is a history log required to undo mistaken actions?

Each question leads to different **guarantees, costs, and designs**.

## 19. Choosing Where to Store Data: Memory, Files, Databases, Object Storage

No single storage type is right for all data.

| Storage target | Typical fit | Boundaries to watch |
| --- | --- | --- |
| **In-process RAM variables** | Temporary computations, request state, small caches. | Loses direct accessibility when process exits. |
| **In-memory cache server** | Lower latency, sharing cache across processes. | Must check persistence mode, TTL, eviction, and failover policies. |
| **Filesystem files** | Configs, logs, reports, small snapshots. | Concurrent updates, crash-consistent writes, backups/volumes. |
| **SQLite/file DB** | Relational data for small/medium apps, local/offline tools. | Writer contention, filesystem environment, and backup API. |
| **Server relational DB** | Multi-table transactions, queries/indexes, many clients. | Connection pooling, isolation, replication, operations. |
| **Document/key–value DB** | Access patterns matching documents/keys, scaling by design. | Consistency, transactions, schema, and failure model vary by system. |
| **Object storage** | Images, videos, large artifacts, backup files, immutable blobs. | Object APIs, versioning, lifecycle, no automatic multi-object transactions. |
| **Message queue/log broker** | Passing and temporarily buffering messages/events per policy. | Retention, acknowledgement, retries, duplicates, ordering. |
| **Block volume** | Storage drives attached to VMs/containers/services. | Mounting, snapshots, fs, durability, and attach/detach mechanics. |

### 19.1. Choose by Required Operations

- Need **keyed reads/writes and multi-record transactions**? Consider a DB with matching capabilities.
- Need to **keep images/videos and serve downloads**? Consider object storage plus metadata in a DB.
- Need to **append large ordered change logs**? Consider log storage/brokers with suitable retention and replay.
- Need **ultra-fast temporary computation**? RAM/cache may fit better without needing transactional durability.

### 19.2. Whether "Databases Are Fast" or "Files Are Fast" Depends on Workload

A JSON file can be dead simple for 10 records, yet rewriting the entire file at 10 million records becomes a bottleneck. A DB carries management overhead yet provides indexes/transactions instead of manually rewriting entire files.

Conversely, **an immutable report file** may be simpler than creating a DB table just to store a blob and export it.

### 19.3. Avoid Creating Two Unsynchronized Sources of Truth

If stock is stored in both `stock.json` and the `book_stock` DB table, the application must state clearly **which is authoritative**, which is a copy/cache, and which rule wins on conflict.

Never merely hope two sources "always match" without an appropriate transaction or sync protocol.

## 20. Containers, Process Restarts, and Persistent Volumes

A container typically has its own image-based filesystem and writable layer, plus configured external mounts.

### 20.1. Processes Inside Containers Are Still Processes

Objects on the heap of an application process inside a container are not automatically persistent. When the process stops and restarts, private RAM state from the old run does not reappear on its own.

### 20.2. Writing to the Container Filesystem Is Not Enough Across Redeploys

For example:

```text
Container A:
  /app/runtime/loans.db  <-- in container A's ephemeral writable layer

New deploy:
Container B:
  /app/runtime/loans.db  <-- old file may be missing
```

When a container is replaced, the old container's writable layer may no longer be attached to the new container. **Restarting the same container** and **recreating/deploying a new container** are two different lifecycle events.

### 20.3. Volumes Decouple Data from Container Lifecycles

```mermaid
flowchart LR
    A["Container A: application process"] --> V["Persistent volume or storage service"]
    V --> B["Container B: process after redeploy"]
```

If the application saves the DB/files at the **correct mount path**, and the new container reattaches the data volume per the deployment setup, it can read records back.

### 20.4. A Volume Does Not Mean "Never Lost"

A volume can still be deleted due to misconfiguration/permissions, suffer hardware failure, corrupt, or be lost in an infrastructure outage. Check:

- Volume deletion policy when deleting the workload.
- Storage region, replica count, and backups.
- Ability to attach/mount on another node.
- Access modes and multi-writer support.
- Snapshot/restore rules and encryption.

### 20.5. One Volume Does Not Automatically Allow Safe Multiple DB Writers

Sharing a single DB instance's data directory between two independent DB server processes **can corrupt data** if the DB does not support that access pattern. Multiple containers mounting the same volume is not equivalent to a DB cluster with leader/election/replication protocols.

**Storage sharing and DB concurrency protocols are two separate concerns.**

### 20.6. Temporary Files and Scratch Space

A container may use temporary files to unpack archives, build intermediate reports, or cache builds. Those files **are permitted to disappear after the job ends** by design.

Not every directory needs a persistent volume; classify data by contract before provisioning resources.

## 21. Object Storage: Persistent Objects Differ from Byte-Editable Files

Object storage provides a storage abstraction organized by **bucket/container and object key** within its service model.

For example:

```text
Bucket: library-reports
Key:    reports/2026/11/LN-001.pdf
Object: report content bytes
```

This is a **logical object address** in the application, not a local file path that a program can arbitrarily seek/append using POSIX file APIs.

### 21.1. Object Keys Are Persistent Data Identifiers

One process generates a report and uploads the object. A later process can use the **stored key** to locate the content under applicable policies and permissions.

But if the object key lived only in an unpersisted local variable, the file may still exist while the business logic **has no way to find it**.

### 21.2. Object Storage Has Its Own Policies

Check:

- PUT/GET/LIST and read-after-write behavior.
- Versioning or retention.
- Overwrite conditions, metadata, and checksums.
- Multipart uploads and completion points.
- Encryption and ACLs/IAM.
- Lifecycle policies automatically transitioning storage tiers or deleting by age.

Do not assume every object storage service shares the **same consistency model, retention period, or multi-object transactions**.

### 21.3. Successful Uploads and DB Metadata Must Stay Consistent

Suppose an API:

1. Uploads a cover image to object storage.
2. Inserts a DB row referencing `object_key`.

If step 1 succeeds and step 2 fails, an **orphan object** may remain. If reversed and the upload fails, the DB may point to a nonexistent object.

This is a **cross-system operation**, typically not solved by a single local SQL transaction. It may require compensating workflows, PENDING/READY states, cleanup, and retries/idempotency.

### 21.4. Do Not Treat Temporary Download URLs as Long-Term Storage Keys

A short-lived signed download URL (*presigned URL*) can expire while the object itself still exists. Store the **authoritative object key and metadata**, then generate access URLs according to permissions and when needed.

## 22. Replication: Do Multiple Replicas Increase Durability?

**Replication** maintains data across multiple replicas/nodes using a protocol. It can improve hardware/node fault tolerance and increase serving capacity, yet **does not automatically guarantee every replica has received a transaction at a given instant**.

### 22.1. Primary and Replicas

```text
             +--> Replica A
Primary -----|
             +--> Replica B
```

When the primary accepts a write, replicas can update via **synchronous, asynchronous, or hybrid** protocols.

### 22.2. Asynchronous Replication and Replica Lag

If the primary returns success before a replica receives the change, the following can happen:

1. Primary commits.
2. Client receives a success response.
3. Primary suffers a severe failure before changes reach the replica.
4. System fails over to a replica missing the transaction.

This illustrates that "written on primary" and "safeguarded on multiple nodes" are **two different milestones**.

### 22.3. Synchronous Replication Is Not Free

If commit must wait for multiple nodes to acknowledge per protocol, latency can rise and write availability can drop when some nodes/network links become unreachable.

Durability, availability, and consistency goals require trade-offs tailored to the system and **failure model**; there is no single "best" mode for every application.

### 22.4. Read-After-Write and Replica Lag

An application writes a loan receipt successfully to the primary, immediately reads from an out-of-date replica, and sees "no receipt." The data may still exist on the primary, yet the **read policy** does not guarantee immediately seeing fresh results.

The system must decide between **read-your-writes, eventual consistency, or strong consistency** according to the service model.

### 22.5. Replication Is Not Backup

If an admin accidentally drops a table and the drop replicates to every replica, all copies share the **corrupted/wrong state**. Replication can propagate operational mistakes or corruption depending on the mechanism.

Backups with versions/history and isolated policies are generally necessary to restore state from before a logical error.

### 22.6. Quorum and Consensus Must Be Understood by Contract

Some systems use quorum/consensus to govern write validity and failover. Do not assume "writing to 2 of 3 nodes" automatically equals zero data loss in all scenarios: you must examine leader election, epochs/terms, read paths, crashes, disk durability, and the protocol specification.

**Never invent a simplistic copy-counting rule to replace a proven/properly implemented distributed protocol.**

## 23. Backup and Restore: Preserving a Path Back to Usable State

A **backup** is a copy/recovery point created and maintained under a policy to restore data when the primary source is lost, corrupted, or wrongly modified.

Yet the critical question is not just "do we have a backup file?" but also:

> "Can we **actually recover** the required business data within the acceptable time and data-loss budget?"

### 23.1. Types of Backup

| Type | Core idea | Points to check |
| --- | --- | --- |
| Full backup | Copy the entire dataset within a consistent scope. | Time, storage size, snapshot consistency. |
| Incremental | Store changes relative to a defined prior backup point. | Chain dependency, recovery if a segment is missing. |
| Differential | Store changes since a base full backup under a specific model. | Growing size, consistency with the full backup. |
| Point-in-time recovery | Combine backups and logs to restore to a chosen timestamp/transaction. | Continuous logs, restore duration, choosing the right point. |
| Storage snapshot | Capture block/filesystem state via infrastructure mechanisms. | Application-consistency, metadata, DB support. |

Exact terminology and guarantees depend on the system. **A disk snapshot at an instant does not automatically guarantee a running database is in an application-consistent state** if flushing/quiescing or a dedicated backup mechanism is required.

### 23.2. A Backup Is Not Valid Just Because the Copy Command Succeeded

A backup can:

- Omit journal or auxiliary files.
- Contain a partially written file.
- Lack decryption keys.
- Lack required version metadata/schemas.
- Be corrupted without checksums/verification.
- Be deleted alongside the source due to shared location/permissions.

Therefore, **test restores**, verify the data, and track recovery duration.

### 23.3. Restore Drills

A practical test scenario:

1. Provision an isolated recovery environment without overwriting production data.
2. Select backups and necessary logs following documented procedures.
3. Restore the DB/files/objects into the test environment.
4. Check schemas, primary keys, record counts, and business invariants.
5. Run a compatible application version against it.
6. Measure elapsed time from start until the service can read/write required data.

This test verifies data **usability**, not just backup byte sizes.

### 23.4. Copies Outside the Failure Domain

If backups sit on the same drive or under the same deletable account as primary data, one drive failure or security incident can destroy both.

A backup policy may require **copies in another failure domain**, separate permissions, encryption, and immutability/delete protection.

### 23.5. Also Back Up Everything Needed to Read the Data

Data may be encrypted. Backing up ciphertext while losing decryption keys renders backups unreadable. If a newer DB schema is incompatible, the application may fail to read old backups until a compatible migration/rollback path exists.

Never store keys/secrets insecurely or place both data and keys together where both are easily lost; recovery design must consider **security and authorized accessibility** together.

## 24. RPO, RTO, and Defining "Successful Recovery"

Two common disaster recovery metrics:

- **RPO — Recovery Point Objective:** maximum acceptable recent data loss, often expressed as a time interval prior to the incident.
- **RTO — Recovery Time Objective:** target duration to restore the service to its defined operational level after an incident.

### 24.1. RPO Example

An application takes one full backup every 24 hours with no supplementary recovery logs. Upon total loss of primary data, changes since the last backup **can be lost**; in the worst case, nearly 24 hours (or more if backups ran late or failed).

If the business tolerates at most 5 minutes of data loss, a daily backup setup **fails to meet** the requirement.

### 24.2. RTO Example

The DB has safe backups yet takes 12 hours to download data, run migrations, and bring the service up. If the committed RTO is 1 hour, the recovery design is insufficient even though backups were intact.

### 24.3. RPO Is Not "Uptime Percentage"

\[
\text{RPO: acceptable data loss}\qquad
\text{RTO: target recovery time}.
\]

Uptime/availability measures a different dimension. A high-availability system can still miss RPO if recently confirmed writes are lost during failover.

### 24.4. Targets Must Align with a Failure Model

RPO/RTO must specify failure classes: process restart, single-disk failure, host loss, deployment region loss, ransomware attack, or accidental deletion. Appropriate recovery mechanisms vary accordingly.

For example, multiple replicas inside one region can survive a single-host failure yet fall short if the whole region fails and data must be restored to another region.

### 24.5. Recovering in a Consistent Order

When a system combines a DB, object storage, and a message queue, you cannot restore each component independently and hope cross-references always align. You need a **consistent recovery point or reconciliation procedure** to prevent DB rows pointing to missing objects, mis-reprocessed messages, or duplicate events.

## 25. Schema Evolution: Data Can Outlive Code Versions

A record persisting across multiple deployments can be read, updated, or migrated by different code versions.

### 25.1. When Code Changes While Old Records Remain

Version 1:

```json
{"loan_id":"LN-001","book_id":"BK-127","status":"OPEN"}
```

Version 2 wants to add:

```json
{
  "loan_id": "LN-001",
  "book_id": "BK-127",
  "status": "OPEN",
  "borrowed_at": "2026-11-29T09:00:00Z",
  "schema_version": 2
}
```

If the new version assumes every record has `borrowed_at` without checking, it can crash when reading old data. You need a strategy for **backward compatibility, valid defaults, or migrations**.

### 25.2. Expand–Migrate–Contract

A phased approach to deploying schema changes:

1. **Expand:** add new fields/columns without breaking old code, allowing missing values where needed.
2. **Migrate:** backfill old data and update code to read/write the new format.
3. **Contract:** once all code versions and records are compatible, remove old fields/mechanisms.

Exact steps depend on the DB, data volume, multiple versions coexisting during rolling deploys, and rollback policies.

### 25.3. Renaming a Column Is Not Always Harmless

If old clients still query `member_id` while the new server stores only `borrower_id`, compatibility breaks. Check APIs, queries, event schemas, backups, scripts, and any still-running deployments.

### 25.4. Timestamps and Units

Time data must clearly specify UTC/offsets or timezone conventions. Monetary values need currency units and rounding rules; loan durations need days/hours specified.

Data that is byte-level "persistent" yet **semantically ambiguous** can cause bugs years later even when storage never failed.

### 25.5. Stable Identifiers

A loan receipt should have a persistent `loan_id` independent of memory addresses, query row order, or position in a Python list.

Identifiers can be DB-generated integers, UUIDs, or rule-based business keys. Each option requires evaluating **uniqueness, reusability, security, indexing, and formatting**.

### 25.6. Migrated Data Also Needs a Recovery Plan

Migrations can be long-running, buggy, or destructive. Ensure appropriate backups/recovery points, progress monitoring, idempotent/safe re-runs, and rollback strategies where possible.

**Changing a schema changes the long-term state of the system**, not just a class in source code.

## 26. Retention Lifecycle: Create, Use, Archive, Expire, and Delete

**Persistence does not mean keeping all data forever.** A sound policy answers:

- Who creates the data and who owns it?
- What function does the data serve?
- How long is it kept?
- Who is authorized to view and modify it?
- When does it move to archive?
- When must it be deleted?
- Do copies/backups still retain content after primary deletion?

### 26.1. Business Data State Machine

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Active: actively used
    Active --> Closed: workflow completed
    Closed --> Archived: moved to archive
    Archived --> Expired: retention elapsed
    Expired --> Deleted: deleted per policy
    Deleted --> [*]
```

This is a modeling example; not every record must pass through these exact states. A record may be deleted early upon valid request, or retained longer under legal obligations or approved policies.

### 26.2. Cache TTL Differs from Record Retention

A cache item with a 10-minute TTL can be **regenerated from the DB** after expiring. A loan receipt stored in the DB may need to be retained for years under business requirements.

Never set a 10-minute TTL on the **authoritative data source** just because the application cache uses that TTL.

### 26.3. Deleting a Record Does Not Guarantee Every Copy Vanishes Instantly

A `DELETE` statement in a DB removes the record from normal query results, yet:

- Old backups may still contain the record.
- Replicas may lag in syncing.
- The storage engine may retain old versions/logs for some time.
- Caches or exported files may hold copies.

If the application has personal-data deletion requirements, design a **policy- and law-compliant deletion/retention workflow** rather than promising a single SQL statement immediately erased every physical byte.

### 26.4. Audit Trails and Privacy

History logs may be needed for transaction tracing, yet retaining every sensitive payload indefinitely increases risk. Distinguish:

- Information needed for auditing.
- Information needed for recovery.
- Information that can be anonymized or minimized.
- Information that must be deleted once its valid retention purpose ends.

### 26.5. Retention Policies Must Also Be Tested

Verify:

- Which records must be retained and until when?
- Is active data accidentally deleted?
- Are archives still readable?
- Does deletion/expiry handle caches, replicas, and backups per policy?
- Are deletion actions audit-logged without leaking sensitive data?

## 27. Encryption, Authentication, and Access Control for Long-Lived Data

Storing persistent data increases the chance **data outlives a working session**, so security must be designed across the entire lifecycle.

### 27.1. Encryption in Transit and at Rest

- **In transit:** TLS or appropriate protected transport safeguards data exchanged with DB/storage servers.
- **At rest:** storage-layer or application-level encryption reduces risk if physical copies/devices are accessed without authorization.

Encryption does not replace **authentication, authorization, and auditing**. An application granted read permission can decrypt data; authorization bugs in the application can still leak information.

### 27.2. Least Privilege

A service that only reads reports should not have permission to drop the entire DB. A backup account may need read/snapshot privileges without needing permission to modify production data.

Limiting privileges contains the blast radius of application bugs and compromised credentials.

### 27.3. Secrets Must Not Be Stored in Source or Logs

Avoid committing DB passwords, tokens, or keys into repositories, screenshots, and long-lived logs. Use proper secret management with rotation and revocation policies.

A "temporary" log file backed up repeatedly can create an unexpected leak path.

### 27.4. Integrity and Checksums

Checksums help detect modifications or corruption within the algorithm's scope; digital signatures/cryptographic MACs verify authenticity under a model with appropriate secret/public keys.

**Plain checksums do not authenticate the sender**, and hashing data does not prove a legitimate source if an attacker can replace both data and hash together.

### 27.5. Losing Keys Is a Recovery Failure

A system can flawlessly back up terabytes of ciphertext and still be unable to read it if decryption keys are lost. Keys need their own lifecycle with access control and lawful recovery plans matched to sensitivity and design.

### 27.6. Do Not Use `pickle` from Untrusted Sources

To store internal Python data, some developers use `pickle` for convenience. However, pickled data **is unsafe when deserialized from untrusted sources**: it can execute dangerous behavior while loading objects.

For long-lived data or data exchanged across components, generally choose a **schema-defined format with clear input validation**.

## 28. Performance: Not Everything Can Be Written the Same Way

Persistent storage commonly balances:

- Write operation latency.
- Read/write throughput.
- Potential data loss on failure.
- Record consistency level.
- Recoverability and infrastructure cost.

### 28.1. Memory and Storage Have Vastly Different Latencies

A cache/DRAM access, a system call, an SSD sync, a networked DB query, and an object storage request have **different cost models**. Do not treat a figure like "RAM is 100x faster than disk" as an immutable law; latency depends on hardware, workload, caches, batching, concurrency, and configuration.

### 28.2. Batching Writes

Instead of syncing after every small record, a DB can group multiple changes into a batch commit/log sync per policy. Batching generally improves throughput yet can increase individual record wait times and alter data-loss risk if acknowledgment is returned before durability steps finish.

**Know the acknowledgment point:** does the user receive "saved" after the request is queued, after the DB transaction commits, or after a remote replica acknowledges?

### 28.3. Write-Through, Write-Back, and Caches

In general conceptual models:

- **Write-through:** changes are sent to the authoritative data tier per protocol before being considered complete at the layer in question.
- **Write-back:** the cache layer may hold changes and flush to storage later; requires flush, eviction, and crash-recovery policies.

Terms are used across systems with varying details. Never assume "the cache is on SSD" automatically makes write-back durable.

### 28.4. Indexes Also Require Maintenance

DB indexes speed up queries by `loan_id` or `book_id` across many workloads, yet every write may also have to update indexes; indexes consume storage and must stay consistent.

Creating every imaginable index is rarely optimal. Measure query patterns, data size, and read/write trade-offs.

### 28.5. Compaction and Data Cleanup

A log or multi-version DB can accumulate old records, tombstones, and segment files. Operations such as compaction, vacuuming, or retention sweeps reclaim storage while consuming I/O and CPU.

**Keeping data persistent** requires a plan for **long-term capacity and cost management**, not just choosing initial write APIs.

### 28.6. Reads Also Face Consistency Issues

After a successful write, reading from a cache or another replica may return stale state if the design permits eventual consistency. Reliability cannot be evaluated by **write completion time alone**; you must specify the relationship between acknowledgment and subsequent reads.

### 28.7. Benchmarks Must Measure What Was Actually Promised

Comparing "10,000 `write` calls in RAM" with "10,000 `COMMIT` transactions synced to storage" is not benchmarking equivalent durability. If you alter durability modes for speed, explicitly disclose **which guarantees changed**.

Measure p50/p95/p99 latency, throughput, write sizes, cache hit rates, checkpoint duration, errors/quotas, and concurrent read/write contention scenarios.

## 29. Observing Persistent Storage Systems

A service should not merely count "how many HTTP 200s occurred" to assume data was preserved.

### 29.1. Useful Technical Metrics

| Layer | Metric or signal |
| --- | --- |
| Application | Write requests received, acknowledged, failed, canceled; retry counts. |
| File I/O | Write/flush/fsync errors, sync duration, disk capacity/quota. |
| Database | Commits/rollbacks, transaction latency, lock contention, WAL/journal size. |
| Connection pool | Active/idle/waiting connections, checkout timeouts. |
| Replication | Replica lag, acknowledging replica count, failover state. |
| Backup | Last successful backup, backup age, checksums, restore drill results. |
| Storage | Remaining capacity, I/O errors, latency, and system device health. |
| Lifecycle | Records past retention, orphan files/objects, migration progress. |

### 29.2. Correlating a Write Request with an Identifier

If a loan request carries a `request_id` or idempotency key, logs can trace:

```text
REQ-202 received
REQ-202 validation passed
REQ-202 DB transaction committed
REQ-202 response sent
```

However, note that **a log record is not a source of truth replacing the DB** if it is only buffered, may be lost on crash, or is out of sync with the transaction.

### 29.3. Error Logs Must Not Leak Sensitive Data

Logging a failed query can accidentally include usernames, credentials, or payloads. Record only fields necessary for diagnosis following least-privilege principles and appropriate log access control.

### 29.4. Alert When No Recovery Path Remains

Backup jobs can fail repeatedly while admin dashboards still show the DB running normally. Without alerts on **age of the most recent successful backup** and restore drills, problems surface only when recovery is already urgent.

### 29.5. Periodically Verify Recovery Capability

An operational procedure can periodically:

1. Fetch backups from a controlled source.
2. Restore into an independent environment.
3. Compare checksums/record counts and business invariants.
4. Run smoke tests against the restored data.
5. Record measured RTO and recoverable data window.

This turns the claim "we have backups" into **evidence of recoverability**.

## 30. Synthesis Case Study: Loan Receipts Must Survive Deploys

A team deploys a new version of the library API. Old loan receipts must not disappear, duplicate requests must not create new receipts, and clients must receive accurate state.

### 30.1. Flawed Initial Design

```python
LOANS: dict[str, str] = {}


def borrow(book_id: str) -> str:
    loan_id = str(len(LOANS) + 1)
    LOANS[loan_id] = book_id
    return loan_id
```

Problems:

- Restart creates a fresh `LOANS` → loses access to old receipts.
- Two processes have two distinct dicts → state diverges.
- `len(LOANS) + 1` is not a durable ID-allocation strategy across restarts, deletions, or concurrency.
- No stock invariant or transactions.
- Nowhere to back up/restore confirmed state.

### 30.2. Business Requirements

Define the contract:

1. Each borrow intent has a unique **request key** per client/service.
2. The system stores a persistent **`loan_id`** record and loan status.
3. Stock is non-negative.
4. After the API returns success, a new process must be able to query the receipt from the configured DB.
5. Duplicate requests with the same key return the same business result instead of creating two receipts.
6. If a timeout leaves the client unsure whether commit succeeded, the client has a way to check.
7. Appropriate backups, restore tests, and retention exist.

### 30.3. Layering Responsibilities

```mermaid
flowchart TD
    U["HTTP client"] --> API["Application request handler"]
    API --> VALID["Check permissions and input data"]
    VALID --> TX["Transaction at authoritative DB"]
    TX --> STOCK["Conditional stock update"]
    TX --> LOAN["Insert receipt + request key"]
    TX --> COMMIT["Commit / acknowledgment per configuration"]
    COMMIT --> RES["Return response or re-query by request key"]
    TX --> REPL["Replication / backup per policy"]
    REPL --> RESTORE["Tested recovery procedure"]
```

In this diagram, replication and backups **do not necessarily occur inside the transaction**, and acknowledgment may require different milestones depending on the DB. They are drawn as related operational responsibilities, not a promise that all operations are automatically atomic together.

### 30.4. What Does the Transaction Protect?

A transaction ensures that:

- Conditionally checking/decrementing stock,
- Creating the loan receipt,
- Recording the idempotency key/outcome if required by design

are properly coordinated at the authoritative data source so no "book deducted without receipt" state occurs at committed boundaries.

### 30.5. What Does a New Process Need?

On deploy:

1. Receive DB/storage connection configuration outside the process lifecycle.
2. Ensure compatible schema version.
3. Read back confirmed records by `loan_id`.
4. Do not depend on heap caches from old processes.
5. Run smoke tests under valid permissions and data conditions.

### 30.6. A Request Loses Its Response After Commit

The client sends request key `REQ-202`. The DB may have committed, yet the TCP connection resets before the response arrives.

The client must not generate a new key and retry endlessly; instead, retry with the **same key** or call a status-lookup API backed by server DB key protection. That avoids duplicate side effects under the contract.

### 30.7. Losing a DB Instance

If the DB sits on a single drive that fails completely, even clean transaction commits can lose data without a usable replica or backup per design.

The operational plan must specify the **required fault tolerance**, RPO/RTO, backups, and how the service switches to a recovered state.

### 30.8. A Record Must Be Deleted Under Policy

Once a loan receipt's valid retention obligations expire, the system needs an appropriate archive/delete workflow. Do not retain all personal data forever simply because "we invested in persistent storage."

### 30.9. End-to-End Test Cases

| Case | Outcome to verify |
| --- | --- |
| API borrows book successfully. | Receipt + stock committed properly. |
| Restart process immediately after success. | Receipt can be read back from storage. |
| Change code version. | Old schema is read/migrated safely. |
| Two requests try to borrow the last copy concurrently. | At most one valid borrow succeeds per invariant. |
| Retry with the same request key. | No duplicate side effects. |
| Client loses response after commit. | Client can look up true state by key. |
| Disk full / DB locked. | Reports appropriate error; never returns false success. |
| Backup and recovery. | Required records and invariants remain valid after restore. |
| Record deletion per retention. | Data handled across copies according to policy. |

## 31. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Global variables live forever." | They typically live only within their process/runtime. |
| "A reachable object is persistent." | Heap reachability does not equal storage persistence. |
| "`del` on an object deletes the DB record." | Removing a Python name does not send `DELETE` to the DB. |
| "JSON is inherently persistent." | JSON is an encoding; storage operations and recovery are required. |
| "Once `write` finishes, data is guaranteed to survive power loss." | Multiple buffer layers and failure models sit in between. |
| "`flush` definitely writes down to storage chips." | Stream flushing typically only pushes data to the lower layer. |
| "`fsync` guarantees survival against all hardware damage." | It depends on OS/filesystem/device and does not replace backups. |
| "`with file` is a transaction." | It manages file handle lifetime; it does not make multi-step writes atomic. |
| "Atomic rename guarantees crash durability." | Name atomicity and data/metadata durability are separate guarantees. |
| "Writing a temp file then replacing prevents all lost updates." | Two writers can still overwrite each other's snapshots. |
| "Appending a text log is automatically like a DB WAL." | Needs framing, ordering, syncing, recovery, and concurrency control. |
| "SQLite connection context manager closes the connection." | `sqlite3.Connection` context manager does not auto-close; close separately. |
| "A DB file cannot be lost inside a container." | Depends on volumes and deployment/storage lifecycles. |
| "DB commit means every replica received it." | Depends on replication/acknowledgment policy. |
| "Transactions are always serializable by default." | Isolation depends on engine and configuration. |
| "ACID automatically enforces all business rules." | Invariants must be explicitly described and protected. |
| "Timeout means the DB did not commit." | Commit may have succeeded while the response was lost. |
| "Retrying with a new ID is always safe." | Can create duplicate side effects. |
| "Having replicas means no backups are needed." | Replicas can propagate mistaken deletes and logic bugs. |
| "Having backups guarantees restoring will work." | Must test restores, verify consistency, and retain decryption keys. |
| "Persistent data means the service is always online." | Durability differs from availability. |
| "Copying an active DB file is a valid backup." | May require dedicated snapshot/backup APIs for consistency. |
| "File paths never change regardless of where code runs." | Relative paths depend on cwd; container mounts/volumes can differ. |
| "A record with an ID like `0x...` can be found in another process." | Pointers are context-bound memory addresses; persistent IDs are required. |
| "Adding a new column gives all old records valid data." | Needs migration/defaults and schema compatibility. |
| "Deleting a row erases every backup/log." | Logical deletion and purging all copies differ. |
| "Storage encryption solves all security." | Authorization, keys, logs, runtime, and application security still matter. |
| "Long-lived data must be kept forever." | Retention/deletion follows valid purposes and policies. |
| "Faster storage means higher correctness." | Performance and correctness are separate evaluation axes. |

## 32. Practice Exercises with Answers

Questions focus on **failure models and guarantee boundaries** and do not require running commands on real data. If practicing file/DB code, use a dedicated test directory or database, never production data.

### Exercise 1 — Variable Alive or Data Alive?

Consider:

```python
LOANS = []
LOANS.append("LN-001")
```

After the Python process exits and a new process starts, can you trust `LOANS` still holds `"LN-001"`?

**Answer:** no. A list on the old process's heap is not automatically transferred to the new process. To reuse it, write it to a storage source with a cross-restart contract and load it back.

### Exercise 2 — Local Scope vs. Object Lifetime

```python
def f():
    value = {"id": "LN-001"}
    return value


saved = f()
```

Why can the dict still be used via `saved` after `f()` exits, yet it is still not persistent data?

**Answer:** `saved` holds a reference to the dict in the running process. Exiting the local scope of `value` does not immediately destroy the dict; however, no storage write has occurred for another process to retrieve it after restart.

### Exercise 3 — GC and Databases

You remove the Python name `loan` with `del loan`. Does a row in the `loans` table disappear automatically?

**Answer:** no. Deleting a Python name alters a reference in the process; deleting a DB row requires an appropriate operation with permissions, transactions, and retention policies.

### Exercise 4 — In-RAM Serialization

`json.dumps({"id": "LN-001"})` produces a JSON string. What is still missing so the receipt can be retrieved on a subsequent run?

**Answer:** storing the representation in storage with an appropriate lifecycle, a key/path to locate it, and write acknowledgment/recovery mechanisms as required. JSON encoding does not write files by itself.

### Exercise 5 — Writing a File with `"w"`

A file contains valid JSON version A. The program opens it with `"w"` and crashes before finishing writing version B. What can happen?

**Answer:** the file is truncated or holds incomplete version B content, losing version A. To reduce snapshot-replacement risk, use a temporary-file write protocol, proper sync/replace, backups, and multi-writer concurrency control.

### Exercise 6 — `flush` and `fsync`

Briefly explain the difference between `stream.flush()` and `os.fsync(stream.fileno())` in Python.

**Answer:** `flush` pushes the stream-layer buffer down to the underlying layer; `fsync` asks the OS to synchronize required data/metadata per the filesystem API. Neither promises immunity against all hardware faults; and if renaming files, directory metadata may still matter.

### Exercise 7 — Does Close Mean Total Safety?

A file is closed properly using `with`. Can we conclude it is backed up and will survive drive destruction?

**Answer:** no. `with` manages handle lifetime; backups and device fault tolerance require separate mechanisms.

### Exercise 8 — Atomic Rename and Durability

`os.replace(temp, target)` can ensure readers see either the old or new file under appropriate conditions. Does it automatically guarantee the new file survives power loss?

**Answer:** you cannot generalize that. Atomicity of the filename operation and crash-durable synchronization of data/metadata are separate properties depending on the OS/filesystem and sync steps.

### Exercise 9 — Two Writers and Lost Updates

Processes A and B both read snapshot version 1. A writes a new snapshot including receipt A; B writes a new snapshot including receipt B, both using temp files and replace. Which receipt can be lost?

**Answer:** A's update can be lost if B replaces the snapshot with a version lacking A (or vice versa). Atomic replace does not automatically provide optimistic concurrency control or multi-writer transactions.

### Exercise 10 — Multi-File Transactions

You must replace `books.json` and `loans.json` together. Do two separate replace commands guarantee a crash between them will not leave an inconsistent state?

**Answer:** no. You need a dedicated recovery/multi-file transaction protocol or a database with suitable transactions to protect invariants across records.

### Exercise 11 — Append-Only Logs

An application appends JSON lines to a file. After a crash, the last line reads only `{"seq":103,"event":`. Should every line be parsed as a committed record?

**Answer:** no. You need framing/validation, complete-record boundaries, and a recovery policy. An incomplete tail may be discarded or repaired per a designed protocol, but never apply ad hoc rules blindly across all logs.

### Exercise 12 — Snapshot and Replay

A snapshot records state up to event sequence 100; the log contains events 101–130. On restart, where must log application start so events already in the snapshot are not duplicated?

**Answer:** typically from **101** onward relative to the snapshot's confirmed watermark, with sequence checks, checksums, and appropriate replay rules. Do not blindly replay 1–130 onto snapshot seq=100.

### Exercise 13 — SQLite vs. a Dict

You insert row `LN-001` in SQLite and close the connection. Then another Python script opens the same DB file and queries by `loan_id`. What makes reading it back possible?

**Answer:** the DB stores data in storage with an appropriate lifecycle, the row has a persistent key, and the DB provides read/transaction mechanisms. The dict in the previous process does not need to stay alive.

### Exercise 14 — `sqlite3` Context Manager

```python
with sqlite3.connect("test.db") as conn:
    conn.execute("INSERT INTO ...")
```

Suppose the statement is valid and the connection has an appropriate transaction. When exiting `with`, is `conn` guaranteed to be closed?

**Answer:** no. `sqlite3.Connection`'s context manager manages ending the transaction per its mode, **not closing the connection**. Call `close` or wrap with `contextlib.closing` for structured closure. The illustrative SQL snippet is not runnable without tables/columns; the question examines only context-manager lifetime.

### Exercise 15 — Parameter Binding

Why does the example use:

```python
conn.execute("SELECT * FROM loans WHERE loan_id = ?", (loan_id,))
```

instead of concatenating input directly into the SQL string?

**Answer:** parameter binding lets the driver treat input as **parameter values**, helping prevent SQL injection from string concatenation. It does not replace authorization or validation, and placeholders cannot substitute for all table/column identifiers.

### Exercise 16 — Atomicity

A transaction decrements stock and then inserts a receipt. If inserting the receipt fails before commit, what must happen?

**Answer:** roll back changes in the transaction per the DB contract so the stock decrement is not kept. Never return success when the business boundary failed to complete.

### Exercise 17 — Consistency

The DB permits `available=-1` because no check constraint or conditional update was used. Can we claim "the DB will stop it automatically because ACID has C"?

**Answer:** no. Consistency requires invariants to be **specified and enforced** via schema, transaction logic, and appropriate conditions. A DB does not deduce all business rules from column names.

### Exercise 18 — Isolation

Two requests concurrently read `available=1` and both create receipts. Does simply wrapping each request in a default transaction guarantee preventing every conflict?

**Answer:** no general guarantee; it depends on isolation level, query style, and DB mechanics. Use conditional updates/locking/constraints and test realistic contention scenarios.

### Exercise 19 — Durability

A transaction is acknowledged by the DB under normal sync mode. Does that guarantee it survives all failures including total loss of the storage region with no backups?

**Answer:** no. Durability is scoped to a **failure model and DB/OS/storage contract**. Disaster recovery typically requires replicas/backups in a different failure domain.

### Exercise 20 — WAL

A DB uses write-ahead logging. May you manually delete the active WAL file just because the main DB file already exists?

**Answer:** no. The WAL may hold information required for recovery or uncheckpointed state. Use official administrative APIs/procedures; never arbitrarily manipulate auxiliary files.

### Exercise 21 — Lost Commit Response

The server sent COMMIT to the DB, then the connection reset before receiving the result. Can you conclude the commit definitely failed?

**Answer:** no. Commit may have succeeded or failed. Use idempotency keys, status queries, and uncertainty handling rather than blindly retrying as a new business intent without checking.

### Exercise 22 — Idempotency

A client resends loan request `REQ-202` after a timeout. Should the server create two separate receipts just because it received the request twice?

**Answer:** no, if the contract requires idempotency by request key. Record keys/outcomes under shared transactions and constraints so retries return the corresponding outcome without duplicate side effects.

### Exercise 23 — Expendable Cache

A cache only holds book catalog data read from the DB. When the cache expires or restarts, the application re-reads the DB. Must the cache be as durable as the primary data source?

**Answer:** not necessarily. If the cache is rebuildable, losing it may affect only performance. Still, consider cache stampedes/DB load and protecting sensitive transient data.

### Exercise 24 — Two Sources of Truth

An application writes stock both to `stock.json` and to the `book_stock` table without a shared transaction. Why is this dangerous?

**Answer:** failures between operations or competing writers can cause the two places to diverge. Designate an authoritative source, clarify which is a cache/copy, and establish a sync/recovery protocol.

### Exercise 25 — Containers and Writable Layers

An application writes a SQLite DB to `/app/data/loans.db` inside container A's writable layer, then the platform deletes A and creates a new container B from the base image. Is B guaranteed to have the old data?

**Answer:** no. Check whether that path resides on a persistent volume/mount or external storage service decoupled from the container. Recreating differs from restarting a process inside the same container.

### Exercise 26 — Volumes

An application moves its DB onto a persistent volume and concludes "we no longer need backups." Where is the flaw in that reasoning?

**Answer:** a volume can be accidentally deleted, corrupted, or lost to hardware faults or regional outages. Volumes address container-lifecycle boundaries, not backup/restore or replication needs.

### Exercise 27 — Two DB Servers Sharing a Volume

Two independent DB containers mount the same data directory, each acting as a primary writer. Is it safe simply because they access the same volume?

**Answer:** no. You need cluster/locking/replication protocols supported by that DBMS. Sharing block/filesystem storage does not automatically create safe multi-server transaction concurrency.

### Exercise 28 — Object Metadata

A process uploads a report under key `reports/LN-001.pdf` and exits, holding the object key only in an unsaved local variable. The object may still exist; what business problem remains?

**Answer:** there is no reliable way to look up the right report by `loan_id` without metadata/indexes/naming conventions. Byte persistence alone does not create **discoverability and identifier linkage**.

### Exercise 29 — Orphan Objects

Object upload succeeds, then inserting the referencing row in the DB fails. What situation can result?

**Answer:** an orphan object with no referencing business record. You need cleanup/compensating workflows or pending states plus reconciliation retries rather than assuming cross-system transactions.

### Exercise 30 — Replica Lag

An application writes a record to the primary and immediately reads from a replica that has not yet received the change, seeing nothing. Has the DB necessarily lost data?

**Answer:** no. It may be reading stale data from asynchronous replication. Know the consistency model and route reads appropriately when read-your-writes is required.

### Exercise 31 — Replication Differs from Backup

An admin accidentally drops the `loans` table, and the change replicates to every node. With three replicas, is the table guaranteed recoverable?

**Answer:** no. Replication propagates logical errors; appropriate backups/versions/history and a restore plan provide the path back to pre-deletion state.

### Exercise 32 — Primary Loss Before Replica Receives Write

The primary returns success for a write before asynchronous replication delivers it to a replica. The primary is permanently lost. What can happen?

**Answer:** upon failover to a replica, the recently confirmed transaction may be absent if the acknowledgment contract allows it. Consider synchronous/quorum modes or RPO-reduction strategies as required.

### Exercise 33 — Backups Without Restore Tests

Ops sees nightly backup jobs returning status SUCCESS. Can you conclude with certainty the DB can be restored within one hour?

**Answer:** no. You need restore drills, data verification, decryption keys, version compatibility checks, and measured recovery duration. A backup job status does not prove RTO.

### Exercise 34 — Calculating RPO

A system backs up only once every 24 hours, with no logs or replicas capturing newer changes. If a failure strikes right before the next backup, how much time's worth of data can be lost?

**Answer:** nearly 24 hours of changes since the last successful backup, assuming previous backups succeeded on schedule. If earlier backups failed or were delayed, the loss can be even larger.

### Exercise 35 — RTO

You have full backups yet need 12 hours to restore the service; the committed RTO is 2 hours. Does the system meet RTO?

**Answer:** no. Data may be recoverable, yet **recovery time** exceeds the target. Infrastructure, procedures, and testing need improvement.

### Exercise 36 — RPO vs. RTO

Classify the following:

- "At most 5 minutes of changes may be lost."
- "The service must reopen within 30 minutes."

**Answer:** the first is an **RPO** target; the second is an **RTO** target.

### Exercise 37 — Schema v1 → v2

Old records lack `borrowed_at`. New code accesses `row["borrowed_at"]` without checking. What is the risk?

**Answer:** failures when reading old records; you need migration/backfill/defaults or backward-compatible readers, plus a rollback plan when multiple versions coexist.

### Exercise 38 — Stable Identifiers

A program uses Python's `id(object)` as the loan receipt key stored in a DB to read back in a later process. Why is this unsuitable?

**Answer:** that is a runtime/process-specific object identifier/address, not a business key stable across restarts. Use IDs allocated by the DB or a persistent allocation mechanism.

### Exercise 39 — Retention vs. Cache TTL

The catalog cache has a 10-minute TTL, while loan receipts must be kept for years. Should DB records auto-delete after 10 minutes to "stay in sync with TTL"?

**Answer:** no. Caches and sources of truth have different lifecycles; retention must derive from business/legal requirements, not copy cache TTLs.

### Exercise 40 — Is Deleting One Row Enough?

An application runs `DELETE FROM loans ...` successfully. Can you claim every backup and old exported file holding that record was simultaneously erased?

**Answer:** no. Backups/logs/replicas/caches/exports have independent lifecycles. You need policies handling/deleting data across all storage locations matching obligations and contracts.

### Exercise 41 — Encryption and Keys

A team backs up encrypted data yet cannot back up or recover valid decryption keys. Are the backups usable?

**Answer:** bytes may remain intact, yet **content cannot be read back** without keys. Keys need retention policies, access governance, and secure recovery procedures.

### Exercise 42 — An Unfair Benchmark

Team A benchmarks one million appends to an in-RAM list; Team B benchmarks one million synced DB transactions. Where is the conclusion "RAM is more persistent than a DB because it's faster" wrong?

**Answer:** the benchmark compares **two different guarantee levels**. Speed does not prove durability; compare equal requirements and measure latency/throughput alongside a failure model.

### Exercise 43 — Temporary Report Files

A pipeline writes intermediate files during image conversion that can be regenerated from source files. Must intermediate files reside on storage backed up for years?

**Answer:** no. If regenerable and allowed by contract, temporary files can reside on scratch/ephemeral storage; enforce capacity limits and timely cleanup.

### Exercise 44 — Process Restarts vs. Crash Tests

You run a test: write to the DB, exit normally, reopen, and read back successfully. What has **not yet been proven**?

**Answer:** power-loss survival, storage failures, write contention, corruption resilience, backup/restore, or all crash conditions. The test confirms only one meaningful lifecycle path.

### Exercise 45 — Successful Write with Lost HTTP Response

An API commits a loan receipt and sends a response, then the TCP connection drops. The client never sees success. What should be designed to prevent duplicate receipts on retry?

**Solution direction:** the client reuses the same idempotency key; the server stores and checks keys/outcomes in the DB at the transaction boundary, optionally providing a lookup endpoint by request ID. Never invent a new ID and create another receipt without checking.

### Exercise 46 — Consistency Across Multi-Storage Restores

DB backup is from 10:00, object storage snapshot is from 09:30. The DB has a 09:45 row pointing to an object uploaded at 09:45. After restoring both, what can break?

**Answer:** the DB points to an object absent in the object-storage snapshot. Coordinate consistent recovery points or design reconciliation, re-upload, or compensating workflows.

### Exercise 47 — Choosing Storage Locations

Match three data types to appropriate storage:

- Immediately regenerable intermediate calculation results.
- Loan receipts needing transactions and multi-year queries.
- Large cover image files and searchable metadata.

**Solution direction:** transient results in RAM/cache; loan receipts in a transactional DB; images in suitable object/file storage with metadata in a DB. Actual decisions also depend on scale and backup schemes.

### Exercise 48 — Existing vs. Being Usable

Record bytes from last year still sit on an SSD, yet the new application dropped the decoder, lost the schema, and lacks decryption keys. Should the data be considered sufficiently preserved for business needs?

**Answer:** no. Data exists physically yet **cannot be validly accessed or interpreted**. Meaningful persistence requires persistent identifiers, schemas, compatibility, and decryption/read access.

### Exercise 49 — Defining Commitment Levels

An API returns `202 Accepted` as soon as a request enters an in-RAM queue; a worker writes to the DB later. Can you say 202 guarantees the DB has committed?

**Answer:** no. `202 Accepted` typically indicates only that the request was accepted for processing under the application protocol, not a commit promise. If the RAM queue can lose items, state the contract clearly, offer status polling by ID, or use a durable queue if required.

### Exercise 50 — Distinguishing Four Cases

Classify:

1. Not yet written to DB; data sits only in an in-RAM list.
2. Committed to DB under proper settings; readable after process restart.
3. DB intact while service is stopped.
4. DB accidentally deleted; historical backups and verified restore exist.

**Answer:** (1) transient state, not persistent; (2) data has a cross-restart persistence mechanism under its contract; (3) durability may remain while availability is lost; (4) recoverability path exists if backups suffice and restore succeeds.

## 33. Checklist When Developing Persistent Data Systems

| Question | What to determine |
| --- | --- |
| Which data must truly survive process restarts? | Separate transient state/caches from authoritative persistent sources. |
| Which failures are inside the durability contract? | Process restart, OS crash, power loss, disk/host/region failure? |
| Where may the application report success? | After write queue, flush, sync, DB commit, or replica ack? |
| Does data have a stable persistent identifier? | Stable ID/key/path, not pointers/row positions. |
| Are schema and encoding defined? | Types, required fields, units, timezones, versions. |
| Can old data still be read? | Migrations, backward compatibility, rollout/rollback. |
| Which buffers do file writes pass through? | Understand `write`, `flush`, `fsync`, and hardware limits. |
| Are atomic snapshot replacements needed? | Temp file + replace appropriate for OS/filesystem. |
| Are there multiple writers? | Locks/versions/transactions preventing lost updates. |
| Does a business action span multiple records? | Transactions protecting all required steps. |
| Is DB isolation sufficient for invariants? | Check concurrent requests, unique/check/conditional updates. |
| Does connection context manager close the connection? | Read the API; `sqlite3.Connection` context manager does not auto-close. |
| Are journals/WAL managed properly? | Never delete auxiliary files or wrongly copy live DBs. |
| Which volume does data reside on? | Never confuse a container writable layer with a persistent volume. |
| Are multiple storage systems involved? | Reconcile operations spanning DB–object store–queue. |
| Do reads hit replicas? | Choose consistency models and handle replica lag. |
| Do write acks require multiple copies? | Define synchronous/asynchronous replication and RPO. |
| Are backups independent? | Different failure domains, protected permissions, and version/history. |
| Have restores been tested? | Verify data, schemas, applications, and recovery duration. |
| Are RPO/RTO clear? | Acceptable data loss and downtime. |
| Are idempotency keys present for retries? | Avoid duplicate side effects when commit responses are lost. |
| Are capacity, quota, and queue limits enforced? | Avoid disk full, runaway logs, and unbounded backlogs. |
| Are retention/expiry/deletion policies in place? | Never keep data indefinitely beyond valid purposes. |
| Do copies contain personal data? | Include backups/caches/logs/exports in retention policies. |
| Are encryption and key management secure? | Prevent unreadable backups from lost keys or exposed keys. |
| Are write/commit/sync/backup metrics tracked? | Observe failures and recoverability before incidents hit. |
| Are restart/crash/concurrency tests written? | Do not test only clean shutdown paths. |
| Are guarantee limits documented? | Never promise "never lost" without a clear failure model. |

## 34. Summary

**Transient data** serves a single execution; **persistent data** has a contract to endure, be identified, be retrieved, and remain usable across defined lifecycle boundaries. Both types typically collaborate within the same application.

Key takeaways:

1. **Variables, objects, and processes are not long-term business data stores.** An object reachable in RAM does not automatically become a record surviving restarts. You need a storage destination and persistent lookup mechanism.
2. **Serialization is not persistence.** JSON, binary formats, or schemas define representation; files/DBs/storage and write/recovery protocols govern persistence across lifecycles.
3. **A `write` call does not automatically mean data withstands power loss.** Runtime buffers, OS page caches, filesystems, and devices have distinct boundaries. `flush`, `fsync`, close, and atomic rename/replace provide different guarantees.
4. **Atomic writes differ from durable writes and multi-writer coordination.** Temp-file replacement reduces partial-write risk under matching conditions, yet does not automatically prevent lost updates or create multi-file transactions.
5. **Database transactions protect designed invariants.** ACID groups operations, manages concurrency, and commits data at specified guarantee levels, yet DBs do not deduce unwritten business rules or replace backups.
6. **Uncertain commits on connection loss must be designed for.** Timeouts do not prove rollbacks; retries require idempotency keys, identifiers, and state lookup to avoid duplicate side effects.
7. **Only storage outside container/process lifecycles provides persistence across redeploys.** Volumes and object stores have distinct contracts; every storage tier still requires evaluating failure domains and deletion/corruption risk.
8. **Replication, backups, durability, availability, and recoverability are not synonymous.** Multiple replicas can replicate a mistaken deletion; backups that cannot restore still fail recovery requirements.
9. **Long-lived data must stay understandable and protected.** Persistent keys, schema migrations, timezones/units, access rights, encryption keys, retention, and deletion policies are all part of the design.
10. **Reliability must be tested against concrete failure modes.** Process restarts are only one test; also evaluate crashes, concurrent writes, disk full, restores, replica lag, schema upgrades, and timeout scenarios.

A sound mental flow:

```text
Business requirements
      |
      v
Which data must survive which boundaries?
      |
      v
Identifiers + schema + authoritative data source
      |
      v
Write protocol + transaction + acknowledgment point
      |
      v
Failure recovery + backups/replicas per failure model
      |
      v
Restart/crash/restore tests + monitoring + retention
```

Whenever deciding how to store information, ask five questions: **"Does it still need to exist after the process stops? At what point may success be reported? If written halfway or timed out, what states are valid? Across new code deploys or losing a storage location, who reads it back and how? When retention expires, how are the data and its copies handled?"**

Answering these questions explicitly shifts thinking from "variables in RAM" to designing data with **lifecycles, identity, correctness, and recoverability**, directly linking programming, operating systems, networking, and databases.
