# SQLite: Journal Modes, WAL, and the Read-Write Concurrency Model

SQLite is an embedded relational database management system: applications typically access the database through an in-process library and data is stored in a single file. SQLite does not operate as a database server with many parallel writer workers. It coordinates access using transactions, file locks, and journals to preserve atomicity, consistency, and durability.

The two most important journal modes are the **rollback journal** and **Write-Ahead Logging (WAL)**. They coordinate readers, writers, and commits differently. The rollback journal records original page contents so the database can recover if a transaction does not complete. WAL writes new pages into a separate log file first and checkpoints them back to the main database later.

WAL generally improves concurrency for workloads with many concurrent reads alongside a writer: readers can continue reading a snapshot while a writer appends data to the WAL. However, SQLite still allows only **one writer at a time**. WAL does not turn SQLite into a multi-writer concurrent database.

## 1. How Does SQLite Store Data and Protect Transactions?

A typical SQLite database is a single file, such as `app.db`. When a transaction modifies data, SQLite must ensure that after commit, new data is readable; if a transaction rolls back or a process/system crash occurs mid-flight, the database is not left in a half-written state.

SQLite uses a journal to achieve this. Depending on the journal mode, common auxiliary files include:

| File | Role |
| --- | --- |
| `app.db` | Main database file containing current data pages |
| `app.db-journal` | Rollback journal in rollback-journal modes; stores information needed to restore original pages |
| `app.db-wal` | Write-ahead log; stores newly written page frames, including committed data not yet checkpointed into the main file |
| `app.db-shm` | Shared memory region serving as the WAL index in WAL mode; helps connections locate frames in the WAL efficiently |

Never manually delete `-journal`, `-wal`, or `-shm` while the database is in use. In particular, the `-wal` file may hold committed transactions not yet checkpointed; deleting it at the filesystem level can cause data loss. The `-shm` file can be reconstructed, yet you should still avoid manual file tampering while connections are open.

SQLite coordinates connections using operating system locking primitives and internal structures. One connection can read while another prepares a write, yet write access is coordinated so two writers never mutate the database simultaneously.

## 2. Rollback Journal: Recording Original Pages Before Modifying the Database

The rollback journal is the traditional journaling model and commonly SQLite's default mode. Before overwriting a page in the database file, SQLite saves a copy of the original page into the journal. If the transaction rolls back or crashes before commit completes, SQLite uses that copy to restore the database file.

General workflow:

```text
BEGIN
  |
  v
Read database pages
  |
  v
Write original page copies to rollback journal
  |
  v
Modify pages in SQLite's page cache
  |
  v
At commit: acquire required exclusive access
  |
  v
Write modified pages to database file
  |
  v
Finalize journal according to journal_mode
  |
  v
COMMIT completes
```

The key invariant is that original data is safely preserved in the journal before database pages are overwritten. The journal enables recovery if writing to the main database does not finish.

### Lock States in Rollback-Journal Mode

SQLite defines five main file lock states:

- **UNLOCKED:** the connection holds no read or write locks on the database file.
- **SHARED:** the connection can read the database. Multiple connections can hold SHARED locks simultaneously.
- **RESERVED:** a connection has declared intent to write. It can still coexist with other readers' SHARED locks; only one RESERVED lock can exist at a time.
- **PENDING:** a writer is waiting for exclusive access. PENDING prevents new readers from entering while allowing existing SHARED-lock readers to finish.
- **EXCLUSIVE:** the connection holds the exclusive access needed to write database pages; no other connection may hold a SHARED lock on the file during this phase.

Simplified state transition diagram:

```text
UNLOCKED
   |
   | start reading
   v
SHARED
   |
   | request write intent
   v
RESERVED
   |
   | wait for current readers to leave
   v
PENDING
   |
   | no SHARED locks remain
   v
EXCLUSIVE
   |
   | write database and complete commit
   v
UNLOCKED
```

