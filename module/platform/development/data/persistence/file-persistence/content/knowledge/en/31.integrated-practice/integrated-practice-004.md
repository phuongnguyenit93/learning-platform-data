# Detecting Two Concurrent Update Requests for the Same Object

A file repository can work properly when only one request writes data, yet lose updates when two requests modify the same object concurrently. A common scenario occurs when two clients both read a record at version 7. Client A changes the email address, while Client B changes the phone number. Both send the full modified object to the server. If each request simply reads the file, modifies it in memory, and overwrites the file, the later request can wipe out the earlier request's changes.

This is the lost update problem. Writing a file via a single atomic replacement only protects readers from seeing a half-written file; it does not protect two writers from overwriting each other's results. The repository must detect that both requests are based on the same version, check the version at commit time, and allow only one request to advance version 7 to version 8. The other request must receive a conflict, re-read the latest data, and decide how to reapply its changes.

This integrated lab builds a per-object file repository with monotonically increasing versions, checksums, per-object locking, and safe replacement writes. Learners will design the request contract, implement the critical section, handle conflicts and retries, distinguish duplicate requests from concurrent updates, and test with two threads and two processes.

## 1. Practice Scenario

A customer profile application stores each customer in its own file. Customer `C-104` currently has:

~~~json
{
  "id": "C-104",
  "version": 7,
  "name": "Nguyen An",
  "email": "an@example.test",
  "phone": "0900000000"
}
~~~

Two clients both fetch version 7:

- Client A changes email to `an.new@example.test`.
- Client B changes phone to `0911111111`.

Both requests send `expectedVersion = 7`. If the server does not detect contention, the execution schedule might look like:

~~~text
Client A                     Client B
--------                     --------
GET C-104 -> version 7
                             GET C-104 -> version 7
PUT email, based on v7
read file v7
                             PUT phone, based on v7
                             read file v7
write file v8 with new email
                             write file v8 with new phone
                             overwrite A's update
~~~

The final result retains only the new phone number; A's email change is lost. Both requests might have received success responses even though one change is no longer in the file.

The correct behavior must be:

~~~text
Client A                     Client B
--------                     --------
GET -> version 7
                             GET -> version 7
PUT expectedVersion=7
acquire object lock
read version 7
write version 8
release object lock
                             acquire object lock
                             read version 8
                             expected 7 != actual 8
                             return CONFLICT
~~~

Only one request commits version 8. The other receives the current version so the client can merge or ask the user to resolve it.

## 2. Objectives and Completion Criteria

After this lab, learners should be able to:

- Explain lost updates and why atomic file replacement alone does not prevent them.
- Include the object's version in the durable record.
- Require clients to send `expectedVersion` on updates.
- Check `expectedVersion` inside the same locked region as reads and writes.
- Coordinate threads within the JVM and other processes accessing the store.
- Write candidates via temp files and publish via atomic replacement per filesystem capabilities.
- Return an explicit conflict when the version has changed.
- Distinguish stale updates from retries of the same request.
- Test concurrently to prove only one request wins when both use the same `expectedVersion`.

## 3. Distinguishing Three Mechanisms

| Mechanism | Problem Solved | Problem Not Solved |
|---|---|---|
| Atomic replace | Readers never see the target file mid-write when supported by provider | Does not prevent lost updates between two writers |
| Version check | Detects requests based on a stale copy | If check and write are not protected together, races remain |
| Lock/serialization | Ensures one writer performs read-check-write-publish at a time within lock scope | Does not detect clients sending data based on an old version without `expectedVersion` |

The repository must combine version checking and coordination. Atomic replacement protects file visibility integrity; locking protects the critical section; versioning protects the client's update intent.

## 4. Designing the Request Contract

The client must send the version it read when constructing its change:

~~~json
{
  "id": "C-104",
  "expectedVersion": 7,
  "changes": {
    "email": "an.new@example.test"
  }
}
~~~

The server does not trust a client-supplied version as the new version. It uses the value strictly as a precondition: update only if the current version in the repository still equals `expectedVersion`.

After committing, the repository computes:

~~~text
newVersion = currentVersion + 1
~~~

Never take the new version from the request body. If clients could choose versions themselves, two clients could write the same version or move versions backward.

## 5. Version as Durable Data

The version must be persisted together with the object content in the same record:

~~~text
record:
  magic
  formatVersion
  objectId
  objectVersion
  payloadLength
  payload
  checksum
~~~

When reading:

