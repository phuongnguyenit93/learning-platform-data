# Walking File Trees in Java: Handling Failing Files, Skipping Branches, or Stopping Early

## 1. Problem and Objectives

When traversing a directory with thousands of files or many subdirectories, an application usually does not want to "read everything at all costs". Common scenarios include:

- A file no longer exists right when the process tries to read its attributes.
- A directory cannot be opened due to access permissions or an I/O error.
- A branch contains cache, temporary data, or out-of-scope information and must be **skipped as a whole subtree**.
- Upon encountering a qualifying file, the program only wants to skip **the remaining sibling files at the same level**.
- Once the first match is found or a processing limit is reached, **the entire traversal must stop**.
- Operators need to know whether a scan **completed** or **was partially skipped/failed/stopped intentionally**.

Since **Java 7**, Java NIO.2 provides the API:

```java
Files.walkFileTree(start, visitor);
```

where `start` is a `Path` object and `visitor` implements `FileVisitor<Path>`. For most needs, you can extend `SimpleFileVisitor<Path>` and override only the required callbacks.

The core of this lesson is distinguishing **three groups of decisions**:

1. **Continuing or skipping during traversal:** returning `FileVisitResult.CONTINUE`, `SKIP_SUBTREE`, or `SKIP_SIBLINGS`.
2. **Intentional termination:** returning `FileVisitResult.TERMINATE`.
3. **Reporting real failure:** throwing or propagating `IOException`, instead of swallowing errors and silently reporting that the scan succeeded.

These APIs **remain supported and used in Java 17+ and modern Java**. The complete runnable example in this lesson uses JDK 17; it does not rely on legacy techniques.

## 2. Callback Lifecycle of `FileVisitor`

`FileVisitor<T>` has four important methods when `T` is `Path`:

| Callback | When Called | Key Value or Information |
| --- | --- | --- |
| `preVisitDirectory(Path dir, BasicFileAttributes attrs)` | Before traversing a directory's contents | Decides whether to enter the branch |
| `visitFile(Path file, BasicFileAttributes attrs)` | When visiting an entry treated as a file | Reads metadata, records file, continues/stops/skips siblings |
| `visitFileFailed(Path file, IOException exc)` | When an entry cannot be visited due to an I/O error during traversal | Error policy: controlled skip, skip siblings, stop, or throw |
| `postVisitDirectory(Path dir, IOException exc)` | After finishing directory traversal, or upon an error iterating entries inside | `exc` can be `null` or an `IOException` to handle |

**Do not assume a directory always has a matching `preVisitDirectory`/`postVisitDirectory` pair.** If `preVisitDirectory` returns `SKIP_SUBTREE` or `SKIP_SIBLINGS`, `postVisitDirectory` is **not called** for that directory. If `TERMINATE` is returned, traversal ends without subsequent completion callbacks. If a callback throws an exception, traversal can abort.

Picture a directory tree:

```text
root/
├── archive/
│   ├── old.log
│   └── images/
│       └── old.png
├── reports/
│   ├── 2025.csv
│   └── 2026.csv
└── config.json
```

With a policy of "do not enter `archive`", when `preVisitDirectory(archive, ...)` returns `SKIP_SUBTREE`, the file `old.log`, the directory `images`, and `old.png` are **not visited**. Entries outside `archive` can still be traversed unless another error or decision stops the scan.

**Listing order within the same directory must not be relied upon as a business guarantee.** Do not write tests assuming `2025.csv` is always visited before `2026.csv` just because its name comes earlier alphabetically.

## 3. The Four `FileVisitResult` Values and Their Scope of Impact

`FileVisitResult` is an enum containing four values:

| Result | Core Meaning | Typical Use |
| --- | --- | --- |
| `CONTINUE` | Continue traversal along the normal path | Finished processing a file, or agreed to skip a specific recorded error |
| `SKIP_SUBTREE` | Do not traverse entries under **the current directory** | Returned from `preVisitDirectory` when skipping a branch |
| `SKIP_SIBLINGS` | Skip **the remaining sibling entries** in the corresponding parent directory | Achieved goal at a level; no need to inspect other entries at the same level |
| `TERMINATE` | Terminate the entire traversal | Found first result, exceeded quota, or received an intentional cancel request |

Important distinctions:

- **`SKIP_SUBTREE`** primarily has meaning in `preVisitDirectory`, when deciding whether to enter a directory. It does **not** mean "stop the program" or "skip every other branch".
- **`SKIP_SIBLINGS`** affects **remaining entries at the same level**; if called inside a subdirectory, branches outside that level's scope can still be traversed.
- **`TERMINATE`** stops the **entire** `walkFileTree` call. Returning normally with this value differs from throwing an I/O exception, and the caller must track state if it needs to distinguish "completed" from "stopped early".
- **`CONTINUE` after an error** does not make the error disappear at the business level: if missing a file affects completeness, you must track an error count, report an incomplete scan, or choose fail-fast.

### Note on the Currently Executing Callback

If the program is inside `visitFile`, the callback receives one file; returning `SKIP_SIBLINGS` does not mean skipping only files "with the same extension". If you want to select by type, design the condition and target set beforehand.

Never return `null` from `FileVisitor`. The API expects a `FileVisitResult` value; returning `null` can throw `NullPointerException` and is not a way to stop traversal.

## 4. Starting with `SimpleFileVisitor` and the Default Strategy

`SimpleFileVisitor<Path>` provides default implementations so applications only override relevant callbacks:

```java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;

static void scan(Path start) throws IOException {
    Files.walkFileTree(start, new SimpleFileVisitor<Path>() {
        @Override
        public FileVisitResult visitFile(Path file,
                                         BasicFileAttributes attrs) {
            System.out.println(file.getFileName());
            return FileVisitResult.CONTINUE;
        }
    });
}
```

This is a **complete method to place inside a class**, requiring no external libraries. `SimpleFileVisitor` continues for normal cases by default and **does not silently swallow I/O errors**: `visitFileFailed` rethrows the exception by default, and `postVisitDirectory` also propagates the received exception when `exc != null`.

**Why is this a good baseline?** If an author only needs to read filenames, failing fast on I/O errors by default avoids reporting a "successful" result that silently missed many files due to permissions or directory read failures. When selective error-skipping is needed, explicitly override the permitted callbacks and cases.

## 5. Handling a Failing File with `visitFileFailed`

Signature:

```java
@Override
public FileVisitResult visitFileFailed(Path file, IOException exc)
        throws IOException {
    // Choose policy.
}
```