This is a conceptual diagram; exact state transitions and lock acquisition timing depend on read/write operations and transaction flow.

### Readers and Writers in Rollback Journal

Multiple readers can hold SHARED locks simultaneously. One writer can acquire a RESERVED lock while readers continue reading. This lets the writer prepare changes and populate the journal without immediately blocking all readers.

When reaching the commit phase to write database pages, the writer needs an EXCLUSIVE lock. If readers still hold SHARED locks, the writer must wait. Once the writer enters PENDING, new readers cannot start; once existing readers finish, the writer acquires EXCLUSIVE.

Thus, in rollback-journal mode, a write transaction can prepare changes concurrently with readers, yet the commit step requires exclusive access and can make new readers wait. Under continuous read workloads, writers may experience waits when committing.

## 3. Rollback Journal Modes

SQLite offers several rollback journal management modes. They differ primarily in how the journal file is handled after commit.

| Mode | Journal Handling | Characteristics |
| --- | --- | --- |
| `DELETE` | Deletes journal file after commit | Traditional mode and commonly the default |
| `TRUNCATE` | Keeps file but truncates it to zero length | Avoids repeated file creation/deletion |
| `PERSIST` | Keeps file and invalidates journal header | Can reduce filesystem metadata operations under repeated transactions |
| `MEMORY` | Holds rollback journal in memory | No persistent journal to recover after process crash or power loss |
| `OFF` | Disables rollback journal | Severe risk to atomicity and database corruption on error/crash during write |
| `WAL` | Uses write-ahead log instead of rollback journal | Allows readers to keep reading snapshots while writer appends to WAL |

You can select a journal mode via pragma, for example:

```sql
PRAGMA journal_mode = DELETE;
PRAGMA journal_mode = TRUNCATE;
PRAGMA journal_mode = PERSIST;
```

SQLite returns the actual mode applied. Read the pragma result instead of assuming the command succeeded. Never use `MEMORY` or `OFF` for data requiring ordinary crash recovery merely to shave I/O. `OFF` is especially dangerous because an error mid-write can leave the database corrupted.

`journal_mode` is a database-level setting, and some mode transitions cannot happen while a transaction is open or other connections are actively using the database. Configure it during initialization rather than toggling modes arbitrarily between requests.

## 4. What Is WAL?

WAL stands for Write-Ahead Logging. Instead of immediately overwriting old pages in the main database file, SQLite writes new page versions to the `app.db-wal` file. When a transaction commits, the WAL contains the frames and commit markers telling SQLite which transactions are complete.

The main database file is not necessarily updated right after every commit. A separate operation called a **checkpoint** transfers committed pages from the WAL back into the main database file.

```text
                 +------------------+
Reader ----------|  app.db (main)   |
                 +------------------+
                          ^
                          | checkpoint
                          |
Writer ---> app.db-wal ---+
            (append frames)
```

WAL changes how readers and writers interact: readers continue reading a snapshot from the main database combined with matching frames in the WAL, while a writer appends new frames to the WAL. The writer does not overwrite pages that active readers are currently reading.

## 5. How Readers See Snapshots in WAL Mode

When a read transaction begins, SQLite records a position in the WAL, often called the **end mark**. This mark defines which commits the reader's snapshot is permitted to see.

A reader looks up a page following this general rule:

1. If the WAL contains a frame for that page within the reader's snapshot, use the latest WAL version not exceeding the end mark.
2. If no matching frame exists within the snapshot range, read the page from the main database file.
3. Frames appended by writers after the end mark do not appear in the reader's current snapshot.

Consequently, an active reader continues seeing a consistent snapshot even if a writer commits new data before the reader finishes.

Example:

```text
Time 1: R1 starts reading, snapshot ends at commit C10.
Time 2: W1 writes a new transaction to WAL and commits C11.
Time 3: R1 continues querying.

R1 still reads the snapshot up to C10.
A new reader R2 can see C11.
```