1. Check magic and format version.
2. Check that length is within bounds.
3. Read the full payload and checksum.
4. Verify the checksum.
5. Verify `objectId` matches the requested object.
6. Return the payload along with `objectVersion`.

Never store the version in a separate file and update the payload in another file without a transaction. If the version advances without the payload changing, or the payload changes without the version advancing, conflict detection becomes unreliable.

## 6. Versions Must Increase Monotonically

For each object, the version is an integer incremented on every commit:

~~~text
v7 -> v8 -> v9 -> v10
~~~

Never use timestamps as versions because two requests can share a timestamp, clocks can skew, or system time can move backward. Use `long` and `Math.addExact` to detect overflow instead of silently wrapping around to negative numbers.

Do not reset the version to 1 when deleting and recreating the same object ID. To delete, write a tombstone with a new version; to recreate, continue advancing the version or issue a new incarnation ID. This prevents ABA anomalies where an object disappears and reappears with the same ID/version, tricking an old client into modifying the wrong instance.

## 7. One File Per Object Storage

A simple layout:

~~~text
store/
  objects/
    8f...a2.record
    b1...9c.record
  locks/
    8f...a2.lock
    b1...9c.lock
  staging/
~~~

Filenames are derived from a hash of the object ID rather than using client-supplied IDs directly. This prevents path traversal and path character limitations. The record must still store the original object ID to verify that the hashed filename points to the expected object.

Lock files are stable per object ID. Never delete and recreate a lock file while another process might hold the lock, as two processes could lock two different file objects.

If the store has only one writer, a single store-wide lock may be used. Per-object locking increases concurrency because updating `C-104` does not block updating `C-205`. In return, lock naming, cleanup, and testing are more complex.

## 8. Path of an Update Request

~~~text
HTTP / application request
          |
          v
validate object ID and expectedVersion
          |
          v
acquire JVM lock for object
          |
          v
acquire stable interprocess file lock
          |
          v
read and verify current record
          |
          v
compare expectedVersion
      /           \
 mismatch         match
    |                |
    v                v
 return conflict   apply mutation
                       |
                       v
                 increment version
                       |
                       v
                 serialize + checksum
                       |
                       v
                 write sibling temp
                       |
                       v
                 force temp
                       |
                       v
                 atomic publish
                       |
                       v
                 return new version
~~~

The lock must span reading the version, comparing, building the new state, and publishing. Locking only the write step still allows two requests to read version 7 and sequentially write two candidates derived from version 7.

## 9. Critical Section Must Include Both Check and Commit

The following code is unsafe:

~~~java
StoredObject current = repository.read(id);
if (current.version() == expectedVersion) {
    repository.write(updated);
}
~~~

Between `read` and `write`, another request can commit. When the first request resumes, its version condition is stale, yet it still writes.

Logically correct flow:

~~~text
LOCK
  READ CURRENT
  CHECK EXPECTED VERSION
  BUILD NEXT VERSION
  WRITE TEMP
  FORCE TEMP
  PUBLISH
UNLOCK
~~~

This forms a single critical section. If serialization is very expensive, some data preparation can occur outside the lock, but you must re-read the version and verify the base version under the lock before publishing. Never skip the recheck step.

## 10. Optimistic Concurrency and Pessimistic Locking

These two concepts are often combined:

**Optimistic concurrency control**

- Client reads the version.
- Client sends `expectedVersion` when updating.
- Server commits only if the version has not changed.
- If the version differs, return conflict.

**Pessimistic locking**

- Writer acquires a lock before reading and modifying.
- Other writers must wait or receive busy.
- The lock is held until commit state is settled.

Version checking detects stale clients. Locking ensures check-and-publish cannot be interleaved. In a multi-process file repository, both are required unless the architecture has a single-writer queue enforcing serialization.

## 11. Distinguishing Stale Updates from Duplicate Requests

Two requests can look similar on the surface yet mean different things:

| Situation | Meaning | Handling |
|---|---|---|
| Two distinct requests with the same `expectedVersion` | Concurrent update contention | One commits, the other conflicts |
| Same request retried due to timeout | First attempt may already have committed | Use idempotency key to look up/return prior result |
| Client sends old `expectedVersion` after another committed | Client is stale | Return conflict and new version |
| Client sends same idempotency key with different payload | Improper key reuse | Return idempotency conflict |

Do not treat every conflict as a duplicate. Do not treat every retry as a new mutation.

## 12. HTTP Contract with ETag and If-Match

