# Files.find with Path and BasicFileAttributes in Java

> **Module:** Java 8 — **Files and I/O**. This lesson focuses on NIO.2's `Files.find`: how to search files recursively by **path** and **metadata** efficiently, specify `maxDepth`, handle `Stream<Path>` and I/O exceptions, distinguish symbolic links, and choose properly among `find`, `walk`, `list`, and `walkFileTree`. The APIs presented have existed since Java 8 and **remain used on current Java**.

## 1. Practical Scenario: Finding Files Based on Name and Attributes

Suppose an application needs to find all `.txt` files larger than a certain number of bytes in a directory tree:

~~~text
project/
├── root.txt               (4 bytes)
├── docs/
│   ├── alpha.txt          (5 bytes)
│   ├── beta.log           (9 bytes)
│   └── sub/
│       └── deep.txt       (7 bytes)
└── images/
    └── icon.bin           (4 bytes)
~~~

There are two distinct kinds of conditions:

1. **Conditions on `Path`:** filename, extension, parent, relative path, or directory structure.
2. **Conditions on `BasicFileAttributes`:** file type (regular file, directory, symlink), size in bytes, modification time, and other basic metadata.

`Files.find` combines both in a `BiPredicate<Path, BasicFileAttributes>`:

~~~java
Path root = Paths.get("project");

try (Stream<Path> matches = Files.find(root, 3,
        (path, attrs) ->
                attrs.isRegularFile()
                && path.getFileName().toString().endsWith(".txt")
                && attrs.size() >= 5)) {
    matches.forEach(System.out::println);
}
~~~

This is an **illustrative snippet**: it assumes the `project` directory exists and requires importing `Path`, `Paths`, `Files`, `Stream`. Without an actual directory on disk, the snippet throws an I/O error; the runnable program at the end of the lesson creates and cleans up its own sample tree.

With the tree above and `maxDepth=3`, `docs/alpha.txt` and `docs/sub/deep.txt` meet the condition. `root.txt` is excluded because it is only 4 bytes; `beta.log` is excluded because it lacks the `.txt` suffix.

### 1.1. Why Not Just Use Files.list?

`Files.list(dir)` lists **one level** of direct directory entries. To search deeper inside subdirectories, you need to descend using `Files.find`, `Files.walk`, or `walkFileTree`.

### 1.2. Why Not Call Files.size for Each Path?

Another approach is walking all paths and calling `Files.isRegularFile` and `Files.size`:

~~~java
// Equivalent in goal, not necessarily optimal:
try (Stream<Path> paths = Files.walk(root, 3)) {
    // Filter Path then call additional metadata-reading methods.
}
~~~

`Files.walk` already needs to read `BasicFileAttributes` while walking entries. `Files.find` passes those attributes directly into the matcher, so it **can avoid redundant attribute reads**, as the Javadoc notes. However, "may be more efficient" **does not mean faster in every workload**; measure in the actual system.

## 2. Exact Signature of Files.find

Java 8 introduced the method:

~~~java
public static Stream<Path> find(
        Path start,
        int maxDepth,
        BiPredicate<Path, BasicFileAttributes> matcher,
        FileVisitOption... options)
        throws IOException
~~~

Common package and imports:

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.FileVisitOption;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.function.BiPredicate;
import java.util.stream.Stream;
~~~

Explanation of each parameter:

| Parameter | Type | Role |
| --- | --- | --- |
| `start` | `Path` | Starting file or directory for the search; `start` itself is also visited |
| `maxDepth` | `int` | **Maximum** depth from `start`; 0 means inspect only `start` |
| `matcher` | `BiPredicate<Path,BasicFileAttributes>` | Receives each `path` and `attrs`, returning `true` to include that `path` in the stream |
| `options` | `FileVisitOption...` | Tree traversal options; usually omitted or `FOLLOW_LINKS` |
| Return value | `Stream<Path>` | Stream of matched paths, **lazily traversed**, must be closed |

**There is only the `find(start,maxDepth,matcher,options...)` overload**, with no standard `Files.find(start,matcher)` overload. If you want to traverse all depths, you can pass `Integer.MAX_VALUE` while keeping resource risks in mind.

### 2.1. A Simple Matcher

~~~java
BiPredicate<Path, BasicFileAttributes> onlyRegularFiles =
        (path, attrs) -> attrs.isRegularFile();

try (Stream<Path> found = Files.find(
        Paths.get("project"), 2, onlyRegularFiles)) {
    found.forEach(System.out::println);
}
~~~

This is an **illustrative snippet** requiring an actual directory. `BiPredicate` takes two parameters, unlike `Stream.filter`'s `Predicate<Path>`. Even when `path` is unused in the predicate, the parameter names indicate the data pair passed in.

### 2.2. Returning true Does Not Stop Searching

`matcher` only decides **whether the current entry is emitted into the stream**. Returning `false` for a directory **does not automatically prune its child branch**.

~~~java
try (Stream<Path> found = Files.find(root, 10,
        (path, attrs) -> attrs.isRegularFile())) {
    // Directories are not emitted because matcher returns false,
    // but reachable directories can still be opened,
    // and child files can still be evaluated.
}
~~~

This differs from `walkFileTree`, where `preVisitDirectory` can return `SKIP_SUBTREE` to actively skip entering a branch.

### 2.3. Path and Attributes Belong to the Same Entry

For each file/directory inspected by traversal, the matcher receives:

- A `Path` constructed by walking from `start` to that entry.
- `BasicFileAttributes` fetched by traversal to describe that entry according to the follow-links semantics.

A matcher can combine checks:

~~~java
(path, attrs) -> attrs.isRegularFile()
        && attrs.size() > 1024
        && path.getFileName().toString().endsWith(".csv")
~~~

There is no need to call `Files.readAttributes(path, BasicFileAttributes.class)` again inside the matcher just to get the same metadata group—doing so can cause an extra I/O query and introduce a time gap between two observations.

## 3. maxDepth: Levels 0, 1, 2, and Deeper

`maxDepth` does **not** count files; it counts directory-level distance from `start`.

~~~text
project/                     depth 0
├── root.txt                 depth 1
├── docs/                    depth 1
│   ├── alpha.txt            depth 2
│   ├── beta.log             depth 2
│   └── sub/                 depth 2
│       └── deep.txt         depth 3
└── images/                  depth 1
    └── icon.bin             depth 2
~~~

Examples:

| `maxDepth` | Which entries are checked? | `.txt` files typically seen |
| --- | --- | --- |
| 0 | Only `project/` (`start`) | None, since `start` is a directory |
| 1 | `start` and direct child entries | `root.txt` |
| 2 | Adds level-2 entries | `root.txt`, `docs/alpha.txt` |
| 3 | Adds level-3 entries | `root.txt`, `docs/alpha.txt`, `docs/sub/deep.txt` |

