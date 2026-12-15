# Java 7 — Walking File Trees: FileVisitor, SimpleFileVisitor, and Callback Order

## Lesson Objectives

When working with a multi-level directory, simply calling `Files.list(...)` on the root directory is not enough to find every file underneath. Java NIO.2 provides `Files.walkFileTree(...)` along with the `FileVisitor<T>` interface and the `SimpleFileVisitor<T>` utility class to **traverse a directory tree depth-first**, receiving callbacks whenever entering a directory, encountering a file, failing to read an entry, or finishing a directory.

The `java.nio.file.FileVisitor`, `SimpleFileVisitor`, `FileVisitResult`, and `Files.walkFileTree` APIs were introduced in **Java 7** and continue to be used in **Java 17+**. They suit tasks such as listing, inventorying, searching for files, computing statistics, copying structures, verifying contents, or deleting trees **when genuinely authorized and intentional**.

This lesson focuses on the core question: **Which callbacks are invoked, in what order, and what conditions alter the normal order?**

After this lesson, you can:

1. Master all **four callbacks**: `preVisitDirectory`, `visitFile`, `visitFileFailed`, and `postVisitDirectory`.
2. Compare implementing `FileVisitor<Path>` directly versus extending `SimpleFileVisitor<Path>`.
3. Describe the exact ordering relationship among a directory's pre-visit callback, its child entries, and that directory's post-visit callback.
4. Understand why **the order of sibling entries is not guaranteed**, even though traversal is depth-first.
5. Distinguish the failure callback when **an entry cannot be read** from an `IOException` thrown by a callback itself.
6. Use `FileVisitResult.CONTINUE`, `SKIP_SUBTREE`, `SKIP_SIBLINGS`, and `TERMINATE` properly.
7. Understand that returning `SKIP_SUBTREE` in `preVisitDirectory` **does not invoke `postVisitDirectory` for the skipped directory**.
8. Interpret `BasicFileAttributes` and the `IOException exc` parameter in the post-visit callback.
9. Use the `walkFileTree` overload with `maxDepth`, `FileVisitOption.FOLLOW_LINKS`, and safety limits.
10. Write OS-independent tests without asserting sibling order, which is unspecified.

**Module Special Note:** Use only knowledge and APIs still applicable in modern Java. Complete examples are verified with `javac --release 17` on a modern JDK; methods added after Java 7 are explicitly noted where they appear.

## 1. Tree and Callback Model

Suppose we have a simple file tree:

```text
root/
  inner/
    one.txt
```

When traversing `root` depth-first, with every callback returning `CONTINUE` and no errors occurring, you can picture it as:

```text
preVisitDirectory(root)
    preVisitDirectory(inner)
        visitFile(one.txt)
    postVisitDirectory(inner, null)
postVisitDirectory(root, null)
```

Meaning of the four callbacks:

| Callback | When Is It Called? | Key Parameters | What Is It Used For? |
| --- | --- | --- | --- |
| `preVisitDirectory(dir, attrs)` | Before traversing contents of an openable directory | Directory `Path`, basic attributes | Initialize state, create target directory when copying, decide to skip |
| `visitFile(file, attrs)` | For an entry visited as a file, including some non-regular entries | Entry `Path`, basic attributes | Count, filter, copy, inspect, process file |
| `visitFileFailed(file, exc)` | Cannot read entry attributes or cannot open directory for traversal | Entry `Path`, `IOException` error | Record error, retry/skip per policy, or propagate |
| `postVisitDirectory(dir, exc)` | After finishing traversal of an opened directory's contents, including certain early-termination cases | Directory `Path`, directory iteration error (possibly `null`) | Finalize aggregations, delete directory after deleting children, propagate error |

**Do not assume every `preVisitDirectory` is guaranteed a matching `postVisitDirectory`.** When `preVisitDirectory` returns `SKIP_SUBTREE` or `SKIP_SIBLINGS`, traversing the subtree is skipped and `postVisitDirectory` is not invoked for that directory. If a callback throws an exception or returns `TERMINATE`, traversal can also stop before the post-visit callback.

### 1.1. Depth-First Order Is Not Alphabetical Order

`Files.walkFileTree` traverses depth-first. That guarantees **parent–child relationships**, not that `a.txt` must appear before `z.txt` or directory `alpha` before `beta`. Sibling entry order depends on the filesystem/provider and the time of enumeration.

For example, with the tree:

```text
root/
  a.txt
  logs/
    app.log
  z.txt
```

Many valid traces can occur. One trace might be:

```text
pre root
file a.txt
pre logs
file app.log
post logs
file z.txt
post root
```

However, tests must not require that exact trace across all systems. The order among `a.txt`, `logs`, and `z.txt` at the same level may differ. **The invariant** is that if `logs` is entered, `pre logs` precedes its child files, and `post logs` follows after finishing inside it, unless skipped, terminated, or interrupted by an error.

If **ascending name order** is required, `walkFileTree` has no "sorted traversal" flag. You must design your own entry-listing and sorting algorithm, while managing resources and cost if directories contain very many items. Do not assume `SimpleFileVisitor` sorts automatically.

## 2. Two Ways to Define a Visitor

### 2.1. `FileVisitor<T>` — The Full Interface

`FileVisitor<T>` is an interface with **four abstract methods**. For filesystem trees in NIO.2, you typically use `FileVisitor<Path>`. When implementing the interface directly, the class must define all four:

```java
FileVisitResult preVisitDirectory(Path dir, BasicFileAttributes attrs)
        throws IOException;

FileVisitResult visitFile(Path file, BasicFileAttributes attrs)
        throws IOException;

FileVisitResult visitFileFailed(Path file, IOException exc)
        throws IOException;

FileVisitResult postVisitDirectory(Path dir, IOException exc)
        throws IOException;
```

These are **illustrative signatures**, not a complete Java class. The `FileVisitResult` return type controls continuing, skipping, or terminating. `throws IOException` allows callbacks to propagate filesystem errors out to the caller of `Files.walkFileTree`.

Advantage: forces the implementer to **explicitly specify behavior for all four cases**. Suits cases needing strict policies for I/O errors and operation ordering.

### 2.2. `SimpleFileVisitor<T>` — Class with Default Behavior

`SimpleFileVisitor<T>` implements `FileVisitor<T>` and provides defaults:

- `preVisitDirectory(...)`: returns `CONTINUE`.
- `visitFile(...)`: returns `CONTINUE`.
- `visitFileFailed(...)`: rethrows the received `IOException`.
- `postVisitDirectory(dir, exc)`: returns `CONTINUE` when `exc == null`; if `exc != null`, rethrows that error.

Thus, if you only need to process files, you can override **one** method—`visitFile`—and inherit the default behavior of the other three. That is the main benefit of `SimpleFileVisitor`: **less boilerplate while still not ignoring I/O errors by default**.

```java
Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
    @Override
    public FileVisitResult visitFile(Path file, BasicFileAttributes attrs) {
        System.out.println(file.getFileName());
        return FileVisitResult.CONTINUE;
    }
});
```

This is an **illustrative fragment** requiring `root` of type `Path` and imports for `Files`, `SimpleFileVisitor`, `FileVisitResult`, `BasicFileAttributes`, and `Path`. If `walkFileTree` hits an unhandled I/O error, the caller needs `throws IOException` or a `catch`.

**Do not confuse "Simple" with "silently ignore errors".** `SimpleFileVisitor` still propagates errors from `visitFileFailed` and `postVisitDirectory` by default.

### 2.3. Comparison

| Criterion | `FileVisitor<Path>` | `SimpleFileVisitor<Path>` |
| --- | --- | --- |
| Nature | Interface | Implementing class |
| How many methods must be written? | All four | Only override callbacks that need changes |
| Default when file cannot be read | No default: you must write it | Rethrows `IOException` |
| Default when directory finishes with error | No default | Rethrows `IOException` |
| Default on normal visit | Up to you | `CONTINUE` |
| When to choose | Explicit policy for every callback | Visitor adding only a few behaviors |
| Usable in modern Java | Yes | Yes |