An API can return the version as an `ETag`:

~~~http
GET /customers/C-104

HTTP/1.1 200 OK
ETag: "C-104-v7"
Content-Type: application/json
~~~

The client sends a conditional update:

~~~http
PUT /customers/C-104
If-Match: "C-104-v7"
Content-Type: application/json
~~~

If the version is still 7, the server commits version 8 and returns the new `ETag`. If the version is already 8, the `If-Match` precondition fails; the API can return `412 Precondition Failed`. If conflict is expressed as a body business rule rather than an HTTP precondition, `409 Conflict` may also be appropriate.

Never check `ETag` only in the HTTP controller before calling the repository. The repository must still accept `expectedVersion` and verify it inside the critical section, because a controller-level check can become stale immediately afterward.

## 13. Merge Rules After Conflict

When a client receives a conflict, do not automatically resubmit the entire old payload with the new version. Doing so can overwrite changes the client has not seen.

A safe flow:

1. Receive conflict and the current version.
2. Fetch the latest object.
3. Compare fields modified by the client against fields changed on the server.
4. If fields do not conflict and business rules allow, merge.
5. Submit a new update with the new `expectedVersion`.
6. If conflict recurs, retry up to a limit or ask the user to resolve.

For example, A edits `email`, B edits `phone`. Those two fields are independent and can be merged into an object containing both changes after B reads version 8. If both A and B edit `email`, business rules or the user must decide the final value.

## 14. Do Not Use Locks to Hide Conflicts

If the server locks and runs two requests sequentially without checking `expectedVersion`, the second request can still overwrite the new object with the entire old object. Locks merely prevent concurrent execution; they do not know which version the client's payload is based on.

Conversely, checking version outside the lock is insufficient because two requests can both see version 7 before either commits.

Mandatory rule: reading the current version, comparing `expectedVersion`, building the next version, and publishing must all reside inside the same protected region.

## 15. FileLock and In-JVM Coordination

Java `FileLock` lets processes coordinate file access according to provider/filesystem semantics. However:

- `FileLock` may be advisory; all writers must obey the protocol.
- Filesystems/network shares can have differing semantics.
- Two threads in the same JVM may encounter `OverlappingFileLockException` rather than waiting for each other.
- Lock files must be stable and never deleted/recreated.

Therefore, repositories typically need two layers:

1. A JVM lock to serialize threads accessing the same object/lock path.
2. A `FileLock` on the lock file to coordinate across processes.

If an application runs a single writer process and all updates pass through a sequential executor, inter-process locking can be simplified. However, that must be an enforced architectural invariant, not an assumption.

## 16. Per-Object Locks vs. Store-Wide Locks

| Design | Pros | Cons |
|---|---|---|
| One store-wide lock | Simple, easy to verify | All objects serialized, lower throughput |
| One lock per object | Independent objects update in parallel | Many lock files, needs stable mapping and lifecycle management |
| Striped JVM locks + per-object `FileLock` | Bounds JVM mutex count, coordinates processes | Potential false contention from stripe collisions |
| Single-writer queue | Easy to establish commit order | Single writer bounds throughput and availability |

For this lab, use striped JVM locks and per-object lock files. Stripe collisions only make two independent objects wait on each other; they never corrupt data.

## 17. Java: Model and Update Result

Example using Java 17 records:

~~~java
import java.util.Objects;

record StoredObject(
        String id,
        long version,
        byte[] payload) {

    StoredObject {
        Objects.requireNonNull(id);
        Objects.requireNonNull(payload);
        if (version < 1) {
            throw new IllegalArgumentException("version must be positive");
        }
        payload = payload.clone();
    }

    @Override
    public byte[] payload() {
        return payload.clone();
    }
}

enum UpdateStatus {
    UPDATED,
    CONFLICT
}

record UpdateResult(
        UpdateStatus status,
        long currentVersion) {
}
~~~

The payload is cloned on input and output so callers cannot mutate the bytes of the current state via a shared reference. In a real system, the payload may be an immutable domain object instead of a byte array.

## 18. Java: Checksummed Codec

The repository should not assemble bytes ad hoc. Use a codec responsible for serialization and verification:

~~~java
import java.io.IOException;

interface ObjectCodec {
    byte[] encode(StoredObject object) throws IOException;

    StoredObject decodeAndVerify(byte[] bytes) throws IOException;
}
~~~

A record format must store object ID, version, payload length, and checksum. The checksum is computed over a canonical representation containing identity/version/payload to detect cases where the payload is intact but the version or ID was altered.

