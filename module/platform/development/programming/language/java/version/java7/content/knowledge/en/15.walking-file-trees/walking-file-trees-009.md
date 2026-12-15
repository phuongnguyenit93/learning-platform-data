# Detecting Link Cycles in a File Tree with Java NIO

## 1. Objectives and Scope

When traversing a directory tree, entries do not necessarily form a **true tree**. A symbolic link (*symlink*) can point to a parent directory or the traversal root itself. If a program **follows links** without proper control, it can revisit a directory it already passed through and loop indefinitely, scan duplicate data, waste time, or escape the file region the application intended to process.

Java NIO.2, introduced in **Java 7**, supports safe tree traversal with `Files.walkFileTree` and provides `FileVisitOption.FOLLOW_LINKS` along with `FileSystemLoopException`. These APIs **remain supported in modern Java**. This lesson explains precisely what a cycle is, how Java detects it, how results differ when **not following** versus **following** symbolic links, and how to handle errors without mistaking valid symlinks for cycles.

By the end of this lesson, you will be able to:

1. Draw and recognize a file-tree cycle caused by a link pointing back to an **ancestor**.
2. Distinguish `Path`/path strings from **real file or directory identity**, and understand the roles of `BasicFileAttributes.fileKey()` and `Files.isSameFile()`.
3. Understand that `Files.walkFileTree(root, visitor)` **does not follow symbolic links by default**.
4. Intentionally enable `FOLLOW_LINKS`, catch `FileSystemLoopException` in `visitFileFailed`, and choose `CONTINUE` or stop/propagate errors per business requirements.
5. Distinguish a **true cycle** from reaching the same directory via two aliases on **branches that are not ancestors of each other**.
6. Know that `Files.walk(..., FOLLOW_LINKS)` (Java 8+) surfaces I/O errors during stream consumption as `UncheckedIOException`.
7. Know that `maxDepth` bounds traversal depth, **not** proof that all links were checked or a path-confinement sandbox.
8. Recognize a valid link pointing **outside the root**—which creates no cycle yet can still violate access policies.
9. Write real tests on filesystems supporting symbolic links, and honestly handle **`SKIPPED`** tests when link creation lacks privileges.
10. Choose suitable traversal strategies for backup, indexing, file search, or content scanning with clear symlink policies.

**Example versions:** All complete programs use **Java 17+** syntax and compile with `javac -encoding UTF-8 --release 17`. `Files.walkFileTree`, `FOLLOW_LINKS`, `FileSystemLoopException`, `SimpleFileVisitor`, and `isSameFile` have existed since Java 7; `Files.walk` was added in Java 8. No deprecated APIs are needed.

**Environment limitations:** Examples were compiled and run on OpenJDK 21 with `--release 17`. Parts using real symlinks were verified on a Linux filesystem allowing symbolic link creation. In a Windows environment without suitable privileges, `Files.createSymbolicLink` is denied; the corresponding programs print `symlinkTest=SKIPPED`. That is **not** a `PASS` result for cycle testing on Windows; re-run on a filesystem with appropriate privileges or configuration.

## 2. Why Can a Directory Tree Contain a Cycle?

Imagine:

~~~text
root/
└── child/
    └── back -> root/
~~~

`back` is a symlink inside `child` that **points to `root`**, an ancestor directory. If links are always followed, the logical path can look like:

~~~text
root
  -> child
     -> back (target is root)
        -> child
           -> back (target is root)
              -> ...
~~~

That is a **cycle**. Cycle detection must care about **the actual target directory**, not just differing path strings. Two paths:

~~~text
/tmp/root
/tmp/root/child/back
~~~

may be two distinct `Path` objects yet resolve to **the exact same directory**.

### 2.1. A Symlink Is Not a Plain Text Shortcut

- **Symbolic link:** A filesystem entry referencing another path. The target can be a file, directory, nonexistent path, or chain of multiple links.
- **Hard link:** Another name referring to the same file object via filesystem mechanics; not synonymous with a symlink and not generally supported for directories. This lesson focuses on **symlinks forming directory cycles**.
- **Path:** A path representation. `Path.equals()` normally compares representations/providers and does not access the filesystem to check whether two paths denote the same file entity.
- **File identity:** The underlying directory/file entity that the filesystem identifies via attributes/file keys or `Files.isSameFile`.
- **Ancestor:** A directory sitting on **the path from the root to the current node**; distinct from "any directory visited anywhere in any branch".

**Important:** A cycle in DFS occurs when you are about to enter **a directory already present on the current ancestor chain**, not merely because that directory was seen earlier in a different branch.

### 2.2. Two Shapes to Distinguish

A cycle that must be intercepted:

~~~text
root/
└── child/
    └── back -> root/
~~~

Not a cycle despite aliases sharing a target:

~~~text
root/
├── shared/
├── alias-a -> shared/
└── alias-b -> shared/
~~~

In the second case, when traversing `root/alias-a` or `root/alias-b`, `shared` is **not an ancestor of the alias currently being traversed**. If following links, the algorithm may traverse the contents of `shared` multiple times, yet that is **duplicate traversal**, not a cycle by `walkFileTree`'s definition.

## 3. Two Traversal Modes in `Files.walkFileTree`

### 3.1. Default: Do Not Follow Symbolic Links

The call:

~~~java
Files.walkFileTree(root, visitor);
~~~

is equivalent in configuration to:

~~~java
Files.walkFileTree(
        root,
        EnumSet.noneOf(FileVisitOption.class),
        Integer.MAX_VALUE,
        visitor);
~~~

This is an **illustrative snippet inside a method**, with `root` of type `Path` and `visitor` of type `FileVisitor<Path>`.

- Symlinks are not automatically followed to open target directories.
- A symlink can still appear in `visitFile` as an entry; `BasicFileAttributes.isSymbolicLink()` can identify it.
- Because links are not followed, the walker will not be led by `child/back → root` into an infinite branch.
- This default usually fits applications wishing to **inventory a tree by physical entry structure** without bringing link targets into traversal scope.

**Do not misinterpret "do not follow links" as "do not see links".** If a system needs to back up symlink metadata, seeing the symlink entry itself is essential.

### 3.2. Enabling `FOLLOW_LINKS`

The call:

~~~java
Files.walkFileTree(
        root,
        EnumSet.of(FileVisitOption.FOLLOW_LINKS),
        Integer.MAX_VALUE,
        visitor);
~~~

allows following symbolic links where possible. A symlink pointing to a directory is then handled like entering the target directory, unless an error or cycle occurs.

When `FOLLOW_LINKS` is enabled, Java **tracks directories along the current branch** to detect if an entry leads back to an ancestor directory. Per Javadoc:

- Java uses `BasicFileAttributes.fileKey()` to identify directories when the system provides keys;
- if keys are unavailable, it can fall back to `Files.isSameFile()` to compare against ancestors;
- upon detecting a cycle, the walker treats it as an **I/O error** and invokes `visitor.visitFileFailed(path, new FileSystemLoopException(...))`.

