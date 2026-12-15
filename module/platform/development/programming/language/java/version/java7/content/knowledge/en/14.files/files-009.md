# Atomic Moves with `Files.move` and Handling `AtomicMoveNotSupportedException`

> **Topic:** `java.nio.file.Files.move(Path source, Path target, CopyOption... options)` and `StandardCopyOption.ATOMIC_MOVE`, two NIO.2 APIs available since **Java 7** and still used in modern Java. This lesson explains when a rename/move operation can be performed **atomically** at the filesystem level, how to properly catch `AtomicMoveNotSupportedException`, choosing **fail-closed** vs. **non-atomic fallback** per application contract, differences from `REPLACE_EXISTING`, and limitations regarding durability, symlinks, permissions, open files, and file-system provider support. Complete examples compile on **JDK 17+**.

## 1. Why Do We Need an Atomic Move?

Suppose an application generates a `report.json` report for another process to read. If new content is written directly to the public path, the reading process may open the file **while writing is still in progress** and see an incomplete file.

A common approach:

1. Create a separate **staging file** inside the target directory or on the same file store.
2. Write complete content to staging and **close** the writer/stream.
3. Ask the filesystem to move/rename staging to the public path as **a single atomic operation** if available.
4. Only when step 3 succeeds is **publishing the target name** considered complete.

Illustration:

```text
While writing:
output/
  .staging-123.tmp   (being written, not used as public name)
  report.json        (not present yet, or old version)

After closing the staging file and atomic move succeeds:
output/
  report.json        (public name pointing to the prepared file)
```

Here **atomic** means the filesystem operation is not observed as a sequence of temporary move steps with intermediate states under the `ATOMIC_MOVE` contract. It does not mean all operations inside the program automatically form a transaction, and **does not** automatically guarantee data remains intact after a crash/power loss.

For replacing an **existing** file, there is one more constraint: per Javadoc, when using `ATOMIC_MOVE` while target already exists, **whether it replaces or fails is implementation-dependent**. Therefore, the "publish a new file when target does not exist" pattern is simpler than "replace the current version" in terms of cross-platform compatibility requirements.

## 2. APIs You Must Know

Primary signature:

```java
public static Path move(
        Path source,
        Path target,
        CopyOption... options
) throws IOException;
```

This is an **illustrative signature** of the method in `java.nio.file.Files`, not code the learner must redeclare. Because it uses `CopyOption...` varargs, the call can pass no options or pass options such as `StandardCopyOption.ATOMIC_MOVE`.

Atomic call form:

```java
Files.move(source, target, StandardCopyOption.ATOMIC_MOVE);
```

This is a **snippet**; `source` and `target` are resolved `Path` objects, and the calling method must declare or handle `IOException`. Common imports:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.AtomicMoveNotSupportedException;
```

Two enum constants to distinguish:

| Option | Main Meaning | What to Remember |
| --- | --- | --- |
| No option | Move/rename with default behavior | May be non-atomic; typically rejects when target exists |
| `StandardCopyOption.REPLACE_EXISTING` | Request replacing target when possible | Does **not** make the move atomic |
| `StandardCopyOption.ATOMIC_MOVE` | Request an atomic move operation | May throw `AtomicMoveNotSupportedException`; when used, **all other options are ignored** |

### 2.1. Meaning of the Word "Atomic"

For a successful move with `ATOMIC_MOVE`, the filesystem performs the relocation/rename under the provider's atomicity guarantee. This suits publishing a fully prepared file: the public name appears in a single transition event, rather than exposing readers to a partial byte-by-byte copy from source to target.

However, a program may need multiple steps:

```text
Create staging file → write → close → move → update database → send notification
```

Only **the move step** is a candidate for an atomic filesystem operation. The whole sequence does not become **a distributed transaction**. If the database update fails after the move, Java does not roll back the file. If power is lost after rename, durability of metadata and written contents still depends on OS/filesystem and flush policies.

### 2.2. `ATOMIC_MOVE` Is Not a Guarantee of Success

Javadoc specifies that if the move cannot be performed as an atomic filesystem operation, Java throws `AtomicMoveNotSupportedException`. Causes can include:

- Source and target reside on **different FileStores**, requiring data copying rather than merely renaming a directory entry.
- The two paths belong to **different providers**.
- The provider or filesystem does not support the requested atomic move in the specific situation.
- Resource and environmental constraints can lead to **other `IOException`s** (missing permissions, file in use, unsuitable target, etc.), not necessarily `AtomicMoveNotSupportedException`.

**Do not guess support solely from the OS name.** Windows/Linux/macOS hosts can mount diverse filesystems, network shares, or providers with differing traits. Test the actual operation or verify capability in a controlled environment.

## 3. Basic Pattern: Request Atomic Move and Catch the Exact Exception

```java
try {
    Files.move(source, target, StandardCopyOption.ATOMIC_MOVE);
    // Reached only when Files.move returns normally.
} catch (AtomicMoveNotSupportedException unsupported) {
    // Decide: abort, keep staging, or fall back if contract allows.
}
```

This is a snippet with variables/imports already in place. `AtomicMoveNotSupportedException` is a **checked exception** under:

```text
Exception
  └─ IOException
       └─ FileSystemException
            └─ AtomicMoveNotSupportedException
```

Because it is a subtype of `IOException`, the specific handler for unsupported must come **before** `catch (IOException error)` if both are used:

```java
try {
    Files.move(source, target, StandardCopyOption.ATOMIC_MOVE);
} catch (AtomicMoveNotSupportedException unsupported) {
    // No atomicity guarantee in this scenario.
} catch (IOException otherIoError) {
    // Other I/O error: do not automatically treat as lack of atomic support.
}
```

Reversing the two `catch` blocks causes a compiler unreachable-catch error because the subclass is already caught by its superclass.

**Principle:** fall back due to missing atomic support only when you **deliberately** accept lowering the guarantee level. Never write `catch(IOException e)` and blindly retry `Files.move` without options; a permission error, locked file, or corrupted filesystem **is not a signal permitting downgrading guarantees**.

## 4. Complete Program: Checking Atomic Move on the Current Filesystem

Save as `AtomicMoveBasicDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

