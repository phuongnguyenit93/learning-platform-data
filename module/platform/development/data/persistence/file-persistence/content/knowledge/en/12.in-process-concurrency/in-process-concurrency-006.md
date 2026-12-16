# Avoiding Creating Two Locks for the Same File via Different Paths

In a Java application, two threads may update a file concurrently and need locks for mutual exclusion. A problem arises when they reference the same file through two different `Path` objects. For instance, one thread uses the relative path `data/../data/state.bin`, while another uses the absolute path `D:/app/data/state.bin`; or one path passes through a symbolic link. If the lock registry keys directly on the raw path string, the application can create two separate `ReentrantLock` instances, and both threads believe they hold an exclusive lock.

To avoid this, determine the **identity of the file** before looking up the lock registry. Normalize relative paths into absolute ones, eliminate `.` and `..` segments, resolve symbolic links when policy requires, and account for filesystem case-sensitivity differences. With hard links, two distinct names can even point to the same file object even though `toRealPath()` returns two different paths. Thus, "canonical path" and "file-object identity" are two concepts that must be distinguished.

This lesson focuses on file-backed persistent storage in Java, specifically in-process locking. We will build rules for deriving lock keys, examine the limits of `Path.normalize()`, `toRealPath()`, `Files.isSameFile()`, and `BasicFileAttributes.fileKey()`, and then design a lifecycle-managed lock registry. The goal is that all coordinating operations on the same resource share an appropriate synchronization mechanism.

## 1. Why Can Two Paths Point to the Same File?

A single file can be referenced through multiple path spellings:

| Alias form | Example | Why can they refer to the same file? |
|---|---|---|
| Relative vs. absolute path | `data/state.bin` and `D:/app/data/state.bin` | Same location once resolved against the working directory |
| `.` segment | `data/./state.bin` | `.` denotes the current directory |
| `..` segment | `data/tmp/../state.bin` | `..` navigates to the parent directory |
| Symbolic link in parent directory | `current/state.bin` and `releases/v4/state.bin` | `current` may point to `releases/v4` |
| Symbolic link at final name | `state-current.bin` and `state.bin` | One name may be a link to the other |
| Case difference | `State.bin` and `state.bin` | Some filesystems are case-insensitive |
| Hard link | `state-a.bin` and `state-b.bin` | Two directory entries can point to the same inode/file object |
| Mount or bind mount alias | `/data/state.bin` and `/mnt/data/state.bin` | Two mount points can expose the same storage object |

If the registry stores locks keyed on `path.toString()`, each distinct string can produce a different lock. If the registry uses `Path` but only calls `normalize()`, it handles some syntactic aliases yet misses symbolic links, hard links, or filesystem-specific differences.

## 2. Locks Must Represent the Protected Resource

Before normalizing paths, decide what the application intends to lock:

- **Logical path:** all read-modify-replace operations at the same storage name must be serialized, even when the file is replaced with a new inode.
- **Current file object:** all in-place content modifications on the same file object must be serialized, even across multiple hard links.
- **A data region:** only operations touching the same record or byte range need to block each other.

These are distinct scopes. With atomic replace, renaming over `state.bin` can place a new file object at the same logical path. Therefore, locking by logical path is appropriate to prevent two writers from publishing two snapshots based on the same stale revision. When mutating in place via two hard links, locking by file-object identity reveals that both names point to the same object.

In many applications, you can simplify through a convention: data is accessed only under one application-managed storage root; arbitrary hard links or symbolic links are disallowed in the storage area; and all operations call a single canonical-path-key function. If that convention cannot be enforced, add a provider-specific file-object identification layer.

## 3. What Do `toAbsolutePath()` and `normalize()` Solve?

`Path.toAbsolutePath()` turns a relative path into an absolute path against the current working directory. `Path.normalize()` strips `.` segments and collapses name/`..` pairs according to path syntax rules.

```java
import java.nio.file.Path;

Path first = Path.of("data", "tmp", "..", "state.bin");
Path second = Path.of("data", "state.bin");

Path firstKey = first.toAbsolutePath().normalize();
Path secondKey = second.toAbsolutePath().normalize();

System.out.println(firstKey.equals(secondKey));
```

