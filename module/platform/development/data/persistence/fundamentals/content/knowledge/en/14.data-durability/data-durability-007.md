# Append-Only, Overwrite, and the Risk of Partial Records

An application can process a write call successfully in Java and still lose data or read incomplete contents after power loss. The cause lies not merely in whether the write call itself was right: the operating system has buffers, storage devices have their own write units, filesystems have metadata update mechanisms, and the application itself can die midway through writing a record.

In the **Data Durability** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, two fundamental strategies must be distinguished:

- **Append-only:** places new data at the end of a sequence of records; older data remains intact until a cleanup or compaction process replaces it.
- **In-place overwrite:** updates bytes or data pages at an existing location.

Each strategy brings different strengths and risks. **Append-only does not automatically guarantee a record is written completely, durably, or recoverably.** Conversely, **overwriting does not mean unsafe**: many DBMSs protect data-page writes using write-ahead logs (WAL), checksums, copy-on-write, or other recovery mechanisms.

This lesson explains why records can suffer *partial/torn writes*, how to detect incomplete data, how to choose a recovery point, and how Java coordinates with storage layers to confirm write outcomes.

## 1. Two Ways to Update State

Suppose a system stores the balance of account 42, initially 1,000, and after a valid transaction it increases to 1,250. There are at least two representations:

**In-place overwrite** replaces the old value in one storage region:

```text
Before: [account=42 | balance=1000 | ...]
                     |
                     v
After:  [account=42 | balance=1250 | ...]
         (same storage location)
```

**Append-only** appends a record describing the new state or event:

```text
[account=42 | balance=1000]
[account=42 | balance=1250]  <- new record at end

Or an event log:
[account=42 | credit=250 | eventId=abc]
```

In the second model, recovering state requires rules to determine which records are valid and in what order to apply them. If storing credit/debit events, replaying the same event twice must be prevented. If storing state snapshots, version numbers or write order are needed to identify the latest value.

| Aspect | Append-only | In-place overwrite |
| --- | --- | --- |
| Primary operation | Appends new data chunks to end of log or segment | Modifies existing pages/bytes |
| Old data | Typically preserved for recovery/audit until cleanup | May be replaced; needs logs or copies to recover |
| When write is interrupted | May leave an **incomplete trailing record** | May leave **old page, new page, or mixed content** |
| Reading latest state | May require rebuilding an index, reading snapshots, or compacting | Often convenient for direct lookup by position/key |
| Cost | Log grows continuously; requires retention/compaction/checkpointing | Can cause random writes, page copies, fragmentation, and recovery overhead |
| Safety | Requires framing, validation, synchronization, recovery | Requires atomic update protocols or WAL/COW protection |

This difference concerns **how writes are organized**, not the ultimate level of guarantee. A sound design must answer: if power fails at any step, what state will the system observe?

## 2. What Is a Partial or Torn Record?

A logical record can span hundreds or thousands of bytes. However, a single `write` call does not necessarily correspond to **one durable, atomic operation** on the storage device. Writing can be interrupted by abrupt process termination, memory/device faults, I/O errors, or power loss.

Suppose a record format has three parts: length, payload, and checksum.

```text
Intended record:
  [ length = 100 ][ payload = 100 bytes ][ checksum = 4 bytes ]

After failure:
  [ length = 100 ][ payload = 37 bytes ] ... EOF

Or:
  [ length = 100 ][ payload with corrupted bytes ][ checksum ]
```

Cases to distinguish:

1. **Partial write:** only part of the bytes the application wanted to write was transferred by an I/O call. APIs usually return how many bytes were actually written; the program must check and loop until all bytes are written or an error occurs.
2. **Torn record:** after a failure, the bytes of a logical record are inconsistent—for instance, part reflects new state and part reflects old state, or the checksum mismatches. A logical record is often larger than the atomic write unit actually provided by the device/filesystem.
3. **Torn page:** a DB data page spanning multiple blocks/sectors is not updated atomically; after a crash, the page can contain pieces from two different writes.
4. **Lost but acknowledged write:** if the application reports success right after data enters buffers, a crash can lose data not yet forced down to storage capable of preserving durability.
5. **Corruption:** all bytes are present, yet contents are damaged; checking length or reading to EOF is insufficient to prove valid contents.