public class AtomicMoveBasicDemo {
    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("atomic-basic-");
        Path source = dir.resolve("incoming.tmp");
        Path target = dir.resolve("ready.txt");
        try {
            Files.writeString(source, "READY", StandardCharsets.UTF_8);
            try {
                Files.move(source, target, StandardCopyOption.ATOMIC_MOVE);
                System.out.println("atomic=SUPPORTED");
                System.out.println("sourceExists=" + Files.exists(source));
                System.out.println("targetContent=" +
                        Files.readString(target, StandardCharsets.UTF_8));
            } catch (AtomicMoveNotSupportedException unsupported) {
                System.out.println("atomic=UNSUPPORTED");
                System.out.println("sourceStillExists=" + Files.exists(source));
            }
        } finally {
            Files.deleteIfExists(source);
            Files.deleteIfExists(target);
            Files.deleteIfExists(dir);
        }
    }
}
```

Run with JDK 17+:

```bash
javac -encoding UTF-8 --release 17 AtomicMoveBasicDemo.java
java AtomicMoveBasicDemo
```

**Observed result on a supporting test filesystem**:

```text
atomic=SUPPORTED
sourceExists=false
targetContent=READY
```

**When the provider does not support atomic move** and raises the expected exception, the expected branch output is:

```text
atomic=UNSUPPORTED
sourceStillExists=true
```

These two branches are **not two real test runs**: the supported branch ran successfully on the test machine, while the unsupported branch represents contract behavior and is verified independently with a simulated test in Section 6.

### 4.1. Why Place Source and Target in the Same Directory?

`Files.createTempDirectory` creates an isolated test directory. Putting `source` and `target` there gives the provider a strong chance to perform an atomic rename without copying across file stores. Still, **being in the same directory is not absolute proof** that every provider always supports atomic move.

In real applications, creating staging **directly inside the target directory** is usually the sensible choice. Never create staging in the default temp directory and assume it shares the same volume as the publishing directory.

### 4.2. Difference Between Name and Content

Input is named `incoming.tmp` and holds `"READY"`. After a successful move:
- `sourceExists=false` when checked right after the call.
- `targetContent=READY`, read from the new path.
- No explicit `Files.copy` step appears in the code.
- `Files.move(...)` returns `Path target` upon normal completion.

Printing `sourceExists=false` is an observation **when no other process interferes** during the demo. In real concurrent programs, another actor could recreate the source name right after the move; never infer long-term guarantees from a single `Files.exists` call.

### 4.3. Why Is `REPLACE_EXISTING` Omitted in This Example?

`target` is constructed as a path name with **no pre-existing file before the move**. The demo focuses on atomic move without invoking existing-file replacement rules. For an existing target, behavior alongside `ATOMIC_MOVE` is **implementation-specific**, analyzed separately below.

## 5. Distinguishing "Atomic Unsupported" from Other Move Errors

Common conditions:

| Condition | Common Error Type | How to Interpret |
| --- | --- | --- |
| Provider cannot perform atomic move | `AtomicMoveNotSupportedException` | Atomicity requirement cannot be satisfied |
| Source no longer exists | `NoSuchFileException` or equivalent `IOException` | Source problem, not an invitation to fall back |
| Insufficient access/write permission | `AccessDeniedException` or `IOException` | Permission/config/resource issue |
| Target already exists and is rejected | `FileAlreadyExistsException` or `IOException` | Depends on options/provider; with `ATOMIC_MOVE`, existing-target behavior is implementation-dependent |
| Target is a non-empty or incompatible directory | `DirectoryNotEmptyException` or `IOException` | Do not infer atomic unsupported |
| Source/target on different FileStores | May raise `AtomicMoveNotSupportedException` when requesting atomic | Provider cannot guarantee an atomic move across that boundary |
| Invalid name per provider | `InvalidPathException` creating `Path` or later filesystem error | Validate input/path schema separately |
| File used/locked by another process | May be `IOException` depending on OS | Concurrency and file-handle condition |

The list of specific subclasses is not "guaranteed identical across every OS". Javadoc calls several specific exceptions **optional**. Robust design relies on the API contract and separating the unsupported branch from other I/O errors.

### 5.1. Using Exception Details for Diagnostics

`AtomicMoveNotSupportedException` extends `FileSystemException`, so it provides these methods:

```java
String sourcePath = unsupported.getFile();
String targetPath = unsupported.getOtherFile();
String detail = unsupported.getReason();
```

This is a snippet inside a `catch (AtomicMoveNotSupportedException unsupported)` handler. Values can be `null` if unavailable/omitted. Because they contain internal paths, **control logging and never expose full server paths** in public responses.

Other useful investigative details:
- Which providers do source and target belong to?
- Which file stores do they reside on?
- What options are passed alongside `ATOMIC_MOVE`?
- Do existing files/dirs have unusual permissions?
- Are antivirus, indexers, network filesystems, other processes, or background services interfering?

Do not assume that merely sharing a `FileStore` **guarantees** atomic move is available; it is only one supporting diagnostic signal.

## 6. Two Policies for Handling `AtomicMoveNotSupportedException`

When an atomic move request fails, there are **two valid strategies under different requirements**.

### 6.1. Fail-Closed: Never Downgrade Atomicity Guarantees

If data must **never appear at target in an incomplete form**, or interface contracts mandate atomic publishing, **rethrow the exception** or translate it into a handleable application error. Never switch automatically to a non-atomic move.

```java
try {
    Files.move(source, target, StandardCopyOption.ATOMIC_MOVE);
} catch (AtomicMoveNotSupportedException unsupported) {
    // Log safely and abort publishing.
    throw unsupported;
}
```

This is a snippet inside a method declaring `throws IOException`. When rethrown, the caller learns the atomic requirement **was not met**. The staging file may be retained for safe retry/ops diagnostics or cleaned up under an explicit rollback/cleanup policy. Do not blindly delete old files or temporary data when an incident needs investigation.

### 6.2. Fallback: Deliberately Accepting a Non-Atomic Move

An application might simply be moving a temp file to organize directories and accept that readers could observe an intermediate state if the provider must copy. In that case, fallback is a **policy decision**, not a technical "bug fix".

```java
try {
    Files.move(source, target, StandardCopyOption.ATOMIC_MOVE);
} catch (AtomicMoveNotSupportedException unsupported) {
    Files.move(source, target); // Fallback without atomicity guarantee.
}
```

This is a snippet, not a blanket recommendation. It fits only if the data tolerates a non-atomic operation and the application accounts for **the state if the non-atomic move fails**.

**Never log "atomic move succeeded" after falling back.** Business outcomes should distinguish `ATOMIC` from `NON_ATOMIC` whenever the difference matters to users or downstream systems.

### 6.3. Why Not Fall Back After Every `IOException`?

Another `IOException` can arise from missing permissions, out of disk space, deleted source, wrong target type, or real I/O failures. Retrying move without understanding the cause can:
- Overwrite data unintentionally if wrong options are added.
- Obscure what state source/target are currently in.
- Turn a config/permission error into a dangerous sequence of new mutations.
- Silently degrade the product's atomicity guarantees without the caller knowing.

Catch only the exception types you **know how to recover from**, letting other errors propagate per the caller's contract.

## 7. Complete Program: Simulating the Exception to Test Policies

A testing challenge: if the developer's machine supports atomic move, how can you **test the unsupported branch** without mounting a separate filesystem?

Solution: wrap the atomic operation in a small interface and use a **test double** that intentionally throws `AtomicMoveNotSupportedException`. This verifies the application's control flow accurately, though it **does not prove** whether the real filesystem supports atomic moves. Real integration tests remain necessary separately.

Save as `AtomicMovePolicyDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