If both paths are resolved against the same working directory and differ only in collapsible syntactic segments, the two keys usually compare equal.

However, `normalize()` does not access the filesystem. It does not know `data/link` is a symbolic link pointing elsewhere. Nor does it check whether the file exists, determine whether two hard links share the same file object, or handle all filesystem case-sensitivity differences.

Hence, `toAbsolutePath().normalize()` is a useful first step, though not always sufficient to determine file identity.

## 4. `toRealPath()` Resolves Symbolic Links

For an existing file or directory, `Path.toRealPath()` returns the real path. By default, it follows symbolic links and can resolve link-based aliases:

```java
Path requested = Path.of("data", "current", "state.bin");
Path real = requested.toRealPath();
```

If `data/current` is a symbolic link to `data/releases/v4`, `real` can resolve to the path for `data/releases/v4/state.bin`. Two initial paths traversing different directory names can yield the same real path.

`toRealPath()` requires the path to exist and can throw `IOException`, such as `NoSuchFileException` when a segment is missing. If the application needs to create a new file, `toRealPath()` cannot be called directly on a target that does not yet exist. One approach is to canonicalize the existing parent directory, then append the final filename:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static Path keyForPossiblyNewFile(Path requested) throws IOException {
    Path absolute = requested.toAbsolutePath().normalize();
    Path name = absolute.getFileName();
    Path parent = absolute.getParent();

    if (name == null || parent == null) {
        throw new IOException("A file name and parent directory are required");
    }

    // Parent directory must exist; create it beforehand if business rules permit.
    Path realParent = parent.toRealPath();
    Path candidate = realParent.resolve(name);

    // If the final entry already exists, resolve links and get its real path.
    try {
        return candidate.toRealPath();
    } catch (java.nio.file.NoSuchFileException missing) {
        // File does not exist yet: keep key from real parent and final name.
        // Broken symbolic links are handled separately since the link entry exists.
        if (Files.isSymbolicLink(candidate)) {
            throw missing;
        }
        return candidate;
    }
}
```

This function assumes the parent directory already exists and the access policy follows a trailing symbolic link. If the parent directory does not yet exist, the application must create it per its own policy before taking the real path. If the trailing entry is a broken symbolic link, the function throws an error rather than silently treating that link as a new file.

This produces a canonical key by logical path within the chosen provider and link policy. It does not yet unify hard links.

## 5. Do Not Automatically Lowercase Paths

A tempting shortcut is converting the entire path string to lowercase before using it as a key. This is unsafe across systems:

- Linux and many filesystems distinguish `State.bin` from `state.bin`.
- Some Windows filesystems are typically case-insensitive, yet can be configured or have directories supporting case sensitivity.
- Unicode normalization and naming rules can differ across filesystems.
- Locale-sensitive lowercasing can transform characters according to language rules.

Never use `toLowerCase()` or `toUpperCase()` as a universal rule to build lock keys. Let the filesystem provider define `Path` semantics, use `toRealPath()` for existing paths, and test on the deployment filesystem. `Path.equals()` and provider name normalization can vary by provider.

## 6. Symbolic Links and Link-Following Policies

By default, many file-opening APIs follow a trailing symbolic link. Consequently, two different names can open the same file object. `toRealPath()` also resolves symbolic links by default.

The application must pick one of two policies:

1. **Follow links:** treat symbolic links as aliases for their target. Canonical keys should resolve links so aliases share the same lock.
2. **No-follow:** treat symbolic links as objects to reject or handle specially. Use `LinkOption.NOFOLLOW_LINKS` where supported and define lock identity for the directory entry itself.

Never mix the two policies. If the file store opens files by following links while the lock registry keys without following links, two alias paths can get two different locks while their I/O operations touch the exact same target file.

### Checking for Symbolic Links

```java
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