If `start` points to **a regular file**, traversal still checks that file at depth 0. Hence `Files.find(file,0,(p,a)->a.isRegularFile())` can return a stream containing one `Path`.

### 3.1. Negative Values

~~~java
// COUNTEREXAMPLE:
Files.find(root, -1, (path, attrs) -> true);
~~~

`maxDepth < 0` is an invalid argument and causes `IllegalArgumentException`. Do not use negative numbers to mean "unlimited". If you truly need full traversal, use `Integer.MAX_VALUE` or an intentional bound matching your needs.

### 3.2. Do Not Infer Depth from Separator Counts

`Path` handles separators according to the filesystem provider; do not count `'/'` characters in a path string. To inspect a relative path:

~~~java
Path relative = root.relativize(path);
int nameCount = relative.getNameCount();
~~~

This is an illustrative snippet with compatible `root` and `path`. Note that name-component counts for `start` itself or empty paths can vary in representation across providers; **`maxDepth` of `Files.find` is the primary contract**, and you do not need to recompute it inside the matcher.

### 3.3. Depth Limits Are Also Resource Limits

Traversing with `Integer.MAX_VALUE` can descend deeply through millions of entries, large mounts, or symbolic links (if followed). Set an appropriate limit when:

- Inspecting only an input folder.
- Searching only within a project structure of known depth.
- Not fully trusting the user-selected directory tree.
- Avoiding scanning an entire drive when a relative path is wrong.

However, `maxDepth` **does not limit the number of entries within each level**. A depth-1 directory containing one million files can still make traversal I/O-heavy.

## 4. BasicFileAttributes: Using Metadata in the Right Place

`BasicFileAttributes` in `java.nio.file.attribute` provides basic attributes common across many filesystems. Notable methods:

| Method | Type | Meaning / what to know |
| --- | --- | --- |
| `isRegularFile()` | `boolean` | Regular file; often used to exclude directories |
| `isDirectory()` | `boolean` | Entry is a directory |
| `isSymbolicLink()` | `boolean` | Entry is observed as a symbolic link under the traversal mode |
| `isOther()` | `boolean` | Not regular/directory/symlink |
| `size()` | `long` | Size in **bytes**, not character count |
| `lastModifiedTime()` | `FileTime` | Last modification timestamp; precision depends on filesystem |
| `lastAccessTime()` | `FileTime` | Last access timestamp, may not be supported/accurate as expected |
| `creationTime()` | `FileTime` | Creation timestamp, may be a default if filesystem does not store it |
| `fileKey()` | `Object` | Provider-specific file identifier key, **may be null** |

### 4.1. isRegularFile Before Reading size

~~~java
(path, attrs) ->
        attrs.isRegularFile()
        && attrs.size() >= 5_000_000L
~~~

This is an **illustrative lambda**. The number `5_000_000L` is **5 million bytes**, not 5 MiB. If you want 5 MiB, use `5L * 1024 * 1024`.

`attrs.size()` for directories or special file types has filesystem-dependent semantics. Therefore, checking `attrs.isRegularFile()` first with `&&` is usually sensible when business logic seeks **regular files**.

### 4.2. Bytes Differ from Character Count

A UTF-8 file containing 1,000 Vietnamese characters does not necessarily have `size=1,000`. `size()` returns byte-level metadata without opening the file to count characters. If the problem requires line count, character count, or content analysis, read the file **after selecting the path** using proper streaming and charset handling.

### 4.3. lastModifiedTime

Example selecting only files modified after a cutoff:

~~~java
Instant cutoff = Instant.parse("2024-01-01T00:00:00Z");

BiPredicate<Path, BasicFileAttributes> recentRegular =
        (path, attrs) -> attrs.isRegularFile()
                && attrs.lastModifiedTime().toInstant().isAfter(cutoff);
~~~

This is an **illustrative snippet**, requiring `import java.time.Instant` and placed in a method/class. `FileTime` is not a local date/time carrying a user timezone; comparing via `Instant` avoids assigning arbitrary timezone meaning.

**Limitation:** filesystems may store timestamps only at a certain resolution, or return a default when a timestamp type is unsupported. Do not turn filesystem metadata into absolute forensic time evidence.

### 4.4. creationTime and lastAccessTime May Not Behave as Expected

- Some filesystems do not accurately store creation time and return defaults.
- Access time may be configured not to update frequently to reduce I/O.
- Copying/moving files can alter metadata depending on provider and options.

When business logic needs "upload time" or "last viewed", the authoritative source is usually an application/database record rather than `attrs.creationTime()` or `attrs.lastAccessTime()`.

### 4.5. fileKey Can Be null and Is Not a Business ID

`fileKey()` can be used by file-tree traversal in certain cycle-detection mechanisms, but its type is a provider-specific `Object`. Do not serialize `fileKey().toString()` as a database primary key, and do not rely on it being stable across restarts, copies, or all OSes.

~~~java
Object key = attrs.fileKey();
if (key != null) {
    // Use only per specific filesystem contract if needed.
}
~~~

### 4.6. Attributes Are an Observation, Not a File Lock

`BasicFileAttributes` was captured at a point in time while walking the file. **There is no transaction holding the file unchanged between when the matcher inspects metadata and when the caller opens the file later.** The file can be renamed, deleted, or resized; this is the TOCTOU (*time of check to time of use*) problem.

If correctness or security requires the file not to change between check and use, design around file handles, resource ownership, atomic moves, locking, or provider-specific mechanisms; `Files.find` does not freeze the directory tree.

## 5. BiPredicate<Path,BasicFileAttributes>: Combining Conditions

### 5.1. Only Files with Extension `.txt`

~~~java
BiPredicate<Path, BasicFileAttributes> txt =
        (path, attrs) ->
                attrs.isRegularFile()
                && path.getFileName() != null
                && path.getFileName().toString().endsWith(".txt");
~~~

This is an **illustrative snippet**, using `attrs` to check file type and `Path` to get the name. `getFileName()` may need null handling when working with special root paths; adding a suitable check makes the predicate more resilient.

### 5.2. Case-Insensitive Filenames per Application Policy

~~~java
BiPredicate<Path, BasicFileAttributes> txtIgnoreCase =
        (path, attrs) ->
                attrs.isRegularFile()
                && path.getFileName() != null
                && path.getFileName().toString()
                        .toLowerCase(Locale.ROOT).endsWith(".txt");
~~~

This is an **illustrative snippet** requiring `import java.util.Locale`. Do not rely on the machine locale to case-fold filenames. However, **actual filesystem case-sensitivity semantics** differ across environments; lowercasing is strictly an application filtering policy and does not prove two filenames have the same identity.