**The atomic write unit does not equal the application’s record size.** Nor can you assume a `write()` call, an `UPDATE` statement, a sector, or a 4 KiB/8 KiB page is atomic across all filesystems, devices, and configurations. A DB can provide transaction-level atomicity via its own protective mechanisms, even when physical writes are not atomic.

## 3. Append-Only: Preserving a Valid Prefix, Handling Incomplete Tails

Suppose a file contains three valid records and the process stops while appending the fourth:

```text
Offset 0
  |
  v
  +---------+---------+---------+--------------------+
  | R1 OK   | R2 OK   | R3 OK   | R4 missing bytes   |
  +---------+---------+---------+--------------------+
                                ^
                                valid prefix ends here
```

If each record is self-describing, a reader can verify records sequentially and pinpoint the **end of the valid prefix**. In a simple single-writer, append-only log without interleaved writes, an incomplete record at the end of the file can be treated as uncommitted log data. On restart, the application can discard the incomplete tail and continue appending.

However, caution is essential:

- A checksum error in the **middle** of a file may indicate corruption of previously valid data, rather than an incomplete final record. Never automatically skip bytes and continue as if nothing happened.
- If **multiple writers** append concurrently without synchronization protocols, bytes from two records can interleave or logical ordering can break.
- If a file holds a record with all bytes written yet **not durably synced**, a crash can lose or damage the tail; checking up to EOF alone does not confirm a commit boundary.
- After detecting an incomplete tail, **you must repair/truncate to the valid offset** under exclusive ownership before the next append. Appending straight after a broken tail prevents sequential scanners from reliably reaching new records.

Append-only enables a clean recovery strategy—**valid prefix recovery**—yet cannot rest on assuming "everything appended is automatically safe."

## 4. Designing a Verifiable Record Format

When writing your own log file, never concatenate plain text lines without defining record boundaries and error detection. A minimal *framed record* can contain:

```text
  4 bytes       4 bytes        4 bytes         N bytes         4 bytes
+----------+-------------+---------------+----------------+------------+
| MAGIC    | VERSION     | PAYLOAD_LEN   | PAYLOAD        | CRC32C     |
+----------+-------------+---------------+----------------+------------+
         \______________________________________________/
                    data covered by checksum
```

Meaning:

- **`MAGIC`:** format identifier helping detect unexpected headers; not an encryption mechanism or proof of authenticity.
- **`VERSION`:** supports future schema/format evolution; readers must check supported versions.
- **`PAYLOAD_LEN`:** tells how many bytes to read. Always bound the maximum size before allocating memory; never trust an anomalous length value.
- **`PAYLOAD`:** record body, such as an event carrying an ID, type, and needed data.
- **`CRC32C`:** detects many accidental byte errors across header and payload; **does not** defend against intentional tampering. If logs must resist malicious modification, use MACs/signatures or appropriate security controls.

Including the header in the checksum is crucial because a corrupted length can cause readers to lose framing alignment. Real-world logs may also require **sequence numbers/LSNs**, transaction IDs, record types, retention bounds, commit flags, and schema versions. Even a well-structured record still requires a protocol defining **which records are eligible to be considered committed**.

### Simple Recovery Read Algorithm

For a log file owned by **a single writer**, unmodified in the middle, using the framed format above, an illustrative algorithm:

```text
lastValidOffset = 0
while not at EOF:
    read MAGIC, VERSION, PAYLOAD_LEN
    if EOF mid-header:
        report "incomplete tail", stop at lastValidOffset
    if invalid magic/version or length exceeds limit:
        report "possible log corruption", do not arbitrarily skip bytes
    read PAYLOAD_LEN bytes and CRC32C
    if EOF mid-payload/checksum:
        report "incomplete tail", stop at lastValidOffset
    if checksum mismatches:
        report "corrupted record", investigate/restore from replica or backup
    process valid record in order
    lastValidOffset = position immediately after record

after accepting recovery state and holding exclusive file ownership:
    truncate only a clear short-byte tail down to lastValidOffset
    sync metadata change if required by protocol
    reopen for appending
```

This is a **mental framework**, not a full DB recovery protocol. For instance, if only the final record has a full length yet a bad checksum, checksum alone cannot distinguish a mid-write crash from corruption of old data. Clear policies are needed: halt service and reconcile, restore from replicas, or use supplementary commit/checkpoint records. Never silently treat every checksum mismatch as "deletable tail."

## 5. Java `FileChannel`: Writing All Bytes and Requesting Synchronization

The example below writes a record to an **illustrative log file** framed with `MAGIC + VERSION + LENGTH + PAYLOAD + CRC32C`. It uses Java 17+, bounds payload size, and calls `FileChannel.force(true)` to ask the OS to sync file data/metadata. The example assumes **one process owns the log file**, all writers honor the same locking mechanism, and tail recovery already ran before appending.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.zip.CRC32C;

public final class FramedEventLog {
    private static final int MAGIC = 0x45565431; // "EVT1"
    private static final int VERSION = 1;
    private static final int HEADER_BYTES = 3 * Integer.BYTES;
    private static final int CHECKSUM_BYTES = Integer.BYTES;
    private static final int MAX_PAYLOAD_BYTES = 1024 * 1024;

    private FramedEventLog() {}

    public static void append(Path path, byte[] payload) throws IOException {
        if (payload == null || payload.length > MAX_PAYLOAD_BYTES) {
            throw new IllegalArgumentException("Invalid payload");
        }

        ByteBuffer frame = ByteBuffer.allocate(
                HEADER_BYTES + payload.length + CHECKSUM_BYTES);
        frame.putInt(MAGIC);
        frame.putInt(VERSION);
        frame.putInt(payload.length);
        frame.put(payload);

        CRC32C crc = new CRC32C();
        crc.update(frame.array(), 0, HEADER_BYTES + payload.length);
        frame.putInt((int) crc.getValue());
        frame.flip();

        try (FileChannel channel = FileChannel.open(
                    path, StandardOpenOption.CREATE, StandardOpenOption.WRITE);
             FileLock ignored = channel.lock()) {
            // Precondition: startup already read/recovered the log
            // and handled any incomplete tail.
            channel.position(channel.size());
            while (frame.hasRemaining()) {
                int written = channel.write(frame);
                if (written <= 0) {
                    throw new IOException("Unable to continue writing record");
                }
            }
            // Request pushing file data and metadata down to storage.
            channel.force(true);
        }
    }
}
```

Clarifying easily misunderstood lines:

1. **`while (frame.hasRemaining())`:** a single `FileChannel.write` may write fewer bytes than requested. Looping until all bytes are written is required to complete the record at the API layer.
2. **`FileLock`:** constrains cooperative writers sharing the file under the same locking scheme. Protection varies by OS and filesystem; do not assume it stops uncooperative writers, or that locking on network drives behaves identically to local drives.
3. **`channel.position(channel.size())`:** seeks to end of file **while holding the lock**. Any process ignoring locks can still break sequential appending. Do not mistake this for a lock-free multi-writer append protocol.
4. **`force(true)`:** requests syncing **file** data and metadata within OS/device capabilities. It does not turn a sequence of bytes into an atomic operation, nor protect against faulty firmware, unsafe hardware caches, or storage failing to uphold its contract.
5. **Mid-flight error:** if `write` or `force` throws `IOException`, the file may already have grown or hold a partial record. Callers **must not confirm the record as durable**, and reopening must run verification/recovery before appending further.

If the file was **newly created**, durability of its directory entry may also require syncing the containing directory, depending on filesystem and OS. Java offers no cross-platform directory sync guaranteed everywhere; systems with strict durability needs must verify target platform behavior.

This example focuses on the **write path**. Production log-based applications must build the read path, recovery, concurrency management, versioning, commit markers/transaction boundaries, duplicate-write protection, and log compaction/cleanup. When using PostgreSQL, MySQL, or another transactional DB, prefer the DB’s built-in commit protocol instead of replacing it with a hand-rolled append file.

## 6. Syncing to Storage and Success Acknowledgement Milestones

There are at least four distinct milestones when an application issues a write:

```text
Application creates record
   |
   +-- (1) Places data into application buffer
   |
   +-- (2) write call returns: bytes accepted by OS
   |
   +-- (3) fsync/FileChannel.force or DB protocol acknowledges sync
   |
   +-- (4) Application returns "success" to caller