boolean isLink = Files.isSymbolicLink(path);
boolean entryExists = Files.exists(path, LinkOption.NOFOLLOW_LINKS);
boolean targetExists = Files.exists(path);
```

`Files.exists(path)` follows links by default; `exists(..., NOFOLLOW_LINKS)` checks the directory entry without following links. Distinguish "the link exists" from "the link target exists."

## 7. Hard Links Are a Different Case

Hard links are not like symbolic links. Two hard-link names are two directory entries referencing the same file object. `toRealPath()` usually returns each of their own real names; thus, two hard links can still produce two distinct canonical path keys.

For two existing paths, `Files.isSameFile(pathA, pathB)` checks whether they point to the same file:

```java
boolean same = Files.isSameFile(pathA, pathB);
```

This method is useful to verify two specific paths, though it does not directly provide a stable key for fast `ConcurrentHashMap` lookup. It also requires paths to be resolvable on the filesystem and may incur I/O.

Another option is `BasicFileAttributes.fileKey()`:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static Object readFileKey(Path existingFile) throws IOException {
    BasicFileAttributes attributes = Files.readAttributes(
            existingFile, BasicFileAttributes.class);
    return attributes.fileKey();
}
```

`fileKey()` can help identify the same file object, even across hard links, if supported by the provider. However, this value is opaque, provider-dependent, and may return `null`. Never parse the string representation of `fileKey()` or assume it remains identical across filesystems, JVMs, or runs.

If the application must reliably unify hard links, use a provider-specific identity adapter based on platform file IDs, or disallow hard links inside the storage area. No purely portable `Path`-only algorithm guarantees unifying every alias on every filesystem.

## 8. Path Identity vs. File-Object Identity

These two identities serve different goals:

| Identity | What the key represents | Suitable for | Limitations |
|---|---|---|---|
| Canonical path key | Logical name/path after normalization | Read-modify-write and atomic replace at one location | Does not unify all hard links or mount aliases |
| File-object key | Current file object via `fileKey`/file ID | In-place writes across multiple hard links | File key can be null; replacing a file changes its object ID |
| `Files.isSameFile` | Comparing two specific paths | Checking known aliases | Not a direct map key; may incur I/O |

For snapshots replaced via rename, locking by canonical path key is usually right: all writers targeting the same name `state.bin` must serialize even when the target does not exist yet or is swapped to a new inode.

For in-place byte updates, if two hard links point to the same file object, a file-object key may be necessary. A complex system might have to acquire both a path lock and an object lock in a consistent order to prevent deadlocks. If hard-link support is unnecessary, prohibiting hard links inside the storage root is simpler and easier to verify.

## 9. Designing an In-JVM Lock Registry

Once a canonical path key is derived, a registry can map each key to a `ReentrantLock`:

```java
private static final ConcurrentMap<Path, ReentrantLock> LOCKS =
        new ConcurrentHashMap<>();

static ReentrantLock lockFor(Path path) throws IOException {
    Path key = keyForPossiblyNewFile(path);
    return LOCKS.computeIfAbsent(key, ignored -> new ReentrantLock());
}
```

`computeIfAbsent` guarantees concurrent threads looking up the same key receive the same lock object from the map. Yet this example keeps locks in the registry forever. If the application opens millions of distinct files, the map can grow unboundedly.

Do not delete a lock from the map immediately after `unlock()` without tracking waiters. One thread may already hold a reference to the old lock and be waiting; meanwhile, another thread deletes the entry and creates a new lock for the same key. Two groups of threads then hold two different locks for the same file.

## 10. Reference-Counted Lock Registry

A reference-counted registry can remove an entry when there are no owners or waiters left. Increment the counter before waiting for the lock and decrement it after releasing the lock to prevent removing an entry while a thread is waiting.

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.locks.ReentrantLock;

final class PathLockRegistry {
    @FunctionalInterface
    interface IOAction<T> {
        T run() throws IOException;
    }

    private static final class Entry {
        final ReentrantLock lock = new ReentrantLock();
        int references; // Only read/written inside map.compute for the same key.
    }

    private final ConcurrentMap<Path, Entry> entries =
            new ConcurrentHashMap<>();

