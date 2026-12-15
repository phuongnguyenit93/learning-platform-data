# Avoiding Unchanged-State Assumptions After Check Operations with `Files` in Java

## 1. The Core Problem: File State Can Change at Any Moment

In Java, `java.nio.file.Files` lets you check existence, type, access permissions, and attributes of a path. However, the file system is **not an immutable database**: another application, another thread, a user, or your own program can create, delete, replace, modify content, or alter a symbolic link in the window between two operations.

An easy mistake to make:

~~~java
if (Files.exists(path)) {
    String text = Files.readString(path, StandardCharsets.UTF_8);
    // Wrong if assuming the file definitely still exists here.
}
~~~

This is an **illustrative snippet**, requiring `Path path` and imports for `Files`, `StandardCharsets`. Even though `Files.exists(path)` returned `true` at check time, another process can delete/move the file before `readString` opens it. `readString` can still throw `NoSuchFileException` or another `IOException`.

This phenomenon is called **TOCTOU** (*time-of-check to time-of-use*). This lesson belongs to the **`Files`** topic and centers on the rule: **a check result describes only an observation at that instant, and does not lock state for the subsequent action**.

**Learning objectives:**

- Distinguish information from `Files.exists`, `notExists`, `isReadable`, `isRegularFile`, `size`, and `readAttributes` from the ability to **execute the operation**.
- Understand why `exists` and `notExists` are not always logical complements of each other.
- Replace "check first and assume it won't change" with direct operations and **accurate exception handling**.
- Use `CREATE_NEW`/`Files.createFile` to perform check-and-create in a single API-level atomic operation.
- Understand limitations around checking symlinks, real paths, attributes, file handles, and file writes.
- Write tests that reproduce state changes **deliberately** without depending on scheduler luck.

**Current relevance:** this is an essential Java NIO.2 principle since Java 7 and still applies on **Java 17, 21, and modern JDKs**. Runnable examples use Java 21, `Files.readString` / `writeString`, and `StandardCharsets.UTF_8`, without legacy APIs.

## 2. Timing Model: A Check Does Not Hold Ownership of the Object

Suppose two actors concurrently access `/data/report.txt`:

~~~text
Time            Thread A                      Thread B
---------       ----------------------------  ----------------------------
t1              Files.exists(path) == true
t2                                            Files.delete(path)
t3              Files.readString(path)
t4              NoSuchFileException
~~~

This is an event-ordering diagram, not runnable Java code. Thread A is **not wrong** to call `exists` to inspect state at `t1`, yet would be **logically wrong** to treat that result as a promise about state at `t3`.

The same issue appears between:

- `Files.notExists(path)` then `Files.createFile(path)`.
- `Files.isReadable(path)` then `Files.newBufferedReader(path)`.
- `Files.isRegularFile(path)` then `Files.readString(path)`.
- `Files.size(path)` then reading contents and assuming size stayed constant.
- `Files.readAttributes(path, BasicFileAttributes.class)` then making access decisions based on stale attributes.
- `path.toRealPath()` then reopening the path, when a symlink can be swapped in between.
- `Files.isSameFile(a, b)` then trusting the two names will always point to the same object.

**Key takeaway:** a `Path` object describes **a name/route** and can stay immutable in value, yet **the file/directory/symlink behind that name can still change**. `Path` being immutable does not make the object on disk immutable.

## 3. Distinguishing `Files` Check Methods

| API | What Does It Answer at Call Time? | What It Does **Not** Guarantee for Later Calls |
| --- | --- | --- |
| `Files.exists(path)` | Can the file be confirmed to exist? | Next open still sees the same file |
| `Files.notExists(path)` | Can the file be confirmed absent? | Name remains free at creation time |
| `Files.isReadable(path)` | Is the file determined readable under current checks? | `newBufferedReader`/`readString` definitely succeeds |
| `Files.isWritable(path)` | Is the file determined writable under current checks? | `writeString` definitely succeeds and writes completely |
| `Files.isRegularFile(path)` | Is it determined to be a regular file? | Name is not later replaced by directory/link |
| `Files.isDirectory(path)` | Is it determined to be a directory? | Subsequent path components remain intact |
| `Files.size(path)` | File size at one instant | Data read later has that exact size |
| `Files.getLastModifiedTime(path)` | Observed last-modified time | Nobody can modify it afterward |
| `Files.readAttributes(...)` | Attribute set at query time | Attributes remain unchanged when used |
| `path.toRealPath()` | Real path of an existing file | Symlinks and directory tree do not change after check |