There is no need for a complex subclass just to count files. Conversely, for operations mutating the filesystem and handling varied errors, coding all four callbacks explicitly and reviewing the policy is often worthwhile.

## 3. Program A — Observing Callback Order on a Single-Branch Tree

To avoid unstable output from sibling ordering, this example creates **only one subdirectory and one file**. Without contention or I/O errors, the illustrative trace shows depth-first order clearly.

Save the file **`CallbackOrderDemo.java`**:

```java
import java.io.IOException;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;

public final class CallbackOrderDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("visitor-order-");
        Path inner = root.resolve("inner");
        Path file = inner.resolve("one.txt");
        try {
            Files.createDirectory(inner);
            Files.createFile(file);

            Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
                private String name(Path p) {
                    return p.equals(root) ? "root" : p.getFileName().toString();
                }

                @Override
                public FileVisitResult preVisitDirectory(
                        Path dir, BasicFileAttributes a) {
                    System.out.println("pre:" + name(dir));
                    return FileVisitResult.CONTINUE;
                }

                @Override
                public FileVisitResult visitFile(
                        Path p, BasicFileAttributes a) {
                    System.out.println("file:" + name(p));
                    return FileVisitResult.CONTINUE;
                }

                @Override
                public FileVisitResult postVisitDirectory(
                        Path dir, IOException error) throws IOException {
                    if (error != null) throw error;
                    System.out.println("post:" + name(dir));
                    return FileVisitResult.CONTINUE;
                }

                @Override
                public FileVisitResult visitFileFailed(
                        Path p, IOException error) throws IOException {
                    throw error;
                }
            });
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(inner);
            Files.deleteIfExists(root);
        }
    }
}
```

Compile and run commands:

```bash
javac --release 17 -encoding UTF-8 CallbackOrderDemo.java
java CallbackOrderDemo
```

**Verified stdout:**

```text
pre:root
pre:inner
file:one.txt
post:inner
post:root
```

### 3.1. Why Does `post` Appear in Reverse Order?

`postVisitDirectory` arrives only after the current directory has finished processing its child entries. For a single-branch tree:

- `root` begins first.
- `inner` begins after being encountered inside `root`.
- `one.txt` is visited when descending into `inner`.
- `inner` finishes before `root`.
- `root` finishes last.

This is the "**first in, last out**" rule of depth-first traversal. It is useful when:

- Creating target trees during copy: create directories in `preVisitDirectory`.
- Aggregating metrics from sub-branches: finalize in `postVisitDirectory`.
- Deleting trees: delete child files in `visitFile`, delete parent directory in `postVisitDirectory`.

The example creates files and directories in a temporary directory without touching user directories. `Files.deleteIfExists` is used in `finally` because items might already have been deleted in a prior step.

### 3.2. Not Every Entry Receives All Four Callbacks

A **single regular file** passed as `root` may trigger only `visitFile`. An unopenable directory may enter `visitFileFailed` without `preVisitDirectory`. A skipped directory gets `pre` without `post`. Therefore, do not write logic assuming "every entry always receives all four callbacks".

## 4. Program B — Implementing `FileVisitor<Path>` Directly

This complete example highlights the API difference: writing `FileVisitor` directly requires **providing all four methods**, even if no errors occur in a normal run.

Save **`InterfaceVisitorDemo.java`**:

```java
import java.io.IOException;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;

public final class InterfaceVisitorDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("visitor-interface-");
        Path sub = root.resolve("sub");
        Path file = sub.resolve("a.txt");
        try {
            Files.createDirectory(sub);
            Files.createFile(file);
            int[] count = new int[4];

            FileVisitor<Path> visitor = new FileVisitor<Path>() {
                @Override
                public FileVisitResult preVisitDirectory(
                        Path p, BasicFileAttributes a) {
                    count[0]++;
                    return FileVisitResult.CONTINUE;
                }

                @Override
                public FileVisitResult visitFile(
                        Path p, BasicFileAttributes a) {
                    count[1]++;
                    return FileVisitResult.CONTINUE;
                }

                @Override
                public FileVisitResult visitFileFailed(
                        Path p, IOException exc) throws IOException {
                    count[2]++;
                    throw exc;
                }

                @Override
                public FileVisitResult postVisitDirectory(
                        Path p, IOException exc) throws IOException {
                    count[3]++;
                    if (exc != null) throw exc;
                    return FileVisitResult.CONTINUE;
                }
            };

            Path result = Files.walkFileTree(root, visitor);
            System.out.println("rootReturned=" + result.equals(root));
            System.out.println("pre=" + count[0]);
            System.out.println("visit=" + count[1]);
            System.out.println("failed=" + count[2]);
            System.out.println("post=" + count[3]);
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(sub);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 InterfaceVisitorDemo.java
java InterfaceVisitorDemo
```

**Exact stdout:**

```text
rootReturned=true
pre=2
visit=1
failed=0
post=2
```

### 4.1. Reading the Results

- `rootReturned=true`: the `Files.walkFileTree(start, visitor)` overload returns `start` itself upon completion.
- `pre=2`: two directories `root` and `sub` were opened, yielding two pre-visit callbacks.
- `visit=1`: one regular file `a.txt`.
- `failed=0`: no entry encountered an attribute-read or directory-open error in the test.
- `post=2`: both directories finished normally without being skipped.

Do not enforce `preCount == postCount` as an **always-true** invariant. It holds only when traversal completes normally without skips, `TERMINATE`, or exceptions.

### 4.2. Using `BasicFileAttributes` Properly

The `visitFile(file, attrs)` callback already receives `BasicFileAttributes` providing basic information that was read, for example:

```java
boolean regular = attrs.isRegularFile();
boolean directory = attrs.isDirectory();
boolean link = attrs.isSymbolicLink();
long size = attrs.size();
```

This is an **illustrative fragment** inside a callback where `attrs` is of type `BasicFileAttributes`. There is no need to call `Files.readAttributes` again for each entry just to retrieve information already present in `attrs`. Note that attributes are a point-in-time observation; if the filesystem changes concurrently, that information is not an immutable identity lock.

## 5. `preVisitDirectory` and Deciding Whether to Enter a Directory

The callback:

```java
FileVisitResult preVisitDirectory(
        Path dir, BasicFileAttributes attrs) throws IOException;
```

is invoked **before** enumerating and entering child entries of an opened directory.

Reasonable tasks to place here:

- Record entering a branch.
- Count visited directories.
- Prepare the matching destination directory when copying.
- Check directory-skipping conditions such as caches or build outputs.
- Set branch-scoped state to be finalized in `postVisitDirectory` if the branch is actually traversed.

If returning `CONTINUE`, traversal proceeds with child entries. If returning `SKIP_SUBTREE`, child entries of that directory are not visited, **and `postVisitDirectory` is not called for it**. If returning `SKIP_SIBLINGS`, the subtree is likewise skipped while also requesting to skip remaining sibling entries at the same level.

### 5.1. Do Not Put Mandatory Cleanup Only in `post` If Skipping Is Allowed

If you open a resource in `preVisitDirectory` and then return `SKIP_SUBTREE`, do not wait for `postVisitDirectory` to close that resource, because `post` will not be called for the skipped directory. Either decide to skip before opening the resource, clean up directly before returning, or manage lifetime via a separate structure.

This is a real-world bug often hidden by tests that only return `CONTINUE`.

## 6. Program C — `SKIP_SUBTREE` Does Not Call `post` for the Skipped Branch

The example creates two sibling directories: `blocked` and `visible`. The order in which the provider visits the two directories is arbitrary; the program **counts callbacks** instead of printing sibling order traces, so the output does not depend on which directory appears first.

Save **`SkipSubtreeDemo.java`**:

```java
import java.io.IOException;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;

public final class SkipSubtreeDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("visitor-skip-");
        Path blocked = root.resolve("blocked");
        Path visible = root.resolve("visible");
        Path hiddenFile = blocked.resolve("secret.txt");
        Path visibleFile = visible.resolve("public.txt");
        try {
            Files.createDirectory(blocked);
            Files.createDirectory(visible);
            Files.createFile(hiddenFile);
            Files.createFile(visibleFile);
            int[] count = new int[4];

            Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult preVisitDirectory(
                        Path dir, BasicFileAttributes a) {
                    count[0]++;
                    if (dir.equals(blocked)) {
                        count[3]++;
                        return FileVisitResult.SKIP_SUBTREE;
                    }
                    return FileVisitResult.CONTINUE;
                }

                @Override
                public FileVisitResult visitFile(
                        Path p, BasicFileAttributes a) {
                    count[1]++;
                    return FileVisitResult.CONTINUE;
                }

                @Override
                public FileVisitResult postVisitDirectory(
                        Path p, IOException exc) throws IOException {
                    if (exc != null) throw exc;
                    count[2]++;
                    return FileVisitResult.CONTINUE;
                }
            });

            System.out.println("pre=" + count[0]);
            System.out.println("files=" + count[1]);
            System.out.println("post=" + count[2]);
            System.out.println("skippedDirectories=" + count[3]);
            System.out.println("hiddenFileStillExists=" +
                    Files.isRegularFile(hiddenFile));
        } finally {
            Files.deleteIfExists(hiddenFile);
            Files.deleteIfExists(visibleFile);
            Files.deleteIfExists(blocked);
            Files.deleteIfExists(visible);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 SkipSubtreeDemo.java
java SkipSubtreeDemo
```

**Verified stdout:**

```text
pre=3
files=1
post=2
skippedDirectories=1
hiddenFileStillExists=true
```

### 6.1. Why 3 `pre` Calls Yet Only 2 `post` Calls?

- `pre=3`: `root`, `blocked`, and `visible` were all encountered.
- `preVisitDirectory(blocked)` returned `SKIP_SUBTREE`: `secret.txt` was not visited.
- `visible` was still traversed; `public.txt` produced one `visitFile`.
- `post=2`: post-visit callbacks arrived only for `visible` and `root`. **There was no `postVisitDirectory(blocked)`**.
- `hiddenFileStillExists=true`: skipping traversal does not delete files. `SKIP_SUBTREE` **is not a deletion API**.

Important design point: algorithms managing state via callbacks must handle the case where "`pre` was called without a matching `post`".

## 7. `visitFile`: Every Entry Visited as a File

Signature:

```java
FileVisitResult visitFile(
        Path file, BasicFileAttributes attrs) throws IOException;
```

It is usually called for regular files, yet **not exclusively regular files**. Per the `walkFileTree` contract:

- When an entry's attributes are read and it is **not treated as a directory to enter**, `visitFile` is called.
- Symbolic links are visited as entries without following their target when `FOLLOW_LINKS` is off.
- Upon hitting the **`maxDepth` limit**, a directory at that depth is passed to `visitFile` instead of `preVisitDirectory`.
- Other non-regular entry types may also be visited this way depending on the provider.

Therefore, the method name "`visitFile`" **does not guarantee `attrs.isRegularFile() == true`**.

If an application wants to process regular files only:

```java
@Override
public FileVisitResult visitFile(Path file, BasicFileAttributes attrs)
        throws IOException {
    if (attrs.isRegularFile()) {
        // Process regular file only per business requirements.
    }
    return FileVisitResult.CONTINUE;
}
```

This is an **illustrative fragment** to place inside a visitor class. It checks the actual entry type instead of relying on the callback name.

### 7.1. Do Not Guess Types by Extension

`file.toString().endsWith(".txt")` only checks the name string, not entry type or file content. If you need only regular `.txt` files, combine `attrs.isRegularFile()` with filename/format/charset checks as required. Symlinks, special files, and directories can all have names that look like files.

### 7.2. Caution When Mutating the Filesystem Inside Callbacks

When `visitFile` deletes, moves, or modifies entries in a tree being walked, traversal does not become a consistent snapshot. Mutations may affect unvisited entries or subsequent passes. Establish clear policies, bound scope, and test on temporary files; avoid assuming unvisited entries are immutable.

## 8. `postVisitDirectory`: Finishing a Branch and the `exc` Parameter

Signature:

```java
FileVisitResult postVisitDirectory(
        Path dir, IOException exc) throws IOException;
```

This method is called **after the directory has been traversed** and its child entries processed, or when iterating directory contents **terminates early** in certain cases.

Meaning of `exc`:

- `exc == null`: no I/O error from iterating the directory was delivered to the callback. The directory may have been traversed completely, or iteration may have stopped early due to a result like `SKIP_SIBLINGS`.
- `exc != null`: an I/O error caused entry iteration to terminate prematurely; the caller should handle it explicitly, typically via `throw exc;`.
- `exc` is **not** an aggregated list of every error that occurred on child files. If `visitFileFailed` logged an error and returned `CONTINUE`, those individually handled child errors do not necessarily show up in `postVisitDirectory`.

### 8.1. Correct Post-Visit Callback Pattern with Errors

```java
@Override
public FileVisitResult postVisitDirectory(Path dir, IOException exc)
        throws IOException {
    if (exc != null) {
        throw exc;
    }
    // Example: finalize metrics or delete an authorized empty directory.
    return FileVisitResult.CONTINUE;
}
```

This is an **illustrative fragment**. Do not ignore `exc` and always return `CONTINUE` if business requirements need to detect incomplete traversals.

### 8.2. Using `post` to Delete a Tree in the Right Order

For a directory that needs to be deleted:

```java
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
```

These are **two illustrative callbacks**, not a standalone program. Use only on **trees owned by the application and authorized for deletion**. Directories must be deleted **after** child files/subdirectories; reversing the order triggers `DirectoryNotEmptyException`.

**Never enable `FOLLOW_LINKS` automatically when deleting a tree**, because a symlink's target may lie outside the permitted scope. Also do not treat `walkFileTree` as an atomic deletion transaction: a mid-way failure can leave part of the tree behind.

## 9. `visitFileFailed`: Entry Could Not Be Accessed or Attributes Read

Signature:

```java
FileVisitResult visitFileFailed(Path file, IOException exc)
        throws IOException;
```

This callback is called when the walker **cannot read `BasicFileAttributes`**, or when a directory **cannot be opened for traversal**, along with related access-failure cases described in the Java API.

Very important points:

- If **the walker** fails to access an entry, `visitFileFailed` can be called with the `IOException` cause.
- If **your own code inside `visitFile` throws `IOException`**, the walker **does not promise to route that error to `visitFileFailed`**. Instead, visitor-thrown exceptions generally propagate out of `Files.walkFileTree` and terminate traversal.
- An `IOException` while **iterating a directory's contents after opening it** may be passed as `exc` to `postVisitDirectory`.
- If `visitFileFailed` **returns `CONTINUE`**, traversal can proceed per policy; if it **rethrows `exc`**, traversal stops and the error reaches the caller.

### 9.1. `SimpleFileVisitor` Defaults to Propagating Errors

`SimpleFileVisitor.visitFileFailed` rethrows the I/O error by default. `SimpleFileVisitor.postVisitDirectory` also throws directory-iteration errors when `exc != null`. Consequently, for visitors that only override `visitFile`, filesystem errors are not silently ignored by default.

### 9.2. Testing a Missing Input File

A particularly illuminating case: starting traversal at a **nonexistent** `Path`. On the tested Windows default provider, the walker calls `visitFileFailed` with `NoSuchFileException`. With the default `SimpleFileVisitor`, that exception is rethrown to the caller.

## 10. Program D — Verifying `visitFileFailed` and `SimpleFileVisitor` Defaults

Save **`VisitFailureDemo.java`**:

```java
import java.io.IOException;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;

public final class VisitFailureDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("visitor-failed-");
        Path missing = root.resolve("missing.txt");
        try {
            int[] counts = new int[3];
            Files.walkFileTree(missing, new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult visitFileFailed(
                        Path path, IOException exc) {
                    counts[0]++;
                    System.out.println("failureType=" +
                            exc.getClass().getSimpleName());
                    return FileVisitResult.CONTINUE;
                }

                @Override
                public FileVisitResult preVisitDirectory(
                        Path path, BasicFileAttributes attrs) {
                    counts[1]++;
                    return FileVisitResult.CONTINUE;
                }

                @Override
                public FileVisitResult postVisitDirectory(
                        Path path, IOException exc) {
                    counts[2]++;
                    return FileVisitResult.CONTINUE;
                }
            });

            System.out.println("failedCount=" + counts[0]);
            System.out.println("preCount=" + counts[1]);
            System.out.println("postCount=" + counts[2]);

            try {
                Files.walkFileTree(missing, new SimpleFileVisitor<Path>() {});
                System.out.println("defaultThrows=unexpected");
            } catch (NoSuchFileException ex) {
                System.out.println("defaultThrows=NoSuchFileException");
            }
        } finally {
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 VisitFailureDemo.java
java VisitFailureDemo
```

**Stdout on the tested Windows/JDK environment:**

```text
failureType=NoSuchFileException
failedCount=1
preCount=0
postCount=0
defaultThrows=NoSuchFileException
```

### 10.1. Analysis

- `missing.txt` was never created.
- In the first traversal, the visitor overrides `visitFileFailed` and returns `CONTINUE`, so the caller receives no exception from this callback.
- No directory was opened and entered during the pass, so `preCount=0` and `postCount=0`.
- The second traversal uses `new SimpleFileVisitor<Path>() {}`—keeping the defaults; the missing-file error is thrown.
- `NoSuchFileException` in the example is the subtype observed on the tested filesystem, not a single guaranteed exception name across **every provider**.

**In real code:** if you need to continue when an individual file cannot be read, override `visitFileFailed` and define a clear policy—e.g., log the file, record the error, return `CONTINUE`. Never turn every access-denied error into "no file exists" or ignore it when completeness is required.

## 11. What Happens When a Callback Throws `IOException` Itself?

Inside a visitor, you may throw `IOException` directly due to application logic:

```java
@Override
public FileVisitResult visitFile(Path path, BasicFileAttributes attrs)
        throws IOException {
    throw new IOException("visitor failed");
}
```

This is an **illustrative fragment**. Per the `Files.walkFileTree` contract, when a callback throws an unhandled `IOException`, traversal **terminates** and the error propagates to the caller. **Do not assume `visitFileFailed` will be invoked to catch errors thrown by `visitFile` itself.**

### 11.1. Program E — Callback Exception Stops Traversal

Save **`VisitorExceptionDemo.java`**:

```java
import java.io.IOException;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;

public final class VisitorExceptionDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("visitor-throw-");
        Path file = root.resolve("a.txt");
        int[] callbacks = {0, 0, 0};
        try {
            Files.createFile(file);
            try {
                Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
                    @Override
                    public FileVisitResult preVisitDirectory(
                            Path dir, BasicFileAttributes attrs) {
                        callbacks[0]++;
                        return FileVisitResult.CONTINUE;
                    }

                    @Override
                    public FileVisitResult visitFile(
                            Path p, BasicFileAttributes attrs)
                            throws IOException {
                        callbacks[1]++;
                        throw new IOException("visitor failed");
                    }

                    @Override
                    public FileVisitResult postVisitDirectory(
                            Path dir, IOException exc) {
                        callbacks[2]++;
                        return FileVisitResult.CONTINUE;
                    }
                });
            } catch (IOException ex) {
                System.out.println("propagated=" + ex.getMessage());
            }

            System.out.println("pre=" + callbacks[0]);
            System.out.println("visit=" + callbacks[1]);
            System.out.println("post=" + callbacks[2]);
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 VisitorExceptionDemo.java
java VisitorExceptionDemo
```

**Stdout:**

```text
propagated=visitor failed
pre=1
visit=1
post=0
```

### 11.2. Lesson on Callback Pairing

- `pre=1`: the walker opened directory `root`.
- `visit=1`: it encountered `a.txt`.
- `visitFile` **threw** `IOException("visitor failed")`.
- The error propagated outward and the walker stopped. `postVisitDirectory(root)` was **not called**, so `post=0`.

This is why critical cleanup must **never** reside solely in `postVisitDirectory` without handling the case where an earlier callback throws or traversal terminates.

## 12. The Four `FileVisitResult` Control Values

Every `FileVisitor` callback returns a **non-null** `FileVisitResult` value:

| Value | Semantics | Key Point to Remember |
| --- | --- | --- |
| `CONTINUE` | Continue traversal | When returned from `preVisitDirectory`, descends into child entries |
| `SKIP_SUBTREE` | Skip entries inside the current directory | **Only has special meaning when returned from `preVisitDirectory`**; from other callbacks it acts like `CONTINUE` |
| `SKIP_SIBLINGS` | Skip remaining **sibling** entries at the same level as the current entry | If returned from `preVisitDirectory`, it **also** skips the subtree and does not invoke `postVisitDirectory` for that directory |
| `TERMINATE` | Stop the entire traversal | Does not guarantee post-visit callbacks for already-entered directories |

### 12.1. `SKIP_SUBTREE` Does Not Mean `SKIP_SIBLINGS`

Suppose:

```text
root/
  blocked/
    secret.txt
  visible/
    public.txt
```

When `preVisitDirectory(blocked)` returns `SKIP_SUBTREE`, **only** the `blocked` branch is not descended into. The `visible` branch can still be visited.

If that same callback returns `SKIP_SIBLINGS`, not only is `blocked` skipped, but also any unvisited siblings at the parent level. Since sibling order is not guaranteed, whichever branch "happens to come first" can affect the outcome.

### 12.2. What Does `SKIP_SIBLINGS` from `visitFile` Mean?

It requests skipping remaining **unvisited** sibling files/directories at the same level as the current file. For the already-opened parent directory, the parent's `postVisitDirectory` callback can still be invoked when its iterator finishes early. Do not write logic assuming `SKIP_SIBLINGS` always prevents **every** `postVisitDirectory`.

### 12.3. `TERMINATE` Stops Everything

`TERMINATE` does not just skip one branch or siblings. It terminates the tree walk. This suits finding your target and stopping further traversal; however, if the visitor holds resources, clean them up with guaranteed control flow rather than waiting for post-visit callbacks that may not fire.

### 12.4. Returning `null` Is an Error

The Java API specifies that when a visitor method returns `null`, `Files.walkFileTree` throws `NullPointerException`. Always return a valid `FileVisitResult`; never use `null` to indicate "no decision".

## 13. Program F — `SKIP_SIBLINGS` and `TERMINATE`

The example creates two sibling directories, yet **prints only invocation counts**, without relying on which directory the provider visits first.

Save **`SkipAndTerminateDemo.java`**:

```java
import java.io.IOException;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;

public final class SkipAndTerminateDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("visitor-control-");
        Path a = root.resolve("a");
        Path b = root.resolve("b");
        try {
            Files.createDirectory(a);
            Files.createDirectory(b);
            int[] skip = {0, 0};

            Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult preVisitDirectory(
                        Path dir, BasicFileAttributes attrs) {
                    skip[0]++;
                    return dir.equals(root)
                            ? FileVisitResult.CONTINUE
                            : FileVisitResult.SKIP_SIBLINGS;
                }

                @Override
                public FileVisitResult postVisitDirectory(
                        Path dir, IOException exc) throws IOException {
                    if (exc != null) throw exc;
                    skip[1]++;
                    return FileVisitResult.CONTINUE;
                }
            });
            System.out.println("skipPre=" + skip[0]);
            System.out.println("skipPost=" + skip[1]);

            int[] terminate = {0, 0};
            Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult preVisitDirectory(
                        Path dir, BasicFileAttributes attrs) {
                    terminate[0]++;
                    return FileVisitResult.TERMINATE;
                }

                @Override
                public FileVisitResult postVisitDirectory(
                        Path dir, IOException exc) {
                    terminate[1]++;
                    return FileVisitResult.CONTINUE;
                }
            });
            System.out.println("terminatePre=" + terminate[0]);
            System.out.println("terminatePost=" + terminate[1]);
        } finally {
            Files.deleteIfExists(a);
            Files.deleteIfExists(b);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 SkipAndTerminateDemo.java
java SkipAndTerminateDemo
```