The codec must bound payload length before allocating memory, verify the checksum before returning the object, and reject unsupported format versions. Do not use native Java serialization for persistent data without explicit versioning, compatibility, and security policies.

## 19. Java: Repository Coordinating Threads and Processes

The skeleton below illustrates the update protocol. Read and write functions are extracted as helpers to focus on synchronization order:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.concurrent.locks.ReentrantLock;
import java.util.function.UnaryOperator;

final class FileObjectRepository {

    private static final int STRIPE_COUNT = 256;
    private static final long MAX_RECORD_BYTES = 16L * 1024 * 1024;
    private static final ReentrantLock[] JVM_LOCKS = createLocks();

    private final Path objectsDirectory;
    private final Path locksDirectory;
    private final ObjectCodec codec;

    FileObjectRepository(
            Path root,
            ObjectCodec codec) {
        this.objectsDirectory = root.resolve("objects");
        this.locksDirectory = root.resolve("locks");
        this.codec = codec;
    }

    UpdateResult update(
            String id,
            long expectedVersion,
            UnaryOperator<byte[]> mutation) throws IOException {

        if (id == null || id.isBlank() || id.length() > 256) {
            throw new IllegalArgumentException("invalid object ID");
        }
        if (expectedVersion < 1) {
            throw new IllegalArgumentException(
                    "expectedVersion must be positive");
        }
        if (mutation == null) {
            throw new IllegalArgumentException("mutation is required");
        }

        Path lockPath = lockPathFor(id);
        ReentrantLock localLock = JVM_LOCKS[
                Math.floorMod(lockPath.toAbsolutePath().normalize().hashCode(),
                        STRIPE_COUNT)];

        localLock.lock();
        try {
            try (FileChannel lockChannel = FileChannel.open(
                    lockPath,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.WRITE);
                 FileLock ignored = lockChannel.lock()) {

                Path objectPath = objectPathFor(id);
                StoredObject current = readAndVerify(objectPath, id);

                if (current.version() != expectedVersion) {
                    return new UpdateResult(
                            UpdateStatus.CONFLICT,
                            current.version());
                }

                byte[] changedPayload =
                        mutation.apply(current.payload());
                long nextVersion;
                try {
                    nextVersion = Math.addExact(current.version(), 1);
                } catch (ArithmeticException overflow) {
                    throw new IOException("Object version overflow", overflow);
                }

                StoredObject updated = new StoredObject(
                        id, nextVersion, changedPayload);
                byte[] encoded = codec.encode(updated);
                replaceAtomically(objectPath, encoded);

                return new UpdateResult(
                        UpdateStatus.UPDATED,
                        nextVersion);
            }
        } finally {
            localLock.unlock();
        }
    }

    private StoredObject readAndVerify(Path path, String expectedId)
            throws IOException {
        byte[] bytes;
        try {
            long size = Files.size(path);
            if (size < 1 || size > MAX_RECORD_BYTES) {
                throw new IOException("Record size is outside allowed bounds");
            }
            bytes = Files.readAllBytes(path);
            if (bytes.length != size) {
                throw new IOException("Record changed while being read");
            }
        } catch (java.nio.file.NoSuchFileException missing) {
            throw new ObjectNotFoundException(expectedId, missing);
        }
        StoredObject object = codec.decodeAndVerify(bytes);
        if (!object.id().equals(expectedId)) {
            throw new IOException("Object ID does not match file identity");
        }
        return object;
    }

    private Path objectPathFor(String id) {
        return objectsDirectory.resolve(sha256Hex(id) + ".record");
    }

    private Path lockPathFor(String id) {
        return locksDirectory.resolve(sha256Hex(id) + ".lock");
    }

    private static ReentrantLock[] createLocks() {
        ReentrantLock[] locks = new ReentrantLock[STRIPE_COUNT];
        for (int i = 0; i < locks.length; i++) {
            locks[i] = new ReentrantLock();
        }
        return locks;
    }

    private static String sha256Hex(String value) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(value.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException impossible) {
            throw new AssertionError(impossible);
        }
    }

    private static void replaceAtomically(Path target, byte[] bytes)
            throws IOException {
        // Implement using a sibling temp, full FileChannel write,
        // force(true), close, then Files.move with ATOMIC_MOVE.
        throw new UnsupportedOperationException("exercise helper");
    }

    static final class ObjectNotFoundException extends IOException {
        ObjectNotFoundException(String id, Throwable cause) {
            super("Object not found: " + id, cause);
        }
    }
}
~~~