`file` identifies the path the walker was attempting to visit; `exc` is the associated I/O error. The error can arise from reading entry metadata, accessing a directory, or other traversal situations.

### 5.1. Selective Skipping, Not Swallowing Every Error

Suppose an application lists **optional** files. A file might disappear because another process cleaned it up right during the scan. If business rules allow skipping it, you can handle `NoSuchFileException` specifically:

```java
@Override
public FileVisitResult visitFileFailed(Path file, IOException exc)
        throws IOException {
    if (exc instanceof java.nio.file.NoSuchFileException) {
        System.err.println("Optional entry disappeared: "
                + file.getFileName());
        return FileVisitResult.CONTINUE;
    }
    throw exc;
}
```

This snippet is an **override method placed inside `SimpleFileVisitor<Path>`**.

**Exact meaning:**

- When `NoSuchFileException` fits the policy "optional entries may vanish", we **record it** and return `CONTINUE` to keep traversing.
- When encountering `AccessDeniedException`, `FileSystemLoopException`, or an unpermitted `IOException`, we **rethrow `exc`** so the caller knows the scan failed.
- For a scan required to be strictly complete, even `NoSuchFileException` may have to be propagated.
- Do not identify error types by checking `exc.getMessage().contains("not found")`; messages are unstable across OS, provider, and language settings.

**Never loosely say that returning `CONTINUE` turns a failed file into a successfully processed one.** Traversal may proceed, yet the failed entry was still not read; distinguish the number of visited files from the number of skipped files.

### 5.2. Skipping Sibling Files After an Error

If the policy genuinely is "when an entry in the current directory fails, stop processing other entries of **that directory**", you can return:

```java
@Override
public FileVisitResult visitFileFailed(Path file, IOException exc) {
    recordFailure(file, exc); // Application-defined method.
    return FileVisitResult.SKIP_SIBLINGS;
}
```

This is an **illustrative** snippet, not standalone because `recordFailure` must be defined yourself. `SKIP_SIBLINGS` does not stop the entire traversal; therefore, when scanning data that requires completeness, this policy requires extra caution: it can skip completely valid files at the same level.

### 5.3. When an Error Must Fail the Operation

When read permission is missing for a critical directory, the straightforward solution is usually:

```java
@Override
public FileVisitResult visitFileFailed(Path file, IOException exc)
        throws IOException {
    throw exc;
}
```

Throwing the error lets the caller receive the `IOException`, log it at the right layer, and decide whether to retry, report, or abort the task. `TERMINATE` also stops traversal, yet **does not automatically carry an `IOException` outward**; if you return `TERMINATE` without storing error state, the caller might mistake it for completion.

### 5.4. Do Not Rely on Intentionally Altering File Permissions in Cross-OS Tests

Trying to test `AccessDeniedException` by modifying directory ACLs often ties tests to account privileges, operating systems, filesystems, and CI environments. A unit test can **invoke the `visitFileFailed` callback directly with an intentionally constructed `IOException`** to verify policy decisions; just state clearly that it is a **callback simulation**, not proof that the real walker encountered a filesystem permission error.

The program in Section 14 combines **real file-tree traversal** for branch-skipping/early-stop decisions with **simulated callback invocations** to test error classification deterministically.

## 6. `postVisitDirectory(dir, exc)`: Errors When Traversing Directory Contents

This callback is called **after finishing processing a directory**. The `exc` parameter can be:

- `null` when traversing the directory's contents finished normally.
- An `IOException` if an I/O error occurred while listing/iterating the directory's entries.

Clear fail-fast handling pattern:

```java
@Override
public FileVisitResult postVisitDirectory(Path dir, IOException exc)
        throws IOException {
    if (exc != null) {
        throw exc;
    }
    return FileVisitResult.CONTINUE;
}
```

This is an **override method** inside a visitor.

### Distinguishing a Single File Error from a Directory Listing Error

| Situation | Relevant Callback | Typical Decision Needed |
| --- | --- | --- |
| Unable to read metadata/open entry to visit | `visitFileFailed(file, exc)` | Conditionally continue or propagate error |
| I/O error while iterating a directory's entry list | `postVisitDirectory(dir, exc)` | Usually fail if completeness is required |
| Do not want to traverse a directory at all | `preVisitDirectory(dir, attrs)` | `SKIP_SUBTREE` |
| Found desired match and no need to go further | `visitFile(file, attrs)` or appropriate callback | `TERMINATE` |
| Application-written callback body throws `IOException` | Error propagates out of `walkFileTree` | Caller catches; does not automatically route to `visitFileFailed` |

**Easy to miss:** if you override `postVisitDirectory` and always return `CONTINUE` regardless of `exc != null`, you can accidentally ignore directory read errors and report an incomplete result as complete.

### What If Intentionally Accepting a Failing Directory?

A "best effort" scanner can record the error and return `CONTINUE` to continue with accessible parts. When doing so, you must:

1. Mark the scan as **incomplete**.
2. Record the file/path and error type in an appropriate technical report.
3. Never emit a message saying "scanned all files" if a directory was skipped.
4. Let the business layer decide whether partial results may be used.

A `CONTINUE` statement only expresses **moving forward in traversal**, not a guarantee of success.

## 7. `SKIP_SUBTREE`: Skipping the Contents of a Branch

This is the right result when knowing a directory does not need inspection, such as a cache directory or one excluded by configuration.

```java
@Override
public FileVisitResult preVisitDirectory(Path dir,
                                         BasicFileAttributes attrs) {
    if ("cache".equals(String.valueOf(dir.getFileName()))) {
        return FileVisitResult.SKIP_SUBTREE;
    }
    return FileVisitResult.CONTINUE;
}
```

This is an **illustrative method placed inside a visitor**. Checking the name `cache` only makes sense if business rules exclude every directory with that name. When needing to exclude **one specific branch**, compare the identified `Path`, such as `dir.equals(ignoredPath)`, rather than matching coincidental names.

**Behavior:**

- Does not traverse files or subdirectories inside the excluded branch.
- Other branches can continue to be traversed.
- No `postVisitDirectory` call occurs for the directory skipped because `preVisitDirectory` returned `SKIP_SUBTREE`.
- Does not delete or alter directory contents; this controls **traversal** only, not a `Files.delete` operation.

### Model Example

```text
root/
├── ignored/
│   └── secret.txt
├── kept/
│   └── visible.txt
└── root.txt
```