    <T> T withLock(Path key, IOAction<T> action) throws IOException {
        Entry entry = entries.compute(key, (ignored, current) -> {
            Entry selected = current == null ? new Entry() : current;
            selected.references++;
            return selected;
        });

        boolean acquired = false;
        try {
            entry.lock.lockInterruptibly();
            acquired = true;
            return action.run();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IOException("Interrupted while waiting for file lock",
                    interrupted);
        } finally {
            if (acquired) {
                entry.lock.unlock();
            }

            entries.compute(key, (ignored, current) -> {
                if (current != entry) {
                    throw new IllegalStateException("Lock registry entry changed");
                }
                entry.references--;
                return entry.references == 0 ? null : entry;
            });
        }
    }
}
```

`withLock` accepts a pre-canonicalized key. `references` is incremented inside `compute` before the thread starts waiting; therefore waiters are counted too. Once the action completes or fails, the thread releases the lock and decrements the counter inside `compute`. The entry is removed only when no owner or waiter remains.

The example uses `lockInterruptibly()` so waiting can be cancelled. When interrupted, the code restores the interrupt flag and translates it into `IOException`; `finally` still decrements the reference count. In real applications, you can use the `Lock` interface or return an `AutoCloseable` guard, provided entry lifecycle invariants are preserved.

This implementation pattern illustrates lifecycle management, not a universal lock library for every provider. `key` must be derived under the exact same policy across all callers; the registry cannot detect aliases on its own if callers pass different keys.

## 11. Using the Registry for Read-Modify-Write Operations

Example of a repository updating a snapshot at a path:

```java
static void updateState(
        Path file,
        PathLockRegistry registry) throws IOException {
    Path key = keyForPossiblyNewFile(file);

    registry.withLock(key, () -> {
        State current = loadState(file);
        State updated = applyChange(current);
        byte[] encoded = encodeState(updated);
        writeTempAndPublish(file, encoded);
        return null;
    });
}
```

The lock spans reading current state, computing new state, and publishing. Locking only around `writeTempAndPublish` would allow two threads to read the same old revision, compute two new versions independently, and overwrite one another; the earlier writer's update could be lost.

All call paths must use the same key-derivation function and the same registry. If one part of the codebase uses `file.toAbsolutePath().normalize()` while another uses `toRealPath()`, two aliases may fail to meet at the same entry.

## 12. Canonicalize Before or After Creating the File?

For an existing file, `toRealPath()` resolves symlinks and yields the real path. For a non-existent file, canonicalize the existing parent directory and append the final name.

A workflow can look like this:

1. Normalize the input path into an absolute path.
2. Verify the path lies under the allowed storage root.
3. Create parent directories if policy permits.
4. Call `toRealPath()` on the parent directory.
5. Append the final filename to construct a key for a non-existent target.
6. If the trailing entry exists and the application follows links, call `toRealPath()` on the entry to resolve symbolic links.
7. Look up the registry using that key.
8. Open the file and perform the operation inside the locked region.

If the file can be replaced or symbolic links altered by a process ignoring the lock, a race condition can exist between canonicalize and open. In-JVM locks only coordinate threads using the registry; they do not stop an external process from altering directories or links. Appropriate directory permissions and, where the threat model demands, platform APIs like `SecureDirectoryStream` (if supported by the provider) are needed.

## 13. When Is `Files.isSameFile()` Useful?

`Files.isSameFile(pathA, pathB)` answers whether two current paths point to the same file. It is useful for:

- Testing whether two alias paths refer to the same file object.
- Verifying hard links inside a data directory.
- Checking whether a user supplied the same file under two different names.
- Building migration or alias-audit tools.

Avoid calling `isSameFile()` against every entry in a registry on every lock acquisition if file counts are large; scanning the registry is expensive and increases contention. When hard-link detection is required, use provider file IDs if available, or maintain a dedicated identity index with appropriate bounds and synchronization.

`isSameFile()` does not replace locking either. It only detects aliases at check time; afterward, a path can still be replaced. Checking and I/O must still sit inside a locking protocol and directory permission controls.

## 14. `fileKey()` and Provider Limitations

`BasicFileAttributes.fileKey()` may return a provider-supplied file-object identifier. On some systems, it reflects a device/inode pair or volume/file ID. On others, the format differs or is unavailable.

Guidelines when using it:

- Check whether `fileKey()` is `null`.
- Do not parse or rely on `toString()` of a file key.
- Compare only within the provider/filesystem scope permitted by the deployment contract.
- Combine with `FileStore` information when collisions across storage volumes must be avoided.
- Do not use file keys as logical path identifiers when files undergo atomic replacement.
- Test file keys across hard links on the exact target filesystem.

If the provider does not supply reliable file keys, pick a fallback: support canonical path aliases only, use `Files.isSameFile()` to check a small set, or prohibit hard links inside the storage root. Do not claim all aliases are unified if you only call `normalize()`.

## 15. In-JVM File Locks and Inter-Process Locks

`ReentrantLock` in a registry only synchronizes threads within the same JVM. If two Java processes open the same file concurrently, each process has its own registry and the two locks have no relation to each other.

For cross-process coordination, Java offers `FileChannel.lock()` and `tryLock()`. However, `FileLock` does not replace in-JVM locks:

- Overlapping locked regions in the same JVM can throw `OverlappingFileLockException` instead of blocking the second thread like `ReentrantLock`.
- File locks are typically advisory; all processes must follow the protocol.
- Behavior and support depend on the OS and filesystem.
- Do not lock the data file itself and then atomically replace that file; the handle may stay bound to the old object after the target name is replaced.

A common two-layer design:

1. Acquire `ReentrantLock` from the registry by canonical path key to serialize threads inside the JVM.
2. Open a separate stable lock file, such as `state.bin.lock`, and acquire `FileLock` to coordinate across JVMs/processes.
3. With both locks held, read state, update, and publish data.
4. Release `FileLock`, close the lock-file channel, and then release `ReentrantLock`.

The lock file must have a stable name tied to the logical path key and must not be replaced during the application's lifecycle. If hashing the key to derive the lock filename, choose a stable hash such as SHA-256 instead of `String.hashCode()`; still store/check metadata to handle collisions per policy.

## 16. Do Not Lock the File Being Atomically Replaced

Suppose `state.bin` is open via `FileChannel` holding a `FileLock`. The application then creates a temporary file and renames it to `state.bin`. On some operating systems, the old channel keeps referencing the old file object, while the name `state.bin` now points to the new object. Another process opening the target name may operate on a different object and not share the same lock.

Therefore, use a dedicated lock file, for example:

```text
data/
├── state.bin
└── .locks/
    └── state-bin.lock