**Distinguish "best effort check" from "operation contract".** When the critical condition is "reading the file succeeds", the decisive event must be **the open/read operation itself** and its result/exceptions, not a prior boolean check.

### 3.1. `exists` and `notExists` Are Not Necessarily Negations of Each Other

A special NIO.2 trap:

~~~java
boolean a = Files.exists(path);
boolean b = Files.notExists(path);
~~~

This is an illustrative snippet. Per Javadoc, **never infer** `b == !a`. When state cannot be determined (such as access or I/O errors), **both can return `false`**. Thus three observable states exist:

| `exists(path)` | `notExists(path)` | Interpretation |
| --- | --- | --- |
| `true` | `false` | Confirmed present at check time |
| `false` | `true` | Confirmed absent at check time |
| `false` | `false` | **Indeterminate** state; never treat as "definitely absent" |

The two calls also execute at **two distinct moments**, so if someone modifies the file in between, the observed booleans can reflect two different states. The table only interprets **a steady filesystem state during observation**, not an atomic snapshot read of two booleans.

**Avoid:**

~~~java
if (!Files.exists(path)) {
    // CANNOT conclude with certainty that no file exists at the path.
}
~~~

`notExists` is more appropriate when asking "is it confirmed absent?", yet **a `true` result can still go stale immediately**.

### 3.2. Symbolic Links Complicate Checks Further

`Files.exists(path)` normally **follows symbolic links**. You can pass `LinkOption.NOFOLLOW_LINKS` to query **the link itself** rather than its target. A dangling symlink can exist as a filesystem object even after its target disappears.

~~~java
boolean targetExists = Files.exists(path);
boolean linkItselfExists = Files.exists(path, LinkOption.NOFOLLOW_LINKS);
~~~

This snippet is illustrative, requiring `LinkOption` imported. The two values can differ on symlinks; **both are still merely point-in-time check results**. `NOFOLLOW_LINKS` does not lock the directory and does not stop another actor from swapping the link afterward.

## 4. Java 21 Program: Deliberate State Mutation Between Check and Use

The example below **does not depend on random real-world races**: the program deliberately creates/deletes/modifies files **after** the check step and **before** the use step. It deterministically reproduces an event sequence that multi-threaded/multi-process systems can encounter.

The test demonstrates four cases:

1. `Files.exists` returns `true`, yet the file is deleted before reading.
2. `Files.notExists` returns `true`, yet another actor creates the same name before our create step.
3. `Files.size` returns the initial size, yet contents change before reading.
4. `Files.isReadable` returns `true`, yet the file is deleted before the actual read.

It also illustrates the right approach: **perform the operation and handle exceptions**, and use `CREATE_NEW` so "create only if absent" is enforced **at the creation step itself**.

Create file `src/main/java/demo/CheckThenActExample.java`:

~~~java
package demo;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Optional;

public final class CheckThenActExample {
    private CheckThenActExample() {}

    static Optional<String> readIfPresent(Path path) throws IOException {
        try {
            return Optional.of(Files.readString(path, StandardCharsets.UTF_8));
        } catch (NoSuchFileException ex) {
            return Optional.empty();
        }
    }