This way, a cycle is **reported as a controlled event** instead of looping forever.

Source: [Oracle Java SE 26 — Files.walkFileTree](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html) and [Oracle Java SE 26 — FileVisitOption](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/FileVisitOption.html).

### 3.3. Key FileVisitor Callbacks

| Callback | When It Occurs | What to Do |
| --- | --- | --- |
| `preVisitDirectory(dir, attrs)` | Before entering a directory | Decide `CONTINUE` or `SKIP_SUBTREE` per policy |
| `visitFile(file, attrs)` | When visiting a file/entry without descending | Process file, unfollowed symlink, or entry at `maxDepth` |
| `visitFileFailed(file, exc)` | When an entry cannot be visited, including cycle detection | Distinguish `FileSystemLoopException` from other errors |
| `postVisitDirectory(dir, exc)` | After finishing directory contents, or on directory iteration error | Record success/error, manage progress |

`SimpleFileVisitor<Path>` provides default implementations; notably, `visitFileFailed` **rethrows I/O errors** by default. To **skip a cycle and continue**, override it intentionally. Never catch all errors and unconditionally `return CONTINUE` in a backup or data-audit tool.

## 4. Example 1 — Normal Tree Traversal Without Following Links

Create the file `NoFollowTreeDemo.java`. This example **requires no symlink-creation privileges** and verifies the basic visitor setup, counting directories and regular files.

~~~java
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.concurrent.atomic.AtomicInteger;