### 5.3. By Name and Size

~~~java
BiPredicate<Path, BasicFileAttributes> largeLog =
        (path, attrs) -> attrs.isRegularFile()
                && attrs.size() > 10L * 1024 * 1024
                && path.getFileName() != null
                && path.getFileName().toString().endsWith(".log");
~~~

`10L * 1024 * 1024` represents 10 MiB in bytes. `>` differs from `>=`; pick according to real requirements. The code does not read log contents.

### 5.4. By Relative Directory

~~~java
BiPredicate<Path, BasicFileAttributes> insideReports =
        (path, attrs) -> attrs.isRegularFile()
                && root.relativize(path).startsWith("reports");
~~~

This is an **illustrative snippet** where `root` is a defined starting `Path`; the `Path` objects must share a compatible filesystem provider and absolute/relative form. `startsWith("reports")` compares **name components**, not a substring on a path string.

However, this predicate **does not prune** other directories: it may still traverse branches not starting with `reports` and then exclude their files from the result. To genuinely avoid entering other branches, start directly from `root.resolve("reports")` when permitted, or use `walkFileTree` with `SKIP_SUBTREE`.

### 5.5. By Suffix and File Age

~~~java
Instant nowCutoff = Instant.parse("2025-01-01T00:00:00Z");

BiPredicate<Path, BasicFileAttributes> archiveCandidate =
        (path, attrs) -> attrs.isRegularFile()
                && attrs.size() > 0L
                && attrs.lastModifiedTime().toInstant()
                        .isBefore(nowCutoff)
                && path.getFileName().toString().endsWith(".log");
~~~

This is an **illustrative snippet**, not a file-deletion program. If after finding matches you plan to delete or move them, you need a policy to **revalidate** and handle races. Do not delete files that may still be open for writing based solely on one metadata check.

### 5.6. Matchers Should Be Short, Pure, and Side-Effect-Free

Avoid:

~~~java
(path, attrs) -> {
    Files.delete(path); // COUNTEREXAMPLE: do not delete files inside a predicate.
    return true;
}
~~~

The snippet above is a **non-standalone counterexample** because `Files.delete` throws checked `IOException` which `BiPredicate.test` does not declare; nor should traversal be turned into tree modification directly inside the matcher.

**Design rationale:** the predicate's job is to **decide whether a file appears in the stream**, not to execute complex side effects. Mutating during traversal changes the tree being walked, increases TOCTOU risks, and makes error handling hard to reason about. If file operations are needed, collect the list with clear bounds, then process and revalidate in a separate workflow.

## 6. Lazy Traversal and Stream Closing Obligation

`Files.find` returns a **lazily populated** `Stream<Path>`: the file tree is walked as you consume the stream, rather than building the entire path list upfront when calling `Files.find`.

~~~java
try (Stream<Path> found = Files.find(
        root, 3, (path, attrs) -> attrs.isRegularFile())) {
    long count = found.count();
    System.out.println(count);
}
~~~

This is an illustrative Java 8 snippet. Because traversal may hold **one or more open directories**, the stream **must be closed**, even if a terminal operation throws an exception.

### 6.1. try-with-resources Is the Default Pattern

~~~java
try (Stream<Path> paths = Files.find(root, 5, matcher)) {
    paths.forEach(this::processPath);
}
~~~

This is an illustrative snippet inside a method with `root`, `matcher`, and `processPath`; not standalone source. When exiting `try`, `close()` is called on both normal return and exception.

**Do not return a `Stream<Path>` from inside try-with-resources** if the caller still needs to consume it: the stream is already closed when the method returns. If an API wants to return a lazy stream to a caller, it must **transfer closing responsibility** transparently; in many applications it is simpler to return a bounded `List<Path>` or accept a processing callback inside the method.

### 6.2. Short-Circuiting Does Not Auto-Close the Stream

~~~java
try (Stream<Path> found = Files.find(root, 10,
        (path, attrs) -> attrs.isRegularFile())) {
    Optional<Path> one = found.findFirst();
    // Even when taking only one, still close the stream via try-with-resources.
}
~~~

This is an illustrative snippet requiring `java.util.Optional`. Terminal operations `findFirst()`, `anyMatch()`, and `limit(n)` do not replace calling `close`. They may stop part of the traversal early, but resources still need to be released.

### 6.3. Do Not Assume Filename Order

File traversal follows a depth-first walk, yet **order among siblings is not guaranteed to suit a consistent business listing**. Across OSes/filesystems, order may vary. For deterministic output, convert to relative form and sort.

~~~java
try (Stream<Path> found = Files.find(root, 3, matcher)) {
    List<Path> sorted = found.sorted().collect(Collectors.toList());
}
~~~

This is an illustrative snippet requiring `import Collectors`. `sorted()` can force materializing many entries; for huge directories, consider memory cost. Also do not rely on `findFirst()` to pick the "alphabetically first" file unless you have established the exact order business logic requires and its cost is acceptable.

### 6.4. Single-Use Streams

A `Stream` is not designed to run multiple terminal operations on the same instance:

~~~java
// COUNTEREXAMPLE:
Stream<Path> stream = Files.find(root, 5, matcher);
long count = stream.count();
// stream.forEach(...); // Cannot reuse a consumed stream.
~~~

If you want to use the results multiple times, collect inside try-with-resources and use the `List<Path>` afterward; keep in mind paths can go stale while waiting to be processed.

### 6.5. Do Not Assume `parallel()` Speeds Up Traversal

~~~java
try (Stream<Path> found = Files.find(root, 8, matcher)) {
    found.parallel().forEach(path -> processPath(path));
}
~~~

This is an **illustrative snippet** requiring `processPath`. Traversal depends on directory I/O and the file tree, unlike an in-memory array that splits evenly. `parallel()` is not guaranteed to be better, and the action must be thread-safe. If tasks need bounded concurrency, separate path discovery from processing on a dedicated executor with backpressure.

## 7. `IOException` on Open and `UncheckedIOException` During Traversal

`Files.find` declares `throws IOException` for errors occurring **when opening/checking `start`**. Because traversal is lazy, directory-access errors occurring **after the method returns the stream** are wrapped in `UncheckedIOException` and thrown during consumption.

### 7.1. Two-Path Handling Pattern

~~~java
try (Stream<Path> found = Files.find(
        root, 5, (path, attrs) -> attrs.isRegularFile())) {
    found.forEach(System.out::println);
} catch (UncheckedIOException ex) {
    // I/O error occurred during lazy traversal.
    IOException cause = ex.getCause();
    System.err.println("Traversal failed: " + cause.getMessage());
} catch (IOException ex) {
    // I/O error when starting search or closing stream.
    System.err.println("Cannot start search: " + ex.getMessage());
}
~~~