This is a learning skeleton; the `replaceAtomically` helper is left for the learner to implement using the safe replace protocol already covered. The hash function uses SHA-256 over UTF-8 so the same object ID always produces the same filename. If two distinct IDs collide in hash, `readAndVerify` detects the mismatched object ID inside the record and rejects the write. The example bounds records at 16 MiB before reading; systems with larger records should use a bounded streaming parser instead of `readAllBytes`. Checking size then calling `readAllBytes` assumes all writers obey the same lock protocol and the storage root is protected from uncooperative processes. The `objects` and `locks` directories must be pre-provisioned, permission-checked, and placed on supported storage. Repository instances must share the same lock stripes within the JVM; the example uses a static array so instances in the same class loader coordinate. If there are multiple class loaders or multiple service processes, `FileLock` remains the cross-process coordination layer and must be tested on real filesystems. Map `ObjectNotFoundException` to `NOT_FOUND` only after startup has verified the correct store root and identity; a missing mount or wrong store must mark the service not-ready. Never auto-create objects on the update path.

## 20. Why Re-Read After Acquiring the Lock?

Never read a record before acquiring the lock and use that result to write. A request may have read version 7 prior to waiting for the lock. While it waited, another request committed version 8. Once it acquires the lock, the waiting request must re-read the record to observe the current state.

Correct sequence:

~~~text
wait for JVM lock
wait for file lock
read latest record
compare expected version
mutate latest payload
write next version
publish
release locks
~~~

This is a detail commonly missed when migrating a single-threaded repository to support concurrency.

## 21. Mutation Functions Must Bound Side Effects

Mutations execute inside the critical section and must transform the payload just read by the repository under the lock. Never pass an old complete object from the client and replace the entire payload, as that can re-write stale fields even when the version check passes. Represent requests as patches/commands and apply the patch to the current state once `expectedVersion` matches. Never invoke email, payment, webhook, or network calls inside the mutation function because:

- It holds the lock too long.
- It increases contention and deadlock risk.
- External calls can succeed even if the file commit fails.
- Retrying the mutation can send duplicate side effects.

Mutations should be pure or near-pure, fast, deterministic data transformations. If post-commit events must be emitted, write an outbox event within the same transaction/log protocol and publish outside the critical section.

## 22. Conflict Results Should Return the Current Version

When `expectedVersion` differs from `actualVersion`, the repository returns:

~~~json
{
  "status": "CONFLICT",
  "expectedVersion": 7,
  "currentVersion": 8
}
~~~

Do not write a new file and do not increment the version on conflict. You may return the latest representation or a URL for the client to `GET` again.

Do not automatically merge arbitrary fields on a last-writer-wins basis. Merging depends on business semantics: which fields are independent, which share invariants, and which require user resolution.

## 23. Distinguishing Conflict from Lock Busy

These two outcomes are not the same:

| Outcome | Meaning | What Should the Client Do? |
|---|---|---|
| `CONFLICT` | Read the latest object, but `expectedVersion` is stale | `GET` again, merge, or ask user to resolve |
| `BUSY/TIMEOUT` | Could not acquire lock within allowed time | Retry later with the same operation ID and `expectedVersion` |
| `NOT_FOUND` | Object does not exist | Handle per create/update contract |
| `INTEGRITY_FAILURE` | Record failed checksum/format validation | Do not retry blindly; escalate to recovery/incident |
| `UPDATED` | Commit confirmed | Use new version |

If using blocking `channel.lock()`, requests can wait indefinitely. The system needs a timeout/cancellation policy or `tryLock` returning busy. Never return conflict simply because a lock is busy; without reading the current version, there is no evidence of staleness.

## 24. HTTP Statuses and Responses

A possible mapping:

| Repository Result | HTTP Response |
|---|---|
| Updated | `200 OK` or `204 No Content`, with new `ETag` |
| Expected version mismatch | `412 Precondition Failed` when using `If-Match` |
| Domain conflict | `409 Conflict` |
| Lock wait timeout | `503 Service Unavailable` or `429` per policy |
| Not found | `404 Not Found` |
| Corrupt record | `500`/Internal storage error, while marking service degraded |

Never return stack traces, filesystem paths, or internal checksums to untrusted clients. Internal logs should record masked/anonymized object ID, operation ID, `expectedVersion`, `actualVersion`, and phase.