    public static void main(String[] args) throws IOException {
        Path work = Files.createTempDirectory("check-act-");
        Path report = work.resolve("report.txt");
        Path claim = work.resolve("claim.txt");

        try {
            Files.writeString(report, "first", StandardCharsets.UTF_8);
            System.out.println("exists-before=" + Files.exists(report));
            Files.delete(report);
            try {
                Files.readString(report, StandardCharsets.UTF_8);
            } catch (NoSuchFileException ex) {
                System.out.println("read-after-delete=NoSuchFileException");
            }
            System.out.println("safe-missing=" + readIfPresent(report).isEmpty());

            System.out.println("slot-absent-before=" + Files.notExists(claim));
            Files.writeString(claim, "competitor", StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);
            try {
                Files.writeString(claim, "mine", StandardCharsets.UTF_8,
                        StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);
            } catch (FileAlreadyExistsException ex) {
                System.out.println("claim-after-create=FileAlreadyExistsException");
            }
            System.out.println("claim-content="
                    + Files.readString(claim, StandardCharsets.UTF_8));

            Files.writeString(report, "A", StandardCharsets.UTF_8);
            long checkedSize = Files.size(report);
            Files.writeString(report, "changed", StandardCharsets.UTF_8,
                    StandardOpenOption.WRITE, StandardOpenOption.TRUNCATE_EXISTING);
            System.out.println("size-when-checked=" + checkedSize);
            System.out.println("content-when-used="
                    + Files.readString(report, StandardCharsets.UTF_8));

            System.out.println("readable-when-checked=" + Files.isReadable(report));
            Files.delete(report);
            try {
                Files.readString(report, StandardCharsets.UTF_8);
            } catch (NoSuchFileException ex) {
                System.out.println("read-after-readable=NoSuchFileException");
            }
        } finally {
            Files.deleteIfExists(report);
            Files.deleteIfExists(claim);
            Files.deleteIfExists(work);
        }
    }
}
~~~

From the directory containing `src/`, using JDK 21 or a JDK supporting `--release 21`:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/CheckThenActExample.java
java -cp out demo.CheckThenActExample
~~~

**Exact stdout** on the tested default file system:

~~~text
exists-before=true
read-after-delete=NoSuchFileException
safe-missing=true
slot-absent-before=true
claim-after-create=FileAlreadyExistsException
claim-content=competitor
size-when-checked=1
content-when-used=changed
readable-when-checked=true
read-after-readable=NoSuchFileException
~~~

### 4.1. Meaning of Each Result Group

**`exists-before=true` / `read-after-delete=NoSuchFileException`:** the file existed at `exists`, yet `Files.delete` changed that fact before `readString`. A successful existence check does not guarantee the next file open succeeds.

**`safe-missing=true`:** `readIfPresent` does not need `exists` beforehand. It attempts reading directly, treating only **`NoSuchFileException`** as "file absent" and letting other `IOException`s propagate. This is **the helper's contract choice**: never turning access errors, disk failures, or decoding errors into "no file".

**`slot-absent-before=true`:** before creation, `claim.txt` was confirmed absent. Then another actor (here the program itself for deterministic testing) created the file before the next step.

**`claim-after-create=FileAlreadyExistsException` / `claim-content=competitor`:** the second creation using `CREATE_NEW` fails instead of overwriting the file created by the competing actor. The file still contains `competitor`, untouched by `mine`.

**`size-when-checked=1` / `content-when-used=changed`:** initial data was just one ASCII byte `A`. After the size check, the program wrote `"changed"`, so subsequent reads observe the new content. The earlier reported size is no constraint on the byte count of later reads.

**`readable-when-checked=true` / `read-after-readable=NoSuchFileException`:** an `isReadable` result does not guarantee the file still exists or remains readable during the real operation.

The example deliberately alters files between statements; it **does not prove the JVM itself causes races**. It proves the assumption of unchanging state is invalid whenever any actor can mutate the file system between check and use.

## 5. Good Design Pattern: Attempt the Real Action and Catch the Appropriate Exception

For most file operations, instead of:

~~~java
// Anti-pattern: exists result can expire before read.
if (Files.exists(path)) {
    return Files.readString(path, StandardCharsets.UTF_8);
}
return "";
~~~

use a helper with a **clear error-handling contract**:

~~~java
static Optional<String> readIfPresent(Path path) throws IOException {
    try {
        return Optional.of(Files.readString(path, StandardCharsets.UTF_8));
    } catch (NoSuchFileException ex) {
        return Optional.empty();
    }
}
~~~

This is a **complete method** when placed in a class with imports for `Optional`, `Path`, `Files`, `StandardCharsets`, `IOException`, `NoSuchFileException`. It is the same helper run in the main example.

Benefits:

- Eliminates the gap created by a separate **`exists` step** prior to reading.
- Success rests on **an actual completed `readString`**, not a predictive boolean.
- `Optional.empty()` is used strictly for **the missing-file case**, if that is what your API chooses to model.
- Other errors still **propagate to the caller**, because retry/reporting/logging policies differ by cause.

**Do not misunderstand:** removing prechecks **does not eliminate all races during reading**. Another process can still modify file contents while reading proceeds, and the file system can still report I/O errors. This style removes false reliance on *stale check results*, rather than creating an immutable snapshot or transaction.