This is an **illustrative snippet**. Where an exception surfaces also depends on acquisition/consumption/close order; separating checked and unchecked catches helps avoid missing lazy errors.

### 7.2. Do Not Catch `IOException` and Assume All Traversal Errors Are Covered

~~~java
// COUNTEREXAMPLE: catching only checked IOException misses lazy errors.
try (Stream<Path> found = Files.find(root, 100, matcher)) {
    found.forEach(System.out::println);
} catch (IOException ex) {
    log(ex);
}
~~~

`log` is an illustrative method. An `UncheckedIOException` in a terminal operation bypasses this catch. The application needs an appropriate handling, reporting, or failure policy.

### 7.3. An Unreadable Directory Can Stop the Stream

Do not treat `Files.find` as a crawler that "skips every failing entry and keeps going". Depending on when an `IOException` occurs, the stream operation may throw `UncheckedIOException` and halt traversal. If you need **per-path/per-branch error handling and continuation**, `Files.walkFileTree` with `SimpleFileVisitor.visitFileFailed` and `postVisitDirectory` usually provides better control.

### 7.4. A File Disappearing Mid-Traversal

If a file is deleted/renamed between when a directory yields the entry and when `attrs` is fetched, traversal can encounter an I/O error. Do not conclude "the tree has the file" from a matcher result and assume the next open will succeed. With concurrently changing data, every operation must tolerate the file no longer existing.

### 7.5. Negative `maxDepth` and Null `matcher`

- `maxDepth < 0` is invalid input (`IllegalArgumentException`).
- Invalid `start`, `matcher`, or `options` can throw corresponding runtime exceptions.
- Do not turn programmer-error exceptions into an empty list if the app needs to detect misconfiguration.

Validate public API inputs before starting a large traversal.

## 8. Symbolic Links and `FOLLOW_LINKS`

By default, `Files.find` and `Files.walk` **do not automatically follow symbolic links**. This is a safer default for ordinary traversal.

### 8.1. Not Following Links

~~~java
try (Stream<Path> found = Files.find(root, 8,
        (path, attrs) -> attrs.isRegularFile())) {
    // By default, symlinks are not traversed to their targets.
}
~~~

When not following, a symbolic link's `BasicFileAttributes` generally identifies it as a symlink rather than the target's regular file. Therefore, the predicate `attrs.isRegularFile()` **does not match symlinks pointing to regular files by default**.

### 8.2. Intentionally Following Links

~~~java
try (Stream<Path> found = Files.find(root, 8,
        (path, attrs) -> attrs.isRegularFile(),
        FileVisitOption.FOLLOW_LINKS)) {
    // Can also find contents reachable through symlink targets.
}
~~~

When `FOLLOW_LINKS` is present, traversal follows symlinks to targets per contract. **Risk:** a link can lead to a directory outside the originally intended scope, causing duplicate data, huge trees, or loops.

### 8.3. Cycle Detection

When following links, Java attempts to detect a directory pointing back to an ancestor using file keys or same-file comparisons; when a cycle occurs, the error is represented by `FileSystemLoopException`. In `Files.find` lazy traversal, the error may surface externally as an `UncheckedIOException` whose `getCause()` is `FileSystemLoopException`.

Do not swallow cycle errors and retry indefinitely. You need an explicit path-traversal policy.

### 8.4. `LinkOption.NOFOLLOW_LINKS` Is Not a `FileVisitOption`

This is a very common compile-time mistake:

~~~java
// WRONG TYPE: find accepts FileVisitOption, not LinkOption.
// Files.find(root, 5, matcher, LinkOption.NOFOLLOW_LINKS);
~~~

`LinkOption.NOFOLLOW_LINKS` is used in APIs like `Files.readAttributes`. `Files.find` uses `FileVisitOption`; **omitting `FOLLOW_LINKS`** is the default way not to follow.

### 8.5. Do Not Assume Following Links Is Safe with Untrusted Paths

If a user can create/modify symbolic links, a checked path can have its target changed between check and open. In high-security systems, consider provider support, permissions, restricted roots, atomic file handles, or specialized APIs. `Files.find` does not provide a sandbox preventing directory traversal attacks.

## 9. How Does `Files.find` Differ from `Files.walk`, `Files.list`, and `walkFileTree`?

| Tool | Depth | Attributes in callback? | Return form | When to choose |
| --- | --- | --- | --- | --- |
| `Files.list(dir)` | One direct child level | Does not pass `BasicFileAttributes` | `Stream<Path>` | Quickly listing immediate entries |
| `Files.walk(root, depth)` | Recursive up to `depth` | Stream does not emit `attrs`; must re-read if filtering on metadata | `Stream<Path>` | General path processing/pipelines |
| `Files.find(root,depth,matcher)` | Recursive up to `depth` | **Yes**, in `BiPredicate` | `Stream<Path>` of matches only | Searching by type, size, time, name |
| `Files.walkFileTree(root,visitor)` | Recursive, has `maxDepth`/`options` overload | **Yes**, in `visitFile`/`preVisitDirectory` | Visitor control | Pruning, per-entry error handling, recursive delete/copy |
| `Files.newDirectoryStream(dir)` | One level | No preloaded `BasicFileAttributes` | `DirectoryStream<Path>` | Directory listing with explicit resource management, provider efficiency |

### 9.1. Use `find` When Conditions Depend on Metadata

Example filtering files larger than 1 MiB using `attrs`:

~~~java
try (Stream<Path> found = Files.find(root, 10,
        (path, attrs) -> attrs.isRegularFile()
                && attrs.size() >= 1024L * 1024)) {
    long count = found.count();
}
~~~

This is an illustrative snippet. `find` receives `attrs` in the matcher, which can reduce metadata I/O compared to `walk(...).filter(p -> Files.size(p)...)` when logic needs the same information.

### 9.2. Use `walk` If You Only Need to Walk Paths or Apply Stream Transforms

~~~java
try (Stream<Path> paths = Files.walk(root, 3)) {
    paths.forEach(System.out::println);
}
~~~

`walk` emits paths as it traverses without a matcher. Note that if you want files only, you must still filter; filtering with `Files.isRegularFile` may trigger extra attribute checks.

### 9.3. Use `list` If Recursion Is Not Needed

~~~java
try (Stream<Path> children = Files.list(root)) {
    children.forEach(System.out::println);
}
~~~

`list` emits only direct entries of `root`, without descending into subdirectories. It also returns a resource-backed stream and must be closed.