## 25. Client Retries After Timeout

Suppose the server published version 8, but the response was lost on the network. The client does not know whether the update succeeded. If it resends the same request with `expectedVersion` 7, the server sees `currentVersion` 8 and returns conflict.

This is a safe response for version checking, yet the client still does not know whether version 8 was created by its own earlier request or by another client.

To distinguish them, add a stable idempotency key:

~~~text
requestId = req-93a1
objectId = C-104
expectedVersion = 7
payloadDigest = ...
~~~

The repository or transaction journal must store a request receipt within the same commit boundary as the change. When receiving the same `requestId` and digest, the server returns the committed result. If `requestId` matches but the digest differs, return an idempotency conflict.

Never store receipts in a separate independent file and update the object file separately without a journal/manifest transaction; crashing between the two writes can leave receipts and state out of sync.

## 26. Two Changes on Different Fields Can Merge

After a conflict, Client B fetches version 8 created by A:

~~~json
{
  "id": "C-104",
  "version": 8,
  "name": "Nguyen An",
  "email": "an.new@example.test",
  "phone": "0900000000"
}
~~~

B can reapply its phone change onto the new version:

~~~json
{
  "id": "C-104",
  "expectedVersion": 8,
  "changes": {
    "phone": "0911111111"
  }
}
~~~

If the commit succeeds, the record advances to version 9 and contains both the new email and new phone. This merge is safe because B re-read the latest state and applied only its own patch.

If both clients edited the same field, or edited fields with coupled invariants, you cannot automatically assume merging is valid. For example, changing a shipping address may affect tax regions and shipping fees; business validation must re-run on the new state.

## 27. Lock Granularity and Deadlocks

Per-object locking lets different objects update in parallel. If a single transaction needs to update multiple objects, define a deterministic lock acquisition order, such as sorting object IDs lexicographically before acquiring locks.

Never let transaction A acquire lock X then Y while transaction B acquires Y then X; the two can deadlock.

For multi-object transactions, atomic replacement of individual files does not guarantee all-or-nothing atomicity. You need a write-ahead journal or manifest transaction recording the object set and a commit marker. This lab commits one object at a time to focus on concurrent update detection.

## 28. Deleting Objects and Tombstones

If you delete the file immediately, an old client could recreate the object at version 1. To prevent ABA:

- Write a tombstone record with the next version.
- Retain object ID and incarnation metadata.
- Reject updates based on pre-deletion versions.
- Define a tombstone retention policy.

Example:

~~~text
version 8: active
version 9: tombstone
version 10: recreated (if business allows)
~~~

If an object ID may be reused for a brand-new entity, issue a new incarnation ID and ensure old clients cannot mistakenly update the new entity.

## 29. Error Handling During Updates

| Failure Point | Expected State | Response |
|---|---|---|
| Before acquiring lock | Unchanged | Retry per policy |
| After acquiring lock, before read | Unchanged | Release lock on exception |
| Record checksum invalid | Unchanged | Integrity failure; do not overwrite |
| `expectedVersion` mismatch | Unchanged | Return conflict |
| Mutation throws exception | Unchanged | Release lock, return validation error |
| Serialization fails | Old file intact | Clean up temp |
| Write/force temp fails | Old file intact | Do not publish |
| Atomic move unsupported | Old file intact per policy | Fail closed |
| Move outcome indeterminate | Inconclusive | Re-read record/version/operation ID |
| Published, response lost | New file committed | Retry with idempotency key to retrieve receipt |

Never increment the version before the candidate is published. The new version lives in the candidate; it becomes current only when the commit point is published.

## 30. Testing Two Concurrent Requests

The test must cause two requests to start from the same `expectedVersion`:

~~~java
CountDownLatch start = new CountDownLatch(1);

Future<UpdateResult> first = pool.submit(() -> {
    start.await();
    return repository.update(
            "C-104", 7, payload -> changeEmail(payload));
});

Future<UpdateResult> second = pool.submit(() -> {
    start.await();
    return repository.update(
            "C-104", 7, payload -> changePhone(payload));
});

start.countDown();

UpdateResult resultA = first.get();
UpdateResult resultB = second.get();
~~~

This is a test skeleton; add `ExecutorService` setup/teardown, version 7 fixture setup, and assertions per your test framework.

Mandatory assertions:

- Exactly one `UPDATED` result.
- Exactly one `CONFLICT` result.
- Final record has version 8.
- Final payload matches the winning request.
- No invalid record checksums or interleaved bytes from both payloads.
- Conflicting request does not alter version or payload.