**Exact stdout:**

```text
skipPre=2
skipPost=1
terminatePre=1
terminatePost=0
```

### 13.1. Analyzing `SKIP_SIBLINGS`

- `skipPre=2`: the walker entered `root` and **one** of the two child directories.
- The `preVisitDirectory` callback of the first child directory encountered returned `SKIP_SIBLINGS`.
- Its subtree was skipped, and the remaining sibling directory was not visited either.
- `skipPost=1`: only `postVisitDirectory(root)` was called; no post callback was invoked for the skipped child directory.

You do not need to know whether `a` or `b` was visited first to verify the contract. This is the right way to write tests when sibling order is not guaranteed.

### 13.2. Analyzing `TERMINATE`

- Second walk: the first callback was `preVisitDirectory(root)`.
- Returned `TERMINATE` immediately.
- No post-visit callback for `root`, so `terminatePost=0`.

**Never build a promise of "post always runs when pre ran" into a cleanup algorithm.** This is a tiny counterexample that runs cleanly on any standard filesystem.

## 14. Limiting Depth: A Directory at `maxDepth` Can Trigger `visitFile`

Full overload:

```java
Files.walkFileTree(
        start,
        options,
        maxDepth,
        visitor);
```

Where:

- `start`: starting path; `start` itself has depth **0** in the traversal.
- `options`: `Set<FileVisitOption>`, e.g., `EnumSet.noneOf(FileVisitOption.class)` or `EnumSet.of(FileVisitOption.FOLLOW_LINKS)`.
- `maxDepth`: maximum number of directory levels to descend; must be non-negative.
- `visitor`: object implementing the four callbacks.

**Easily misunderstood semantics:** With `maxDepth=0` and `start` being a directory, the walker processes `start` via `visitFile` instead of calling `preVisitDirectory`. At a level reaching the limit, a directory is visited like a file at the callback level because the walker **does not open it to descend further**.

This means you should not write `visitFile` assuming every `Path` arriving there has `attrs.isRegularFile() == true`.

### 14.1. Program G — `MaxDepthDemo.java`

Save:

```java
import java.io.IOException;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.EnumSet;

public final class MaxDepthDemo {
    private static int[] count(Path root, int depth) throws IOException {
        int[] result = new int[3];
        Files.walkFileTree(
                root,
                EnumSet.noneOf(FileVisitOption.class),
                depth,
                new SimpleFileVisitor<Path>() {
                    @Override
                    public FileVisitResult preVisitDirectory(
                            Path p, BasicFileAttributes attrs) {
                        result[0]++;
                        return FileVisitResult.CONTINUE;
                    }

                    @Override
                    public FileVisitResult visitFile(
                            Path p, BasicFileAttributes attrs) {
                        result[1]++;
                        return FileVisitResult.CONTINUE;
                    }

                    @Override
                    public FileVisitResult postVisitDirectory(
                            Path p, IOException exc) throws IOException {
                        if (exc != null) throw exc;
                        result[2]++;
                        return FileVisitResult.CONTINUE;
                    }
                });
        return result;
    }

    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("visitor-depth-");
        Path child = root.resolve("sub");
        Path file = child.resolve("a.txt");
        try {
            Files.createDirectory(child);
            Files.createFile(file);
            for (int depth = 0; depth <= 2; depth++) {
                int[] n = count(root, depth);
                System.out.println("depth=" + depth +
                        " pre=" + n[0] +
                        " file=" + n[1] +
                        " post=" + n[2]);
            }
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(child);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 MaxDepthDemo.java
java MaxDepthDemo
```

**Exact stdout:**

```text
depth=0 pre=0 file=1 post=0
depth=1 pre=1 file=1 post=1
depth=2 pre=2 file=1 post=2
```

### 14.2. Reading Each Level

| `maxDepth` | How the Walker Handles It | `pre` Count | `visitFile` Count | `post` Count |
| --- | --- | ---: | ---: | ---: |
| 0 | `start` is a directory yet at maximum depth, so it is passed to `visitFile` | 0 | 1 | 0 |
| 1 | `root` is opened; `sub` hits the limit and is passed to `visitFile` | 1 | 1 | 1 |
| 2 | `root` + `sub` are opened; `a.txt` is visited as a regular file | 2 | 1 | 2 |

This result helps avoid the counting bug "number of files = number of `visitFile` calls", because at blocked depths, `visitFile` can receive **directories**. To count **regular files**, check `attrs.isRegularFile()` inside the callback.

### 14.3. When Is Depth Limiting Useful?

- Only needing to display the first few levels of a tree.
- Ensuring an inventory tool does not descend endlessly in a massive tree.
- Avoiding traversal into deep non-target directories.
- Combining a depth limit with a maximum file count and access controls.

Do not treat `maxDepth` as a sole security mechanism. Symlinks, mounts, concurrency, and filesystem permissions still need evaluation per application requirements.

## 15. Symbolic Links, `FOLLOW_LINKS`, and Loop Errors

The simple overload:

```java
Files.walkFileTree(start, visitor);
```

is contractually equivalent to:

```java
Files.walkFileTree(
        start,
        EnumSet.noneOf(FileVisitOption.class),
        Integer.MAX_VALUE,
        visitor);
```

That is, **by default it does not follow symbolic links**, and it can walk the entire tree deeply. Both snippets above are illustrative fragments with `start` and `visitor` already created.

### 15.1. Not Following Links by Default

If a directory contains a symbolic link pointing to another directory, the walker by default **does not enter the target tree** through that link. The symbolic link is an entry processed via the link's own attributes during traversal.

This default is helpful when surveying or deleting a tree belonging to a directory's own scope. It reduces the risk of "following links out of scope", though it is **not a complete security boundary** if another actor can swap entries or directories mid-traversal.

### 15.2. Explicitly Enabling `FOLLOW_LINKS`

```java
Files.walkFileTree(
        start,
        EnumSet.of(FileVisitOption.FOLLOW_LINKS),
        Integer.MAX_VALUE,
        visitor);
```

This is an illustrative fragment requiring imports for `EnumSet` and `FileVisitOption`. Enable this only when business requirements **truly need to enter symbolic link targets** and you have accounted for:

- Targets that may reside outside the intended logical base/root.
- Potential repeated looping through links between directories.
- Target files that may disappear or lack read permissions.
- Entry counts and `maxDepth` potentially being insufficient to protect application resources.
- If callbacks delete/copy/write files, the effects of following links can differ drastically from read-only inventory.

### 15.3. Link Cycles and `FileSystemLoopException`

When `FOLLOW_LINKS` is enabled, `walkFileTree` tracks already-visited directories to detect cycles caused by a link pointing back to an ancestor. Upon detecting a loop, Java can deliver `FileSystemLoopException` to `visitFileFailed`.

If you use the default `SimpleFileVisitor`, this error is thrown. If you want to skip a loop and continue, define an explicit policy in `visitFileFailed`, and never blindly count a loop as a normal file without assessing safety.

### 15.4. Why Don't the Main Examples Create Symlinks?

On Windows, creating symbolic links can depend on privileges, system mode, or machine configuration; other providers also have restrictions. The runnable programs in this lesson prioritize running reliably with temporary files **without requiring special symlink-creation privileges**. Tests for `FOLLOW_LINKS`/loops should be **conditional** test suites on supporting environments, with explicit cleanup and scope bounds.

## 16. Decision Table for Returning `FileVisitResult`