### 5.1. Do Not Catch Broadly and Treat Every Error as "Missing File"

Avoid:

~~~java
try {
    return Files.readString(path, StandardCharsets.UTF_8);
} catch (IOException ex) {
    return "";
}
~~~

This is a **counter-example**. It can mask `AccessDeniedException`, `MalformedInputException`, device failures, or many other situations behind a seemingly valid empty string.

Reading an empty file successfully and failing to read a file **are not the same business outcome**. To display friendly errors, preserve the root cause or classify specific exceptions and return an explicit error status rather than losing track of the failure.

### 5.2. Retries Must Be Bounded and Know Which Errors Are Retryable

When file state is volatile, **retrying** can suit certain transient failures. However, you must:

- Identify which errors are genuinely transient versus permission errors, bad paths, wrong charsets, or invalid data.
- Bound retry attempts/duration with backoff as needed.
- Ensure the retried operation is **idempotent** or paired with deduplication. Retrying writes can duplicate data or corrupt files.
- Never turn security/validation errors into infinite retry loops.

Calling `Files.exists` repeatedly before acting does not close the TOCTOU window. Even after the final check returns `true`, the file can change immediately afterward.

## 6. When You Want "Create Only If Absent": Use Atomic Operations

Common mistake:

~~~java
// Anti-pattern: another actor may create the file between these two lines.
if (Files.notExists(path)) {
    Files.writeString(path, content, StandardCharsets.UTF_8);
}
~~~

Problem: `Files.writeString` without options defaults to **create if missing or truncate existing file**. If another process creates the file between `notExists` and `writeString`, the snippet above can **overwrite their data**.

### 6.1. `StandardOpenOption.CREATE_NEW`

Enforce "create if name is absent" inside the write operation itself:

~~~java
try {
    Files.writeString(path, content, StandardCharsets.UTF_8,
            StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);
} catch (FileAlreadyExistsException ex) {
    // Name already existed at creation time: pick another name or report conflict.
}
~~~

This is an illustrative snippet requiring `Path path`, `String content`, and outer `IOException` handling.

Under `CREATE_NEW`'s contract, **checking existence and creating the file if absent** is a single operation **atomic with respect to activities that may affect that directory**. That is a critical guarantee missing from manually combining `notExists` + `writeString`.

**Limitations:** this guarantee covers **check-and-create**. It does not turn writing full content into an unobservable mid-write transaction, does not ensure data is flushed/durable across power loss, and does not eliminate I/O errors occurring after file creation.

### 6.2. `Files.createFile`

If you only need to create a new empty file and handle conflicts:

~~~java
try {
    Files.createFile(path);
} catch (FileAlreadyExistsException ex) {
    // File already existed at creation time.
}
~~~

Per Javadoc, `Files.createFile` checks existence and creates an empty file in **one atomic operation** at the API level, unlike `if (!exists) create...`.

Once created, contents can still be modified by others with permissions. To control the same file object across multiple steps, manage file handles/permissions and explicit operation contracts rather than relying solely on the `Path` name.

### 6.3. `CREATE` vs. `CREATE_NEW`

| Option | Meaning | Suitable For |
| --- | --- | --- |
| `CREATE` | Create file if absent; if present, may open existing file | Intentionally allowing writes to existing files |
| `CREATE_NEW` | Create file **only if absent**, reject existing names | Must not overwrite a file created by another party |
| `TRUNCATE_EXISTING` | When opened for writing, truncate existing file to size 0 | Intentional overwrite; dangerous if name was claimed |
| `APPEND` | Append bytes at end of file | Logs/appends per contract, **not an automatic logical transaction** |
| `WRITE` | Open write access | Intentionally modifying contents |

Never use `CREATE` or `TRUNCATE_EXISTING` as a substitute for `CREATE_NEW` in a "name must be absent" workflow. Even if `Files.notExists` just returned `true`, the name can be claimed immediately afterward.

## 7. Creating Directories: `createDirectories` Differs from Repeated Prechecks

Unreliable pattern:

~~~java
if (!Files.exists(directory)) {
    Files.createDirectory(directory);
}
~~~

If another actor creates the directory after `exists` and before `createDirectory`, your create call can throw `FileAlreadyExistsException` even though the final state already matches what you wanted.

When the goal is **ensuring a parent directory chain exists**, use:

~~~java
Files.createDirectories(directory);
~~~

`Files.createDirectories` creates missing parent directories, allows pre-existing directories per contract, and is designed for preparing directory trees. Still:

- It is **not an atomic transaction for the entire directory chain**.
- If an error occurs midway, **some already-created parent directories may remain**.
- If the path changes or a component is already a regular file, it can still fail.
- If the problem is "I must be the one creating this brand-new directory", `createDirectories` does not replace the conflict/ownership control of `createDirectory`.

Even when using the right method, still **handle exceptions from the actual operation**.

## 8. `Files.isReadable`, `isWritable`, `isRegularFile` Are Only Observations

Applications often precheck before opening:

~~~java
if (Files.isRegularFile(path) && Files.isReadable(path)) {
    return Files.readString(path, StandardCharsets.UTF_8);
}
~~~

This is a counter-example if the program treats those checks as *guarantees*. Between statements, the file can:

- Be deleted, renamed, or replaced with another object.
- Have its permissions modified.
- Be swapped with a directory, symlink, or different file.
- Have its contents altered while being read.

`isReadable` can also return `false` when **access permissions cannot be determined**, and even `true` is not a promise every subsequent open/read will succeed.

**When are checks still useful?** In UIs displaying preliminary status, in logs/diagnostics, when filtering file lists, or when choosing strategies based on approximate info. Even then, **error handling on the real operation must remain**.

### 8.1. `size`, Timestamps, and Attributes Are Not Permanent Snapshots

~~~java
long before = Files.size(path);
String text = Files.readString(path, StandardCharsets.UTF_8);
~~~

Both results are captured at two different instants. The file may grow/shrink, keep the same size while changing bytes, or be replaced between the two calls. Identical timestamps are likewise not proof contents did not change: time resolution, metadata update behavior, and external operations all affect them.

When a **consistent snapshot** of data is needed:

- Check whether the file system/storage offers suitable snapshots/versioning or locking.
- Where possible, **open one handle** and read under a concurrency-managed protocol instead of repeatedly re-resolving the name.
- For critical data, consider checksums, version markers, locking, or transactional mechanisms **specific to the storage system**.
- Never claim a file handle automatically prevents all concurrent content modifications: other processes can still write depending on OS and permissions.

`BasicFileAttributes.fileKey()` can help distinguish objects on some providers, yet it can be `null`, is filesystem-dependent, and does not replace race/ownership management.

## 9. Symlinks, `toRealPath`, and Path Traversal: Check Then Open Can Still Race

Common precheck before opening sensitive files:

~~~java
Path realRoot = allowedRoot.toRealPath();
Path realTarget = realRoot.resolve(userRelative).toRealPath();

if (!realTarget.startsWith(realRoot)) {
    throw new SecurityException("outside allowed root");
}

// The check above DOES NOT lock links/directories before opening.
String text = Files.readString(realTarget, StandardCharsets.UTF_8);
~~~

This is an **illustrative snippet insufficient to build a secure sandbox**, requiring appropriate variables and imports.

- `toRealPath()` asks the file system for the real path **at check time**.
- `Path.startsWith(Path)` compares **path components**, better than `String.startsWith` yet unable to stop subsequent changes.
- If an attacker can swap a symlink or directory between check and open, the subsequent operation can access a **different** object.
- `LinkOption.NOFOLLOW_LINKS` changes symlink following for supporting APIs; it **does not lock the entire directory tree**, nor replace security design.
- For sensitive access, consider OS permission controls and **directory-handle** APIs such as `SecureDirectoryStream` on supporting providers instead of trusting a chain of boolean checks.

**Distinguish two levels:** using `toRealPath` and `Path.startsWith` can be a **reasonable step to inspect current status**, whereas guaranteeing "never open outside the directory" against an adversary requires race-resistant access mechanisms, not just a canonicalized path check.

## 10. Multi-Step File Replacement: `ATOMIC_MOVE` Has a Specific Guarantee Scope

For config files needing updates, overwriting directly can expose readers to an empty or half-written file. A common pattern to consider:

1. Create a **separate temp file** inside the appropriate same file-system region.
2. Write the full content and handle errors in the write step.
3. Once content is ready, rename/move the temp file to the target using an appropriate API, such as `Files.move` with `StandardCopyOption.ATOMIC_MOVE` **if supported by the provider**.
4. Have policies for error handling, cleanup, and data durability per the file system.