Do not assert that request A always wins. Scheduling is nondeterministic; tests must verify invariants.

## 31. Testing Multiple Threads in the Same JVM

Beyond two requests, test N threads concurrently updating one object:

- All read the same initial version.
- All send the same `expectedVersion`.
- Only one commits the next version.
- All remaining requests receive conflict.

Then have each thread re-read the new version and retry its independent patch under merge rules. Verify the final version increments by the exact count of successful commits and every field reflects the commit order.

Run the test repeatedly with barriers/latches to maximize race exposure. Never use `Thread.sleep` as the primary synchronization mechanism because timing is unreliable.

## 32. Testing Two Processes

Static `ReentrantLock` only coordinates threads in one JVM. To verify inter-process `FileLock`:

1. Create a temporary store on the target filesystem.
2. Launch processes A and B with the same store root.
3. Have both read the initial version and wait on an external barrier outside the repository.
4. Submit concurrent updates with the same `expectedVersion`.
5. Verify one process commits and the other conflicts.
6. Read the record back from a third process.
7. Verify version, payload, and checksum.

Process tests must use the same lock path and protocol. If running on NFS/SMB/CSI volumes, test the exact production provider and mount options; local disk tests do not prove network storage semantics.

## 33. Negative Test: Lost Update Without Version Checks

Write a negative test:

1. Two clients both read version 7.
2. Both compute new payloads from version 7.
3. Let A write first, then B write second.
4. Confirm B drops A's field.

The negative test demonstrates that the bug truly exists in a naive implementation. Once version checking is added inside the lock, the exact same execution schedule must yield one commit and one conflict.

Do not leave a negative test in the suite expecting the system to misbehave; keep it in documentation or an illustrative test fixture so learners see the difference.

## 34. Fault Injection Testing Around Commit

Place fault injection points at:

~~~text
after lock acquired
after current record read
after version comparison
after mutation
after temp created
after partial write
after complete write
after force
before atomic move
after atomic move
before response
~~~

After each stop, start a new process and verify:

- The active record is either the complete old version or the complete new version.
- No partially written new version exists.
- If publish occurred, retrying does not duplicate the change.
- If publish did not occur, the request can be retried per idempotency policy.
- Locks are released when the process dies.
- Orphan temp files are never treated as current.

Killing a process is not equivalent to power loss because the OS page cache may still flush. To verify power-loss durability, use filesystem/block-device fault injection or a dedicated storage test platform.

## 35. Testing Version and Identity Edge Cases

Include:

- `expectedVersion` less than `currentVersion`.
- `expectedVersion` greater than `currentVersion`.
- Version zero or negative.
- Version reaching `Long.MAX_VALUE`.
- Empty or overly long object ID.
- Object ID containing path traversal characters.
- Hash filename pointing to a record with a different object ID.
- Bad record checksum.
- Unsupported record format version.
- Tombstoned object.
- Recreated object with a new incarnation ID.

Never silently reset an invalid version to 1. Never auto-create a new object when updating a nonexistent object unless the API explicitly defines upsert with corresponding version preconditions.

## 36. Testing Merges and Business Validation

Two changes to different fields are not always independent. Tests should distinguish:

| A Edits | B Edits | Outcome |
|---|---|---|
| `email` | `phone` | Can merge after B reads the new version |
| `email` | `email` | Conflict requiring value resolution |
| `country` | `taxRegion` | Re-run business validation |
| `quantity` | `quantity` | Recompute from new state; never overwrite with stale absolute value |
| `status` | `status` | Obey state transition rules |

The repository protects only versioning and commits. Domain services must enforce invariants and decide whether a mutation remains valid against the new state.

## 37. Observability for Concurrent Updates

Emit structured logs containing:

| Field | Meaning |
|---|---|
| `requestId` | Logical request ID |
| `objectId` | Masked/anonymized ID |
| `expectedVersion` | Version sent by client |
| `actualVersion` | Version read under lock |
| `committedVersion` | New version if committed |
| `result` | `UPDATED`, `CONFLICT`, `BUSY`, `NOT_FOUND`, or `ERROR` |
| `lockWaitMillis` | Time spent waiting for lock |
| `criticalSectionMillis` | Time lock was held |
| `operationPhase` | `READ`, `CHECK`, `MUTATE`, `WRITE`, `FORCE`, `PUBLISH` |
| `processId` | Executing process |
| `generation/checksum` | Evidence of record read/written |