| Goal | Typical Callback | Return Value | Consequence |
| --- | --- | --- | --- |
| Traverse entire tree normally | All successful callbacks | `CONTINUE` | Proceeds depth-first |
| Skip `cache`/`build` directory | `preVisitDirectory` | `SKIP_SUBTREE` | Skips children; no `post` for skipped directory |
| Stop processing remaining sibling entries | `preVisitDirectory` or `visitFile` | `SKIP_SIBLINGS` | Skips unvisited siblings, and skips subtree if returned from `pre` |
| Desired target found | `visitFile` | `TERMINATE` | Stops entire traversal |
| File unreadable yet skippable | `visitFileFailed` | `CONTINUE` | Continues per policy; report error if results incomplete |
| Error must fail the operation | `visitFileFailed` or `postVisitDirectory` | `throw exc` | Stops traversal; caller receives `IOException` |
| Create target directory before copying children | `preVisitDirectory` | `CONTINUE` | Ensures destination directory exists |
| Delete directory after deleting children | `postVisitDirectory` | `CONTINUE` after `Files.delete(dir)` | Directory deleted after entries beneath it |
| Process shallow depths only | `walkFileTree` overload | `maxDepth` | Directory at boundary may enter `visitFile` |

### 16.1. "Do Not Process Further" Has Multiple Meanings

Do not mix up the three options:

- `SKIP_SUBTREE`: skips **children of the directory currently in `pre`**, while continuing siblings.
- `SKIP_SIBLINGS`: skips **remaining entries at the same level**; if returned in `pre`, also skips the current directory's subtree.
- `TERMINATE`: stops the **entire** walk.

A common bug is returning `SKIP_SUBTREE` when finding a target in `visitFile` and expecting the walk to stop. The Java API specifies that `SKIP_SUBTREE` from any callback other than `preVisitDirectory` acts like `CONTINUE`. To stop completely, return `TERMINATE`.

## 17. Callback Pairing Is Not Guaranteed in All Cases

You can memorize the basic trace:

```text
pre(dir)
    entries...
post(dir)
```

yet this is **not** an automatic `try/finally` pair. Situations that break "balanced pairing" include:

1. `preVisitDirectory(dir)` returns `SKIP_SUBTREE` → no `post` for `dir`.
2. `preVisitDirectory(dir)` returns `SKIP_SIBLINGS` → also no `post` for `dir`.
3. A callback returns `TERMINATE` → currently open directories are not guaranteed to receive `post`.
4. A callback throws `IOException`/runtime exception → traversal stops with no guarantee of invoking missing `post` callbacks.
5. A directory cannot be opened → typically calls `visitFileFailed`, with no `pre`/`post` for that directory.
6. A directory at `maxDepth` → calls `visitFile` instead of the `pre`/`post` pair.

### 17.1. Safe Resource Management in Visitors

If you must open a resource inside `preVisitDirectory`, plan how to close it even when:

- `pre` decides to skip,
- a child callback throws an exception,
- `TERMINATE` is returned,
- an iterator error occurs,
- a branch never reaches `post`.

Solutions include outer-scope resource ownership, a `try/finally` wrapping the entire `walkFileTree` call, or structuring visitor state on a stack with boundary cleanup. **Do not rely solely on `postVisitDirectory` as a global `finally`.**

### 17.2. `postVisitDirectory(exc)` Does Not Receive Every Error

If `visitFile` itself throws an exception, the walker terminates immediately; it does not necessarily invoke `postVisitDirectory` for ancestors. If `visitFileFailed` returns `CONTINUE` because a missing file was allowed to be skipped, `postVisitDirectory` does not necessarily receive that error in `exc`. To obtain a comprehensive error summary, track state or collect reports explicitly.

## 18. Practical Tasks: Listing and Statistics

### 18.1. Counting Only Regular Files

You can use `SimpleFileVisitor`:

```java
final long[] regularCount = {0};

Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
    @Override
    public FileVisitResult visitFile(
            Path file, BasicFileAttributes attrs) {
        if (attrs.isRegularFile()) {
            regularCount[0]++;
        }
        return FileVisitResult.CONTINUE;
    }
});
```

This is an **illustrative fragment**, requiring NIO.2 imports and `root` defined. Because the walker descends the whole tree by default without following symlinks, the count reflects that traversal mode. If a file-read error occurs, the default visitor rethrows instead of silently returning a "fully checked" number.

### 18.2. Summing Size from Attributes

In `visitFile`, you can add `attrs.size()` when `attrs.isRegularFile()`. However, that reflects filesystem state observed when the walker read attributes. Files may be concurrently written by another process, so total size is not an atomic snapshot of the whole tree.

Watch for overflow when summing huge sizes into a `long`; use `Math.addExact` to catch overflow if the computation requires strict accuracy.

### 18.3. Finding the First File and Stopping

In `visitFile`, once a matching file is found, you can save its `Path` and return `TERMINATE`. Keep in mind that "first" here means **first in provider traversal order**, not alphabetically smallest filename. If you need the "alphabetically smallest name", you must traverse/sort using a designed rule.

### 18.4. Skipping Irrelevant Directories

For trees containing caches or generated outputs, `preVisitDirectory` can return `SKIP_SUBTREE` based on a well-defined rule, such as checking directory names against an allowlist/blocklist. When correctness or security matters, avoid overly broad name checks like unchecked `contains("temp")`; inspect path components and enforce explicit policies.

## 19. Practical Tasks: Copying or Deleting a Tree

### 19.1. Copying a Tree

A common organization is:

- `preVisitDirectory`: compute `target.resolve(source.relativize(dir))` and ensure the destination directory exists.
- `visitFile`: copy each file to its corresponding destination.
- `postVisitDirectory`: finalize directory attributes/metadata if required.
- `visitFileFailed`: propagate or explicitly collect errors.

This is only an **organizational skeleton**, not a complete copy algorithm. Copying metadata, symbolic links, file permissions, name conflicts, and source/target overlap each need dedicated rules; do not neglect them just because callbacks run in the right order.

### 19.2. Deleting a Tree

One organization is:

- `visitFile`: delete the child entry visited by the visitor.
- `postVisitDirectory`: after all child entries are deleted and `exc == null`, delete the directory.
- `visitFileFailed`: if an entry cannot be visited, propagate the error when full deletion is required.
- By default **do not follow links**, avoiding descending into targets outside the tree.
- Enforce application-controlled bounds/roots; never traverse/delete from an unverified user-supplied path.

**A point to make explicit:** `walkFileTree` is not a deletion transaction. If an error occurs mid-way, some files may already be deleted while others remain. If rollback, backup, or auditing is required, design it at the business layer.

## 20. Differences Between `Files.walkFileTree` and `Files.walk`

Modern Java has two common approaches:

| Feature | `Files.walkFileTree` | `Files.walk` |
| --- | --- | --- |
| Introduced in | Java 7 | Java 8 |
| Mechanism | Visitor callbacks | `Stream<Path>` |
| Pre/post directory callbacks | Has `preVisitDirectory`/`postVisitDirectory` | No direct equivalents |
| Callback-level error handling | Has `visitFileFailed`/`postVisitDirectory(exc)` | Some I/O errors during stream consumption wrap in `UncheckedIOException` |
| Subtree/sibling skip control | `FileVisitResult` | No equivalent control-flow model |
| Use when | Copying/deleting trees, per-level error/navigation policies | Stream-based listing/filter/map |
| Resource closing | Walker manages directory streams during traversal | **Must close `Stream`** with try-with-resources |

Example reading entries via `Stream`:

```java
try (Stream<Path> paths = Files.walk(root)) {
    long count = paths.filter(Files::isRegularFile).count();
    System.out.println(count);
}
```

This is an **illustrative fragment** requiring imports for `java.util.stream.Stream`, `Path`, `Files`, a defined `root`, and `IOException` handling. With `Files.walk`, the stream must be closed to release directory handles. `walkFileTree` fits better if you genuinely need to know "before entering directory" and "after leaving directory" or need precise skipping control.

Do not call `walkFileTree` legacy just because the Stream API exists: **both approaches remain actively supported** and solve different needs.

## 21. Concurrency, Permissions, and Safety During Traversal