Conceptual snippet:

~~~java
Files.move(staged, destination, StandardCopyOption.ATOMIC_MOVE);
~~~

This is an **illustrative snippet**, not a complete safe-write workflow. On filesystems lacking support for that operation, it can throw `AtomicMoveNotSupportedException`. With `ATOMIC_MOVE`, behavior when **target already exists** is implementation-dependent per the Javadoc contract; never assume adding `REPLACE_EXISTING` yields identical semantics across all providers.

**Do not confuse:** `ATOMIC_MOVE` states that **moving/renaming is a supported atomic operation**. It does not guarantee the whole sequence of creating the temp file, writing content, flushing, fsyncing, and moving forms a single transaction or survives power loss. Separate the goals: *not seeing partial writes*, *not overwriting others' files*, *surviving power loss*, or *preventing symlink races*.

## 11. Guarantee Scope: Atomic Creation Does Not Make Subsequent Steps Atomic

When seeing `Files.createFile` or `StandardOpenOption.CREATE_NEW`, assert only what Javadoc guarantees: **checking name absence and creating the file if absent is a single atomic step**.

Do not infer:

- All bytes written afterward appear simultaneously to every reader.
- File permissions will never change.
- Nobody can delete or rename the file right after creation.
- No other process can write to the content.
- The file will live forever if the process crashes.
- The file and its contents definitely survive power loss.

The same applies to `Files.deleteIfExists`: using this API avoids a redundant "exists then delete" step, yet should not be taken as a guarantee that deletion always succeeds or that the file cannot be recreated immediately afterward.

**Identify the business's required atomicity level**, then look up APIs and real filesystem/storage guarantees instead of chaining independent checks and calling it a transaction.

## 12. Designing Clear APIs and Exception Handling

A file workflow often has multiple outcome types:

| Real Outcome of Operation | How Application Can Handle |
| --- | --- |
| Read succeeded | Return data and continue |
| `NoSuchFileException` | If "no file" is normal, return `Optional.empty()` or suitable message |
| `FileAlreadyExistsException` | In create-new-only mode, report conflict or pick a new name |
| `AccessDeniedException` | Report missing permissions / denied access; never treat as empty file |
| `MalformedInputException` | Wrong charset or invalid bytes; handle per format and data policy |
| `AtomicMoveNotSupportedException` | Choose fallback strategy per real requirements; **do not claim non-atomic fallback is equivalent** |
| Other `IOException` | Log/diagnose, bounded retry if allowed, or fail |

Catching a specific subtype is how you **express business decisions**, not merely appeasing the compiler for checked exceptions.

### 12.1. Why Does `readIfPresent` Catch Only `NoSuchFileException`?

In the test, when no file sits at the path, the helper returns `Optional.empty()`. If it encountered `AccessDeniedException` or a device failure, returning an "empty value" would lie to the caller. That is why the helper catches only the error **meaning data may legitimately be absent**.

If the application needs to report **missing file, permission error, and I/O error** as three distinct states, define an explicit result type (e.g., a sealed interface/record in modern Java). There is no need to collapse all errors into `null` or empty strings.

### 12.2. Should `Files.exists` Be Used Before Showing a UI Option?

Yes, it can. If the purpose is showing a "file currently exists" hint to enable an open button, checking is useful. Still, when the user clicks the button, **attempt the open and handle errors**, because state may have changed while the user was deciding.

Distinguish a **status hint** from a **precondition guarantee**. The `Files` API never turns a previously read boolean into a lasting precondition.

## 13. Testing TOCTOU Reliably

A unit/integration test using two "nearly concurrent" threads can be flaky due to the scheduler: sometimes the race triggers, sometimes it does not. To test state-change logic, **control event ordering explicitly**:

1. Create file.
2. Check `exists`.
3. **Deliberately delete file**.
4. Attempt read and verify `NoSuchFileException`.

Or:

1. Check `notExists`.
2. Create file in a step acting as another actor.
3. Attempt creating again with `CREATE_NEW`.
4. Verify `FileAlreadyExistsException` **and that the original file was not overwritten**.

That is how `CheckThenActExample` works. The test reflects an interleaving possible in reality while producing deterministic stdout without guessing scheduler timing.