```

Depending on durability requirements, point **(4)** should be tied to a clear criterion such as "commit acknowledged by the DB per required durability settings" or "log record synced per protocol." Reaching step (2) alone does not establish power-loss survival.

| Failure timing | What must not be assumed |
| --- | --- |
| Before calling write | No reason to believe the record appeared. |
| After `write` returns, before sync | Cannot guarantee the record survives power loss, even if storage might retain it. |
| While `force` or DB commit is running | Outcome may be **uncertain** to the app; recovery/reconciliation needed before retries with business effects. |
| After sync/commit succeeds per configuration | Basis exists under storage guarantees, yet hardware faults, sync scope, replication, and specific settings still apply. |

**Atomicity** and **durability** are separate properties. Atomicity addresses whether a logical group of changes appears completely or not at all after recovery; durability addresses whether committed changes persist across failures covered by the model. Even a successfully `force`d record may still need torn-record detection if faults occur on other writes or if devices lack atomicity.

### Group Commit and Latency

Syncing every single record can increase latency and lower throughput. Many systems batch commits to share a single durable flush (*group commit*). This strategy must define precisely **which records are acknowledged** after each sync. Returning success before the batch flushes means accepting a data-loss window. Any such trade-off must be measured and agreed upon against business requirements.

## 7. In-Place Overwrite: Safe Thanks to Recovery Protocols

Directly overwriting a large data structure risks a crash occurring after some bytes changed but before all related portions finished writing:

```text
Initial page:  [ Old header | Old data | Old checksum ]
Desired page:  [ New header | New data | New checksum ]
Crash midway:  [ New header | Old data | Old checksum ]
```

Without checksums or change logs, an application can read mixed state without noticing. Overwriting the sole copy without preserving prior state can leave data unrecoverable.

Two common families of solutions:

**A. Write-ahead logging (WAL)**

1. Write a log record describing the change or redo/undo info.
2. Ensure required log records are synced under the write-ahead rule **before** the related data page is flushed.
3. On commit acknowledgement, the DBMS ensures necessary commit/log info is durable per policy.
4. After a crash, recovery uses logs and related metadata to determine which changes to replay or discard. Specific details vary by engine.

```text
Transaction writes data
      |
      +--> WAL record --sync--> durable log
      |                           |
      +--> data page may flush <--+
      |
      +--> commit record / commit protocol
                                 |
                    Crash -> recover from WAL + pages
```

WAL **does not mean all business data is stored append-only forever**. The DB can still overwrite data pages in place, while logs recover operations not yet fully reflected in those pages.

**B. Copy-on-write (COW), shadow paging, or write-new-file-and-replace**

Rather than mutating the old copy immediately, the system writes a new version, checks/syncs it, and updates a reference or metadata pointer to the new version. For small config files, the common pattern is:

```text
1. Write state.tmp on the same filesystem.
2. Flush and sync state.tmp.
3. Rename/replace state.tmp -> state.dat via an operation
   supported atomically for visibility by the platform.