If `preVisitDirectory(ignored)` returns `SKIP_SUBTREE`, the file-finding visitor records only `kept/visible.txt` and `root.txt`. Because sibling listing order is not guaranteed, sort the list **after traversal** before comparing against expected output in unit tests.

### Why Not Use `return TERMINATE` Here?

`TERMINATE` would **stop the entire traversal**, losing `kept/visible.txt` and `root.txt` if those files had not been processed yet. `SKIP_SUBTREE` scopes the effect to **just one branch**, matching the requirement to skip an excluded directory.

## 8. `SKIP_SIBLINGS`: Skipping Remaining Entries at the Same Level

Suppose we traverse a directory only to pick **any single qualifying entry**; once we encounter one file, we can skip the remaining files at the same level:

```java
@Override
public FileVisitResult visitFile(Path file, BasicFileAttributes attrs) {
    results.add(file); // Application-managed results list.
    return FileVisitResult.SKIP_SIBLINGS;
}
```

This is an **illustrative snippet with an externally declared `results` list**. When the current directory has three sibling files, the result is processing **one file** and skipping the rest. **Do not rely on filename order**: the first file visited could be `a.txt` or another name depending on the provider.

### `SKIP_SIBLINGS` vs. `SKIP_SUBTREE`

- `SKIP_SUBTREE` in `preVisitDirectory` avoids entering **the contents of the current directory**, yet can still visit sibling entries of that directory.
- `SKIP_SIBLINGS` from `visitFile` stops processing **remaining files/entries with the same parent** at the current level; it does not skip the rest of the tree outside that level.
- `SKIP_SIBLINGS` from `preVisitDirectory` also prevents traversing the current directory and remaining sibling entries; it is not the same as "only skipping the current directory's contents".

A strategy like "pick one file from **each** directory" can use `SKIP_SIBLINGS` at the right level, though subdirectories and completeness must be considered. If the requirement is "find the first match across the **entire tree**", `TERMINATE` usually expresses that more clearly.

### Impact on the Post-Visit Callback

When `visitFile` returns `SKIP_SIBLINGS`, visiting remaining sibling files is skipped. However, the parent directory can still **finish normally**, and the parent's `postVisitDirectory` callback is still invoked. In the lesson's test example, three files in one directory result in **exactly one `visitFile` and exactly one `postVisitDirectory` for that directory**.

## 9. `TERMINATE`: Stopping the Entire Traversal Early

If a program is searching for a file matching a condition and **only needs the first result**, it can stop the entire traversal:

```java
@Override
public FileVisitResult visitFile(Path file, BasicFileAttributes attrs) {
    if (file.getFileName() != null
            && file.getFileName().toString().endsWith(".json")) {
        found.set(file); // An application-defined holder.
        return FileVisitResult.TERMINATE;
    }
    return FileVisitResult.CONTINUE;
}
```

This is an **illustrative snippet**, not standalone because `found` must be declared with an appropriate type. In real code, avoid storing results in unsafe variables if the caller runs multiple scans concurrently.

**Two things you must understand:**

1. `TERMINATE` causes `Files.walkFileTree` to **return normally** after the stop decision. It does not throw an exception by default or return a status enum to the caller. Therefore, use a separate variable or result structure to know whether a file was found or cancelled due to a limit.
2. Do not expect `postVisitDirectory` to be called for "business cleanup" when traversal is terminated. Never place mandatory actions solely in `postVisitDirectory`.

### Early Termination Means an Incomplete Scan

When using `TERMINATE` to find **one** file, that is an **intentional success** if the contract only required one file. When using `TERMINATE` due to a critical error, however, the outcome is an **intentional failure**, which must not be displayed under the same status as "found all files".

If the application produces a summary report, record:

```text
status = COMPLETED | STOPPED_EARLY | FAILED
visitedFiles = ...
skippedSubtrees = ...
visitFailures = ...
stopReason = ...
```

This is an **illustrative business status template**, not a built-in Java type. `Files.walkFileTree` does not compute or return these numbers itself.

### `TERMINATE` Is Not an Asynchronous Cancellation Mechanism

A `TERMINATE` value can only be returned **from a currently executing callback**. If the thread is blocked inside a provider I/O call, the program cannot expect setting a boolean flag on another thread to immediately invoke the callback. Cancellation, interruption, timeouts, and resource closing must be designed explicitly for real environments.

## 10. Throwing `IOException` from a Callback: Different from `visitFileFailed`

A common misconception: "If my `visitFile` throws an `IOException`, `walkFileTree` will call `visitFileFailed` to ask whether to continue."

**Do not rely on that assumption.** Errors from **application callback code** propagate out of `walkFileTree`; `visitFileFailed` is primarily for **traversal errors when attempting to visit filesystem entries**.

Example of intentionally stopping with an error:

```java
Files.walkFileTree(start, new SimpleFileVisitor<Path>() {
    @Override
    public FileVisitResult visitFile(Path file, BasicFileAttributes attrs)
            throws IOException {
        throw new IOException("visitor callback stopped");
    }
});
```

This is an illustrative snippet inside a method declaring `throws IOException`. At the caller layer, `IOException` propagates upward; `visitFileFailed` does not automatically swallow it.

### Choosing Between `TERMINATE` and `throw`

| Goal | Usually Correct Choice | Why |
| --- | --- | --- |
| Found the single needed result | `TERMINATE` | Intentional stop, not an I/O error |
| Reached configured result count limit | `TERMINATE` with status | Valid stop per policy |
| Optional file vanished; scan allowed to omit it | `visitFileFailed` + `CONTINUE` and record | Do not halt whole tree for an optional entry |
| Lacking permission to read a required directory | Propagate `IOException`/`AccessDeniedException` | Caller knows completeness cannot be guaranteed |
| Error occurred while app processed file contents | Throw or wrap with appropriate cause | Do not turn real data errors into "scan finished" |
| User cancelled operation and app stops at next callback | `TERMINATE` + cancelled status | Distinguishes cancellation from full completion |

A higher-level method can catch `IOException` to attach task context, yet should preserve the **cause** and avoid classifying every error as "file not found".

## 11. File Trees with Symbolic Links and Link Cycles

By default, `Files.walkFileTree(start, visitor)` **does not follow symbolic links** the way `FOLLOW_LINKS` does. When not following links, a symbolic link is normally visited as a file entry with corresponding metadata.

To follow symbolic links:

```java
import java.nio.file.FileVisitOption;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.EnumSet;

// Illustrative snippet inside a method with visitor defined.
Files.walkFileTree(start,
        EnumSet.of(FileVisitOption.FOLLOW_LINKS),
        20,
        visitor);
```