### 9.4. Use `walkFileTree` When Pruning Is Needed

Example skipping directories named `.git`:

~~~java
Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
    @Override
    public FileVisitResult preVisitDirectory(Path dir,
            BasicFileAttributes attrs) throws IOException {
        if (dir.getFileName() != null
                && dir.getFileName().toString().equals(".git")) {
            return FileVisitResult.SKIP_SUBTREE;
        }
        return FileVisitResult.CONTINUE;
    }

    @Override
    public FileVisitResult visitFile(Path file,
            BasicFileAttributes attrs) throws IOException {
        // Process file per business logic.
        return FileVisitResult.CONTINUE;
    }
});
~~~

This is an **illustrative snippet inside a method with `root`**, requiring imports `SimpleFileVisitor`, `FileVisitResult`, `IOException`. `SKIP_SUBTREE` avoids descending into unneeded branches, unlike `Files.find`'s matcher returning `false`.

### 9.5. Use `walkFileTree` for Selective Error Handling

~~~java
@Override
public FileVisitResult visitFileFailed(Path file, IOException ex) {
    // Log file error, decide to continue anyway.
    return FileVisitResult.CONTINUE;
}
~~~

This is a **method snippet to place inside a `FileVisitor`**. It is useful in large scan utilities that report unreadable entries without halting the entire job, if security/business policy allows.

### 9.6. Newer API Does Not Automatically Mean Better

`Files.find` has existed since Java 8 and remains useful. `walkFileTree` was introduced earlier and remains well suited when pruning or error callbacks are needed. `Files.list` remains the right choice for a single level. Choose based on **traversal type and required level of control**, not API age.

## 10. Performance and Resources When Searching Files

### 10.1. Avoid Reading `attrs` Twice Unnecessarily

~~~java
// find already provides attrs:
try (Stream<Path> found = Files.find(root, 6,
        (path, attrs) -> attrs.isRegularFile()
                && attrs.size() >= 1000)) {
    // ...
}
~~~

`BasicFileAttributes` is already supplied; there is no need to immediately call `Files.size(path)` just to repeat the same check. However, if the application needs the latest state at processing time, it may have to **re-read** and handle TOCTOU; in that case the extra I/O is a correctness requirement, not redundant.

### 10.2. Use `maxDepth` Intentionally

`Files.find(root, Integer.MAX_VALUE, ...)` is appropriate when you truly need to scan the whole tree, but on user-supplied roots it can be very time-consuming or access unintended filesystem areas. Bound depth and root directory per business requirements.

### 10.3. Filtering Results Is Not Filtering Which Subtrees Are Visited

The predicate only filters stream emissions; it does not avoid the cost of entering directories. A matcher:

~~~java
(path, attrs) ->
        attrs.isRegularFile()
        && path.toString().contains("reports")
~~~

does not cause traversal to skip a `tmp` directory. When pruning is needed, use `walkFileTree` or start the search from a narrower subdirectory.

### 10.4. The Filesystem Is I/O, Not an In-Memory Array

Even with a lazy stream, traversal must open directories and read metadata. On network disks, mounts, containers, or millions of files, the cost can be substantial. Do not invoke `Files.find` directly on a UI/event-loop thread if waiting on I/O can cause severe latency. Consider worker pools and cancellation/timeouts per application architecture.

### 10.5. `sorted()` and `collect()` Have Memory Costs

~~~java
try (Stream<Path> found = Files.find(root, 10, matcher)) {
    List<Path> paths = found.sorted()
            .collect(Collectors.toList());
}
~~~

If there are 10 million matches, `collect` holds a huge list. Design streaming output, business-layer pagination, or result caps—while keeping in mind that limiting a stream does not turn `Files.find` into an indexed search engine.

### 10.6. Do Not Necessarily Parallelize Traversal

`parallel()` can run complex processing across multiple workers, yet filesystem traversal itself has I/O characteristics and is not guaranteed to scale well. Explicitly regulate concurrency limits to avoid opening too many files simultaneously.

### 10.7. Do Not Claim `find` Is Faster Than `walk` from a Single Measurement

The Javadoc states `find` **may be more efficient** by avoiding redundant `BasicFileAttributes` reads. Real performance is affected by OS caching, filesystem provider, device I/O, file count, predicate cost, and match ratio. Benchmark with a realistic directory fixture before optimizing.

## 11. Designing Service APIs Returning Results from `Files.find`

### 11.1. Return `List<Path>` If Match Count Is Bounded

~~~java
public static List<Path> findText(Path root, int depth)
        throws IOException {
    try (Stream<Path> paths = Files.find(root, depth,
            (path, attrs) -> attrs.isRegularFile()
                    && path.getFileName().toString().endsWith(".txt"))) {
        return paths.collect(Collectors.toList());
    }
}
~~~

This is an **illustrative method** requiring appropriate class imports. Inside the method, the stream is closed before returning the list. The caller does not have to release directory handles, though if results are huge the list can use significant memory and paths can become stale afterward.

### 11.2. If Streaming Across an API, Define Ownership

A method returning `Stream<Path>` from `Files.find` places **stream-closing responsibility** on the caller. Document this in the service Javadoc, or provide a helper taking a callback/function so it closes internally. Do not let resource-backed streams live across requests hoping GC cleans them up in time.

### 11.3. Do Not Treat a `Path` as an Open File

`Path` only describes a location under a filesystem provider, not a `FileChannel` or pinned handle. When you call `Files.readAllBytes(path)` after searching, data may already have changed and can throw an error. If the system handles untrusted data, recheck and design safe boundaries.

### 11.4. Be Even More Careful with APIs That Delete or Archive Files

A predicate based on `lastModifiedTime` and size can select candidates. Before deleting, however, the application must verify:

- No other process is still writing the file.
- Policies cover symlinks, permissions, and root boundaries.
- Revalidation or atomic rename-to-quarantine is applied where appropriate.
- Logging/auditing and recovery exist when deletion fails.
- User-controlled paths cannot escape the allowed area.

`Files.find` does not provide transactions and does not replace that workflow.

## 12. Complete Java 8 Example: Building a Tree, Searching by Depth and Attributes

This example avoids depending on pre-existing machine paths by:

1. Creating **a temporary directory** and subdirectories.
2. Writing five files with **fixed byte contents**.
3. Searching by `maxDepth`, `.txt` suffix, `attrs.size()`, and file type.
4. Converting paths to relative paths and **sorting** so stdout is deterministic across filesystems.
5. Using `try-with-resources` in the `search` helper.
6. Cleaning up the entire temporary directory tree in `finally` with `walkFileTree`.