This is WAL reader snapshot isolation. It does not mean R1 automatically switches to new data when a writer commits. To see new changes, the reader must end its old transaction and start a new transaction.

## 6. WAL Allows Multiple Readers, Still Only One Writer

In WAL mode:

- Multiple readers can read the database concurrently.
- One writer can append to the WAL while readers read their snapshots.
- Only one writer can write to the WAL at a time.
- Other writers must wait or receive `SQLITE_BUSY` depending on the situation and wait settings.

Diagram:

```text
R1: reads snapshot C10 --------------------- finishes
R2:       reads snapshot C10/C11 ---------------- finishes
W1:             writes WAL -> COMMIT C11
W2:                                      waits for W1 -> writes WAL
```

WAL improves concurrency mainly because readers do not have to yield read access to the main file on every commit. However, SQLite never lets two writers modify the database concurrently. If a workload performs continuous writes to the same database, writers still queue behind one another, and WAL does not remove the single-writer bottleneck.

WAL fits applications with heavy reads, short writes, and moderate writer concurrency. For write-heavy workloads, measure throughput and lock waits; a client-server database such as PostgreSQL or MySQL may be a better fit when many parallel writers are required.

## 7. Checkpointing: Moving Data from WAL Back to the Main Database

Checkpointing is the process of copying committed frames from the WAL back into their corresponding pages in the main database file. Once checkpointing satisfies the necessary conditions, SQLite can reuse or reset the WAL.

A checkpoint is not the application transaction's commit. A transaction is already committed once its commit record is written to the WAL according to the configured durability mode. Checkpointing is the consolidation step merging WAL data into the main file to bound WAL size and assist recovery.

SQLite supports four main checkpoint modes:

| Mode | General Behavior |
| --- | --- |
| `PASSIVE` | Checkpoints as many frames as possible immediately without waiting on blocking readers or writers |
| `FULL` | Waits as needed to checkpoint the entire current WAL up to the latest checkpointable point |
| `RESTART` | Like FULL, plus waits until the WAL can restart from the beginning once no readers need old contents |
| `TRUNCATE` | Like RESTART, plus attempts to truncate the WAL file to zero length |

You can trigger a checkpoint manually:

```sql
PRAGMA wal_checkpoint(PASSIVE);
PRAGMA wal_checkpoint(FULL);
PRAGMA wal_checkpoint(RESTART);
PRAGMA wal_checkpoint(TRUNCATE);
```

The pragma result returns checkpoint statistics; operational tooling should inspect the result and monitor WAL size rather than blindly firing the command and assuming every frame was transferred.

SQLite normally checkpoints automatically when the WAL reaches a configured page threshold. `wal_autocheckpoint` is configurable, though you should never disable auto-checkpointing without a dedicated worker or replacement checkpoint process.

## 8. Long-Running Readers Can Cause the WAL to Grow

A reader holding an old snapshot needs the WAL frames belonging to that snapshot. Checkpointing cannot arbitrarily overwrite or reuse frames a reader still needs. If a read transaction stays open long, checkpointing may complete only partially and the WAL cannot reset.

Example:

```text
R1: BEGIN; SELECT ...; holds snapshot C10 ---------------------------
W1:                writes and commits C11
W2:                       writes and commits C12
W3:                              writes and commits C13
Checkpoint: may be blocked by the old snapshot R1 is still holding
```

While R1 holds the old snapshot, writers keep appending to the WAL. The `-wal` file grows because checkpointing cannot complete a full reset. This is commonly called checkpoint starvation or a checkpoint blocked by a long-running reader.

Ways to mitigate this:

1. Keep read transactions short; never open a transaction and wait for user input or network calls.
2. Read in pages/batches and end the transaction once the old snapshot is no longer needed.
3. Monitor WAL file size and checkpoint outcomes.
4. Pick a checkpoint mode aligned with application latency requirements.
5. Avoid leaving cursors or result sets open long if they keep a read transaction alive.