This illustrates using `maxDepth = 20`. The number `20` is a **business choice**, not a mandatory Java limit. Following symlinks changes the scope of traversed data and can introduce link cycles.

When a cycle is detected, traversal can deliver `FileSystemLoopException` to `visitFileFailed`. We need a clear policy:

- If the goal is inventorying **path entries inside a root**, usually start in no-follow mode to avoid accidentally stepping into other trees.
- If the goal truly requires following links, decide how to handle cycles, depth, permissions, and files outside the root.
- Do not assume `SKIP_SUBTREE` after entering a symlink always preserves security scope; it only controls traversal among already-resolved entries.
- Do not assume catching and ignoring all `FileSystemLoopException`s is safe for every business case: scan data can be incomplete.

### `maxDepth` Is Not the Number of Visited Files

The overload:

```java
Files.walkFileTree(start, options, maxDepth, visitor);
```

limits **branch depth**, not file count. When `maxDepth` is reached, a directory at the depth boundary can be processed as a file visit instead of descending further; do not assume `preVisitDirectory` always runs for every visible directory. To limit the **number of processed files**, maintain a business counter and return `TERMINATE` when reached.

### Not Following Symlinks Does Not Replace Access Control

Even in no-follow mode, an adversarial actor can alter the filesystem between operations. When scanning an untrusted tree, you need policies verifying roots, permissions, symbolic links, resource limits, and threat models. Operations like `startsWith`/`normalize` on `Path` are **lexical path-value** checks, not a comprehensive security sandbox.

## 12. Traversing via "Best Effort" vs. "Fail Fast"?

Both strategies have their place, yet should not be mixed ambiguously.

### 12.1. Fail Fast: Prioritize Complete Results or Fail

Suited for asset inventories, mandatory backups, data reconciliation, or compliance scans where missing even one file invalidates the result.

Approach:

```java
@Override
public FileVisitResult visitFileFailed(Path file, IOException exc)
        throws IOException {
    throw exc;
}

@Override
public FileVisitResult postVisitDirectory(Path dir, IOException exc)
        throws IOException {
    if (exc != null) throw exc;
    return FileVisitResult.CONTINUE;
}
```

Both methods belong to `FileVisitor<Path>`. Throwing lets the caller recognize real failures rather than treating an incomplete scan as normal.

### 12.2. Best Effort: Accept Partial Results While Reporting Clearly

Suited for rebuildable search indexes, UI suggestions, or diagnostic scans not requiring absolute coverage.

You can write:

```java
@Override
public FileVisitResult visitFileFailed(Path file, IOException exc) {
    failures.add(file); // Application's failures list.
    return FileVisitResult.CONTINUE;
}
```

This is an **illustrative snippet needing an external `failures` list**. Upon completing traversal, the result should carry:

- The list of successfully read results.
- The number of failed entries, error types, and log-safe details.
- A `PARTIAL` status if the failure count is greater than 0.
- Retry policy or user warning depending on criticality.

**Never report `COMPLETED` meaning "covered all files" if errors were actually skipped.** Any exception may contain sensitive path details; when logging or displaying, filter according to permissions rather than exposing server absolute paths to all users.

### 12.3. Error-Specific and Branch-Specific Policies

A clean modern approach defines groups:

| Group | Example | Possible Policy Choice |
| --- | --- | --- |
| Optional file vanished | `NoSuchFileException` under a cache branch | Record and `CONTINUE` |
| Required file unreadable | `AccessDeniedException` in primary data | Throw and fail |
| Intentionally excluded branch | `preVisitDirectory` matches `ignored` | `SKIP_SUBTREE`, not counted as an error |
| Remaining sibling files unneeded | Already picked one representative in directory | `SKIP_SIBLINGS` |
| Enough results for the entire task | Found one valid file | `TERMINATE`, intentional stop status |
| Directory listing failed | `postVisitDirectory(exc != null)` | Usually throw, or explicitly recorded `PARTIAL` |
| Symlink loop in `FOLLOW_LINKS` mode | `FileSystemLoopException` | Per loop and scope policy; never swallow blindly |

**Avoid tying policies mechanically to exception class names.** `NoSuchFileException` on a required file is a critical error; `AccessDeniedException` on an optional branch might be skippable in a non-exhaustive task. Business contracts decide.

## 13. Early Termination Does Not Mean Complete Results

Suppose software scans a tree to find **the first configuration copy**. Upon encountering a valid file and returning `TERMINATE`, `walkFileTree` returns **without throwing an error**, yet has not visited the entire tree.

Distinguish two kinds of "success":

1. **Found one sufficient result**, no need to scan further: status `FOUND`, remaining file count irrelevant.
2. **Collect all results** per contract: fully successful only when every required branch was traversed with no unpermitted errors.

Java status template:

```java
enum ScanStatus {
    COMPLETED,
    STOPPED_EARLY,
    PARTIAL,
    FAILED
}
```

This is an **illustrative enum to place in a class or separate file**. Depending on business needs, replace it with a result type carrying visited file count, failed file count, intentionally skipped branches, and stop reason.

### Why Not Rely Solely on `walkFileTree`'s Return Value?

`Files.walkFileTree` returns a `Path` representing the start path by contract; it **does not return** the final `FileVisitResult` or a list of files. If a callback returns `TERMINATE`, the caller still receives the normal return value. Store the **stop status** in the visitor or an application-managed result object.

### Directory Completion Callback Is Not `finally`

If you need to release application resources **in all cases**, do not put all cleanup solely inside `postVisitDirectory`, because that callback may not run upon skip, terminate, or thrown exceptions. Use `try/finally` or `try-with-resources` at the appropriate resource-ownership scope.

## 14. Complete Java 17+ Example: Controlling Three Stop Modes and Error Policies

The example below creates a temporary file structure and tests distinct semantics **independently of file enumeration order**:

- `SKIP_SUBTREE` excludes `ignored` and `siblings` from an inventory pass while keeping the files to inspect.
- `SKIP_SIBLINGS` runs a separate pass on a three-file directory: processes any one file and skips the remaining two siblings.
- `TERMINATE` stops a separate pass upon visiting the first file, without invoking `postVisitDirectory` for the directory being walked.
- Directly tests `visitFileFailed` with intentionally constructed errors: allows `NoSuchFileException`, yet propagates `AccessDeniedException`.
- Directly tests `postVisitDirectory` receiving a simulated `IOException` to confirm directory errors are not swallowed.
- Verifies that an `IOException` thrown by `visitFile` itself propagates out of `walkFileTree`.
- Cleans up temporary files and directories at the end.