public class AtomicMovePolicyDemo {
    @FunctionalInterface
    interface AtomicMover {
        void move(Path source, Path target) throws IOException;
    }

    static boolean publish(Path source, Path target, boolean allowFallback,
                           AtomicMover atomicMover) throws IOException {
        try {
            atomicMover.move(source, target);
            return true;
        } catch (AtomicMoveNotSupportedException unsupported) {
            if (!allowFallback) {
                throw unsupported;
            }
            Files.move(source, target);
            return false;
        }
    }

    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("atomic-policy-");
        Path sourceStrict = dir.resolve("strict.tmp");
        Path targetStrict = dir.resolve("strict.txt");
        Path sourceFallback = dir.resolve("fallback.tmp");
        Path targetFallback = dir.resolve("fallback.txt");
        Path sourceError = dir.resolve("other-error.tmp");
        Path targetError = dir.resolve("other-error.txt");

        AtomicMover simulatedUnsupported = (source, target) -> {
            throw new AtomicMoveNotSupportedException(
                    source.toString(), target.toString(), "test simulation");
        };

        try {
            Files.writeString(sourceStrict, "strict", StandardCharsets.UTF_8);
            try {
                publish(sourceStrict, targetStrict, false, simulatedUnsupported);
                throw new AssertionError("Expected unsupported atomic move");
            } catch (AtomicMoveNotSupportedException expected) {
                System.out.println("failClosed=UNSUPPORTED");
            }
            System.out.println("strictSourceRemains=" + Files.exists(sourceStrict));
            System.out.println("strictTargetAbsent=" + Files.notExists(targetStrict));

            Files.writeString(sourceFallback, "fallback", StandardCharsets.UTF_8);
            boolean atomic = publish(
                    sourceFallback, targetFallback, true, simulatedUnsupported);
            System.out.println("fallbackAtomic=" + atomic);
            System.out.println("fallbackContent=" +
                    Files.readString(targetFallback, StandardCharsets.UTF_8));

            Files.writeString(sourceError, "data", StandardCharsets.UTF_8);
            try {
                publish(sourceError, targetError, true, (source, target) -> {
                    throw new IOException("simulated I/O failure");
                });
                throw new AssertionError("Expected I/O failure");
            } catch (IOException expected) {
                System.out.println("otherError=" + expected.getMessage());
            }
            System.out.println("otherSourceRemains=" + Files.exists(sourceError));
        } finally {
            Files.deleteIfExists(sourceStrict);
            Files.deleteIfExists(targetStrict);
            Files.deleteIfExists(sourceFallback);
            Files.deleteIfExists(targetFallback);
            Files.deleteIfExists(sourceError);
            Files.deleteIfExists(targetError);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 AtomicMovePolicyDemo.java
java AtomicMovePolicyDemo
```

**Actually executed** stdout:

```text
failClosed=UNSUPPORTED
strictSourceRemains=true
strictTargetAbsent=true
fallbackAtomic=false
fallbackContent=fallback
otherError=simulated I/O failure
otherSourceRemains=true
```

### 7.1. Why Is This Test Suite Valuable?

- `simulatedUnsupported` intentionally throws the exact subclass under test, forcing execution into the `catch` branch independently of the underlying file store.
- With `allowFallback=false`, `publish` rethrows; source remains and target does not appear.
- With `allowFallback=true`, it calls `Files.move` **without `ATOMIC_MOVE`**; returning `false` expresses an unguaranteed non-atomic outcome, even if the provider happened to use a rename internally.
- An `IOException("simulated I/O failure")` is **not** `AtomicMoveNotSupportedException`, so it does not trigger fallback. That proves the code does not catch all `IOException`s indiscriminately.

**Accuracy on boolean meaning:** `publish` returns `true` when the `AtomicMover` path completes normally per interface contract. In production, pass an implementation that actually calls `Files.move(..., ATOMIC_MOVE)`. With a throwing test double, `true` never occurs; `false` indicates the fallback path. This **does not measure** atomicity of the option-less `Files.move` call: it simply verifies the application did not request/receive an atomic guarantee on fallback.

### 7.2. Plugging the Real Mover into the Same Design

In application code, you can pass:

```java
AtomicMovePolicyDemo.publish(
        source,
        target,
        false,
        (s, t) -> {
            Files.move(s, t, StandardCopyOption.ATOMIC_MOVE);
        }
);
```

This is a **snippet within the context of the class/variables from the full program**, with policy `false` meaning no fallback. Whether to inject an interface or call `Files.move` directly depends on error/provider testability needs; not every tiny method needs an abstraction.

### 7.3. When Can Fallback Make Data Unsafe?

If the application lets readers open `target` as soon as it appears, and a non-atomic move must copy a large file across file stores, readers can observe an incomplete `target`. If that is **unacceptable**, set `allowFallback=false` and avoid non-atomic publication.

If fallback is allowed, consider designing it so readers never read the target mid-copy—for example, copying to a **non-public staging name** on the target file store, completing the copy, and then attempting an atomic rename **on the target file store**. This plan still depends on atomic capability at the final step and requires its own cleanup/recovery.

## 8. Staging → Close → Atomic Publish Workflow

A modern use case: generating new data so downstream consumers only see a completely written file. Program steps:

1. Create a test directory owned by the code.
2. Create a staging file **directly inside the target directory**.
3. Write a UTF-8 String to staging and close the `Files.writeString` resource.
4. Call `Files.move(staging, target, ATOMIC_MOVE)` with `target` absent.
5. If unsupported, **do not fall back**; report the issue clearly.
6. Clean up test data.

### 8.1. Complete Program

Save as `StagedAtomicPublishDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

public class StagedAtomicPublishDemo {
    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("atomic-publish-");
        Path target = dir.resolve("published.txt");
        Path staging = null;
        try {
            staging = Files.createTempFile(dir, ".staging-", ".tmp");
            Files.writeString(staging, "COMPLETE", StandardCharsets.UTF_8);

            try {
                Files.move(staging, target, StandardCopyOption.ATOMIC_MOVE);
                System.out.println("publish=ATOMIC");
                System.out.println("content=" +
                        Files.readString(target, StandardCharsets.UTF_8));
                System.out.println("stagingGone=" + Files.notExists(staging));
            } catch (AtomicMoveNotSupportedException unsupported) {
                System.out.println("publish=UNSUPPORTED");
                System.out.println("stagingRetained=" + Files.exists(staging));
            }
        } finally {
            if (staging != null) {
                Files.deleteIfExists(staging);
            }
            Files.deleteIfExists(target);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 StagedAtomicPublishDemo.java
java StagedAtomicPublishDemo
```

Verified stdout on a supporting file store:

```text
publish=ATOMIC
content=COMPLETE
stagingGone=true
```

When the provider cannot perform an atomic move, the expected branch is:

```text
publish=UNSUPPORTED
stagingRetained=true
```

In the unsupported branch, the code **does not publish `published.txt`** via a non-atomic move. It retains staging until the `finally` cleanup and reports that the requirement was not met. This illustrates **fail-closed** behavior; real applications may keep staging for safe retry, move to a suitable file store, or return an error to the caller rather than always deleting it.

### 8.2. Why `Files.createTempFile(dir, ...)` Instead of `Files.createTempFile(prefix,suffix)`?

The overload accepting `dir` creates staging in the **application-chosen target directory**. The overload without `dir` uses the default temp location, which may sit on a different volume. Cross-volume atomic moves cannot be assumed supported.

**Note on target name:** the example creates a brand-new target. If another actor could create `published.txt` before the move, behavior with `ATOMIC_MOVE` when target exists is implementation-specific. Thus a workflow requiring **no overwrite** under concurrency needs a separate naming/locking/permission strategy; `Files.notExists(target)` before move **does not yield atomic check-and-create**.

### 8.3. Data Is Fully Written, Yet Is It Durable After Power Loss?

Completing writes and closing streams are reasonable preconditions to publish, but **atomic visibility** and **crash durability** are two separate properties.

- Atomic rename generally governs how a directory entry transitions from before to after while the system is running.
- On power loss, file contents and directory entry metadata may not yet be durably flushed to physical media under every configuration.
- When system-level durability is required, study `FileChannel.force(...)`/`FileDescriptor.sync()` along with directory metadata flush policies and actual OS/filesystem guarantees. Java provides no single portable "atomic move + durable file + durable directory" call across all providers.

**Conclusion:** Never present `ATOMIC_MOVE` as a substitute for durable storage, transaction logs, backups, or database commit ordering requirements.

## 9. How Does `REPLACE_EXISTING` Differ from `ATOMIC_MOVE`?

These two options answer **two different questions**:

- **`REPLACE_EXISTING`:** when used in a non-atomic move, allows replacing an existing target file (with limits such as non-empty directories).
- **`ATOMIC_MOVE`:** requires the **move operation itself** to be executed atomically by the provider.

Crucial point from `Files.move` Javadoc: **when `ATOMIC_MOVE` is present, all other options are ignored**. If target already exists, whether the provider replaces target or throws `IOException` is **implementation-specific**.

Therefore, this snippet is **not a portable guarantee** that replacement is both atomic and always overwrites:

```java
Files.move(
    source,
    target,
    StandardCopyOption.ATOMIC_MOVE,
    StandardCopyOption.REPLACE_EXISTING
);
```

This snippet illustrates a situation requiring caution. It cannot be interpreted as "Java performs atomic replace if target exists thanks to `REPLACE_EXISTING`". A provider may replace or reject per its `ATOMIC_MOVE` contract.

### 9.1. If Target Exists and Business Logic Wants Replacement

An application publishing configuration may need to **swap from old content to new content** without readers seeing a partial file. On a file store/provider tested and documented for atomic replacement capability, staging + atomic rename can fit.

For a **cross-platform design**, however, verify:
- Does the product strictly require **atomic replacement**?
- Does the target filesystem support replacing under `ATOMIC_MOVE`?
- Are there multiple concurrent writers?
- Do readers hold open file handles?
- Do backups/versions/rollbacks need to be retained?
- Which metadata and durability steps remain to be handled?

If these conditions are unverified, never promise that combining `REPLACE_EXISTING` with `ATOMIC_MOVE` solves everything.

### 9.2. When You Only Need Replace Without Requiring Atomicity

Example:

```java
Files.move(source, target, StandardCopyOption.REPLACE_EXISTING);
```

This is a snippet with valid `source`/`target`. It allows replacing during a non-atomic move, yet **provides no atomic visibility guarantee**. Before using in production, consider overwrite policy, backups, and failure states on I/O errors.

## 10. Complete Program: Rejecting Existing Target vs. Intentional Replace

Save as `NonAtomicReplaceDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

public class NonAtomicReplaceDemo {
    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("replace-demo-");
        Path source = dir.resolve("new.txt");
        Path target = dir.resolve("existing.txt");
        try {
            Files.writeString(source, "NEW", StandardCharsets.UTF_8);
            Files.writeString(target, "OLD", StandardCharsets.UTF_8);

            try {
                Files.move(source, target);
                throw new AssertionError("Existing target should be rejected");
            } catch (FileAlreadyExistsException expected) {
                System.out.println("withoutReplace=REJECTED");
            }
            System.out.println("sourceStillExists=" + Files.exists(source));
            System.out.println("targetBefore=" +
                    Files.readString(target, StandardCharsets.UTF_8));

            Files.move(source, target, StandardCopyOption.REPLACE_EXISTING);
            System.out.println("targetAfter=" +
                    Files.readString(target, StandardCharsets.UTF_8));
            System.out.println("sourceGone=" + Files.notExists(source));
        } finally {
            Files.deleteIfExists(source);
            Files.deleteIfExists(target);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 NonAtomicReplaceDemo.java
java NonAtomicReplaceDemo
```

Stdout on the test machine's default provider:

```text
withoutReplace=REJECTED
sourceStillExists=true
targetBefore=OLD
targetAfter=NEW
sourceGone=true
```

Analysis:

1. Source contains `NEW`, target contains `OLD`.
2. The first move **omits** `REPLACE_EXISTING`, so the default provider rejects with `FileAlreadyExistsException`; source and target keep their contents.
3. The second move includes `REPLACE_EXISTING`; target becomes `NEW`, and source is no longer at its original path.
4. The code **does not** use `ATOMIC_MOVE`, so you cannot infer from stdout that this replacement was atomic, even if the implementation happened to use an OS-level rename.

**Portability limit:** `FileAlreadyExistsException` is a specific exception that can depend on the provider; other I/O errors can still occur. This example was tested on a local file store supporting the observed behavior, not as a promise every filesystem prints identical stdout in every case.

## 11. When Source/Target Are on Different FileStores or Providers

An atomic move may be unavailable when source and target live on different volumes, mounts, or providers. In some cases a non-atomic move executes as **copy + delete**; that is a completely different mechanism from renaming a directory entry.

Key characteristics to remember:

| Condition | Impact to Consider |
| --- | --- |
| Same directory / same file store | Increases likelihood of atomic rename, yet **never an absolute guarantee** |
| Different FileStore | May require copying; `ATOMIC_MOVE` can be rejected |
| Different provider | Behavior and support depend on provider; may be rejected |
| Network filesystem | Metadata, caching, and rename/locking semantics may differ from local filesystems |
| Filesystem with special access controls | Permissions, share modes, or open files can cause move to fail |

### 11.1. Does `Files.getFileStore` Help Predict Support?

`Files.getFileStore(path)` retrieves file store information for an existing path. It helps diagnose which storage area two paths belong to, yet **is not an API guaranteeing `ATOMIC_MOVE` will succeed**. Two paths on the same file store can still hit other limits.

In particular, if target does not exist yet, inspect the existing parent directory of target rather than calling `getFileStore` directly on a non-existent filename and expecting it to work on all providers.

### 11.2. Strategy When Publishing Across File Stores

If source sits on volume A while public target sits on volume B, one design option is:

1. Copy contents to a **dedicated staging file on volume B** (not the public name).
2. After writing, verify required data and close all streams.
3. Move **volume B's staging file** to the public target name via `ATOMIC_MOVE` if supported on volume B.
4. Only after success, update application state and clean up source on A per contract.

This approach is **not an atomic move across two file stores**. Copying is a separate step that can fail, and the final move can still be unsupported. It needs its own cleanup/retry/verification.

## 12. Errors in Non-Atomic Moves and Recovery

Per `Files.move` Javadoc, when a **non-atomic** move throws `IOException`, the state of the files is **unspecified**. Possible outcomes include:
- Both source and target remain present.
- Target exists yet is incomplete.
- Some file attributes were not copied.
- Other states depending on provider and failure point.

Therefore, if policy permits non-atomic fallback, never write:

```java
try {
    Files.move(source, target);
} catch (IOException ignored) {
    Files.deleteIfExists(source); // Dangerous: state is unknown.
}
```

This is an **intentionally flawed error-handling snippet**, never to be run in production. If fallback fails, deleting source immediately can destroy the intact copy. Verify source/target existence and checksum/size if available, design staging/recovery, and report errors thoroughly enough to handle.

### 12.1. Recovering from `AtomicMoveNotSupportedException`

This exception notifies that **the atomic move requirement cannot be satisfied**. It is not an instruction to "retry the exact same call repeatedly with backoff". When the limitation is cross-FileStore or missing provider capability, waiting and retrying blindly changes nothing.

Possible actions:
- Stop and report that the environment does not meet the requirement.
- Place staging in an appropriate directory/file store and retry using a **different plan**.
- Allow fallback if functional specs accept losing atomicity.
- Log diagnostics safely, retaining or cleaning staging per policy.
- Verify the final result whenever any non-atomic operation occurred.

### 12.2. Should You Retry Every `IOException`?

No. Transient errors may have a retry policy, yet you must consider idempotence, destination state, open files, permissions, and contention. Uncontrolled repeated writes or moves can overwrite a newer version. Design retries as a stateful workflow rather than wrapping in `while(true)`.

## 13. Atomic Move Does Not Change Multiple Resources Together

If an application must update:
- `config.json`
- `users.json`
- `index.json`

then three `Files.move(..., ATOMIC_MOVE)` calls are **three separate atomic operations**, not a single transaction over all three files. Readers may see two files at the new version and one at the old version if reading between moves.

To publish a consistent multi-file logical version, common approaches include:
- Creating an immutable versioned directory and publishing a **manifest or version pointer** via an appropriate name-update step.
- Coordinating locks with readers.
- Using a database/transactional store when multi-item consistency constraints are required.
- Embedding a version ID in the manifest so readers verify a consistent dataset.

Publishing the pointer still carries its own provider atomicity, replacement behavior, and durability limits. Do not assume "atomic manifest" means all underlying data is already durable.

## 14. Pitfalls Involving Directories, Symlinks, and Open Files

### 14.1. Moving a Directory

`Files.move` can move/rename a directory when the implementation can do so appropriately. Moving a populated directory that would actually require moving individual entries across locations may cause the provider to report `IOException`. **Do not assume atomic moving of arbitrary directory trees across file stores is supported.**

When the goal is relocating an entire file tree across different storage locations, `Files.walkFileTree` with copy/delete may be required, which is a different workflow—not **one atomic move of the whole tree**.

### 14.2. Moving a Symbolic Link

Under the `Files.move` contract, if **source is a symbolic link**, the move relocates **the link itself**, not the contents of the file it points to. This matters greatly when inputs may be user-controlled.

A successful `ATOMIC_MOVE` does not verify that the path lies within an allowed directory. In security-sensitive applications, enforce root/path ownership, symlink policies, and filesystem permissions separately; atomicity and authorization are separate concerns.

### 14.3. Files Already Opened by Another Process

On some operating systems and providers, moving an open file can succeed under OS semantics; on others, being in use can cause the move to be rejected. Never assume it always succeeds on the same volume or always fails when a reader has the file open.

To reduce variability in examples, **close streams/writers before moving**, and only then open target to verify. If an application must hot-swap files while readers hold them open, test across all OSes/providers supported by the product.

### 14.4. Loss of Metadata and Attributes

`Files.move` may copy last-modified time if both file stores support it; providers may attempt to copy other attributes without necessarily failing if unable. Never assume permissions, owners, ACLs, extended attributes, or timestamp precision are always preserved across cross-provider moves.

Explicitly verify critical metadata after moving in appropriate workflows, and avoid adding `COPY_ATTRIBUTES` to "force" `ATOMIC_MOVE` to both move atomically and copy all metadata: per Javadoc, when `ATOMIC_MOVE` is specified, **other options are ignored**.

## 15. Security and Write Permissions: Essential Steps Outside Atomicity

If source/target names come from users, choosing `ATOMIC_MOVE` alone **does not make paths safe**. Applications must enforce allowed directories, verify `Path` under root, and check symlink/permission policies; if an attacker can swap directories between check and move, TOCTOU risks also arise.

Key principles:
- Storage roots must come from trusted configuration.
- Do not let callers supply full paths outside allowed areas when only relative filenames are needed.
- Staging files and their containing directories should be managed by the application with appropriate permissions.
- Public target names must not allow overwriting another user's document merely because `REPLACE_EXISTING` is enabled.
- Never return raw full server paths/stack traces to clients.
- In multi-tenant systems, check document/tenant authorization explicitly rather than checking path prefixes alone.
- Where race-resistant path traversal protection is required, consider directory-handle-relative APIs and provider constraints rather than assuming `normalize()` controls symlinks.

**Lesson scope:** Deep path-containment and symlink-authorization analysis is a separate specialty. Within this scope, the takeaway is that **atomic move is not a substitute for access controls and path validation**.

## 16. Defining Business Statuses for Move Outcomes

Some systems need to distinguish at least:

| Status | When It Occurs | What Should Be Reported |
| --- | --- | --- |
| `ATOMIC_OK` | Move with `ATOMIC_MOVE` returned normally | Move step was executed atomically by provider per contract |
| `ATOMIC_UNSUPPORTED` | Caught `AtomicMoveNotSupportedException` with no fallback | Not published atomically; environment/policy needs attention |
| `NON_ATOMIC_OK` | Fallback permitted and move without `ATOMIC_MOVE` returned normally | Move succeeded without an atomicity guarantee |
| `FAILED_IO` | Another `IOException` occurred or fallback also failed | Do not report success; investigate source/target state |
| `REJECTED_POLICY` | Input/operation lacked permission or preconditions per contract | Rejected before touching files |
| `UNKNOWN_OUTCOME` | Interrupted/indeterminate state after non-atomic error | Requires reconciliation before retrying |

These status names are **application design suggestions**, not built-in JDK enums. Design internal APIs to report clear outcomes or throw appropriate exceptions rather than collapsing everything into a boolean "moved".

### 16.1. Should You Return a Boolean Like PolicyDemo?

In `AtomicMovePolicyDemo`, a boolean simplifies the test: `true` represents the atomic path, `false` represents fallback. In real systems, an `enum MoveMode { ATOMIC, NON_ATOMIC }` or a result record holding target, mode, and details expresses intent more clearly.

However, **never** return an `ATOMIC` status when the code merely called `Files.move(source, target)` assuming the provider used a rename. Without requesting `ATOMIC_MOVE`, the code has no API atomicity guarantee.

## 17. Designing Reliable Tests

At least **two test layers** are needed.

### 17.1. Unit Tests for Exception-Handling Branches

Use a test double like `simulatedUnsupported` to force execution of the unsupported branch. Verify:
- Fail-closed rethrows the exception and never invokes a non-atomic move.
- When fallback is enabled, execution proceeds to the non-atomic step and reports the actual guarantee level accurately.
- Other `IOException`s do not trigger fallback.
- No policy-violating overwrites occur.
- Staging cleanup does not accidentally delete old versions.

These tests are deterministic and independent of whether the developer machine supports `ATOMIC_MOVE`.

### 17.2. Integration Tests for Real Provider Capabilities

On every OS/file store in the deployment environment:
- Create source and target in **the same test directory**.
- Call `Files.move(..., ATOMIC_MOVE)` and record `SUPPORTED` or `UNSUPPORTED`.
- If the design requires **atomic replacement** of an existing file, test specifically against the target provider with real overwrite policies.
- Test target absent, target present, source absent, and permission limits.
- Cross-store: record the actual error returned by the provider; do not assume every filesystem throws the exact same subclass in every situation.
- Test startup/cleanup when leftover staging files remain from an earlier run.

**Never treat a single test printing `SUPPORTED` on a laptop as proof** for every network file store or production cluster.

### 17.3. Checking That Readers Never Observe Partial Content

To evaluate atomic publishing in a real environment, you can write an integration test coordinating reader and writer via concurrency primitives, having the reader repeatedly open target during updates. Still, a test **observing no errors** is not a mathematical proof that all races are eliminated. Rely on filesystem/API contracts, pairing tests as an empirical verification layer.

Specifically, stdout reading target once after a successful move **does not prove** concurrent readers never see intermediate data. `AtomicMoveBasicDemo` proves only that the call branch succeeded and what the post-move content is; the atomicity guarantee comes from the `ATOMIC_MOVE` contract when implemented by the provider.

## 18. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Right Approach |
| --- | --- | --- |
| Calling `Files.move(source,target)` and calling it atomic | No atomicity request or guarantee | Pass `ATOMIC_MOVE` and handle unsupported |
| Catching `IOException` and always falling back | Masks permission/I/O errors and violates policy | Catch only `AtomicMoveNotSupportedException` when appropriate |
| Falling back even when app demands atomic publish | Readers may observe incomplete contents | Fail-closed |
| Combining `ATOMIC_MOVE` + `REPLACE_EXISTING` and promising overwrite | Other options ignored; existing-target behavior is implementation-dependent | Test/document provider policy |
| Checking `Files.exists(target)` before atomic move and trusting no overwrite | Race between check and move | Manage naming/permissions/locks appropriately |
| Creating staging in default temp and publishing to another volume | Cross-store atomic move is often unsupported | Create staging on target file store |
| Assuming same FileStore always guarantees atomic | Provider may still have limits | Test operation and handle exceptions |
| Using `Files.move(..., REPLACE_EXISTING)` for atomic publish | Replace does not guarantee atomicity | Request `ATOMIC_MOVE` if actually required |
| Ignoring `IOException` on fallback and reporting success | Target may be incomplete or source unmoved | Report error and reconcile |
| Deleting source right after a failed non-atomic move | Can destroy the only intact data copy | Inspect and recover per workflow |
| Using `ATOMIC_MOVE` as fsync/durable storage | Data/metadata may not be durable after crash | Design flushing/durability separately |
| Replacing multiple files with multiple atomic moves and calling it a transaction | Readers may see mixed versions | Manifest/version coordination or DB transactions |
| Assuming moving a symlink moves its target file | `Files.move` moves the link itself | Follow link contracts and permissions |
| Assuming every directory tree moves atomically | Provider may need to move individual entries | Understand directory/FileStore limits |
| Moving while a stream is still open | OS/provider behavior varies | Close streams before moving whenever possible |
| Using client input paths without validation | Risk of moving files outside allowed area | Containment + authorization + permissions |
| Compiling `Files.writeString` with Java 7 | Method added in Java 11 | Target JDK 17+ or use Java 7 `Files.write` |
| Testing only when `ATOMIC_MOVE` succeeds | Zero coverage on unsupported branch | Test doubles and integration tests |
| Retrying forever on unsupported | Provider limitation may be permanent | Change plan or fail clearly |
| Exposing full paths/exceptions to clients | Leaks server structure | Separate internal diagnostics from public responses |

## 19. Common Confusions About Java Versions

`Files.move`, `StandardCopyOption.ATOMIC_MOVE`, `AtomicMoveNotSupportedException`, `FileSystemException`, `Files.createTempFile`, and `try-with-resources` are all **Java 7 APIs/syntax** and still work well in modern Java.

Learning examples here use **JDK 17+** so `Files.writeString` and `Files.readString` (added in **Java 11**) keep short-file creation/reading concise. If a project must build at Java 7 source/target level, substitute `Files.write(path, bytes)` and `new String(Files.readAllBytes(path), StandardCharsets.UTF_8)` with proper resource handling; that is a compatibility choice, **not advice to return to obsolete APIs**.

Equivalent snippet when Java 7 APIs are required:

```java
Files.write(path, "READY".getBytes(StandardCharsets.UTF_8));
String content = new String(
        Files.readAllBytes(path),
        StandardCharsets.UTF_8
);
```

This is a snippet with `Path path` and imports already present. For large files, stream instead of loading all into RAM. The atomic move topic itself **does not depend** on which API wrote the staging file contents.

## 20. Exercises with Guided Solutions

**Question 1.** When is `Files.move(source,target)` considered to carry an atomic guarantee?  
**Answer:** When called with `StandardCopyOption.ATOMIC_MOVE` and returning normally per the provider's contract. Calls without the option are not automatically promoted to atomic guarantees.

**Question 2.** Is `AtomicMoveNotSupportedException` checked or unchecked?  
**Answer:** Checked, because it is a subclass of `IOException`. Callers must catch or declare it.

**Question 3.** Source is on volume A, target is on volume B. Can we assume `ATOMIC_MOVE` succeeds?  
**Answer:** No. The provider may need to copy data across file stores, cannot perform it as an atomic move, and throws `AtomicMoveNotSupportedException`.

**Question 4.** If atomic move is unsupported yet the contract mandates readers see only complete files, should we fall back automatically?  
**Answer:** No. Abort/recover or rebuild the staging strategy on the target file store; do not silently downgrade guarantees.

**Question 5.** Why can catching `IOException` and immediately retrying `Files.move` be dangerous?  
**Answer:** `IOException` could mean denied permissions, storage failure, missing source, etc. Not every error is atomic-unsupported; blind retry/fallback can leave state uncontrollable.

**Question 6.** Does adding `REPLACE_EXISTING` to `ATOMIC_MOVE` guarantee an existing target is always replaced?  
**Answer:** No. When `ATOMIC_MOVE` is specified, other options are ignored; whether an existing target is replaced or throws `IOException` is implementation-dependent.

**Question 7.** Does `Files.move(source,target,REPLACE_EXISTING)` promise atomicity?  
**Answer:** No. It requests replacement when supported, without requesting an atomic filesystem operation.

**Question 8.** Why is creating staging in the target directory usually helpful?  
**Answer:** It avoids needing cross-file-store copies and increases the chance of atomic rename, though it is not a guarantee every provider supports it.

**Question 9.** After an atomic move, is the file guaranteed to survive a power loss?  
**Answer:** Not based on `ATOMIC_MOVE` alone. Crash durability/flushing of file contents and metadata must be designed separately.

**Question 10.** Can you use three atomic moves to update three files and call it a transaction?  
**Answer:** No. Each move is independently atomic; coordination/versioning is required if a consistent multi-file dataset is needed.

**Question 11.** If a non-atomic fallback throws `IOException`, are source and target guaranteed intact?  
**Answer:** No. Javadoc notes state after a failed non-atomic move is unspecified; reconciliation is required.

**Question 12.** Does `Files.move` with a symbolic link source move the link or the target file?  
**Answer:** It moves the symbolic link itself per contract, not the file the link points to.

**Question 13.** Do unit tests need a second physical drive to test the unsupported branch?  
**Answer:** No. Use a test double throwing `AtomicMoveNotSupportedException` to test policies; integration tests can verify real providers separately.

**Question 14.** Why doesn't `Files.exists(target) == false` before moving guarantee target stays absent at move time?  
**Answer:** There is a race between check and use; another actor can create that name in between.

**Question 15.** Does a successful atomic move confirm the application had authorization to access the document?  
**Answer:** No. User/document authorization and path containment must be checked separately.

### Practice A — Fail-Closed

Run `AtomicMovePolicyDemo`, keep `allowFallback=false`, and verify source remains while target stays absent when the mock throws unsupported. Change it to `true` and observe the different data flow.

### Practice B — Errors Other Than Unsupported

Modify the test double to throw `NoSuchFileException` or `AccessDeniedException`. Verify they are **not** swallowed by the unsupported handler and turned into a fallback.

### Practice C — Same-FileStore Staging

Run `StagedAtomicPublishDemo`, then edit the code to create staging via `Files.createTempFile("x", ".tmp")` without passing a directory. Compare the actual locations of staging and target, explaining why choosing the target directory is more reliable. Do not force a cross-volume setup if the machine lacks one.

### Practice D — Existing Target

Run `NonAtomicReplaceDemo` to verify why the optionless move is rejected while `REPLACE_EXISTING` replaces successfully on the test provider. **Do not generalize that behavior to `ATOMIC_MOVE`**; re-read Javadoc to see the difference.

### Practice E — Atomic Capability

Run `AtomicMoveBasicDemo` on the local filesystem and in another test environment if permitted. Record `SUPPORTED`/`UNSUPPORTED` and the file store type; never fake an error and label it a real integration test result.

### Practice F — Status Representation

Write an `enum MoveOutcome { ATOMIC, NON_ATOMIC }` and replace the boolean in `PolicyDemo` with the enum. Keep propagating the distinction to callers. Design the error path to throw `IOException` or return a real status result.

### Practice G — Reader and Writer

Design an experiment with a writer writing staging, closing, and publishing while a reader reads the public name. On providers supporting atomic rename, the test must not observe a partially copied file from **the move step**. Distinguish post-move content verification from provider concurrency guarantees.

### Practice H — Recovery Testing

Simulate a failed non-atomic fallback using a test double and design a workflow checking existence, size, and hash of source/target before retrying. Never delete source without sufficient evidence that data was safely persisted.

## 21. Pre-Production Checklist

1. **Is atomicity truly required?** If not, `Files.move` with suitable options may suffice.
2. **Which file stores/providers hold source and target?** Is staging created in the target directory?
3. **Could target already exist?** If so, has replacement under `ATOMIC_MOVE` been verified on the target provider?
4. **Is fallback allowed?** If yes, does the product accept readers seeing intermediate states?
5. **Is `AtomicMoveNotSupportedException` caught specifically?** Are other `IOException`s propagated per contract?
6. **Are file streams/writers closed before moving?** Are other handles/processes using the file?
7. **Are atomic vs. non-atomic outcomes recorded differently?** Are abnormal error paths ever ignored?
8. **Can target change during the move?** Are permissions, locking, staging names, and race policies in place?
9. **Are path containment, symlinks, and authorization validated?** Atomicity does not solve them.
10. **Are safe cleanup and retry designed?** Especially after a failed non-atomic fallback.
11. **Is crash durability required?** Have file/directory flushes been studied for the target OS/filesystem?
12. **Do multiple files form a single logical version?** Is there a coordination/manifest/transaction layer?
13. **Are there unit tests for unsupported and integration tests on real providers?**
14. **Does the build command match the Java target?** E.g., Java 17+ for `Files.readString/writeString`; core atomic move exists since Java 7.
15. **Do error messages leak file paths or internal data?** Separate diagnostic logs from public responses.

## 22. Official Documentation

- [Java SE 17 — Files.move](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html#move(java.nio.file.Path,java.nio.file.Path,java.nio.file.CopyOption...)): definition of move, `ATOMIC_MOVE`, existing-target behavior, errors, metadata, and state when non-atomic move fails.
- [Java SE 17 — StandardCopyOption](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/StandardCopyOption.html): enum constants `ATOMIC_MOVE`, `REPLACE_EXISTING`, `COPY_ATTRIBUTES`.
- [Java SE 17 — AtomicMoveNotSupportedException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/AtomicMoveNotSupportedException.html): checked exception when atomic move cannot be performed.
- [Java SE 17 — FileSystemException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystemException.html): `getFile`, `getOtherFile`, `getReason` for diagnostics.
- [Java SE 17 — Path](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html): `resolve`/`resolveSibling`/`toAbsolutePath` and path structure.
- [Java SE 17 — FileStore](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileStore.html): underlying storage store information.
- [Java SE 17 — FileChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/FileChannel.html): `force` and considerations for pushing changes to storage.
- [Dev.java — Moving, Copying and Deleting Files](https://dev.java/learn/api/io/java-io/file-system/move-copy-delete/): NIO.2 API usage examples and meaning of atomic operations.

**Core takeaway:** `Files.move(source, target, ATOMIC_MOVE)` succeeds as an **atomic filesystem operation** only when supported by the provider; otherwise, `AtomicMoveNotSupportedException` gives the application the opportunity to **stop safely** or **fall back deliberately**. `ATOMIC_MOVE` does not guarantee overwriting an existing target, does not imply durability or multi-file transactions, and does not replace access controls. Create staging on the target file store, close data before publishing, catch the right exception, and design recovery according to the guarantee level the application genuinely needs.