```

The lock file represents the logical location and is not renamed when the snapshot is replaced. Every writer must canonicalize the same logical path key to locate the right lock file. If the storage allows hard links and needs coordination across multiple names pointing to the same file object, add file-ID-based identity or disallow hard links.

## 17. Avoiding Deadlocks When Multiple Locks Are Needed

An operation may need to lock two files, such as updating a snapshot and an index. If thread A locks file 1 then waits for file 2, while thread B locks file 2 then waits for file 1, both can deadlock.

The common solution is sorting lock keys in a global order before acquiring locks:

1. Build canonical keys for all files needing locks.
2. Deduplicate keys.
3. Sort using a stable comparator within the same provider.
4. Acquire locks in the sorted order.
5. Execute the transaction.
6. Release locks in reverse order.

Never use arbitrary input order because callers may request the same set of keys in different orders. Across multiple providers, define an application-level total order; never compare `Path` instances from different providers with arbitrary assumptions.

## 18. Lock Striping Is an Alternative

If file counts are huge and creating one lock per key puts pressure on memory, lock striping can be used: preallocate a fixed lock array and map each key to a stripe:

```java
private final ReentrantLock[] stripes = createLocks(256);

ReentrantLock lockFor(Path canonicalKey) {
    int index = Math.floorMod(canonicalKey.hashCode(), stripes.length);
    return stripes[index];
}
```

Lock striping bounds the lock count and needs no entry eviction. In return, two different files can land on the same stripe and serialize unnecessarily. Collisions only reduce concurrency; they do not compromise safety if every caller computes the same canonical key.

Striping does not fix alias bugs: if two paths to the same file yield two different keys, they can land on different stripes. Canonicalization must still run before computing the stripe.

## 19. TOCTOU Issues and Untrusted Paths

TOCTOU (*time-of-check to time-of-use*) happens when a path is checked at one moment and changed before it is opened or written. For example:

1. The application verifies `root/data/state.bin` is inside the storage root.
2. Another process swaps `data` for a symbolic link to a directory outside the root.
3. The application reopens the path and writes outside the intended location.

Canonical path keys do not by themselves prevent such changes. `ReentrantLock` only protects cooperating threads in the same JVM. To reduce risk:

- Restrict write permissions on the storage root and parent directories to the application account only.
- Never accept arbitrary paths from untrusted input.
- Normalize and verify paths reside beneath the root.
- Explicitly choose follow vs. no-follow for symbolic links.
- Use `LinkOption.NOFOLLOW_LINKS` on supporting APIs when trailing links must be rejected.
- Consider `SecureDirectoryStream` when supported by the provider and required by the threat model for operations relative to a directory handle.

Do not treat calling `toRealPath()` followed by `Files.newOutputStream()` as an atomic operation. If another actor can modify directories, a gap still exists between the two calls.

## 20. Testing Aliases and Concurrency

Tests should prove that alias paths map to the same lock while distinct files can still be accessed in parallel.

| Case | What to verify |
|---|---|
| Relative and absolute paths | Same canonical key under the same working directory |
| `.` or `..` segments | `normalize()` yields equivalent keys |
| Symbolic link in parent directory | Follow-links policy produces the same key |
| Symbolic link at trailing name | Key resolves or is rejected per policy |
| Broken symbolic link | Not mistaken for a normal new file |
| Case differences | Behavior matches target filesystem; no arbitrary lowercasing |
| Two hard links | `isSameFile`/fileKey detects if supported by provider |
| Non-existent file | Key constructed from real parent and final name |
| Atomically replaced file | Path lock continues protecting logical destination |
| Multiple threads via aliases | Only one thread enters the critical section at a time |
| Multiple threads on different files | Not unintentionally serialized unless stripes collide |
| Unused registry entry | Reference count safely cleans up entry |
| Two JVMs | Lock file/`FileLock` coordinates per protocol |
| Concurrent symbolic link swap | Permission controls or anti-TOCTOU mechanisms detect/mitigate risk |

For concurrency tests, use `CountDownLatch` or `CyclicBarrier` to synchronize start timing, increment a counter inside the critical section, and assert the maximum concurrency never exceeds 1 for the same key. Avoid using `Thread.sleep()` to simulate ordering because results become scheduler-dependent.

## 21. Lock Identity Design Checklist

Before implementing a lock registry, answer:

- Does the lock represent a logical path, file object, or byte range?
- Are relative paths converted to absolute paths?
- Are `.` and `..` normalized?
- Is the parent directory resolved with `toRealPath()`?
- Is the symbolic link policy follow or no-follow?
- How is a key constructed from the real parent and final name for non-existent files?
- How does the filesystem handle case sensitivity and Unicode normalization?
- Are hard links or mount aliases permitted inside the storage root?
- If hard-link identity is required, does the provider expose `fileKey()` or support `Files.isSameFile()`?
- Does the registry track waiters and reference counts when cleaning up entries?
- Do all callers share the exact same canonicalization function?
- Is `FileLock` needed for multiple processes?
- Is the lock file stable across atomic replacement?
- Does multi-lock acquisition order prevent deadlocks?
- Is the storage root protected against external actors swapping symbolic links?

To avoid creating two locks for the same file, you cannot rely solely on input path strings. Determine the type of identity to protect, build canonical path keys using steps matched to the provider and symbolic-link policy, and use that key uniformly across the registry. For hard links and mount aliases, identify file objects using provider capabilities or strictly constrain storage layout. The registry must manage lock lifecycle safely, while `FileLock` provides a separate coordination layer for multiple processes. When these rules are unified, different paths pointing to the same protected resource will not accidentally enter independent critical sections.