4. Sync parent directory if needed and supported for
   durability of the rename.
```

This is **a protocol to verify**, not merely calling `Files.move(..., ATOMIC_MOVE)` and assuming power-loss immunity. Atomic rename generally protects readers from seeing half-written files; post-crash durability of the new file and directory entry is a separate question. Filesystems, OSs, and replacing existing targets can impose varying restrictions.

| Technique | Which risk does it reduce? | Key limitations |
| --- | --- | --- |
| Framed append + checksum | Detects truncated/corrupted records; preserves valid prefix in suited models | Does not replace commit protocols and syncing; logs can grow large |
| WAL | Enables transaction state recovery when data pages are unsynced or torn, per engine design | Must uphold log/page ordering, commit, and recovery rules; settings can lower durability |
| COW / shadow paging | Preserves old copy while writing new copy; flips pointer per protocol | Write amplification and metadata overhead; must handle crashes at pointer swap |
| Doublewrite buffer | Aids restoring torn data pages via safer page copies | Requires engine to manage write ordering and recovery accurately |
| Backups and replication | Recovers from device failure, accidental deletes, or wide outages per solution scope | Does not make single commits atomic; replicas copy bugs and backups have RPO |

## 8. Java Transactions: Do Not Confuse DB Commit with Writing a File

When Java uses JDBC to update multiple tables in one transaction, delegate atomicity/durability to the DB under the chosen settings:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class BalanceRepository {
    public void transfer(Connection connection, long fromId, long toId,
                         BigDecimal amount) throws SQLException {
        // Transaction lifecycle is managed by the caller.
        try (PreparedStatement debit = connection.prepareStatement("""
                UPDATE accounts
                SET balance = balance - ?
                WHERE account_id = ? AND balance >= ?
                """);
             PreparedStatement credit = connection.prepareStatement("""
                UPDATE accounts
                SET balance = balance + ?
                WHERE account_id = ?
                """)) {
            debit.setBigDecimal(1, amount);
            debit.setLong(2, fromId);
            debit.setBigDecimal(3, amount);
            if (debit.executeUpdate() != 1) {
                throw new SQLException("Unable to debit source balance");
            }

            credit.setBigDecimal(1, amount);
            credit.setLong(2, toId);
            if (credit.executeUpdate() != 1) {
                throw new SQLException("Unable to credit target balance");
            }
        }
    }
}
```

The service layer must begin a transaction before calling `transfer`, call `commit` once all steps succeed, and `rollback` on failure. The repository method above **does not confirm commit itself**; it also assumes callers validated `amount > 0`, `fromId != toId`, and transaction authorization. A real transfer system also needs unique business keys, idempotency, and ledgers to handle retries or uncertain commit outcomes.

If the transaction commits yet the application hits a connection error before receiving the reply, you cannot simply conclude "unwritten" from the exception and rerun the transfer. For financial operations, look up status via a unique request identifier or use a designed idempotent workflow.

Similarly, appending a line to a separate log file **does not automatically become part of the JDBC transaction**. For example:

```text
1. UPDATE orders table in DB
2. Append "ORDER_PAID" to a separate log file
3. COMMIT DB transaction
```

If it crashes after step 2 before step 3, the log file may contain `ORDER_PAID` even though the DB rolled back. Reversing the order means crashing after DB commit before appending omits the event. When DB data and external events must stay consistent, consider a **transactional outbox** or appropriate coordination protocol. Calling `force()` on a file and `commit()` on a DB separately does not form an atomic distributed transaction.

## 9. Power-Loss Scenarios and Recovery Decisions

Consider a payment log with confirmed records `P1`, `P2` while the application appends `P3`. A reliable recovery procedure must handle:

| Observed state after restart | Appropriate action | What to avoid |
| --- | --- | --- |
| First two records valid, EOF inside `P3` header | Identify short-byte tail, check commit markers, handle tail per protocol | Do not treat `P3` as durable just because header bytes exist |
| `P3` header valid, payload missing bytes | Stop at valid prefix; if policy permits, truncate under exclusive lock | Do not append new records after an incomplete payload |
| `P3` payload and checksum complete, checksum valid | Check commit marker/LSN and ack policy before deciding to apply | Do not infer from checksum alone that the business transaction committed |
| `P2` checksum fails in previously confirmed region | Report data corruption; restore from replica/backup or designed repair | Do not silently skip `P2` and proceed as if healthy |
| DB commit returned no reply due to dropped network | Reconcile via idempotency key/DB state before retrying | Do not conclude rolled back or committed solely from timeout |

Operationally, establish **RPO** (maximum acceptable data loss on failure), **RTO** (acceptable recovery duration), backup methods, independent copy counts, and restore verification. One durable write on a single disk still fails to protect against server fires, whole-zone loss, or accidental deletions propagating to replicas.

## 10. Practice Exercises

### Exercise 1: Comparing Append and Overwrite

An application has two file-update designs:

```text
A. App overwrites 8 KiB of old data in place.
B. App appends a new 8 KiB record to the end of a log.
```

Power fails midway. Explain why **both A and B require error detection**, yet B typically offers an easier-to-identify valid record prefix. What additional information is needed to know which data was acknowledged?

**Hint:** consider bytes written, record boundaries, checksums, flush rules, commit milestones, and whether multiple writers exist.

### Exercise 2: Finding Flaws in a Java Write Snippet

```java
channel.write(buffer);
return true;
```

**Question:** what conditions are missing if `true` means the record was durably saved?

**Answer:** must loop until the buffer has no remaining bytes; define framing/checksum checks and recovery; synchronize using an appropriate mechanism; prevent interleaved writers; define acknowledgement milestones and handle `IOException`/uncertain outcomes. Returning from `write` does not guarantee survival across power loss.

### Exercise 3: Recovering a Log

```text
[R1: valid][R2: valid][R3: only half payload written] EOF
```

**Question:** where should the scanner stop? What must happen **before the next append**? If `R2`’s checksum fails, is it acceptable to truncate from `R2` onward?

**Answer:** assuming a single-writer append-only log, the scanner stops at the end offset of `R2`. Once recovery policy is confirmed and under an exclusive lock, remove the incomplete tail before appending. If `R2` fails checksum inside confirmed data, treat it as a data integrity error requiring investigation/restore; do not arbitrarily erase confirmed history.

### Exercise 4: Checking a New-File Write Protocol

You update a critical config file by writing `settings.tmp` and calling `Files.move(tmp, target, ATOMIC_MOVE)`.

**Question:** what is still missing to guarantee power-loss survival?

**Answer:** check whether the temp file data was synced; whether rename/replace is supported and atomic on that exact filesystem; whether parent directory metadata must be synced for the new name to survive; and how to recover on failure at each step.

### Data Durability Design Checklist

- Have you defined the **logical record**, size limits, format version, checksums, and short-byte record handling?
- Have you distinguished **writing all bytes**, **syncing to storage**, and **business commit**? Which milestone lets the application return success?
- After a crash, is there an algorithm to find the valid prefix and rules distinguishing mid-log corruption from an incomplete tail?
- Do all writers obey the same locking/ordering mechanism and run recovery before appending further?
- For in-place updates, are WAL/COW/doublewrite/backups or equivalent recovery protocols present?
- When updating both a DB and another system, is there protection against divergent states and duplicate retries?
- Have you simulated faults **before write, mid-write, before sync, during commit, and after commit**, plus tested backup restores?

**Conclusion:** Append-only helps preserve history and locate valid record prefixes, while in-place overwrite updates state directly at the cost of protecting old data across crashes. Neither approach solves **partial records, commit acknowledgement, and data durability** by itself. Correctness depends on a consistent protocol uniting **write framing, error detection, sync ordering, recovery, and handling uncertain outcomes**.