public class NoFollowTreeDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("nofollow-");
        Path sub = Files.createDirectory(root.resolve("sub"));
        Path a = root.resolve("a.txt");
        Path b = sub.resolve("b.txt");

        try {
            Files.createFile(a);
            Files.createFile(b);

            AtomicInteger dirs = new AtomicInteger();
            AtomicInteger files = new AtomicInteger();

            Files.walkFileTree(root, new SimpleFileVisitor<>() {
                @Override
                public FileVisitResult preVisitDirectory(
                        Path dir, BasicFileAttributes attrs) {
                    dirs.incrementAndGet();
                    return FileVisitResult.CONTINUE;
                }

                @Override
                public FileVisitResult visitFile(
                        Path file, BasicFileAttributes attrs) {
                    if (attrs.isRegularFile()) {
                        files.incrementAndGet();
                    }
                    return FileVisitResult.CONTINUE;
                }
            });

            System.out.println("directories=" + dirs.get());
            System.out.println("regularFiles=" + files.get());
        } finally {
            Files.deleteIfExists(b);
            Files.deleteIfExists(a);
            Files.deleteIfExists(sub);
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 NoFollowTreeDemo.java
java NoFollowTreeDemo
~~~

Stdout:

~~~text
directories=2
regularFiles=2
~~~

There are two directories (`root` and `sub`) and two files (`a.txt` and `b.txt`). The order returned by the filesystem does not affect the counts. The program verifies visitor/cleanup operation; testing behavior with **real symlinks** appears in the next example.

**Why clean up bottom-up?** `Files.deleteIfExists` does not delete a directory that still contains entries. Delete child files first, then subdirectories, and finally `root`. This is also an essential rule if writing cleanup tools—never accidentally follow symlinks when deleting.

## 5. Example 2 — Creating a Real Symlink Cycle and Detecting It with a Visitor

Construct:

~~~text
root/
└── child/
    └── back -> root/
~~~

The example below performs two passes:

- **Without `FOLLOW_LINKS`:** counts the symlink as an entry without entering its target.
- **With `FOLLOW_LINKS`:** the walker detects the target is an ancestor, calls `visitFileFailed` with `FileSystemLoopException`, and proceeds because the visitor returns `CONTINUE`.

Create the file `FollowLinksCycleDemo.java`:

~~~java
import java.io.IOException;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.EnumSet;
import java.util.concurrent.atomic.AtomicInteger;

public class FollowLinksCycleDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("cycle-demo-");
        Path child = Files.createDirectory(root.resolve("child"));
        Path back = child.resolve("back");

        try {
            try {
                Files.createSymbolicLink(back, root);
            } catch (IOException
                     | UnsupportedOperationException
                     | SecurityException e) {
                System.out.println("symlinkTest=SKIPPED");
                return;
            }

            AtomicInteger symlinks = new AtomicInteger();
            Files.walkFileTree(root, new SimpleFileVisitor<>() {
                @Override
                public FileVisitResult visitFile(
                        Path p, BasicFileAttributes attrs) {
                    if (attrs.isSymbolicLink()) {
                        symlinks.incrementAndGet();
                    }
                    return FileVisitResult.CONTINUE;
                }
            });

            AtomicInteger loops = new AtomicInteger();
            AtomicInteger dirs = new AtomicInteger();

            Files.walkFileTree(
                    root,
                    EnumSet.of(FileVisitOption.FOLLOW_LINKS),
                    Integer.MAX_VALUE,
                    new SimpleFileVisitor<>() {
                        @Override
                        public FileVisitResult preVisitDirectory(
                                Path p, BasicFileAttributes attrs) {
                            dirs.incrementAndGet();
                            return FileVisitResult.CONTINUE;
                        }

                        @Override
                        public FileVisitResult visitFileFailed(
                                Path p, IOException e)
                                throws IOException {
                            if (e instanceof FileSystemLoopException) {
                                loops.incrementAndGet();
                                return FileVisitResult.CONTINUE;
                            }
                            throw e;
                        }
                    });

            System.out.println("nofollowSawLink=" +
                    (symlinks.get() == 1));
            System.out.println("followDirs=" + dirs.get());
            System.out.println("loopEvents=" + loops.get());
            System.out.println("sameTarget=" +
                    Files.isSameFile(back, root));
        } finally {
            Files.deleteIfExists(back);
            Files.deleteIfExists(child);
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 FollowLinksCycleDemo.java
java FollowLinksCycleDemo
~~~

Stdout verified **on Linux permitting symlink creation**:

~~~text
nofollowSawLink=true
followDirs=2
loopEvents=1
sameTarget=true
~~~

If the environment **forbids creating symbolic links**, the example prints:

~~~text
symlinkTest=SKIPPED
~~~

and cleans up the directories. **`SKIPPED` is not `PASS`** for cycle detection. In CI, classify tests lacking privileges/support separately or ensure the runner can create symlinks before expecting the test to pass.

Explanation:

1. `Files.createTempDirectory` creates a unique `root`; `Files.createDirectory` creates `child` inside it.
2. `Files.createSymbolicLink(back, root)` creates entry `child/back` pointing back to `root`. Creating links is an **optional operation**, and privileges depend on filesystem/OS.
3. The no-follow pass treats `back` as a symbolic-link entry, and `visitFile` receives attributes with `isSymbolicLink() == true`.
4. The follow pass enters two directories: `root` and `child`. When about to enter `back` leading to `root` (an ancestor), the visitor receives one `FileSystemLoopException` and increments `loops`.
5. Because the cycle branch returns `CONTINUE`, the walker **does not enter the cycle** yet can continue to other entries.
6. `Files.isSameFile(back, root)` returns `true` when both point to the same real directory despite differing paths.
7. For I/O errors other than cycles, the visitor **rethrows the error** instead of ignoring it and risking missing data.
8. `Files.deleteIfExists(back)` deletes **the link entry**, never descending through the link to delete `root`'s contents; cleanup runs bottom-up.

**Production note:** Catching `IOException | UnsupportedOperationException | SecurityException` in the demo allows running on OSes without support/privileges and reporting `SKIPPED`. In strict CI, distinguish actual failure causes instead of lumping every `IOException` into "missing privileges"; hardware disk failures or out-of-space errors should be reported separately.

## 6. Where Is `FileSystemLoopException` Delivered?

A common mistake is expecting to handle cycles in `preVisitDirectory` or catching at the outer `walkFileTree` call. **When using a visitor**, the API specifies that upon detecting a cycle it invokes:

~~~java
@Override
public FileVisitResult visitFileFailed(
        Path file, IOException exc) throws IOException {
    if (exc instanceof FileSystemLoopException) {
        // Record link pointing back to an ancestor.
        return FileVisitResult.CONTINUE;
    }
    throw exc;
}
~~~

This is a **snippet inside a class extending `SimpleFileVisitor<Path>`**, not a standalone runnable class.

Why isn't the cycle handled in `preVisitDirectory`?

- `preVisitDirectory` is called only after the walker has determined the directory can be entered per traversal rules.
- An entry triggering a cycle is treated as an error before descending and routed to `visitFileFailed`.
- There is no need to call `Files.isSameFile` manually against every ancestor just to reimplement the mechanism `walkFileTree(FOLLOW_LINKS)` already provides.

For an application needing to **halt the entire process** upon cycle detection, rethrow the exception or return `TERMINATE` per design. If you only want to count and skip the cyclic link to process remaining entries, `CONTINUE` fits.

**Strictly avoid:**

~~~java
@Override
public FileVisitResult visitFileFailed(
        Path file, IOException exc) {
    return FileVisitResult.CONTINUE;
}
~~~

This snippet is **unsuitable for many production tasks**: it ignores **all errors**, including permission denied, I/O failures, or unreadable directories. A "scan complete" result could actually have skipped many files. Decide explicitly which errors may proceed and report any missing coverage clearly.

Source: [Java SE 26 — FileSystemLoopException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/FileSystemLoopException.html) and [Java SE 26 — SimpleFileVisitor](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/SimpleFileVisitor.html).

## 7. Example 3 — Testing Visitor Error Policy Without Symlink Privileges

In environments disallowing symlink creation, you can still **unit-test the error-handling branch separately**, though that does not replace end-to-end cycle-detection tests on a real filesystem.

The program below **feeds a simulated exception directly into the callback** to confirm:

- On `FileSystemLoopException`, the policy records it and returns `CONTINUE`.
- On `AccessDeniedException`, the policy **rethrows** rather than swallowing the error.

Create the file `VisitorErrorPolicyDemo.java`:

~~~java
import java.io.IOException;
import java.nio.file.*;
import java.util.concurrent.atomic.AtomicInteger;

public class VisitorErrorPolicyDemo {
    public static void main(String[] args) throws Exception {
        AtomicInteger count = new AtomicInteger();

        SimpleFileVisitor<Path> visitor =
                new SimpleFileVisitor<>() {
            @Override
            public FileVisitResult visitFileFailed(
                    Path p, IOException e) throws IOException {
                if (e instanceof FileSystemLoopException) {
                    count.incrementAndGet();
                    return FileVisitResult.CONTINUE;
                }
                throw e;
            }
        };

        FileVisitResult action = visitor.visitFileFailed(
                Path.of("back"),
                new FileSystemLoopException("back"));

        boolean otherWasPropagated = false;
        try {
            visitor.visitFileFailed(
                    Path.of("private"),
                    new AccessDeniedException("private"));
        } catch (AccessDeniedException e) {
            otherWasPropagated = true;
        }

        System.out.println("simulatedLoopAction=" + action);
        System.out.println("simulatedLoopEvents=" + count.get());
        System.out.println("otherErrorPropagated=" +
                otherWasPropagated);
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 VisitorErrorPolicyDemo.java
java VisitorErrorPolicyDemo
~~~

Stdout on tested JDK:

~~~text
simulatedLoopAction=CONTINUE
simulatedLoopEvents=1
otherErrorPropagated=true
~~~

**Important limitation:** `new FileSystemLoopException("back")` in the example **merely simulates an error delivered to the visitor**. It creates no cycle on the filesystem and does not prove the walker actually detects cycles. To test Java NIO's mechanism with the real filesystem, run `FollowLinksCycleDemo` where symlink creation is permitted.

## 8. `Files.walk` and Errors Wrapped in `UncheckedIOException`

Since Java 8, you can traverse via the Stream API:

~~~java
try (Stream<Path> paths =
             Files.walk(root, FileVisitOption.FOLLOW_LINKS)) {
    paths.forEach(path -> process(path));
}
~~~

This is a snippet inside a method with `root` and `process(Path)` defined, plus imports for `Files`, `Path`, `FileVisitOption`, and `Stream`.

`Files.walk` returns a lazy `Stream`; some I/O errors, including cycle errors when following symlinks, surface **while consuming the `Stream`**, not necessarily at the `Stream`-creation call. For I/O errors arising while advancing, the API throws `UncheckedIOException` wrapping the `IOException` cause.

### 8.1. Example 4 — Stream Encountering a Cycle

Create `WalkStreamCycleDemo.java`:

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.*;
import java.util.stream.Stream;

public class WalkStreamCycleDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("stream-cycle-");
        Path child = Files.createDirectory(root.resolve("child"));
        Path back = child.resolve("back");

        try {
            try {
                Files.createSymbolicLink(back, root);
            } catch (IOException
                     | UnsupportedOperationException
                     | SecurityException e) {
                System.out.println("symlinkTest=SKIPPED");
                return;
            }

            boolean detected = false;
            try (Stream<Path> paths =
                         Files.walk(
                                 root, FileVisitOption.FOLLOW_LINKS)) {
                paths.forEach(path -> { });
            } catch (UncheckedIOException e) {
                detected =
                        e.getCause() instanceof FileSystemLoopException;
            }

            System.out.println("streamLoopDetected=" + detected);
        } finally {
            Files.deleteIfExists(back);
            Files.deleteIfExists(child);
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 WalkStreamCycleDemo.java
java WalkStreamCycleDemo
~~~

Stdout on Linux supporting symlinks:

~~~text
streamLoopDetected=true
~~~

If symlinks cannot be created:

~~~text
symlinkTest=SKIPPED
~~~

**Comparing the two API styles:**

| API | How Cycle Errors Arrive | Resource Management |
| --- | --- | --- |
| `Files.walkFileTree(... FOLLOW_LINKS ..., visitor)` | `visitFileFailed(path, FileSystemLoopException)` | Walker closes directories it opens |
| `Files.walk(root, FOLLOW_LINKS)` | May throw `UncheckedIOException` during stream iteration; `getCause()` is `FileSystemLoopException` | Close `Stream` in try-with-resources |
| `Files.find(root, depth, matcher, FOLLOW_LINKS)` | Similar `Stream` error mechanism during iteration | Close `Stream` in try-with-resources |

When you need fine-grained control to continue past specific path errors, **a visitor** is usually clearer. For data pipelines where errors should fail the job, `Files.walk` is convenient, though you must handle errors occurring while consuming the `Stream`.

**Do not write:**

~~~java
Stream<Path> stream =
        Files.walk(root, FileVisitOption.FOLLOW_LINKS);
// Neither closed nor handling errors that can occur during iteration.
~~~

This snippet demonstrates **missing resource management**. The `Stream` holds filesystem resources and must be closed. Avoid catching `IOException` only around `Stream` creation while ignoring `UncheckedIOException` in terminal operations.

## 9. Understanding `maxDepth` and When Cycles Are Reported

`walkFileTree(start, options, maxDepth, visitor)` limits the number of directory levels descended:

- Root `start` is at depth **0**.
- Direct entries under `root` are at depth **1**.
- Entries inside a subdirectory are at depth **2**, and so on.
- Right at `maxDepth`, a directory may be passed to `visitFile` instead of being opened and descended into. Because it is not entered, it may **not yet trigger cycle detection**.

Given:

~~~text
root/          depth 0
└── child/     depth 1
    └── back   depth 2 (symlink -> root)
~~~

a depth limit stopping at `back` does not necessarily trigger loop detection. Only when the walker actually attempts to **enter** the target at a permitted depth does the cycle become an error to report.

### 9.1. Example 5 — `maxDepth=1/2/3` on the Same Cycle

Create `MaxDepthCycleDemo.java`:

~~~java
import java.io.IOException;
import java.nio.file.*;
import java.util.EnumSet;
import java.util.concurrent.atomic.AtomicInteger;

public class MaxDepthCycleDemo {
    static int loops(Path root, int depth) throws IOException {
        AtomicInteger events = new AtomicInteger();

        Files.walkFileTree(
                root,
                EnumSet.of(FileVisitOption.FOLLOW_LINKS),
                depth,
                new SimpleFileVisitor<>() {
                    @Override
                    public FileVisitResult visitFileFailed(
                            Path p, IOException e) throws IOException {
                        if (e instanceof FileSystemLoopException) {
                            events.incrementAndGet();
                            return FileVisitResult.CONTINUE;
                        }
                        throw e;
                    }
                });
        return events.get();
    }

    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("depth-cycle-");
        Path nested = Files.createDirectory(root.resolve("nested"));
        Path back = nested.resolve("back");

        try {
            try {
                Files.createSymbolicLink(back, root);
            } catch (IOException
                     | UnsupportedOperationException
                     | SecurityException e) {
                System.out.println("symlinkTest=SKIPPED");
                return;
            }

            System.out.println("depth1Loops=" + loops(root, 1));
            System.out.println("depth2Loops=" + loops(root, 2));
            System.out.println("depth3Loops=" + loops(root, 3));
        } finally {
            Files.deleteIfExists(back);
            Files.deleteIfExists(nested);
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 MaxDepthCycleDemo.java
java MaxDepthCycleDemo
~~~

Stdout verified on the Linux filesystem in this lesson:

~~~text
depth1Loops=0
depth2Loops=0
depth3Loops=1
~~~

When symlinks cannot be created: `symlinkTest=SKIPPED`.

Explanation:

1. At depth 1, the walker reaches `nested` only as a boundary and has not reached `back` yet.
2. At depth 2, `back` sits at the boundary and can be passed to `visitFile` without entering its target; the cycle is not reported yet.
3. At depth 3, the walker can step toward `back`'s target, detects it matches ancestor `root`, and reports one loop.
4. The output illustrates the boundaries on the tested filesystem, not a rule that "every cycle always appears at depth 3". With deeper directory structures, the detection depth differs.

**Role of `maxDepth`:** Useful to avoid scanning too deeply or exceeding budgets, **yet does not enforce** security domain boundaries. A shallow symlink can point somewhere completely outside without creating a cycle.

Source: [Files.walkFileTree — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html) — describes `maxDepth` and boundary callback behavior.

## 10. A Previously Visited Directory Is Not Necessarily a Cycle

Structure:

~~~text
root/
├── shared/
├── a -> shared/
└── b -> shared/
~~~

When `FOLLOW_LINKS` is enabled, the walker can reach **the same `shared` directory three times**: via the real path and via both aliases. Because `shared` is not **an ancestor of `a` or `b`** on the current stack, Java does not consider it a cycle.

This is a key point when building indexing/search tools:

- **Cycle detection** must prevent infinite recursion caused by revisiting an **ancestor**.
- **Deduplication** is a separate task: avoiding processing **the same directory/file** multiple times across different paths.
- Do not maintain a global `visited` set and label every revisit a "cycle". That can block legitimate branches, even when deduplication is the behavior an application wants.
- If global deduplication is required, define identity, ownership, path semantics, file keys/provider behavior, permissions, and concurrent changes.

### 10.1. Example 6 — Two Aliases Do Not Form a Cycle

Create `RepeatedAliasDemo.java`:

~~~java
import java.io.IOException;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.EnumSet;
import java.util.concurrent.atomic.AtomicInteger;

public class RepeatedAliasDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("alias-demo-");
        Path target = Files.createDirectory(
                root.resolve("shared"));
        Path a = root.resolve("a");
        Path b = root.resolve("b");

        try {
            try {
                Files.createSymbolicLink(a, target);
                Files.createSymbolicLink(b, target);
            } catch (IOException
                     | UnsupportedOperationException
                     | SecurityException e) {
                System.out.println("symlinkTest=SKIPPED");
                return;
            }

            AtomicInteger visits = new AtomicInteger();
            AtomicInteger loops = new AtomicInteger();

            Files.walkFileTree(
                    root,
                    EnumSet.of(FileVisitOption.FOLLOW_LINKS),
                    Integer.MAX_VALUE,
                    new SimpleFileVisitor<>() {
                        @Override
                        public FileVisitResult preVisitDirectory(
                                Path dir, BasicFileAttributes attrs)
                                throws IOException {
                            if (Files.isSameFile(dir, target)) {
                                visits.incrementAndGet();
                            }
                            return FileVisitResult.CONTINUE;
                        }

                        @Override
                        public FileVisitResult visitFileFailed(
                                Path dir, IOException e)
                                throws IOException {
                            if (e instanceof FileSystemLoopException) {
                                loops.incrementAndGet();
                                return FileVisitResult.CONTINUE;
                            }
                            throw e;
                        }
                    });

            System.out.println("visitsToSameDirectory=" +
                    visits.get());
            System.out.println("loopEvents=" + loops.get());
        } finally {
            Files.deleteIfExists(a);
            Files.deleteIfExists(b);
            Files.deleteIfExists(target);
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 RepeatedAliasDemo.java
java RepeatedAliasDemo
~~~

Stdout on the tested Linux filesystem:

~~~text
visitsToSameDirectory=3
loopEvents=0
~~~

If symlinks cannot be created: `symlinkTest=SKIPPED`.

Reasons:

1. `Files.isSameFile(dir, target)` returns `true` when `dir` actually resolves to `shared`, even via an alias.
2. There are three paths leading to the same directory: `shared`, `a`, and `b`. Each branch completes normally.
3. Neither alias points back to an ancestor on **its own branch**, so `loops=0`.
4. Avoid confusing "visited 3 times" with "a cycle occurred". If business rules forbid duplicate scans, add a **dedicated deduplication policy**; built-in cycle detection does not promise visiting each identity only once.

## 11. Comparing Identity: `Path.equals`, `normalize`, `toRealPath`, and `isSameFile`

You may encounter paths like:

~~~text
root/note.txt
root/sub/../note.txt
~~~

Both can lead to **the same file** when `sub` exists. However, the `Path` objects have different components; `Path.equals` does not access the filesystem to infer file identity.

### 11.1. Comparison Table

| API | Nature | When to Use |
| --- | --- | --- |
| `Path.equals(other)` | Compares paths by representation and provider | Check if two `Path`s are directly equal per API |
| `path.normalize()` | Eliminates `.`/`..` components lexically; does not necessarily touch filesystem | Simplify display/representation; **does not** guarantee symlink safety or identity |
| `path.toRealPath()` | Resolves real filesystem path per options; follows symlinks by default | When a canonical path at a moment in time is needed; may throw `IOException` |
| `Files.isSameFile(a,b)` | Checks whether two `Path`s locate **the same file/directory** | Check filesystem identity; may throw `IOException` |
| `BasicFileAttributes.fileKey()` | Opaque key identifying the file if provided; **may be null** | Use as an algorithm component within provider capabilities |

Do not use `path.toAbsolutePath().toString()` or `normalize()` as a formal cycle-detection mechanism. A symbolic link can produce two very different-looking paths pointing to the same entity; conversely, `..` components can be affected by symlinks when actually resolved.

### 11.2. Example 7 — Two Different Path Representations for the Same File

Requires no symlink privileges; the test works with valid `..` components:

Create `IdentityVsPathDemo.java`:

~~~java
import java.nio.file.*;

public class IdentityVsPathDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("identity-");
        Path sub = Files.createDirectory(root.resolve("sub"));
        Path real = root.resolve("note.txt");
        Path alias = sub.resolve("..").resolve("note.txt");

        try {
            Files.createFile(real);

            System.out.println("lexicallyEqual=" +
                    real.equals(alias));
            System.out.println("normalizedEqual=" +
                    real.normalize().equals(alias.normalize()));
            System.out.println("sameFile=" +
                    Files.isSameFile(real, alias));
            System.out.println("realPathsEqual=" +
                    real.toRealPath().equals(alias.toRealPath()));
        } finally {
            Files.deleteIfExists(real);
            Files.deleteIfExists(sub);
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 IdentityVsPathDemo.java
java IdentityVsPathDemo
~~~

Stdout on the tested filesystem:

~~~text
lexicallyEqual=false
normalizedEqual=true
sameFile=true
realPathsEqual=true
~~~

The result confirms: **differing path representations do not mean different identities**. Still, do not infer that `normalize()` always determines identity in the presence of symlinks; `normalize` operates on path components lexically only.

**File key warning:** Do not store `fileKey()` in a database assuming it is a globally unique, permanent UUID or always non-null. Javadoc describes it as an **opaque** object that may be `null`; stability and limits depend on the filesystem. For cycle checks when using `walkFileTree(FOLLOW_LINKS)`, prefer the built-in mechanism that handles keys and `isSameFile` fallbacks for you.

Source: [BasicFileAttributes.fileKey — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/attribute/BasicFileAttributes.html#fileKey()), [Files.isSameFile](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html#isSameFile(java.nio.file.Path,java.nio.file.Path)), and [Path.normalize/toRealPath](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Path.html).

## 12. Distinguishing Cycles from Links Pointing Outside the Root Directory

A link can cause a program to scan **outside the intended scope** without forming a cycle:

~~~text
root/
└── external -> /outside/

outside/
└── marker.txt
~~~

If `FOLLOW_LINKS` is enabled, `walkFileTree(root, ...)` can reach `/outside/marker.txt` via `root/external/marker.txt`. Because `outside` is not an ancestor of `root/external`, the walker **does not throw `FileSystemLoopException`**.

This directly affects backup, antivirus, data-import, and search applications operating on user-supplied directories. **Cycle detection is not a path sandbox.**

### 12.1. Example 8 — Link Outside Root Without a Cycle

Create the file `OutsideRootDemo.java`:

~~~java
import java.io.IOException;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.EnumSet;
import java.util.concurrent.atomic.AtomicInteger;

public class OutsideRootDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("inside-");
        Path outside = Files.createTempDirectory("outside-");
        Path alias = root.resolve("external");
        Path marker = outside.resolve("marker.txt");

        try {
            Files.createFile(marker);

            try {
                Files.createSymbolicLink(alias, outside);
            } catch (IOException
                     | UnsupportedOperationException
                     | SecurityException e) {
                System.out.println("symlinkTest=SKIPPED");
                return;
            }

            AtomicInteger outsideVisits = new AtomicInteger();
            AtomicInteger loops = new AtomicInteger();

            Files.walkFileTree(
                    root,
                    EnumSet.of(FileVisitOption.FOLLOW_LINKS),
                    Integer.MAX_VALUE,
                    new SimpleFileVisitor<>() {
                        @Override
                        public FileVisitResult visitFile(
                                Path p, BasicFileAttributes attrs) {
                            if (p.getFileName().toString()
                                    .equals("marker.txt")) {
                                outsideVisits.incrementAndGet();
                            }
                            return FileVisitResult.CONTINUE;
                        }

                        @Override
                        public FileVisitResult visitFileFailed(
                                Path p, IOException e) throws IOException {
                            if (e instanceof FileSystemLoopException) {
                                loops.incrementAndGet();
                                return FileVisitResult.CONTINUE;
                            }
                            throw e;
                        }
                    });

            System.out.println("visitedOutsideRoot=" +
                    (outsideVisits.get() == 1));
            System.out.println("cycleEvents=" + loops.get());
        } finally {
            Files.deleteIfExists(alias);
            Files.deleteIfExists(marker);
            Files.deleteIfExists(outside);
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 OutsideRootDemo.java
java OutsideRootDemo
~~~

Stdout on Linux with link-creation privileges:

~~~text
visitedOutsideRoot=true
cycleEvents=0
~~~

When symlinks cannot be created: `symlinkTest=SKIPPED`.

**Takeaways:**

- Even though `root` started as a temporary directory, following links still reached an entry outside the real root region.
- No `FileSystemLoopException` occurred because the symlink does not lead to an ancestor.
- If the application may only process files **genuinely inside `root`**, a safe policy is usually much simpler when **`FOLLOW_LINKS` is not enabled**.
- If following links is mandatory, enforce appropriate **root-containment rules**, checking target/canonical paths, permissions, and races per your threat model. Checking `String.startsWith(root.toString())` alone is dangerous: string prefixes and filesystem identities are not equivalent.
- Checking `toRealPath()` at a single instant **does not eliminate races** if an untrusted process can swap a symlink between the check and opening the file. High-security apps need filesystem-level primitives, permissions, and safe file-opening mechanisms.

This concerns **preventing traversal outside root**, not pure cycle detection, yet must be distinguished to use `FOLLOW_LINKS` safely in production.

## 13. Implementing Safe Policies for Tree-Walking Tools

### 13.1. Policy A: Do Not Follow Links — Simplest

If the goal is "scan files actually located under `root`, without following symlinks":

~~~java
Files.walkFileTree(root, new SimpleFileVisitor<>() {
    @Override
    public FileVisitResult visitFile(
            Path file, BasicFileAttributes attrs) {
        if (attrs.isSymbolicLink()) {
            // Record link entry without opening its target.
            return FileVisitResult.CONTINUE;
        }

        if (attrs.isRegularFile()) {
            // Process regular file per application policy.
        }
        return FileVisitResult.CONTINUE;
    }
});
~~~

This is an illustrative snippet inside a method with `root` and NIO/attributes imports. `walkFileTree` does not follow links by default, so no extra directive is needed to cut off symlinks at the traversal level.

### 13.2. Policy B: Follow Links While Handling Cycles Explicitly

If the application needs to enter symlink targets—for example, a search tool **intentionally** traversing linked directories:

~~~java
Files.walkFileTree(
        root,
        EnumSet.of(FileVisitOption.FOLLOW_LINKS),
        maxDepth,
        new SimpleFileVisitor<>() {
            @Override
            public FileVisitResult visitFileFailed(
                    Path file, IOException exc)
                    throws IOException {
                if (exc instanceof FileSystemLoopException) {
                    // Log/count cycle, then skip the cyclic entry.
                    return FileVisitResult.CONTINUE;
                }
                throw exc;
            }
        });
~~~

This is a snippet inside a method with `root` and `maxDepth` declared. **Do not turn every error into `CONTINUE`.** For tasks that cannot tolerate missing data, fail/abort on cycle detection instead of skipping.

### 13.3. Policy C: Multiple Valid Links Without Duplicate Scanning

For backups or indexers, you may want to visit each directory **identity** once across the whole job. This is **deduplication**, requiring dedicated design:

- Determine identity with an appropriate filesystem mechanism, accounting for `fileKey` possibly being `null` and falling back to `isSameFile`.
- Distinguish **visited globally** from **ancestors in active traversal**.
- Decide whether to keep multiple alias paths or only one canonical path in the output.
- If storing keys in a map/set, ensure key scope and stability across the scan session; avoid assuming file keys are permanently immutable.
- If the filesystem changes concurrently, a `visited` set or a `Files.isSameFile` call does not create a consistent snapshot.

In most applications, **use `Files.walkFileTree(FOLLOW_LINKS)`'s built-in cycle detection** before considering rolling your own filesystem DFS. Manually implementing cycle detection via path-string comparisons breaks easily with symlinks and differing providers.

## 14. When Are `Files.isSymbolicLink` and `NOFOLLOW_LINKS` Needed?

Auxiliary APIs:

~~~java
boolean isLink = Files.isSymbolicLink(path);

BasicFileAttributes attrs = Files.readAttributes(
        path,
        BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS);
~~~

This is a snippet inside a method with `path` of type `Path` and appropriate imports.

- `Files.isSymbolicLink(path)` checks whether the entry represented by `path` is a symlink.
- `Files.readAttributes(..., NOFOLLOW_LINKS)` reads metadata of **the link entry itself**, instead of following the link to its target by default.
- `attrs.isSymbolicLink()` and `attrs.isDirectory()` reflect the chosen attribute-reading mode.
- `Files.isDirectory(path)` without `NOFOLLOW_LINKS` can follow a symlink to a target directory, whereas `Files.isDirectory(path, NOFOLLOW_LINKS)` does not treat the link itself as a directory.
- Attribute checks can fail or return changing results while the filesystem mutates; do not treat them as atomic guards paired with a subsequent open call.

**Broken symlinks:** A link exists, yet its target does not (dangling/broken symlink). With `FOLLOW_LINKS`, the Javadoc permits the walker to **attempt reading the link's own attributes** if reading the target fails; if the link's attributes are readable, `visitFile` can be called with the link's attributes rather than always invoking `visitFileFailed`. **Do not assume every broken link raises `FileSystemLoopException`.** That is a different entry/error case from an ancestor cycle.

Source: [Files.readAttributes — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html), [LinkOption](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/LinkOption.html).

## 15. Related Errors to Handle Beyond Cycles

| Situation | Is It a Cycle? | How to Handle |
| --- | --- | --- |
| Symlink points to `root`/ancestor and follow is enabled | **Yes** | `visitFileFailed` receives `FileSystemLoopException` |
| Symlink points to a sibling directory | Not necessarily | May cause duplicate traversal; add deduplication if desired |
| Symlink points outside `root` | Not necessarily | Scope/permission/sandbox policy |
| Broken symlink (missing target) | **Not automatically** | May call `visitFile` with link attrs, or `visitFileFailed` if attrs unreadable |
| Lacking permission to enter directory | No | `IOException`/`AccessDeniedException`; do not swallow |
| Filesystem modified during traversal | Not automatically | May error or yield inconsistent data; needs retry/abort policy |
| `maxDepth` set too low | No | Unentered branches are unchecked; do not infer the tree is cycle-free |
| `Path.equals` is `false` for two aliases | Inconclusive | Needs identity-based check |
| `fileKey() == null` | Not a cycle error | Java can fall back to `isSameFile` in its algorithm |
| Hard link to the same data file | Not a directory symlink cycle by default | Handle duplicate file identity separately |
| Error while consuming `Files.walk` `Stream` | Could be cycle or other I/O | Inspect cause of `UncheckedIOException` |
| Two aliases pointing to one non-ancestor target | Not a cycle | Target may be traversed multiple times |

**Why does classification matter?** A backup tool must never silently skip an unreadable directory and claim the backup is complete. A best-effort search tool may be allowed to skip cycles, yet must report skipped counts or partial-result status to the caller.

## 16. Bounding Cost, Depth, and Protecting Inputs

Even when the algorithm intercepts cycles, a tree can still be huge. When walking filesystems outside application control, enforce limits based on real requirements:

1. **Limit `maxDepth`** if scanning infinite levels is unnecessary. Depth is not a security boundary.
2. **Limit time and entry count** in the orchestration layer; Java NIO does not impose business resource budgets for you.
3. **Restrict process access permissions** and validate allowed roots; never treat the absence of detected cycles as proof of safety.
4. **Do not follow symlinks** if the product does not require it.
5. **Close `Files.walk`/`find` `Stream`s** with try-with-resources; do not hold directory handles longer than needed.
6. **Distinguish full completion from partial results** caused by I/O errors.
7. **Do not assume stable traversal order** across filesystems/OSes; sort for deterministic reporting while watching memory.
8. **Avoid TOCTOU** when untrusted processes can modify directories or symlinks.
9. **Do not needlessly re-traverse a subtree** just under a different alias name; define deduplication by identity when needed.
10. **Track separate counters** for symlinks, cycles, skipped errors, and processed entries for debugging and QA.

## 17. Structuring Tests Across Windows, Linux, and macOS

A rigorous test suite needs two tiers:

**Tier 1: Always runnable on basic filesystems**

- Test `walkFileTree` on real files/directories without symlinks.
- Test `visitFileFailed` policy code with simulated exceptions (explicitly noting it does not test real filesystem cycle detection).
- Test path representation comparison, `normalize`, and `isSameFile` with simple `..` aliases.
- Test I/O and permission error cases in a controlled environment.

**Tier 2: Requires real symbolic-link creation privileges**

- Create `root/child/back -> root` and count `FileSystemLoopException` events under `FOLLOW_LINKS`.
- Verify links are **not** followed in the default overload, and symlinks are identified in `visitFile`.
- Verify `Files.walk(FOLLOW_LINKS)` throws `UncheckedIOException` with the matching cause.
- Test `maxDepth` and boundary behavior when a link sits right at the limit.
- Verify two aliases pointing to the same sibling target are **not** flagged as a cycle.
- Verify a symlink pointing outside `root` does **not** automatically trigger a cycle.
- Test broken links per filesystem/provider if the product requires handling them.

| Platform | What to Verify |
| --- | --- |
| Linux | Link-creation permissions, behavior of the active filesystem, traversal, and cleanup |
| macOS | Run the same suite on the specific filesystem; do not extrapolate from Linux |
| Windows | Symlink privileges/Developer Mode/policy and provider; if lacking privileges, real tests must be **`SKIPPED`**, not `PASS` |
| CI container | Mount/filesystem symlink support; do not assume it matches the host |
| Network filesystem | `fileKey` may differ or be `null`; I/O errors and timing can differ from local disk |
| ZIP filesystem/other providers | Symlink support may be limited; check the provider's contract |

**Honest reporting:** record OS, JDK, filesystem, whether link creation is supported, actual-cycle test `PASS`/`FAIL`/`SKIPPED`, loop event counts, and other exceptions. If `SKIPPED`, the feature is not verified on that platform; provision a suitably privileged runner if needed.

### 17.1. Why Not Hardcode Real Paths in Expected Stdout?

- `Files.createTempDirectory` generates random names and different root paths across OSes.
- `FileSystemLoopException.getMessage()` may include paths and provider-specific text.
- Directory entry ordering is not guaranteed.
- Symlink creation may be disallowed on Windows or unsupported by a provider.

Examples use booleans or **event counts** for stable stdout on environments supporting links. For portable tests, avoid asserting on absolute path strings or exact JVM exception messages.

## 18. Common Mistakes

| Mistake | Reality |
| --- | --- |
| "A file tree is always a tree, never containing cycles." | When following symlinks, the traversal graph can contain cycles. |
| "`Path.equals()` true/false suffices to tell if two paths are the same file." | Filesystem identity is needed; use `Files.isSameFile` where appropriate. |
| "`normalize()` detects all cycles." | It handles `.`/`..` syntax only and does not resolve symlink identity. |
| "`walkFileTree(root, visitor)` follows symlinks by default." | **No**. You must enable `FOLLOW_LINKS`. |
| "Not following links means symlink entries are invisible." | Symlink entries can still be visited as files in `visitFile`. |
| "Cycles happen due to duplicate path names." | It depends on revisiting the same **real directory** along the ancestor chain. |
| "Enabling `FOLLOW_LINKS` loops forever on cycles." | The built-in API detects ancestor cycles and reports `FileSystemLoopException`. |
| "Cycles are always reported via `preVisitDirectory`." | In `walkFileTree`, they are reported via `visitFileFailed`. |
| "Catching `IOException` outside the walker call is enough to skip only cycles." | The visitor decides error handling and whether to continue. |
| "Catching all `IOException`s in the visitor and returning `CONTINUE` is always safe." | It can mask permission errors and yield incomplete scans. |
| "Every revisit to a previously visited directory is a cycle." | Only returning to **an ancestor on the current branch** is a cycle; other aliases cause duplicate traversal. |
| "File keys always exist and are immutable global IDs." | `fileKey()` is opaque, provider-dependent, and may be `null`. |
| "`Files.walk(FOLLOW_LINKS)` always throws checked `IOException` when creating the Stream." | Errors can occur **during consumption** as `UncheckedIOException`. |
| "A small `maxDepth` proves the tree has no cycles." | Traversal may simply not have descended deep enough to reach the cycle. |
| "No cycles means never leaving `root`." | A symlink can point to a directory outside `root` without forming a loop. |
| "Calling `toRealPath` once permanently locks down a path." | TOCTOU can still occur if the filesystem mutates concurrently. |
| "A test unable to create a symlink counts as cycle test PASS." | That is `SKIPPED`; a privileged/supporting runner is needed to verify it. |
| "Using `FOLLOW_LINKS` by default for directory deletion tasks." | Very dangerous if links point outside; requires explicit policy. |
| "Two symlinks sharing a target always trigger `FileSystemLoopException`." | If the target is not an ancestor, it simply traverses duplicates. |
| "Broken symlinks are always reported as cycles." | No; link attributes are read as fallback when target resolution fails. |

## 19. Practical Implementation Checklist

1. Does the task need to **follow symlinks**? If not, keep the default no-follow behavior.
2. Is it clear how a symlink pointing back to an **ancestor** creates a cycle?
3. Does the visitor handle `FileSystemLoopException` specifically in `visitFileFailed`?
4. Are other errors (`AccessDenied`, `NoSuchFile`, I/O errors) **propagated or reported** properly?
5. If returning `CONTINUE` after a cycle, are events counted/logged so missing data is visible?
6. Are duplicate traversals via aliases distinguished from cycles via ancestors?
7. Is global deduplication needed? If so, how are identity and `fileKey == null` handled?
8. Are you avoiding mistakenly using `Path.equals` or `normalize` as file identity?
9. Is `maxDepth` bounded as needed without treating it as a sandbox?
10. Are symlinks pointing **outside the allowed root** blocked per your threat model?
11. Are symlinks avoided when deleting, writing, or modifying untrusted files?
12. With `Files.walk`/`find` `Stream`s, are resources properly closed and `UncheckedIOException` caught at terminal operations?
13. Are there basic traversal tests on a symlink-free root?
14. Are there tests creating a **real cycle** on a symlink-capable filesystem, rather than only passing simulated exceptions to a visitor?
15. Are there tests for two aliases sharing a target without misclassifying it as a loop?
16. Are there tests for links sitting right at the `maxDepth` boundary?
17. Are broken links and permission errors tested if required by the product?
18. Does CI clearly report symlink tests as `PASS`/`FAIL`/`SKIPPED` without equating `SKIPPED` with `PASS`?
19. Are Windows/Linux/macOS target platforms tested, given filesystem/provider differences?
20. Is test-fixture cleanup designed not to follow links and accidentally delete external contents?

## 20. Self-Check Questions

**1.** What can following a symlink in `root/child` pointing to `root` cause?  
**Answer:** A cycle returning to the ancestor `root`.

**2.** Does `Files.walkFileTree(root, visitor)` follow symlinks by default?  
**Answer:** No.

**3.** Which option enables following symlinks?  
**Answer:** `FileVisitOption.FOLLOW_LINKS`.

**4.** When `walkFileTree` detects a cycle, which callback receives the error?  
**Answer:** `visitFileFailed(Path, IOException)`, with a `FileSystemLoopException`.

**5.** To skip cycles without hiding other errors, what should the visitor do?  
**Answer:** Check `exc instanceof FileSystemLoopException`, return `CONTINUE` for cycles, and rethrow other exceptions.

**6.** When not following links, do symlink entries vanish from all callbacks?  
**Answer:** No. They can be visited as entries via `visitFile` with `attrs.isSymbolicLink() == true`.

**7.** Does Java detect cycles by comparing plain path strings?  
**Answer:** No. It uses file keys or identity checks (`isSameFile`) against ancestors.

**8.** Do two aliases pointing to the same non-ancestor directory necessarily report a cycle?  
**Answer:** No; they may simply cause duplicate traversal.

**9.** Does `Path.normalize` follow symlinks to locate the real directory?  
**Answer:** No; it is a lexical operation, not filesystem identity resolution.

**10.** Can `Files.isSameFile` check if two paths resolve to the same file?  
**Answer:** Yes, with `IOException` handling and awareness that the filesystem can change.

**11.** Is `BasicFileAttributes.fileKey()` always non-null?  
**Answer:** No. Keys are provider-dependent and can be `null`.

**12.** What can `Files.walk(root, FOLLOW_LINKS)` throw while consuming the `Stream` if it hits a cycle?  
**Answer:** `UncheckedIOException` wrapping `FileSystemLoopException` as its cause.

**13.** If `maxDepth=2` reports no cycles, does that prove the tree contains no cycles?  
**Answer:** No. The walker may simply not have been permitted to descend far enough into the target to meet the ancestor.

**14.** Does a link pointing to a directory **outside root** necessarily create a cycle?  
**Answer:** No. It may not loop yet still escape the business scope.

**15.** How should a symlink test that cannot create symlinks on Windows be reported?  
**Answer:** `SKIPPED` or setup failure per CI policy, never reported as `PASS` for cycle detection.

**16.** Is `Files.createSymbolicLink` guaranteed to be supported on every filesystem?  
**Answer:** No, it is an optional operation; privileges and providers can reject it.

**17.** Why shouldn't you catch every `IOException` in a visitor and continue?  
**Answer:** It can mask permission/I/O errors and yield an incomplete scan result.

**18.** When deleting a directory tree, should symlinks be followed by default?  
**Answer:** No; define an explicit policy to avoid affecting targets outside `root`.

**19.** Does a broken symlink automatically become a `FileSystemLoopException`?  
**Answer:** No. When following its target fails, the API can use the link's own attributes or report a different error.

**20.** What is the difference in goal between cycle detection and deduplication?  
**Answer:** Cycle detection prevents returning to an ancestor on a branch; deduplication avoids processing the same identity multiple times across the entire job.

## 21. Official Documentation

- [Oracle Java SE 26 — Files.walkFileTree / Files.walk / Files.find](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): default no-follow symlinks, `FOLLOW_LINKS`, `maxDepth`, cycle detection via file-key/`isSameFile`, and callbacks.
- [Oracle Java SE 26 — FileSystemLoopException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/FileSystemLoopException.html): checked exception on filesystem loop detection, since Java 7.
- [Oracle Java SE 26 — FileVisitOption](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/FileVisitOption.html): `FOLLOW_LINKS` configuration.
- [Oracle Java SE 26 — SimpleFileVisitor](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/SimpleFileVisitor.html): callbacks and default behavior on visit failure.
- [Oracle Java SE 26 — FileVisitResult](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/FileVisitResult.html): `CONTINUE`, `TERMINATE`, `SKIP_SUBTREE`, and `SKIP_SIBLINGS`.
- [Oracle Java SE 26 — BasicFileAttributes.fileKey](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/attribute/BasicFileAttributes.html#fileKey()): provider-dependent file identity key, possibly `null`.
- [Oracle Java SE 26 — Files.isSameFile](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html#isSameFile(java.nio.file.Path,java.nio.file.Path)): checks whether two `Path`s share the same file identity.
- [Oracle Java SE 26 — Path](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Path.html): `equals`, `normalize`, `toRealPath`.
- [Oracle Java SE 26 — LinkOption](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/LinkOption.html): `NOFOLLOW_LINKS` for attribute checks.
- [Oracle Java SE 26 — Files.createSymbolicLink](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html#createSymbolicLink(java.nio.file.Path,java.nio.file.Path,java.nio.file.attribute.FileAttribute...)): symlink creation support and provider/privilege exceptions.
- [Oracle Java SE 26 — UncheckedIOException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/UncheckedIOException.html): wrapper for `IOException` inside `Stream`.
- [Oracle Java SE 7 — Files](https://docs.oracle.com/javase/7/docs/api/java/nio/file/Files.html): historical origin of `walkFileTree`/`FOLLOW_LINKS` in Java 7, not replacing current Javadoc.
- [Dev.java — Walking the File Tree](https://dev.java/learn/api/io/java-io/file-system/walking-tree/): official guide for handling cycles via `visitFileFailed`.
- [Oracle Java Tutorial — Walking the File Tree](https://docs.oracle.com/javase/tutorial/essential/io/walk.html): visitor and `FileSystemLoopException` examples, useful for comparing ideas; prefer current Javadoc to confirm API contracts.

**Takeaway:** **Do not enable `FOLLOW_LINKS` without a clear need.** If following is required, use `Files.walkFileTree` with a `visitFileFailed` callback to intercept `FileSystemLoopException`, track **ancestor** directories rather than mere path-string equality, and never mask other I/O errors. Aliases sharing a target do not necessarily form a cycle; a symlink escaping `root` may not loop yet remains hazardous. Real cycle tests must run on filesystems permitting link creation; lacking permissions is **`SKIPPED`**, not `PASS`.