**Clear distinction:** the three `SKIP_*` and `TERMINATE` groups run on a real file tree; the lines prefixed with `simulated` are **unit tests calling callbacks directly**, not real filesystem permission or directory-iterator errors.

Create the file **`WalkFailurePolicyDemo.java`**:

```java
import java.io.IOException;
import java.nio.file.AccessDeniedException;
import java.nio.file.FileVisitResult;
import java.nio.file.FileVisitor;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public final class WalkFailurePolicyDemo {
    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    private static String display(Path path) {
        return path.toString().replace('\\', '/');
    }

    private static void deleteFixture(Path root) throws IOException {
        Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
            @Override
            public FileVisitResult visitFile(Path file, BasicFileAttributes attrs)
                    throws IOException {
                Files.delete(file);
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult postVisitDirectory(Path dir, IOException exc)
                    throws IOException {
                if (exc != null) throw exc;
                Files.delete(dir);
                return FileVisitResult.CONTINUE;
            }
        });
    }

    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("walk-policy-demo-");
        try {
            Path ignored = Files.createDirectory(root.resolve("ignored"));
            Files.writeString(ignored.resolve("secret.txt"), "secret");
            Path kept = Files.createDirectory(root.resolve("kept"));
            Files.writeString(kept.resolve("visible.txt"), "visible");
            Files.writeString(root.resolve("root.txt"), "root");
            Path siblings = Files.createDirectory(root.resolve("siblings"));
            Files.writeString(siblings.resolve("a.txt"), "a");
            Files.writeString(siblings.resolve("b.txt"), "b");
            Files.writeString(siblings.resolve("c.txt"), "c");

            List<String> visited = new ArrayList<>();
            int[] skippedDir = {0};
            Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult preVisitDirectory(Path dir,
                                                         BasicFileAttributes attrs) {
                    if (dir.equals(ignored)) {
                        skippedDir[0]++;
                        return FileVisitResult.SKIP_SUBTREE;
                    }
                    if (dir.equals(siblings)) {
                        return FileVisitResult.SKIP_SUBTREE;
                    }
                    return FileVisitResult.CONTINUE;
                }

                @Override
                public FileVisitResult visitFile(Path file,
                                                 BasicFileAttributes attrs) {
                    visited.add(display(root.relativize(file)));
                    return FileVisitResult.CONTINUE;
                }

                @Override
                public FileVisitResult visitFileFailed(Path file, IOException exc)
                        throws IOException {
                    throw exc;
                }

                @Override
                public FileVisitResult postVisitDirectory(Path dir, IOException exc)
                        throws IOException {
                    if (exc != null) throw exc;
                    return FileVisitResult.CONTINUE;
                }
            });
            Collections.sort(visited);
            check(visited.equals(List.of("kept/visible.txt", "root.txt")),
                    "SKIP_SUBTREE must hide ignored and siblings");
            check(skippedDir[0] == 1, "ignored subtree intercepted");
            System.out.println("skip subtree files = " + visited);
            System.out.println("skip subtree count = " + skippedDir[0]);

            int[] siblingFiles = {0};
            int[] siblingPost = {0};
            Files.walkFileTree(siblings, new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult visitFile(Path file,
                                                 BasicFileAttributes attrs) {
                    siblingFiles[0]++;
                    return FileVisitResult.SKIP_SIBLINGS;
                }

                @Override
                public FileVisitResult postVisitDirectory(Path dir, IOException exc)
                        throws IOException {
                    if (exc != null) throw exc;
                    siblingPost[0]++;
                    return FileVisitResult.CONTINUE;
                }
            });
            check(siblingFiles[0] == 1, "skip remaining sibling files");
            System.out.println("skip siblings visited = " + siblingFiles[0]);
            System.out.println("skip siblings post = " + siblingPost[0]);

            int[] terminatedFiles = {0};
            int[] terminatedPost = {0};
            Files.walkFileTree(siblings, new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult visitFile(Path file,
                                                 BasicFileAttributes attrs) {
                    terminatedFiles[0]++;
                    return FileVisitResult.TERMINATE;
                }

                @Override
                public FileVisitResult postVisitDirectory(Path dir, IOException exc)
                        throws IOException {
                    terminatedPost[0]++;
                    return FileVisitResult.CONTINUE;
                }
            });
            check(terminatedFiles[0] == 1 && terminatedPost[0] == 0,
                    "TERMINATE stops without post callbacks");
            System.out.println("terminate files = " + terminatedFiles[0]);
            System.out.println("terminate post = " + terminatedPost[0]);

            int[] allowedMissing = {0};
            FileVisitor<Path> policy = new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult visitFileFailed(Path file, IOException exc)
                        throws IOException {
                    if (exc instanceof NoSuchFileException) {
                        allowedMissing[0]++;
                        return FileVisitResult.CONTINUE;
                    }
                    throw exc;
                }

                @Override
                public FileVisitResult postVisitDirectory(Path dir, IOException exc)
                        throws IOException {
                    if (exc != null) throw exc;
                    return FileVisitResult.CONTINUE;
                }
            };
            FileVisitResult decision = policy.visitFileFailed(
                    root.resolve("missing.txt"),
                    new NoSuchFileException("missing.txt"));
            check(decision == FileVisitResult.CONTINUE && allowedMissing[0] == 1,
                    "controlled missing-file callback policy");
            System.out.println("simulated missing = " + decision);

            boolean deniedPropagated = false;
            try {
                policy.visitFileFailed(root.resolve("blocked.txt"),
                        new AccessDeniedException("blocked.txt"));
            } catch (AccessDeniedException expected) {
                deniedPropagated = true;
            }
            check(deniedPropagated, "access denied must not be swallowed");
            System.out.println("simulated denied propagated = " + deniedPropagated);

            boolean directoryFailurePropagated = false;
            try {
                policy.postVisitDirectory(root,
                        new IOException("synthetic directory failure"));
            } catch (IOException expected) {
                directoryFailurePropagated = true;
            }
            check(directoryFailurePropagated,
                    "post-visit directory error propagates");
            System.out.println("simulated directory failure propagated = "
                    + directoryFailurePropagated);

            boolean callbackExceptionPropagated = false;
            try {
                Files.walkFileTree(siblings, new SimpleFileVisitor<Path>() {
                    @Override
                    public FileVisitResult visitFile(Path file,
                                                     BasicFileAttributes attrs)
                            throws IOException {
                        throw new IOException("visitor callback stopped");
                    }
                });
            } catch (IOException expected) {
                callbackExceptionPropagated =
                        "visitor callback stopped".equals(expected.getMessage());
            }
            check(callbackExceptionPropagated,
                    "IOException thrown by callback aborts walk");
            System.out.println("callback IOException propagated = "
                    + callbackExceptionPropagated);
        } finally {
            deleteFixture(root);
        }
        System.out.println("cleanup = done");
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac --release 17 -Xlint:all -Werror -encoding UTF-8 WalkFailurePolicyDemo.java
java WalkFailurePolicyDemo
```