Never delete the WAL file at the filesystem level to shrink a large WAL. Locate the reader holding the snapshot, end that transaction, and let SQLite checkpoint properly.

## 9. BEGIN DEFERRED, BEGIN IMMEDIATE, and BEGIN EXCLUSIVE

SQLite supports three common transaction modes. They govern when a transaction requests write access.

### BEGIN DEFERRED

```sql
BEGIN DEFERRED;
```

This is the default mode when using `BEGIN` without specifying a mode. It begins a logical transaction without immediately claiming read or write locks. When the first read statement runs, the transaction acquires a snapshot/read lock. When the first write statement runs, the transaction attempts to upgrade to a writer.

The advantage is not occupying the writer slot if the transaction turns out to be read-only. The drawback is that a transaction can read first and only later discover it cannot upgrade to writer because another transaction already wrote or holds write access.

### BEGIN IMMEDIATE

```sql
BEGIN IMMEDIATE;
```

This requests starting a write transaction immediately. If another writer is active, SQLite can return `SQLITE_BUSY` (or wait via the busy handler/timeout). If it succeeds, the transaction claims the writer role before performing reads and calculations.

`BEGIN IMMEDIATE` is useful when you know the transaction will write and want to detect writer contention upfront rather than reading data only to fail later on upgrade. In return, it holds the writer slot sooner, so do not use it for read-only transactions or hold it open too long.

### BEGIN EXCLUSIVE

```sql
BEGIN EXCLUSIVE;
```

In rollback-journal mode, an EXCLUSIVE transaction acquires exclusive access and prevents other connections from reading the database while held. In WAL mode, `BEGIN EXCLUSIVE` behaves similarly to `BEGIN IMMEDIATE` for readers: readers can continue reading snapshots, while only one writer is allowed.

Never use `BEGIN EXCLUSIVE` merely because the name sounds safer. It blocks readers in rollback mode and reduces concurrency. Choose the mode based on specific requirements.

### Quick Comparison

| Mode | When Locks Are Acquired | Rollback-Journal Mode | WAL Mode | Best Fit |
| --- | --- | --- | --- | --- |
| `DEFERRED` | When the first read/write statement accesses the database | Can start reading and later upgrade to write | Can start a read snapshot and try acquiring writer later | Transactions that may remain read-only |
| `IMMEDIATE` | Immediately at BEGIN | Claims writer intent; existing readers can still read | Claims writer slot; readers continue reading | Transactions guaranteed to write |
| `EXCLUSIVE` | Immediately at BEGIN | Acquires exclusive access, blocking other readers | Essentially like IMMEDIATE for readers | Cases needing exclusivity in rollback mode where blocking readers is acceptable |

## 10. SQLITE_BUSY and SQLITE_BUSY_SNAPSHOT

Because SQLite allows only one writer, applications must handle cases where write access cannot be obtained immediately.

### SQLITE_BUSY

`SQLITE_BUSY` generally means a connection could not acquire a required lock or permission because another connection holds a conflicting resource. For example:

- Another writer is executing a transaction.
- A rollback-journal transaction needs EXCLUSIVE to commit while readers have not finished.
- `BEGIN IMMEDIATE` cannot claim the writer slot because another writer is active.

Applications can configure a wait timeout:

```sql
PRAGMA busy_timeout = 5000;
```

This sets roughly a 5-second busy timeout on the current connection. Equivalent APIs exist in SQLite's C interface and JDBC driver options. A timeout does not eliminate contention; it only lets SQLite wait before returning an error. If the transaction still cannot proceed, the application must roll back and retry per policy.

### SQLITE_BUSY_SNAPSHOT in WAL Mode

A WAL-specific scenario occurs when a transaction starts reading an older snapshot, another writer commits new changes, and the older read transaction then tries to upgrade to a writer. SQLite cannot let that transaction write on top of a stale snapshot in a way that violates serializability. It can return `SQLITE_BUSY_SNAPSHOT`.