### 13.1. Additional Cases Worth Testing

- File deleted or renamed after fetching metadata.
- File replaced by directory after `isRegularFile`.
- Symlink swapped before opening (in test environments supporting symlinks).
- No read/write permission, or permissions changing after check.
- File content mutated while keeping the exact same size.
- Two actors racing to create the same name, or concurrently appending to one file.
- Writing a config file fails midway and cleaning up the temp file.
- `Files.exists`/`notExists` returning **indeterminate** when the provider refuses to report.
- File system lacking `ATOMIC_MOVE` and fallback workflow obeying the contract.

Do not make every test depend on symlink-creation privileges or file identity across all platforms. Cross-platform tests should use temp resources and portable boolean/exception assertions; symlink/security tests should run on the appropriate providers and privileges.

## 14. Common Mistakes

| Mistake | Why Is It Wrong? | Right Approach |
| --- | --- | --- |
| `if (Files.exists(p)) read(p)` and assuming no errors | File can vanish after check | Perform real read, handle `IOException` |
| `if (!Files.exists(p)) create(p)` | `!exists` can mean **indeterminate**, and name may be created after check | `CREATE_NEW` or `createFile` |
| `if (Files.notExists(p)) writeString(p, text)` | Default write may truncate a file just created by someone else | `CREATE_NEW` + handle `FileAlreadyExistsException` |
| `Files.isReadable(p) == true` means reading definitely works | Permissions/file can change afterward | Catch errors on open/read |
| `Files.size(p)` is fixed for the next read | File can be modified | Rely on actually read data or snapshot/versioning |
| `Files.readAttributes` proves immutable metadata | Result is only one observation | Do not hold assumptions across operations |
| `toRealPath().startsWith(root)` is a complete sandbox | Symlink/directory can change between check/open | Access via TOCTOU-resistant mechanisms when needed |
| Catching all `IOException` and returning empty | Hides permission/charset/system errors | Classify exceptions; never equate distinct failures |
| Calling `exists` multiple times to shrink the race | Race still exists right after final check | Design operations with atomic semantics or error contracts |
| Thinking `CREATE_NEW` makes full file writes a transaction | Only check-and-create is guaranteed atomic | Use staging/move/durability per needs |
| Thinking `ATOMIC_MOVE` is always available and replaces uniformly | Provider/FS-dependent; target-exists semantics vary | Handle unsupported and design overwrite policy |
| Forgetting to clean up temp resources after tests | Leaks files/directories | Use `try/finally`/try-with-resources |
| Relying on `String.startsWith` for boundaries | Character prefix is not a directory boundary | Use `Path.startsWith` + solve link/race issues |

## 15. Practice Exercises with Answers

**Exercise 1.** `Files.exists(path)` just returned `true`. Can you omit `try/catch` around `Files.readString(path, charset)` because the file is definitely still there?

**Answer:** No. The file may be deleted, renamed, have permissions changed, be modified, or hit I/O errors after the check. `readString` can still fail; handling checked `IOException` is mandatory per API.

**Exercise 2.** Why can `Files.notExists(path)` not serve as a "filename lock"?

**Answer:** It only observes the name at call time. Another actor can create that name right afterward. Use `CREATE_NEW` or `Files.createFile` for atomic check-and-create.

**Exercise 3.** If `Files.exists(path) == false`, can you conclude `Files.notExists(path) == true`?

**Answer:** No. When state is indeterminate, both can return `false`. Two separate calls can also observe the file system at two different instants.

**Exercise 4.** An application reads size and allocates a buffer of that exact size; the file grows before reading. What assumption failed?

**Answer:** Size is a metadata snapshot at check time, not an immutable bound for later reads. Use read APIs managing actual data volume or suitable snapshot/versioning mechanisms.

**Exercise 5.** `isReadable` returns `true`, then `newBufferedReader` fails. Does that mean Java `Files` has a bug?

**Answer:** No. File state, permissions, or filesystem can change; a check boolean does not guarantee a subsequent operation succeeds.

**Exercise 6.** Want to create a new report only if nobody else has used the name—should you use `CREATE` or `CREATE_NEW`?

**Answer:** `CREATE_NEW`. It provides atomic check-and-create and rejects existing names. `CREATE` does not mean "name must be absent".

**Exercise 7.** Does `Files.createDirectories(dir)` atomically create an entire `a/b/c` chain?