**Exact stdout verified on the default Windows filesystem:**

```text
skip subtree files = [kept/visible.txt, root.txt]
skip subtree count = 1
skip siblings visited = 1
skip siblings post = 1
terminate files = 1
terminate post = 0
simulated missing = CONTINUE
simulated denied propagated = true
simulated directory failure propagated = true
callback IOException propagated = true
cleanup = done
```

### 14.1. Why Is the `SKIP_SUBTREE` Output Deterministic?

The visitor records only files under `kept` and `root.txt`; the `ignored` branch is excluded by exact `Path`, and `siblings` is excluded during this inventory pass. The list is then sorted with **`Collections.sort`** so it does not depend on the traversal order provided by the operating system. Names are formatted with `/` for consistent Windows/Unix display, while all actual path operations use `Path`.

### 14.2. Why Does `SKIP_SIBLINGS` Yield Exactly One File?

The second pass traverses only the `siblings` directory containing three files. `visitFile` on the first file returns `SKIP_SIBLINGS`, preventing the remaining two entries from being visited. The code **does not print the first filename** because file order is not guaranteed. `postVisitDirectory` is still invoked for the directory being walked and counts `1` here.

### 14.3. Why Does `TERMINATE` Differ from `SKIP_SIBLINGS`?

The third pass returns `TERMINATE` upon encountering one file. Because the entire traversal stops immediately, `postVisitDirectory` does not run, so the post-visit counter is `0`. This is a critical difference if your code plans to update a counter or release resources inside `postVisitDirectory`.

### 14.4. Simulated Callback Testing Section

The lines `simulated missing`, `simulated denied propagated`, and `simulated directory failure propagated` are produced by **calling the visitor's methods directly with test-constructed exceptions**. Reason: this test does not need to alter directory permissions, delete files across threads, or manufacture a flaky I/O failure to force the callbacks.

It verifies **the exact conditional branches and return/throw behavior of the callbacks**; it does not prove every provider raises those exact exceptions under identical circumstances. Real filesystem interaction needs environment-specific integration tests when applications have strict requirements.

### 14.5. Final Step: Exception Thrown by the Callback Itself

The final pass directly throws `IOException("visitor callback stopped")` from `visitFile`. `walkFileTree` propagates the error to the caller, and the code checks the **program-constructed** message to verify the flow. In production, logic should not classify **OS errors** by message text; here, the self-created message merely verifies an internal test condition.

### 14.6. Cleanup Does Not Depend on the Test Traversal Completing

The `finally` block calls `deleteFixture(root)` to clean up the test tree. This is **a file tree created by the test inside a temp directory**, not a recommendation to recursively delete arbitrary user directories. The cleanup helper deletes files in `visitFile` and directories in `postVisitDirectory`, rethrowing directory errors if any occur.

If the environment denies creating/deleting temp directories or an external actor modifies the tree, the program can still throw `IOException`. The stdout above was verified in the stated test environment, not promised across every file-system provider.

## 15. Designing Tests Independent of OS Ordering and Permissions

A test suite for traversal control should focus on **invariants**:

| Policy | Fixture / Input | What to Verify |
| --- | --- | --- |
| Normal `CONTINUE` | A small tree | All in-scope entries are processed |
| `SKIP_SUBTREE` | One excluded branch and one kept branch | Zero files from excluded branch appear; other branch has results |
| `SKIP_SIBLINGS` | Directory with multiple sibling files | Only one file visited after sibling-stop condition, without requiring a specific filename |
| `TERMINATE` | At least one file | Returns after one file; no post-visit called on stopped branch |
| `visitFileFailed` skipping permitted error | Direct call with simulated `NoSuchFileException` | `CONTINUE` and error counter increments |
| `visitFileFailed` on disallowed error | Direct call with `AccessDeniedException` | Exception propagates |
| `postVisitDirectory` with `exc != null` | Direct call with simulated `IOException` | Directory error is not swallowed |
| Callback throws exception | `visitFile` throws `IOException` | Caller receives error; traversal halts |
| `FOLLOW_LINKS` | Controlled symlink fixture | Does not hang; applies loop/risk policy |
| Max depth | Multi-level tree | Does not process entries deeper than desired threshold |

**Do not write tests forcing permission errors by modifying system ACLs or real directory permissions.** Use simulated callbacks to test callback policies; keep filesystem integration tests in controlled, authorized environments.

### "Partial Failure" Tests Must Verify Result Quality

Suppose a visitor skips file errors to collect a list of accessible files. Upon completion, tests should not only verify that the list has a few elements. They must verify:

- How many files were visited.
- How many errors were permitted to be skipped.
- That disallowed errors were propagated.
- How many branches were intentionally skipped.
- That the final status accurately reflects **partial/complete/stopped** per contract.

If a backup tool returns `CONTINUE` for every error and then prints "backup succeeded", that is a **business bug** even if the Java API was invoked syntactically correctly.

## 16. Reliability, Performance, and Data Safety

### 16.1. Bounding Scope and Entry Counts

A tree can be very deep or very wide, and directory entries can change during traversal. `maxDepth` bounds **depth**, while counting files and returning `TERMINATE` can bound **the number of visited entries**. When timeouts or resource quotas are needed, add limits on file count, bytes read, duration, and allowed errors.

Do not assume traversal completes instantaneously just because `FileVisitor` uses callbacks. It still performs filesystem I/O and can take significant time on network drives or drives with huge entry counts.

### 16.2. Traversing and Reading File Contents Are Two Separate Tasks

`walkFileTree` delivers entries and `BasicFileAttributes` to the visitor; if inside `visitFile` you also read the file with `Files.readAllBytes`, that operation can raise **a separate content-level error** after the entry itself was visited successfully.

Example:

```java
@Override
public FileVisitResult visitFile(Path file, BasicFileAttributes attrs)
        throws IOException {
    byte[] bytes = Files.readAllBytes(file);
    inspect(bytes); // Application-defined content handler.
    return FileVisitResult.CONTINUE;
}
```