Example:

```text
T1: BEGIN DEFERRED
T1: SELECT ...       -> snapshot S0

T2: BEGIN IMMEDIATE
T2: UPDATE ...
T2: COMMIT           -> database now has snapshot S1

T1: UPDATE ...       -> SQLITE_BUSY_SNAPSHOT
```

T1 cannot merely retry the UPDATE inside the old transaction because its snapshot remains S0. The correct fix is rolling back T1, starting a fresh transaction to obtain snapshot S1, re-reading data, and recomputing the entire decision.

`busy_timeout` cannot solve a stale snapshot merely by waiting. The issue is not simply a busy writer; the current transaction needs a fresh snapshot to write validly.

### SQLITE_LOCKED

`SQLITE_LOCKED` is a separate lock error class from `SQLITE_BUSY`, typically involving conflicts within the same connection or shared-cache/table-level locking. Never lump every lock error into one generic timeout error. Check extended error codes and driver context to decide whether to roll back, close statements/cursors, or retry.

## 11. Designing Read-Then-Write Transactions

If a transaction is certain to write, `BEGIN IMMEDIATE` helps avoid reading first and then fighting for the writer slot afterward. Example:

```sql
BEGIN IMMEDIATE;

SELECT quantity
FROM inventory
WHERE product_id = 501;

UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 501
  AND quantity > 0;

-- Application verifies exactly one row was updated.
COMMIT;
```

The transaction acquires write access before reading quantity. Other writers must wait, so the transaction avoids having another writer commit between the read snapshot and the write upgrade as happens in deferred transactions.

Still, use conditions inside UPDATE and constraints such as `CHECK (quantity >= 0)` to guard inventory rules. Coordination locks do not replace business validation on the write statement.

If a transaction is read-only, use a regular read transaction rather than occupying the writer slot. A long reporting query must not use `BEGIN IMMEDIATE` because it would block all writers for the entire duration of the report.

## 12. WAL Configuration and Common Pragmas

To enable WAL:

```sql
PRAGMA journal_mode = WAL;
```

SQLite returns the effective journal mode. Run this configuration during database initialization, outside any open transaction. WAL mode persists in the database header, so subsequent connections continue using it.

Several commonly considered pragmas:

```sql
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;
PRAGMA busy_timeout = 5000;
PRAGMA wal_autocheckpoint = 1000;
```

Meaning:

- `journal_mode`: selects rollback journal or WAL.
- `synchronous`: tunes storage sync strictness and the trade-off between durability and performance.
- `busy_timeout`: wait time when encountering certain lock conflicts.
- `wal_autocheckpoint`: WAL page threshold triggering auto-checkpointing.

### synchronous in WAL Mode

Two settings commonly considered are `FULL` and `NORMAL`:

- `FULL` syncs the WAL on every commit per SQLite's durability guarantees, better protecting commits against power loss or OS crash.
- `NORMAL` still preserves database consistency, though recent transactions can be lost after a power loss because the WAL is not synced on every commit. The database can still recover to a consistent state.

Choose `synchronous` according to confirmed data-loss tolerance and storage hardware characteristics. Never pick `NORMAL` solely for faster benchmarks if business rules demand maximum durability. `OFF` or weaker journal settings require extreme caution.

Connection-scoped pragmas such as `busy_timeout`, `foreign_keys`, and connection settings must be applied per connection. Never assume a setting applied on one connection automatically applies to all connections in a pool.

## 13. WAL Does Not Fit Every Filesystem Environment

WAL relies on the WAL file and a shared-memory region to coordinate connections. Therefore, processes accessing the same WAL database must run on the same host capable of sharing memory properly. WAL is not designed for multiple machines accessing the same database over network filesystems such as NFS.

If an application places SQLite files on a network filesystem or cloud-synced folder, verify filesystem locking and shared-memory support carefully. WAL normally requires the database and auxiliary files to reside on an appropriate local filesystem.