Save as **FilesFindDemo.java**:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.List;
import java.util.function.BiPredicate;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public final class FilesFindDemo {
    private static List<String> search(Path root, int maxDepth,
            BiPredicate<Path, BasicFileAttributes> matcher)
            throws IOException {
        try (Stream<Path> found = Files.find(root, maxDepth, matcher)) {
            return found.map(root::relativize)
                    .map(p -> p.toString().replace('\\', '/'))
                    .sorted()
                    .collect(Collectors.toList());
        }
    }

    private static boolean isTxt(Path path, BasicFileAttributes attrs) {
        return attrs.isRegularFile()
                && path.getFileName().toString().endsWith(".txt");
    }

    private static void cleanup(Path root) throws IOException {
        Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
            @Override
            public FileVisitResult visitFile(Path file,
                    BasicFileAttributes attrs) throws IOException {
                Files.delete(file);
                return FileVisitResult.CONTINUE;
            }
            @Override
            public FileVisitResult postVisitDirectory(Path dir,
                    IOException error) throws IOException {
                if (error != null) {
                    throw error;
                }
                Files.delete(dir);
                return FileVisitResult.CONTINUE;
            }
        });
    }

    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("files-find-demo-");
        try {
            Path docs = Files.createDirectories(root.resolve("docs/sub"));
            Files.createDirectories(root.resolve("images"));

            Files.write(root.resolve("root.txt"),
                    "ROOT".getBytes(StandardCharsets.UTF_8));
            Files.write(root.resolve("docs/alpha.txt"),
                    "ALPHA".getBytes(StandardCharsets.UTF_8));
            Files.write(root.resolve("docs/beta.log"),
                    "BETA_LOG!".getBytes(StandardCharsets.UTF_8));
            Files.write(docs.resolve("deep.txt"),
                    "DEEPTXT".getBytes(StandardCharsets.UTF_8));
            Files.write(root.resolve("images/icon.bin"),
                    "ICON".getBytes(StandardCharsets.UTF_8));

            System.out.println("depth0 directories = "
                    + search(root, 0, (p, a) -> a.isDirectory()).size());
            System.out.println("depth1 txt = "
                    + search(root, 1, FilesFindDemo::isTxt));
            System.out.println("depth2 txt = "
                    + search(root, 2, FilesFindDemo::isTxt));
            System.out.println("depth3 txt = "
                    + search(root, 3, FilesFindDemo::isTxt));
            System.out.println("depth2 size>=5 = "
                    + search(root, 2,
                            (p, a) -> a.isRegularFile() && a.size() >= 5));
            System.out.println("depth3 files = "
                    + search(root, 3, (p, a) -> a.isRegularFile()).size());
            System.out.println("depth3 directories = "
                    + search(root, 3, (p, a) -> a.isDirectory()).size());
        } finally {
            cleanup(root);
        }
    }
}
~~~

Compile with a JDK that supports `--release 8` (JDK 9+):

~~~bash
javac --release 8 FilesFindDemo.java
java FilesFindDemo
~~~

If using JDK 8 itself, compile with `javac FilesFindDemo.java` on JDK 8. All APIs in the source are Java 8 compatible. Modern JDKs sometimes print a **compiler warning** about older source/target versions, which does not alter the program if compilation succeeds.

**Actual verified stdout:**

~~~text
depth0 directories = 1
depth1 txt = [root.txt]
depth2 txt = [docs/alpha.txt, root.txt]
depth3 txt = [docs/alpha.txt, docs/sub/deep.txt, root.txt]
depth2 size>=5 = [docs/alpha.txt, docs/beta.log]
depth3 files = 5
depth3 directories = 4
~~~

### 12.1. Why Does Depth 0 Have One Directory?

`root` is also a visited entry; at depth 0, the matcher `a.isDirectory()` receives the start directory and returns `true`. `search(...).size()` is 1. It does not mean the stream includes the contents of that directory.

### 12.2. Depths 1, 2, and 3 Yield Different Results

- Depth 1 sees only `root.txt` among `.txt` files.
- Depth 2 adds `docs/alpha.txt`.
- Depth 3 adds `docs/sub/deep.txt`.
- `beta.log` and `icon.bin` do not match the `.txt` suffix.

### 12.3. Size Filter

At depth 2, the regular files of at least 5 bytes are:

- `docs/alpha.txt`: 5 bytes.
- `docs/beta.log`: 9 bytes.

`root.txt` and `images/icon.bin` are only 4 bytes; `deep.txt` is at depth 3 so it is not evaluated.

### 12.4. Why Are There Five Files and Four Directories?

In the entire test tree:

- There are **5 regular files**: `root.txt`, `alpha.txt`, `beta.log`, `deep.txt`, `icon.bin`.
- There are **4 directories**: `root`, `docs`, `docs/sub`, and `images`.

The `depth3 files` and `depth3 directories` lines verify `BasicFileAttributes.isRegularFile` / `isDirectory` rather than relying on filename extensions.

### 12.5. Making Stdout Deterministic

The temporary directory has a JDK-assigned random name, yet the program **does not print the absolute root path**. `search` uses `root.relativize`, normalizes separators for printing, and finally sorts; thus stdout does not depend on arbitrary directory-listing order across runs.

This is a technical test, not a promise that every filesystem allows creating files/directories. In permission-restricted environments, creating a temporary directory can still throw `IOException` per contract.

### 12.6. Why Use `walkFileTree` for Cleanup?

Deleting a non-empty directory requires deleting contents first and then directories from bottom up. `walkFileTree` provides `visitFile` and `postVisitDirectory` to execute in that order. Meanwhile, `Files.find` is great for **searching and filtering**, but is not the most convenient API for controlling recursive deletion and handling per-directory errors.

## 13. Common Mistakes and How to Fix Them

### Mistake 1 — Forgetting to Close the Stream

`Files.find` can hold open directory handles. **Fix:** always use `try (Stream<Path> s = Files.find(...))` or an equivalent control structure.

### Mistake 2 — Thinking `Files.find` Traverses Immediately Upon Calling

Traversal is lazy; I/O errors can happen when a terminal operation consumes the stream. **Fix:** handle both checked `IOException` and `UncheckedIOException` appropriately.

### Mistake 3 — Using `Files.list` to Search Multiple Levels

`list` gives only immediate children. **Fix:** use `find`/`walk`/`walkFileTree` for recursion.

### Mistake 4 — Using `maxDepth=1` and Expecting the Whole Tree

Depth 1 covers only `start` and one child level. **Fix:** count depth from `start=0`.

### Mistake 5 — Using Negative `maxDepth` as "Unlimited"

Negative values are invalid. **Fix:** positive depth or `Integer.MAX_VALUE` under control.

### Mistake 6 — Returning `false` on a Directory in `filter` to Prune