This is an **illustrative snippet**, not standalone because `inspect` must be defined. If `Files.readAllBytes` throws `IOException`, the error propagates out of the callback; `visitFileFailed` does not automatically handle errors from the callback's own logic.

If you genuinely want to skip content-read errors selectively, catch **right inside `visitFile`** and return `CONTINUE` per policy while recording the skipped item. For large files, avoid unbounded `readAllBytes`; use streams/buffers and byte limits.

### 16.3. Avoid Assuming Snapshot Consistency

Files can be renamed, deleted, created, or modified mid-traversal. `BasicFileAttributes` provided for an entry **is not a file lock** and does not guarantee the state remains the same when the file is opened afterward.

For backups or inventories requiring consistent data, consider filesystem snapshots, application locking/ownership mechanisms, or post-scan verification. A normal `walkFileTree` pass does not automatically create a transactional snapshot.

### 16.4. Access Permissions and Safe Logging

`IOException` and `FileSystemException` can contain absolute paths or system details. Do not expose raw stack traces, user directory names, or server paths directly in public responses. Technical logs may include error type, operation, sanitized path, and correlation ID, protected under access policies.

Returning `SKIP_SUBTREE` or `CONTINUE` after a permission error **does not escalate permissions**. It merely avoids traversing entries that cannot or should not be accessed.

## 17. Comparing `walkFileTree` with `Files.walk` and `Files.find`

Java has other tree-traversal APIs:

| API | Interface Style | Error and Branch-Skipping Control |
| --- | --- | --- |
| `Files.walkFileTree` (Java 7+) | `FileVisitor` callbacks | Direct `visitFileFailed`/`postVisitDirectory`, `SKIP_SUBTREE`/`SKIP_SIBLINGS`/`TERMINATE` |
| `Files.walk` (Java 8+) | `Stream<Path>` | Convenient for pipelines, yet no per-callback `FileVisitResult`; can raise `UncheckedIOException` during traversal |
| `Files.find` (Java 8+) | `Stream<Path>` with predicate receiving `BasicFileAttributes` | Suited for pipeline filtering; does not replace visitor error-specific branch control |

If the requirement is "when a file fails, choose skip/stop, and skip branches right in `preVisitDirectory`", `walkFileTree` is usually the clearer choice. If only a standard `Path`-filtering pipeline is needed, `Files.walk` or `Files.find` can be more concise.

**Resource management difference:** streams returned by `Files.walk`/`Files.find` must be closed, e.g., with `try-with-resources`; `walkFileTree` itself executes the traversal lifecycle within the method call and returns no stream for the caller to close.

```java
try (java.util.stream.Stream<Path> paths = Files.walk(start)) {
    long count = paths.filter(Files::isRegularFile).count();
    System.out.println(count);
}
```

This is an **illustrative snippet** with `start` of type `Path` and `IOException` handling, requiring verification against the real filesystem. `Files.walk` does not let you return `SKIP_SUBTREE` from a `filter` lambda; filtering results **does not equal** preventing the walker from descending into that directory.

## 18. Common Mistakes

| Mistake | Why It Causes Bugs | How to Fix |
| --- | --- | --- |
| Returning `CONTINUE` for all `IOException`s without recording | Incomplete scan reported as complete | Skip only allowed errors, record error count and `PARTIAL` status |
| Thinking `SKIP_SUBTREE` stops the entire tree | Other branches can still be visited | Use `TERMINATE` to stop everything |
| Thinking `SKIP_SIBLINGS` only skips files with the same extension | Skips remaining sibling entries regardless of extension | Define sibling scope and conditions accurately |
| Using `TERMINATE` to signal an error without saving state | Caller sees `walkFileTree` return normally | Rethrow `IOException` or explicitly record `FAILED` status |
| Expecting `postVisitDirectory` to run for every directory | Skipped/terminated/thrown paths may omit the callback | Use `finally` for mandatory cleanup |
| Overriding `postVisitDirectory` and ignoring `exc` | Swallows directory-enumeration errors | If `exc != null`, throw or intentionally record partial |
| Thinking `visitFileFailed` catches exceptions thrown by `visitFile` | Callback exceptions can propagate straight to caller | Catch inside the callback if policy allows |
| Assuming filename order | Directory iteration order is not guaranteed | Sort results after traversal when needed |
| Counting `SKIP_SIBLINGS` as a complete scan | Remaining siblings were not processed | Record intentional skip status |
| Following symlinks without cycle handling | May hit `FileSystemLoopException` or escape scope | Choose `FOLLOW_LINKS` intentionally with depth and loop policies |
| Treating `maxDepth` as max file count | Limits depth only | Count files yourself and stop per quota |
| Treating `BasicFileAttributes` as immutable state | Files can change during traversal | Handle real I/O, errors, and races |
| Calling `readAllBytes` on every file in `visitFile` | Memory risk on large files | Use streams/buffers/quotas when needed |
| Printing raw absolute paths in public logs | May leak system information | Log controlled details and safe messages |
| Catching only `NoSuchFileException` and assuming all access is fine | Providers can throw other subclasses | Include an `IOException` fallback branch |
| Using `Files.walk` thinking `filter` blocks descending into a branch | Stream filter does not skip subtrees | Use `walkFileTree` with `preVisitDirectory` |
| Treating `null` as a valid visit return value | Can throw an error | Always return a `FileVisitResult` enum value |
| Using real user directories in deletion tests | Risk of data loss | Use fixtures created in temp directories and clean within scope |
| Testing permissions by altering system ACLs | OS/privilege-dependent and unsafe | Test policies with simulated callbacks; isolate integration tests |

## 19. Exercises and Answers

### Exercise 1 — Skipping a Cache Branch

A program scans `root`; upon reaching `root/cache`, it needs zero files underneath, yet still wants to traverse remaining branches. What should be returned, and from which callback?

**Answer:** In `preVisitDirectory` when `dir.equals(cachePath)`, return `FileVisitResult.SKIP_SUBTREE`. Other branches continue traversing; `postVisitDirectory` is not called for the skipped directory itself.

### Exercise 2 — Finding the First Match Across the Entire Tree

An application only needs to find **one** matching file and does not need to scan any more branches. Use `SKIP_SIBLINGS` or `TERMINATE`?

**Answer:** `TERMINATE`, because you want to stop the **entire** traversal. Save the found `Path` in a separate result structure before returning `TERMINATE`.