If multiple machines need network access to the database, place SQLite behind a service on the same host or consider a client-server DBMS. Never share WAL files across hosts over a network as if they were a database server.

## 14. Backing Up a Database While Using WAL

In WAL mode, `app.db` may not yet contain the latest transactions because recent committed data still sits in `app.db-wal`. Copying only the main database file while the application is running can yield an incomplete or inconsistent backup.

Safer approaches:

- Use the SQLite Online Backup API or a SQLite-aware backup tool.
- Use the `.backup` command in the SQLite CLI when appropriate.
- Use `VACUUM INTO` in supported versions following proper operational procedures.
- If copying files manually, coordinate stopping/closing connections and checkpointing cleanly; never copy just the `.db` file alone while WAL is active.

WAL and SHM are auxiliary files whose lifecycle is managed by SQLite. When all connections close cleanly, SQLite checkpoints and cleans up auxiliary files depending on state. Never delete them manually to "free disk space."

## 15. Java/JDBC Example

SQLite is often accessed from Java via a JDBC driver. Default JDBC connections typically enable autocommit; each standalone statement becomes its own transaction. When multiple statements must succeed or roll back together, use explicit transactions.

General JDBC example:

```java
try (Connection connection = DriverManager.getConnection("jdbc:sqlite:app.db")) {
    connection.setAutoCommit(false);

    try {
        int updated;
        try (PreparedStatement statement = connection.prepareStatement(
                "UPDATE inventory " +
                "SET quantity = quantity - ? " +
                "WHERE product_id = ? AND quantity >= ?")) {
            statement.setInt(1, 1);
            statement.setLong(2, 501L);
            statement.setInt(3, 1);
            updated = statement.executeUpdate();
        }

        if (updated != 1) {
            throw new IllegalStateException("Insufficient inventory or product not found");
        }

        connection.commit();
    } catch (Exception ex) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            ex.addSuppressed(rollbackError);
        }
        throw ex;
    }
}
```

This is a standard JDBC transaction pattern; how a driver starts a transaction upon `setAutoCommit(false)` depends on the driver. Typically it starts in deferred mode when the first database-accessing statement runs.

If `BEGIN IMMEDIATE` is needed, use the transaction-mode configuration supported by your specific JDBC driver or manage transactions with SQLite syntax per driver documentation. Never issue `BEGIN IMMEDIATE` after the driver already opened a transaction via `setAutoCommit(false)`, because SQLite rejects nested transactions. Nor should you mix `connection.commit()` with explicit SQL transactions in ways unsupported by the driver.

### Connection Configuration

Example SQL pragmas executed when a connection is created:

```sql
PRAGMA busy_timeout = 5000;
PRAGMA foreign_keys = ON;
```

`foreign_keys` is a per-connection setting in SQLite, so enable it on every connection in the pool. `busy_timeout` must also be configured per connection. JDBC drivers may support these via pragma statements or driver properties.

WAL mode is typically enabled once during database initialization:

```sql
PRAGMA journal_mode = WAL;
```

There is no need to switch journal modes on every request. Once enabled, verify the return value and manage the database, WAL, and SHM files under the same path configuration.

## 16. Worker Queue Pattern in SQLite

Because SQLite has a single writer, multiple workers can read the job list concurrently, yet only one worker at a time can write state changes. You can use a conditional UPDATE to atomically claim a job:

```sql
BEGIN IMMEDIATE;

UPDATE job_queue
SET status = 'PROCESSING',
    claimed_at = CURRENT_TIMESTAMP
WHERE job_id = (
    SELECT job_id
    FROM job_queue
    WHERE status = 'READY'
    ORDER BY created_at
    LIMIT 1
)
AND status = 'READY';

COMMIT;
```

Then the application reads the claimed job and processes it outside the transaction if the job takes time. Never hold a write transaction open while calling external services. If a process crashes while a job is PROCESSING, use a lease/timeout or recovery mechanism so the job can be reclaimed.