Useful metrics:

- `repository_update_attempts_total`
- `repository_update_commits_total`
- `repository_update_conflicts_total`
- `repository_lock_wait_seconds`
- `repository_lock_timeouts_total`
- `repository_write_failures_total`
- `repository_integrity_failures_total`
- `repository_version_overflow_total`

Do not place raw object IDs, request IDs, or full paths into metric labels if cardinality can grow unboundedly. Access-controlled logs can retain correlation IDs for investigation.

## 38. Common Pitfalls

- **Using only atomic move:** avoids partial files but still loses updates. Add version checking and locking.
- **Checking version before acquiring the lock:** another request can commit between check and write. Re-read and check inside the lock.
- **Locking only during the write:** two writers can both build candidates from the same old state. Lock the full read-check-write-publish cycle.
- **Not sending `expectedVersion`:** the server cannot know which version the client based its update on. Use `ETag` or a version field.
- **Letting the client supply `newVersion`:** versions can duplicate or regress. Let the repository increment versions.
- **Treating lock busy as conflict:** current version has not been read. Return busy/timeout separately.
- **Retrying conflict with the old payload:** can overwrite newer changes. `GET`, merge, and submit the new `expectedVersion`.
- **Treating timeout retries as new updates:** can duplicate changes. Use idempotency keys.
- **Using temporary lock files and deleting them:** processes can lock two different file objects. Keep lock paths stable.
- **Using only `ReentrantLock`:** does not coordinate across processes. Add `FileLock` or a single-writer coordinator.
- **Using only `FileLock` within the same JVM:** threads can hit `OverlappingFileLockException`. Add a local mutex.
- **Deleting files when deleting objects:** old clients can recreate version 1. Use tombstones/incarnations.
- **Merging fields without domain validation:** can violate invariants. Validate against the new state.

## 39. Complete Practice Workflow

Execute in order:

1. Create a test store with `objects` and `locks` directories.
2. Create object `C-104` at version 7, checksum-encode it, and persist it durably.
3. Write a codec that reads/writes records with object ID, version, length, and checksum.
4. Write a helper to hash object IDs into safe filenames.
5. Write safe replacement using a sibling temp file, handling partial writes, `force`, and atomic move.
6. Create JVM striped locks and a stable inter-process lock file per object.
7. Write repository `update` accepting `expectedVersion` and a mutation.
8. Inside the lock, read the latest record and verify checksum and object ID.
9. Compare `expectedVersion` with `currentVersion`.
10. If different, return `CONFLICT` without writing any file.
11. If equal, apply the mutation, increment version via `Math.addExact`, and publish.
12. Write a two-thread test with the same `expectedVersion`; verify one `UPDATED` and one `CONFLICT`.
13. Write multi-thread and two-process tests on the target filesystem.
14. Add fault injection before/after `force` and atomic move.
15. Add idempotency receipts if the API must handle timeout retries.
16. Add merge tests and domain validation.
17. Emit metrics/logs for conflicts, lock wait, and commits.

## 40. Acceptance Criteria

| Criterion | Expected Result |
|---|---|
| Two requests with same `expectedVersion` | Only one commits |
| Losing request | Receives conflict and new `currentVersion` |
| Conflict | Payload and version remain unchanged |
| Winning request | Version increments by exactly one |
| Record after commit | Valid checksum and exact object ID |
| Concurrent update from another process | Lock protocol prevents lost updates |
| Lock timeout | Returns `BUSY/TIMEOUT`, never masquerades as conflict |
| Client retry after timeout | Idempotency key returns prior result if already committed |
| Crash before publish | Old record remains valid |
| Crash after publish | Recovery identifies new record or verifies outcome |
| Two different objects | Can update in parallel when using per-object locks |
| Corrupt record | Halts update and reports integrity failure |
| Version overflow | Rejects commit without wrapping version |

## Conclusion

To detect two concurrent update requests for the same object, clients must send the `expectedVersion` they read, and the repository must compare it against the current version inside a locked region spanning read-check-mutate-write-publish. One request advances version 7 to 8; the other reads version 8 and receives a conflict without modifying the file. Atomic replacement protects files from partial-write states, locking protects the critical section, and version checking protects the client's update intent. On conflict, clients must re-read, merge per business rules, and send the new version. Retries of the same request require a dedicated idempotency key. Tests must prove these invariants with two threads, multiple threads, two processes, and crash injection on real filesystems.