### Exercise 3 — Picking Only One Entry per Directory

If `visitFile` returns `SKIP_SIBLINGS` after the first file, is the program guaranteed to have read **the alphabetically smallest filename**?

**Answer:** No. Sibling traversal order is not guaranteed. To pick the smallest name, collect and compare per application rules or choose an appropriate sorting strategy; `SKIP_SIBLINGS` simply skips remaining entries rather than selecting by name.

### Exercise 4 — Optional File Error

A file may be deleted by another process while scanning a cache tree, and the application permits missing that file. What should `visitFileFailed` do when receiving `NoSuchFileException`?

**Answer:** If policy permits, record the skipped file, increment an error/change counter, and return `CONTINUE`. Disallowed errors should be rethrown. If the scan requires absolute completeness, even missing-file errors must fail the scan.

### Exercise 5 — Failing Directory in `postVisitDirectory`

`postVisitDirectory(dir, exc)` receives `exc != null`. What is wrong with returning `CONTINUE` without recording anything?

**Answer:** It can mask a directory listing error and cause an incomplete result to be reported as complete. Normally `exc` should be thrown; if partial results are allowed, record the error and reflect it in the result status.

### Exercise 6 — Error Thrown by Callback Itself

Inside `visitFile`, the application calls a content-reading API that throws `IOException`. Can you rely on `walkFileTree` automatically calling `visitFileFailed` for this content error?

**Answer:** No. Exceptions from callbacks can propagate directly out of `walkFileTree`. To handle it internally, put a `try/catch` inside `visitFile` per policy, or let the caller catch it on failure.

### Exercise 7 — Why Not Use `postVisitDirectory` to Close Primary Resources?

An application returns `TERMINATE` from `visitFile` yet closes its output file only in `postVisitDirectory`. What can happen?

**Answer:** The post-visit callback may not run after `TERMINATE`, leaving the resource unclosed as expected. Manage resources with `try-with-resources` or `finally` at the proper ownership scope.

### Exercise 8 — Limiting Depth

To avoid descending more than 5 levels deep, should you use `maxDepth = 5` or `SKIP_SIBLINGS`?

**Answer:** `maxDepth = 5` in the `Files.walkFileTree(start, options, maxDepth, visitor)` overload when the goal is strictly limiting depth. `SKIP_SIBLINGS` skips entries at the same level and does not express depth limits.

### Exercise 9 — Symlink Loop

A traversal enables `FOLLOW_LINKS` and encounters `FileSystemLoopException`. How should it be handled?

**Answer:** Follow business requirements: if completeness is mandatory, report an error; if loops may be skipped, record the missed branch and apply the appropriate continuation policy. Do not follow links blindly in all cases and do not treat skipped errors as a complete scan.

### Exercise 10 — Early Termination Without an Exception

After `visitFile` returns `TERMINATE`, `Files.walkFileTree` returns normally. Can you infer that the entire tree was scanned?

**Answer:** No. `TERMINATE` is an intentional stop decision, not an exception. The caller must inspect state managed by the visitor or application layer to know it stopped early.

### Exercise 11 — OS-Independent Testing

Why does the practice example call `policy.visitFileFailed(path, new AccessDeniedException(...))` directly instead of changing temp directory permissions to force access denied?

**Answer:** The unit test's goal is verifying **the callback's policy branches**, which can be verified with simulated exceptions requiring no special privileges. Real permission errors depend on OS/provider/CI privileges and should be tested separately in a controlled environment.

### Exercise 12 — When `Files.walk` Cannot Replace `walkFileTree`

A task needs to skip an entire directory when `preVisitDirectory` detects it is on an exclusion list, while also handling per-entry errors individually. Which API should you choose?

**Answer:** `Files.walkFileTree` combined with `SimpleFileVisitor`, because it lets you return `SKIP_SUBTREE` before entering a branch and override `visitFileFailed`/`postVisitDirectory`. `Files.walk` returns a stream for filtering results, yet `filter` is not a directive preventing the filesystem walker from descending into a branch.

## 20. Practice Checklist

- [ ] Determined whether the scan goal is **complete**, **best effort**, **find one result**, or **file-count bounded**.
- [ ] Used the right callback for each decision: `preVisitDirectory` to skip branches; `visitFileFailed` for entry-visit errors; `postVisitDirectory` for directory-traversal errors.
- [ ] Distinguished the scopes of `SKIP_SUBTREE`, `SKIP_SIBLINGS`, and `TERMINATE`.
- [ ] Did not assume `postVisitDirectory` runs after skip/terminate/throw.
- [ ] Did not return `CONTINUE` when serious errors went unrecorded or unpermitted.
- [ ] If partial results are accepted, included an error counter, appropriate error list, and **`PARTIAL`** status.
- [ ] If stopped early, included a **`STOPPED_EARLY`** status or explicit stop reason.
- [ ] Handled application callback errors inside callbacks or propagated to caller without expecting `visitFileFailed` to catch everything.
- [ ] Distinguished no-follow symlink mode from `FOLLOW_LINKS`, with depth limits and loop policies if needed.
- [ ] Did not hardcode directory entry order into unit tests.
- [ ] Used `try-with-resources`/`finally` at the proper scope for application resources.
- [ ] Tested missing optional files, access denied, directory errors, skipped branches, skipped siblings, `TERMINATE`, and callback-thrown errors.
- [ ] Never used real user data directories for deletion tests.
- [ ] Clearly distinguished current APIs: `Files.walkFileTree`, `FileVisitor`, `SimpleFileVisitor`, and `FileVisitResult` from Java 7; `Files.writeString`/`Path.of` in the program from Java 11 running on Java 17+.

## 21. Conclusion

In Java NIO.2, **`Files.walkFileTree`** gives fine-grained control over walking a file tree via `FileVisitor` callbacks. `SKIP_SUBTREE` skips **the contents of a branch**, `SKIP_SIBLINGS` skips **remaining entries at the same level**, and `TERMINATE` stops **the entire traversal**. File errors are handled via `visitFileFailed`; directory-enumeration errors arrive via `postVisitDirectory(dir, exc)`; and errors thrown by **application callback code itself** must be handled locally or propagated to the caller.

Most importantly, **preserve exact result semantics**: skipping a file does not mean processing it succeeded; stopping early does not mean the whole tree was scanned; returning `CONTINUE` after an error must be paired with completeness-reporting policies. These Java 7 principles still apply in modern Java systems, making file-search, indexing, backup, and directory-scanning tools safer and easier to test.