Do not try to emulate `SKIP LOCKED` as if SQLite were a multi-writer database server. In SQLite, the single writer slot already serializes the claim step; other workers must wait or retry. Queue design must account for the engine's single-writer model.

## 17. Choosing Rollback Journal or WAL?

| Workload Characteristic | Rollback Journal | WAL |
| --- | --- | --- |
| Small app, low concurrency | Simple and suitable | Usable, though introduces WAL/SHM files and checkpointing |
| Many readers and short writers | Readers may be impacted when writers need EXCLUSIVE to commit | Readers normally keep reading snapshots while writer writes WAL |
| Many concurrent writers | Only one writer; writers can wait on readers at commit | Still only one writer; other writers wait for write slot |
| Long read transactions | Can block writers from acquiring EXCLUSIVE to commit | Can block checkpoints and cause WAL growth |
| Files on network filesystem | Depends on filesystem locking; requires caution | Unsuitable for multi-host WAL access over network filesystems |
| Backup operations | Must coordinate transactions and journal files | Must include WAL; use backup API or WAL-aware workflow |

WAL is usually the better fit for read-heavy applications needing concurrent readers and a writer on the same host. Rollback journal remains appropriate for simple workloads, small database files, or environments wanting to avoid WAL's operational requirements.

Benchmark with a realistic workload: reader count, writer count, transaction size, cursor hold times, checkpoint frequency, filesystem, and `synchronous` settings. Never pick a mode based on a single isolated insert benchmark.

## 18. Common Design Mistakes

### Thinking WAL allows multiple simultaneous writers

WAL lets readers and a writer run concurrently better, yet only one writer can write to the WAL at a time. Concurrent write transactions still serialize in line.

### Using DEFERRED for guaranteed-write transactions and hitting upgrade errors

A transaction can read a snapshot first and then fail to upgrade to writer. When you know a transaction will write, consider `BEGIN IMMEDIATE` to claim write access upfront.

### Holding read transactions open too long

Long-lived readers in WAL retain old snapshots, block checkpoints from resetting the WAL, and make the WAL file grow. Close cursors/result sets and end transactions promptly.

### Retrying only the UPDATE after SQLITE_BUSY_SNAPSHOT

The old transaction's snapshot is already stale. Roll back and re-run the entire transaction with a fresh snapshot, including re-reading and recomputing.

### Raising busy_timeout to cure every lock error

A timeout only helps wait through transient lock conflicts that clear when another connection finishes. It cannot fix stale snapshots, logical deadlocks, or infinitely held transactions. Keep transactions short, use bounded retries, and monitor errors.

### Manually deleting the WAL file

The WAL may hold committed transactions not yet checkpointed. Deleting it while the database is active can lose data or corrupt database state. Use checkpoints and the backup API.

### Placing WAL on a network filesystem

WAL depends on shared memory and proper locking on a single host. Sharing WAL files across multiple machines may be unsafe. Place the database on a supported local filesystem or use a client-server database.

### Assuming a successful flush or statement means the transaction committed

A statement can succeed inside a transaction and still be rolled back later. Treat changes as complete only after commit succeeds; if connection drops during commit, the outcome may be indeterminate and require proper recovery logic.

## 19. Workflow for Handling SQLITE_BUSY in Applications

An error-handling strategy can include:

1. Distinguish `SQLITE_BUSY`, `SQLITE_BUSY_SNAPSHOT`, and `SQLITE_LOCKED` via driver-specific error codes.
2. On `SQLITE_BUSY` when starting a write transaction, wait via busy timeout or backoff and retry the transaction if safe.
3. On `SQLITE_BUSY_SNAPSHOT`, roll back the stale read transaction, start a new transaction, and re-read data before writing.
4. On `SQLITE_LOCKED`, inspect unclosed cursors/statements, shared-cache usage, or intra-connection lock conflicts; never retry blindly.
5. Cap retry attempts and add jitter so colliding requests do not retry in lockstep.
6. Keep transactions short and never perform network I/O while holding the writer slot.
7. Ensure retries do not repeat external side effects; use idempotency keys or an outbox if needed.