Walking a filesystem tree is not reading an immutable snapshot. While the walker runs:

- Another thread/process can create new entries.
- A file seen during listing may vanish by the time attributes are read.
- A directory's permissions may change, making it unreadable, or it may be moved.
- A symbolic link may be added or have its target changed.
- File attributes may change before callbacks process them.

Therefore:

1. **Do not rely on inventory counts as atomic transactional numbers** if the filesystem is modified concurrently.
2. Define which errors fail the job; if files are skipped, explicitly report the missing scope.
3. Do not treat `Files.exists` before callbacks as a way to prevent races.
4. If the visitor deletes or moves files, know that those mutations can affect the remainder of the traversal.
5. Never follow symlinks outside allowed regions when copying or deleting.
6. For untrusted inputs, verify root/base, path traversal, symlinks, permissions, and TOCTOU at the filesystem level. `normalize` and `startsWith` are **lexical** checks only and do not guarantee subsequent operations stay confined.
7. Set file-count, depth, and time limits and error policies when trees can be huge.
8. Avoid logging raw sensitive paths directly to unauthorized viewers.

### 21.1. When to Continue After an Error?

In a **diagnostic scanner**, skipping an unreadable file, incrementing an error counter, and continuing may be acceptable. In a **full-tree deletion** tool, skipping errors can leave parent directories non-empty and cause later deletion steps to fail. In a **backup copier**, skipping files can leave the backup incomplete.

There is no single policy for all applications; the visitor must express the business logic explicitly.

### 21.2. `FileVisitor` Does Not Create a Multithreaded Environment

`Files.walkFileTree` does not define a parallel traversal where callbacks are invoked concurrently across threads. Do not assume callbacks run in parallel, and do not treat single-walk sequential execution as a guarantee that all system resources are thread-safe.

If you dispatch work from callbacks to an executor, you must manage lifecycle, completion ordering, error propagation, and resource control yourself, ensuring `postVisitDirectory` does not proceed before async tasks finish if ordering matters.

## 22. Testing Callbacks: Test What Is Guaranteed, Not What Is Unspecified

A solid test suite for `FileVisitor` should cover:

| Case | Contract Expectation | Verification Example |
| --- | --- | --- |
| One directory with one file | `pre` before `visitFile`, `post` after | `CallbackOrderDemo` |
| Full interface implementation | All 4 callbacks present and invoked appropriately | `InterfaceVisitorDemo` |
| Default `SimpleFileVisitor` | `CONTINUE` normally, rethrows I/O errors | `VisitFailureDemo` |
| `SKIP_SUBTREE` from `pre` | Skips children, no `post` for skipped directory | `SkipSubtreeDemo` |
| `SKIP_SIBLINGS` from `pre` | Skips subtree and unvisited siblings; no `post` for that directory | `SkipAndTerminateDemo` |
| `TERMINATE` from `pre` | Stops walk, no guaranteed `post` | `SkipAndTerminateDemo` |
| Directory at `maxDepth` | May be passed to `visitFile` | `MaxDepthDemo` |
| Unreadable entry | `visitFileFailed` when walker cannot read/open | `VisitFailureDemo` |
| `visitFile` throws `IOException` | Walker stops, error propagates, `post` not guaranteed | `VisitorExceptionDemo` |
| Multiple siblings | Parent–child invariants hold, **sibling order unfixed** | Do not assert alphabetical order |
| Regular symlinks | Not followed by default | Environment-conditional test |
| `FOLLOW_LINKS` with cycle | `visitFileFailed` may receive `FileSystemLoopException` | Environment-conditional test |
| `postVisitDirectory(exc)` with iteration error | Do not ignore `exc` if completeness required | Controlled fault/supporting provider test |

### 22.1. Keeping Stdout Deterministic

The demos print only **filenames inside the temp tree**, booleans, or callback counts—never absolute temp paths (which typically contain random names or usernames). With multiple siblings, demos print counters rather than order. That makes results verifiable across machines.

Exception types like `NoSuchFileException` depend on the provider; the stdout values shown in this lesson were run on **Windows/JDK** and should not be interpreted as a guarantee of the exact subtype across every filesystem.

### 22.2. Tests Must Exercise Both Skip Paths and Error Paths

If you test only a normal tree, you might mistakenly assume:

- `post` is always called;
- `visitFileFailed` handles exceptions thrown by `visitFile`;
- `visitFile` always receives regular files;
- sibling order is alphabetical;
- `SKIP_SUBTREE` works from any callback to stop the whole walk.

Your test suite must deliberately trigger `SKIP_SUBTREE`, `SKIP_SIBLINGS`, `TERMINATE`, `maxDepth`, and missing-path/`IOException` cases to observe these critical distinctions.

## 23. Common Mistakes

### 23.1. Treating "pre → file → post" as an Absolute Complete Sequence

That is the template sequence for a successful branch, not covering skips, exceptions, or depth limits. Read each callback's contract.

### 23.2. Asserting Sibling Order by Name

Sibling entry order is not guaranteed. Assert **callback invariants**, counts, or the set of visited paths; if name order is needed, sort explicitly in your algorithm.

### 23.3. Assuming Every `preVisitDirectory` Has a Matching `postVisitDirectory`

Disproven by `SKIP_SUBTREE`, `SKIP_SIBLINGS`, `TERMINATE`, and exceptions. Plan resource lifecycles differently.

### 23.4. Returning `SKIP_SUBTREE` in `visitFile` Expecting to Skip the Whole Tree

Per `FileVisitResult`, `SKIP_SUBTREE` only has special meaning from `preVisitDirectory`; from other callbacks it acts like `CONTINUE`. To stop everything, use `TERMINATE`.

### 23.5. Returning `SKIP_SIBLINGS` and Forgetting It Affects Other Siblings

It skips remaining entries at the same level, not just the current file or directory. Results can depend on whichever sibling the provider visits first.

### 23.6. Ignoring `IOException exc` in `postVisitDirectory`

A non-null `exc` indicates a directory iteration error. Ignoring it can mask an incomplete traversal. When completeness matters, usually rethrow.

### 23.7. Treating `visitFileFailed` as a Catch-All for Any Error in the Visitor

Errors thrown by your own callback code propagate and can terminate traversal immediately; `visitFileFailed` is not guaranteed to be invoked for them.

### 23.8. Overriding `visitFileFailed`, Always Returning `CONTINUE`, and Reporting "SUCCESS"

Continuing is a policy choice; it does not turn unreadable files into successfully processed ones. Count failures and report status when completeness matters.

### 23.9. Assuming `SimpleFileVisitor` Silently Ignores Errors

By default it **rethrows** errors in `visitFileFailed` and in `postVisitDirectory` when `exc` is non-null. Override only with clear intent.

### 23.10. Using `visitFile` as a Synonym for "Regular File"

Directories at `maxDepth`, symbolic links, and special entries can enter `visitFile`. Check `attrs.isRegularFile()` if that is your criterion.

### 23.11. Using `FOLLOW_LINKS` When Deleting or Copying Without Understanding Link Targets

It can step outside permitted bounds or hit cycles. Default is not to follow; enable only with an explicit contract.

### 23.12. Failing to Bound Work on Huge Trees

A very deep or wide tree can cause massive I/O and time cost. Consider `maxDepth`, quotas, and `TERMINATE` as appropriate.

### 23.13. Hardcoding Developer Machine Paths in Tests

Use `Files.createTempDirectory` and clean up in `finally` so you never alter real project or user files.

### 23.14. Deleting a Directory in `preVisitDirectory`

The directory still contains child entries; deleting immediately triggers `DirectoryNotEmptyException`. For an authorized tree deletion, delete in `postVisitDirectory` after deleting children.

### 23.15. Treating the Walker as a Filesystem Snapshot

Files can change between enumeration and processing. Never treat statistics as atomic on a filesystem with concurrent writers.

### 23.16. Mixing Up `Files.walk` and `walkFileTree` as the Same API

`Files.walk` returns a `Stream<Path>` that must be closed; `walkFileTree` uses visitor callbacks and `FileVisitResult`. Choose according to the operation's goals.