Returning `false` from the matcher only excludes that entry from the result stream; traversal can still descend into the subtree. **Fix:** use `walkFileTree`/`SKIP_SUBTREE` or choose a narrower root.

### Mistake 7 — Calling `Files.readAttributes` Again Inside the Matcher

`Files.find` already passes `BasicFileAttributes`. **Fix:** leverage the provided `attrs` to reduce redundant I/O, unless separate revalidation is needed.

### Mistake 8 — Confusing Bytes with Characters

`attrs.size()` is in bytes. **Fix:** if character count is desired, read content using the proper charset.

### Mistake 9 — Calling `attrs.size` Without Checking File Type

Directory or special-file sizes do not always carry the same business meaning as regular files. **Fix:** `attrs.isRegularFile() && attrs.size() ...`.

### Mistake 10 — Thinking Every Filesystem Stores Accurate `creationTime`

It may return a default or have limited resolution. **Fix:** use an application timestamp if business logic requires more reliable metadata.

### Mistake 11 — Treating `fileKey` as a Global ID

`fileKey` is provider-specific and can be `null`. **Fix:** do not use it as a durable primary key.

### Mistake 12 — Using a Lambda with File-Deleting Side Effects

Can disrupt traversal and introduce TOCTOU. **Fix:** separate the selection phase from mutation with a safe policy.

### Mistake 13 — Swallowing `IOException` and Returning an Empty List

Does not distinguish "no files" from "unable to read directory". **Fix:** surface errors or explicit partial results per contract.

### Mistake 14 — Catching Only `IOException`

Errors during lazy stream consumption can be `UncheckedIOException`. **Fix:** handle the corresponding exception paths.

### Mistake 15 — Thinking Symlinks Are Followed by Default

They are not. **Fix:** choose `FileVisitOption.FOLLOW_LINKS` only when truly needed, understanding cycle/traversal risks.

### Mistake 16 — Passing `LinkOption.NOFOLLOW_LINKS` to `find`

Wrong option type; `find` accepts `FileVisitOption`. **Fix:** omit `FOLLOW_LINKS` when you do not want to follow links.

### Mistake 17 — Following Links Without Root Controls

A symlink can take traversal outside the intended scope. **Fix:** define clear boundaries, permissions, and security policies.

### Mistake 18 — Treating a Found `Path` as Proof the File Still Exists

The file can be deleted/renamed before opening. **Fix:** handle `IOException`/TOCTOU at the time of use.

### Mistake 19 — Expecting Results Ordered by Name

Directory listing/sibling order is not sorted by default. **Fix:** sort when business logic needs it, accounting for memory cost.

### Mistake 20 — Using `findFirst` to Pick the Alphabetically First File

No guarantee of "smallest name" without sorting. **Fix:** define a comparator and apply it properly.

### Mistake 21 — Reusing a `Stream` After `count`

A stream terminal operation consumes the stream. **Fix:** create a new traversal or collect results once.

### Mistake 22 — Closing the Stream Before the Caller Consumes It

Try-with-resources inside a method returning the stream externally leaves the stream already closed. **Fix:** return a bounded `List` or explicitly transfer closing ownership to the caller.

### Mistake 23 — Collecting Millions of `Path`s Without Checking RAM

`collect`/`sort` accumulates many results. **Fix:** bounded streaming processing, root/depth limits, or a dedicated batching protocol.

### Mistake 24 — Assuming `parallel` Is Always Faster

Filesystem traversal and processing have distinct I/O properties. **Fix:** benchmark, and control concurrency and side effects.

### Mistake 25 — Reading `attrs` and Treating File Deletion as Completely Safe

Metadata can be stale and the file replaced between check and use. **Fix:** revalidate and use an appropriate atomic/ownership workflow.

### Mistake 26 — Using String `path.contains` for Permission Boundaries

Substring checks do not establish filesystem containment. **Fix:** normalize/resolve/provider-aware validation and proper security policies; avoid following untrusted links.

### Mistake 27 — Expecting `Files.find` to Handle Per-Branch Errors and Continue

When the lazy stream throws `UncheckedIOException`, traversal does not skip cleanly by default. **Fix:** `walkFileTree` with visitor error handling if needed.

### Mistake 28 — Failing to Test File Types Other Than Regular Files

Directories, symlinks, and special files behave differently. **Fix:** add type cases to integration tests and verify portability.

### Mistake 29 — Assuming the File Tree Never Changes During Traversal

`walk`/`find` are only **weakly consistent** under concurrent mutations. **Fix:** design for eventual results or protect snapshots at another layer.

### Mistake 30 — Catching `SecurityException` Under Legacy Assumptions as Sufficient Security

On modern JDKs, the traditional Security Manager is no longer the recommended permission-control foundation. **Fix:** rely on OS permissions, sandbox/process identity, path access policies, and proper exception handling rather than legacy knowledge.

## 14. Design Checklist Before Using `Files.find`

| Question | If the answer is... |
| --- | --- |
| Is `root` a real directory or a regular file? | Determine depth-0 semantics |
| Need only one level? | Consider `Files.list` |
| Need recursive traversal with metadata filtering? | `Files.find` fits |
| Need to prune directories? | Use `walkFileTree` |
| Expected `maxDepth`? | Set limits matching the real structure |
| Does the matcher need name/size/type/time? | Use `Path` and `BasicFileAttributes` |
| Is file size in bytes or characters? | Define units clearly |
| Are there symbolic links? | Choose follow/no-follow intentionally |
| Do you have read permission for every directory? | Handle I/O errors |
| Traversing a large number of files? | Consider memory and streaming |
| Need alphabetical order? | Sort and account for cost |
| Using short-circuiting? | Still must close the stream |
| Possible lazy I/O errors? | Catch `UncheckedIOException` properly |
| Need per-file error handling? | `walkFileTree` has callbacks |
| Mutating files after selection? | Control TOCTOU and security |
| Need durable results after scan? | `Path` does not freeze the file |
| Does code run on Java 8? | Use APIs available since Java 8 |
| Have cross-OS integration tests? | Test separators, links, permissions |
| Need to benchmark? | Measure I/O and predicate with real workloads |

### 14.1. Key Test Matrix