Never retry indefinitely. If the workload experiences constant writer contention, raising timeouts may just make requests stall longer. Shorten transaction hold times, batch writes sensibly, or move to a client-server DBMS if parallel write demands exceed SQLite's capabilities.

## 20. Testing the Read/Write Model

To test journal modes, use at least two independent connections and control when transactions start, read, write, and commit.

### Testing rollback-journal mode

1. Set `PRAGMA journal_mode = DELETE`.
2. Open R1 and start a read transaction; run a SELECT to hold a SHARED lock.
3. Open W1 and start a write transaction; update a row to claim preparatory write access.
4. Attempt to commit W1 while R1 stays open.
5. Observe W1 waiting or receiving `SQLITE_BUSY` when needing exclusive access.
6. Finish R1 and let W1 commit again per retry policy.

### Testing WAL reader snapshots

1. Set `PRAGMA journal_mode = WAL`.
2. R1 starts a transaction and reads the initial value.
3. W1 updates the same row and commits.
4. R1 reads again in the same transaction and confirms it still sees the old snapshot.
5. Finish R1, open a new transaction R2, and confirm R2 sees the new value.

### Testing BUSY_SNAPSHOT

1. R1 starts a deferred transaction and reads a row.
2. W1 updates that row and commits.
3. R1 tries to update based on the old snapshot.
4. Confirm the driver reports the appropriate snapshot/busy error.
5. Roll back R1, start a new transaction, re-read, and recompute.

### Testing checkpoints

1. Open a long read transaction in WAL mode.
2. Run multiple short write transactions so the WAL grows.
3. Run a checkpoint and observe checkpointed frame counts and remaining frames.
4. Close the long reader.
5. Run checkpoint again and verify the WAL can now be processed/reset as expected.

Run tests on a filesystem and SQLite version matching deployment. Timeout behavior, checkpointing, and extended error codes can vary by SQLite version, JDBC driver, and connection settings.

## 21. Key Points to Remember

- SQLite uses journals to protect transactions; rollback journals save old pages, while WAL writes new pages to a log file before checkpointing to the main database.
- Rollback-journal mode uses SHARED, RESERVED, PENDING, and EXCLUSIVE lock states to coordinate readers and writers; writers need exclusive access during database writes at commit.
- `DELETE`, `TRUNCATE`, and `PERSIST` differ in how they manage the rollback journal file; `MEMORY` and `OFF` weaken crash recovery.
- WAL lets multiple readers keep reading snapshots while a writer appends to the WAL, yet SQLite still allows only one writer at a time.
- A reader in WAL holds an end mark/snapshot; it does not automatically see new commits until the old read transaction ends and a new one begins.
- Checkpointing copies committed frames from the WAL back to the main database file. Long-lived readers can block checkpoints and inflate WAL size.
- `BEGIN DEFERRED` delays acquiring locks; `BEGIN IMMEDIATE` claims the writer slot right away; `BEGIN EXCLUSIVE` blocks readers in rollback mode but behaves similarly to IMMEDIATE in WAL mode.
- `SQLITE_BUSY_SNAPSHOT` requires rolling back and starting a fresh transaction; waiting or retrying a statement on the stale snapshot cannot succeed.
- `busy_timeout` helps absorb brief lock waits but does not replace bounded retries and short transactions.
- WAL requires shared memory and proper locking on a single host; never share WAL files directly across machines over a network filesystem.
- When backing up in WAL mode, include data still in the WAL; use the Online Backup API or SQLite-aware tooling.
- In Java/JDBC, use explicit transactions, close statements/cursors, configure pragmas per connection, and verify which transaction mode the driver actually uses.