## 24. Code Review Checklist

- [ ] Is the starting root clearly identified, including whether it is a directory or a file?
- [ ] Was `FileVisitor<Path>` or `SimpleFileVisitor<Path>` chosen according to policy?
- [ ] Are all four callbacks and the meaning of `exc` understood?
- [ ] Does the code avoid relying on sibling order without an explicit sorting step?
- [ ] Is it handled that `SKIP_SUBTREE` skips `post` on the skipped directory?
- [ ] Is it understood that `SKIP_SIBLINGS` in `pre` skips both the subtree and remaining siblings?
- [ ] Is `TERMINATE` not assumed to guarantee full unwinding through `post` callbacks?
- [ ] Does no visitor method ever return `null`?
- [ ] Are `IOException` paths handled without ignoring critical errors?
- [ ] If counting only regular files, is `attrs.isRegularFile()` checked?
- [ ] Are `maxDepth` semantics checked when counting files vs. directories?
- [ ] Is there a clear policy for symlinks, `FOLLOW_LINKS`, and loops?
- [ ] Is the walker prevented from deleting/copying outside the permitted root scope?
- [ ] Is there a cleanup plan when a visitor skips, terminates, or throws?
- [ ] When using a `Files.walk` stream, is try-with-resources used to close it?
- [ ] Do tests use temporary directories without touching real user files?
- [ ] Are tests sibling-order-independent and covering error/skip paths?
- [ ] Are Java 7 APIs distinguished from utilities introduced in later releases?

## 25. Practice Exercises

**Exercise 1 — Single-branch order.** Given `root/dir/file.txt`, write out the callback sequence if no errors occur and all callbacks return `CONTINUE`. Why is `postVisitDirectory(root)` last?

**Exercise 2 — All four methods.** Write a class implementing `FileVisitor<Path>` directly to count `pre`, `visit`, `failed`, and `post`. Compare it with extending `SimpleFileVisitor<Path>`.

**Exercise 3 — Skipping a directory.** Given a tree with `blocked/secret.txt` and `visible/public.txt`, write a visitor returning `SKIP_SUBTREE` when `pre` sees `blocked`, then predict the counts for `pre`, `visitFile`, and `post`.

**Exercise 4 — Sibling order.** Why is a test asserting "`a.txt` is always visited before `z.txt`" wrong when using standard `walkFileTree`? Fix the test to verify the set of files and callback relationships.

**Exercise 5 — Early stop.** Write `visitFile` returning `TERMINATE` upon finding a matching file. Why shouldn't you wait for every `pre`-visited directory to receive `post`?

**Exercise 6 — `SKIP_SUBTREE` in the wrong place.** What happens when returning `SKIP_SUBTREE` from `visitFile`? What value should be used to stop the entire walk?

**Exercise 7 — `SKIP_SIBLINGS`.** Create two sibling subdirectories and return `SKIP_SIBLINGS` from `pre` of whichever child directory the walker visits first. Predict the `pre`/`post` counts independent of provider order.

**Exercise 8 — Default errors.** Walk a nonexistent path using default `SimpleFileVisitor`; then override `visitFileFailed` to return `CONTINUE` and compare results.

**Exercise 9 — IOException in callback.** Throw `IOException` from `visitFile`. Does `visitFileFailed` receive that exception automatically? Is `postVisitDirectory` guaranteed to run?

**Exercise 10 — `maxDepth`.** Given `root/sub/a.txt`, run depths 0, 1, 2. Why can `visitFile` receive `root` or the `sub` directory at the limit?

**Exercise 11 — Regular files.** Write a visitor counting `attrs.isRegularFile()` instead of counting every `visitFile` call. Compare with `MaxDepthDemo`.

**Exercise 12 — Following symbolic links.** If your filesystem supports it, create a symlink to another directory. Try the default walk and `FOLLOW_LINKS` within a test scope. Explain why bounds and loop policies are required.

**Exercise 13 — Deleting a tree.** Strictly inside a test-created temp directory, write a visitor deleting files in `visitFile` and directories in `postVisitDirectory`. Explain why directories must not be deleted in `preVisitDirectory`.

**Exercise 14 — Post error.** If `postVisitDirectory(dir, exc)` receives `exc != null`, how should a backup tool requiring zero missed files handle it?

**Exercise 15 — No snapshot guarantee.** Another process continuously creates and deletes files while you walk. Which results can be missing or inconsistent? What should you do if the application needs a consistent inventory?

**Exercise 16 — Resource lifecycle.** A visitor opens a resource in `pre` and then returns `SKIP_SUBTREE`. Why is closing in `post` insufficient? Propose a reliable place for cleanup.

### Short Answer Hints

- **Exercise 1:** `pre root`, `pre dir`, `file`, `post dir`, `post root`.
- **Exercise 2:** Interface requires all four methods; `SimpleFileVisitor` supplies defaults.
- **Exercise 3:** `3 pre`, `1 file`, `2 post` for the sample tree.
- **Exercise 4:** Sibling order is not guaranteed; assert sets and parent/child relationships.
- **Exercise 5:** `TERMINATE` stops the walk; post-visit callbacks are not guaranteed for open directories.
- **Exercise 6:** `SKIP_SUBTREE` from `visitFile` acts like `CONTINUE`; use `TERMINATE` to stop.
- **Exercise 7:** Root `pre`, one child `pre` then `SKIP_SIBLINGS`; only root gets `post`.
- **Exercise 8:** Default rethrows; override can allow skipping the error and continuing.
- **Exercise 9:** Errors thrown by the callback propagate to the caller; they do not route to `visitFileFailed`.
- **Exercise 10:** Directories at `maxDepth` are visited as files without descending further.
- **Exercise 11:** Check regular-file attributes rather than relying on the callback name.
- **Exercise 12:** Default does not follow; `FOLLOW_LINKS` needs loop and escape policies.
- **Exercise 13:** Delete children before parents; enforce clear scope and permissions.
- **Exercise 14:** Rethrow or report failure rather than claiming a complete backup.
- **Exercise 15:** The walker is not a snapshot; use dedicated synchronization or filesystem snapshots.
- **Exercise 16:** A `pre`-skipped directory has no `post`, so clean up explicitly outside/before skipping.

## Current Official Documentation

- [Java SE 17 — `FileVisitor<T>`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileVisitor.html): four callbacks, pre/post ordering, failure handling.
- [Java SE 17 — `SimpleFileVisitor<T>`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/SimpleFileVisitor.html): default `CONTINUE` behavior and rethrowing I/O errors.
- [Java SE 17 — `FileVisitResult`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileVisitResult.html): `CONTINUE`, `SKIP_SUBTREE`, `SKIP_SIBLINGS`, `TERMINATE`, and applicability limits.
- [Java SE 17 — `Files.walkFileTree`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html#walkFileTree(java.nio.file.Path,java.util.Set,int,java.nio.file.FileVisitor)): depth-first, `maxDepth`, `FOLLOW_LINKS`, cycle detection, and errors.
- [Java SE 17 — `BasicFileAttributes`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/BasicFileAttributes.html): basic attributes passed to callbacks.
- [Java SE 17 — `FileVisitOption`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileVisitOption.html): link-traversal option.
- [Java SE 17 — `FileSystemLoopException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystemLoopException.html): exception when detecting a symbolic-link cycle.
- [Java SE 17 — `Files`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): filesystem operations, modern `walkFileTree` and `walk`.

**Conclusion:** `FileVisitor` defines four callbacks, and `SimpleFileVisitor` provides defaults so you only override the callbacks you need. Along a successful branch, the order is **`preVisitDirectory` → process child entries → `postVisitDirectory`**; however, sibling order **is not guaranteed**, and upon skips, termination, or errors, `post` does not necessarily appear. Use `FileVisitResult` accurately, distinguish walker errors from visitor-thrown errors, and understand `maxDepth`/symbolic links to traverse trees safely, within scope, and with reliable results.