**Answer:** No. It creates parent directories as needed, yet does not promise the entire chain is an atomic transaction. On error, partially created parent directories may remain.

**Exercise 8.** Why are `toRealPath()` and `Path.startsWith(...)` insufficient to defend against all symlink race attacks?

**Answer:** Because after checking the real path, an actor with permission to alter directories/symlinks can redirect the target before opening. Race-reducing access designs are required, not just name checks.

**Exercise 9.** Should you catch all `IOException`s and return `Optional.empty()`?

**Answer:** No, unless business rules truly treat all I/O failures identically (which is rarely appropriate). For a "read if present" helper, catching only `NoSuchFileException` preserves permission and other I/O error info.

**Exercise 10.** Does `CREATE_NEW` mean the complete file is written and fsynced atomically so no data can be lost on power outage?

**Answer:** No. The guarantee is **check-and-create** of the filename in one atomic step. Writing contents, durability, and power-loss protection are separate requirements.

## 16. Code Review Checklist

- [ ] Treat `Files` check results solely as **information at the moment of observation**.
- [ ] Never hinge correctness of file operations on the gap between `exists/notExists/isReadable` and acting.
- [ ] When the goal is opening/reading/writing, execute that operation directly and handle exceptions semantically.
- [ ] Never treat `!Files.exists` as equivalent to `Files.notExists`.
- [ ] For "create only if absent", use `CREATE_NEW`/`Files.createFile`; avoid prechecks + truncating writes.
- [ ] For parent directory trees, use `createDirectories` appropriately and understand it lacks whole-chain atomicity.
- [ ] When file identity/ownership matters, reason about file handles, symlinks, and filesystem mutation.
- [ ] Never treat `toRealPath`/`isSameFile`/`readAttributes` as permanent snapshots.
- [ ] For critical files, separate "no overwrite", "no half-written visibility", "power-loss durability", and "symlink-race defense".
- [ ] When retrying, select appropriate errors, bound retries, and consider idempotence.
- [ ] Test interleavings deliberately instead of relying on delays/schedulers to hit races.
- [ ] Use Java NIO.2 and modern APIs with documented guarantees rather than legacy APIs.

## 17. Official Documentation Still Applicable

- [Java SE 21 — Files.exists](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html#exists(java.nio.file.Path,java.nio.file.LinkOption...)): point-in-time check only, does not guarantee subsequent access and can return indeterminate.
- [Java SE 21 — Files.notExists](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html#notExists(java.nio.file.Path,java.nio.file.LinkOption...)): not the negation of `exists` in all cases.
- [Java SE 21 — Files.isReadable](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html#isReadable(java.nio.file.Path)): best-effort check; state can change immediately.
- [Java SE 21 — Files.createFile](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html#createFile(java.nio.file.Path,java.nio.file.attribute.FileAttribute...)): atomic check-and-create.
- [Java SE 21 — StandardOpenOption.CREATE_NEW](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/StandardOpenOption.html#CREATE_NEW): atomic check-and-create when opening a file for writing.
- [Java SE 21 — Files.createDirectories](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html#createDirectories(java.nio.file.Path,java.nio.file.attribute.FileAttribute...)): creates parent directory chain, not atomic overall.
- [Java SE 21 — Files.move](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html#move(java.nio.file.Path,java.nio.file.Path,java.nio.file.CopyOption...)) and [StandardCopyOption.ATOMIC_MOVE](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/StandardCopyOption.html#ATOMIC_MOVE): atomic move if supported, plus limits on target and provider.
- [Java SE 21 — Files.readString](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html#readString(java.nio.file.Path,java.nio.charset.Charset)): actual read operation and exceptions.
- [Java SE 21 — SecureDirectoryStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/SecureDirectoryStream.html): directory-handle API on supporting providers to reduce race risks.
- [Java SE 21 — BasicFileAttributes](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/attribute/BasicFileAttributes.html): metadata, size, timestamps, and `fileKey`.

**Conclusion:** in a mutable file system, "checked" **does not mean** "still valid at use time". Design around the outcome of **the real operation and appropriate exceptions**, leverage `CREATE_NEW`/`createFile` when atomic check-and-create is needed, and handle symlinks/ownership/TOCTOU explicitly whenever security requirements demand it. This knowledge remains essential in modern Java.