1. `root` is a directory and depth 0 returns the directory if the matcher accepts it.
2. `root` is a regular file and depth 0 still inspects that file.
3. Depth 1 does not descend into grandchildren.
4. Depth 2/3 yield the exact match count for the constructed tree.
5. Matcher returns `true`/`false` for `isRegularFile` and `isDirectory`.
6. Files with `.txt` suffix but small size are excluded by the size filter.
7. Paths with Unicode names or spaces are handled accurately by the provider.
8. Non-existent input produces a clear I/O error, not a fake empty list.
9. Negative `maxDepth` reports invalid argument.
10. Omitting `FOLLOW_LINKS` prevents traversing symbolic link targets.
11. With `FOLLOW_LINKS`, links/cycles are handled properly without escaping allowed roots.
12. Stream is closed even when terminal operations return early or throw.
13. Exceptions during stream consumption are handled per contract.
14. When the filesystem changes concurrently, the reader handles stale paths/permissions.
15. When determinism is required, sort results before asserting.
16. Complete cleanup of temporary directories after tests.
17. Pure matcher unit tests require no I/O when logic is cleanly separated.
18. Integration tests on real filesystems for symlinks/case sensitivity/time resolution.

## 15. Self-Check Questions and Answers

**Q1.** What type does `Files.find` return?

**Answer:** A lazily traversed `Stream<Path>`; must be closed.

**Q2.** What arguments does the matcher receive?

**Answer:** A `Path` and a `BasicFileAttributes`, returning `boolean` via `BiPredicate.test`.

**Q3.** Can `Files.find(root,0,...)` return a result?

**Answer:** Yes. It checks `root` itself at depth 0.

**Q4.** Does `maxDepth=1` visit a file at `root/docs/sub/deep.txt`?

**Answer:** No; relative to `root`, that file is at depth 3.

**Q5.** Does returning `false` from the matcher for directory `docs` skip `docs/sub`?

**Answer:** No. The matcher only filters entry output; it does not prune traversal.

**Q6.** Why can `Files.find` save I/O compared to `Files.walk(...).filter(Files::isRegularFile)`?

**Answer:** Because `find` supplies the `attrs` already retrieved during traversal; filtering on `walk` may have to read metadata again.

**Q7.** What unit does `BasicFileAttributes.size()` return?

**Answer:** Bytes, not characters or lines.

**Q8.** Is `creationTime()` always the exact real creation date?

**Answer:** No. Filesystems may lack or round metadata and return defaults.

**Q9.** Is `fileKey()` always non-null or globally stable across systems?

**Answer:** No. It is provider-specific and can be `null`.

**Q10.** Why is `try-with-resources` needed when using `Files.find`?

**Answer:** Because the stream can hold open directory handles; it must be closed to release resources.

**Q11.** Does `findFirst()` close the stream automatically?

**Answer:** No. Still use try-with-resources.

**Q12.** How can an `IOException` when reading a directory after `find` returns the stream appear?

**Answer:** As `UncheckedIOException` at the terminal/stream operation; inspect the cause per contract.

**Q13.** Does `Files.find` follow symbolic links by default?

**Answer:** No. It only follows them when `FileVisitOption.FOLLOW_LINKS` is supplied.

**Q14.** Can you pass `LinkOption.NOFOLLOW_LINKS` as an option to `Files.find`?

**Answer:** No; that is a different option type.

**Q15.** Should you automatically delete a newly found file if `attrs` indicates it is old?

**Answer:** No. Metadata and paths can be stale; you need a revalidation/ownership policy and race handling.

**Q16.** When you need to skip a directory subtree immediately, which API should you pick?

**Answer:** `Files.walkFileTree` with `FileVisitResult.SKIP_SUBTREE`, or start searching from a narrower subdirectory.

**Q17.** What is an easy-to-remember difference between `Files.list` and `Files.find`?

**Answer:** `list` lists one level; `find` traverses a tree up to `maxDepth` with a `Path` + `attrs` matcher.

**Q18.** What should you do if you want stable filename ordering across systems?

**Answer:** Convert to relative paths per policy and sort; do not depend on directory enumeration order.

**Q19.** Is `Files.find` an instant database file index?

**Answer:** No. It performs filesystem traversal, with I/O cost and entry count depending on the tree.

**Q20.** When using `Files.find` to safely scan files, does every file's content stay unchanged after matching?

**Answer:** No. Paths and attributes are point-in-time observations; handle TOCTOU and security separately.

## 16. Summary

- **`Files.find(start,maxDepth,matcher,options...)`** is a Java 8 API **still relevant today** for finding `Path`s in a directory tree using **name/path and `BasicFileAttributes`**.
- **`maxDepth` is counted from `start=0`**; `start` is also evaluated. Returning `false` from the matcher **does not prune** subtrees.
- `BasicFileAttributes` provides `isRegularFile`, `isDirectory`, `size` in bytes, `FileTime` timestamps, and provider-dependent `fileKey`; do not assume metadata is strictly accurate or that files remain unchanged.
- The API can save redundant attribute reads compared to `walk` + metadata re-filtering, though performance still depends on filesystem and workload.
- **The lazy stream holds directory resources**, so always use `try-with-resources`, even with `findFirst`/`limit`.
- **IOException** on open differs from **UncheckedIOException** that can occur during stream consumption.
- **Symlinks are not followed by default**; `FOLLOW_LINKS` requires cycle and security evaluation. `LinkOption.NOFOLLOW_LINKS` is not an argument to `Files.find`.
- `Files.list` suits one level; `Files.walk` suits a `Path` stream; **`Files.walkFileTree` supports pruning and per-branch error handling**.
- **The full Java 8 test** in section 12 compiled and ran, verifying depths 0–3, type/size/extension filtering, deterministic output, and cleanup.
- When searching to delete/move/archive, design revalidation and TOCTOU handling rather than relying solely on traversal-time `attrs`.

### Official Reference Documentation

- [Oracle Java SE 8 — Files.find, walk, list, walkFileTree](https://docs.oracle.com/javase/8/docs/api/java/nio/file/Files.html)
- [Oracle Java SE 8 — BasicFileAttributes](https://docs.oracle.com/javase/8/docs/api/java/nio/file/attribute/BasicFileAttributes.html)
- [Oracle Java SE 8 — Path](https://docs.oracle.com/javase/8/docs/api/java/nio/file/Path.html)
- [Oracle Java SE 8 — FileVisitOption](https://docs.oracle.com/javase/8/docs/api/java/nio/file/FileVisitOption.html)
- [Oracle Java SE 8 — SimpleFileVisitor](https://docs.oracle.com/javase/8/docs/api/java/nio/file/SimpleFileVisitor.html)
- [Oracle Java SE 8 — UncheckedIOException](https://docs.oracle.com/javase/8/docs/api/java/io/UncheckedIOException.html)
- [Oracle Java SE 8 — FileTime](https://docs.oracle.com/javase/8/docs/api/java/nio/file/attribute/FileTime.html)
- [Oracle Java SE 8 — Stream](https://docs.oracle.com/javase/8/docs/api/java/util/stream/Stream.html)
- [Oracle Java SE 26 — Current Files.find](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html)
