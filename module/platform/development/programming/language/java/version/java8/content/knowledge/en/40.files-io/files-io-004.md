# Files.walk and Depth Limits in Java

**`Files.walk`** is the file-tree traversal API in `java.nio.file.Files`, introduced in **Java 8** and still supported in current Java. The method creates a `Stream<Path>` that is lazily populated as consumed, letting you traverse from a starting `Path` down to a **maximum depth** of your choice.

Core focus of this lesson: `maxDepth` **counts levels starting from the start path itself, with the root at level 0**; the stream can emit both directories and regular files, and must be **closed** with try-with-resources. `filter` only filters output, **it does not prevent traversing into subtrees**. When following symbolic links or handling large trees, you must understand cycles, I/O errors, and security boundaries.

This Knowledge lesson belongs to **Files and I/O**, diving into `Files.walk` syntax, `maxDepth`, lazy streams, filter conditions, error handling, comparisons with `Files.list` / `Files.find` / `Files.walkFileTree`, and six verified standalone Java 17+ programs. Core APIs work from Java 8; utilities like `Files.writeString` and `Stream.toList` in the demo programs require a newer JDK and are noted at the end.

## 1. Overloads of Files.walk

Two primary overloads:

```java
Files.walk(Path start, FileVisitOption... options);
Files.walk(Path start, int maxDepth,
           FileVisitOption... options);
```

These are illustrative call forms placed inside a method that handles `IOException` and closes the resulting stream.

| Parameter / result | Meaning |
| --- | --- |
| `start` | Starting path, may be a directory or a regular file |
| `maxDepth` | Limit on levels visited relative to `start`, must be non-negative |
| `FileVisitOption...` | Traversal options, notably `FOLLOW_LINKS` |
| `Stream<Path>` | `Path` instances emitted lazily as the stream is consumed |
| `IOException` | Error accessing `start` when creating the stream |
| `UncheckedIOException` | Possible I/O error arising while the stream is traversing |

`Files.walk(start)` behaves like `Files.walk(start, Integer.MAX_VALUE)` per the API contract. It does **not** default to traversing only one level. Traversal proceeds **depth-first**, with each directory visited before its own entries; **the order of sibling entries is not guaranteed**.

### Basic Usage Pattern

```java
Path root = Path.of("data");

try (Stream<Path> paths = Files.walk(root, 2)) {
    paths.forEach(System.out::println);
}
```

This snippet is placed inside a method with `import java.nio.file.*;`, `import java.util.stream.Stream;`, and `throws IOException` or exception handling. `Path.of` is a Java 11+ API; in Java 8 use `Paths.get("data")`. In a real environment, the `data` directory must exist and be accessible.

**Set explicit limits** instead of using the unbounded overload on user-supplied roots. However, `maxDepth` by itself does not control file count, byte volume, elapsed time, or access permissions.

## 2. Defining Levels 0, 1, 2, 3

Consider the tree:

```text
root/                    depth 0
├── root.txt             depth 1
├── one/                 depth 1
│   ├── a.txt            depth 2
│   └── deep/            depth 2
│       └── c.log        depth 3
└── two/                 depth 1
    └── b.md             depth 2
```

- `Files.walk(root, 0)` contains only **root**.
- `Files.walk(root, 1)` contains `root`, `root.txt`, `one`, `two`.
- `Files.walk(root, 2)` also includes `one/a.txt`, `one/deep`, `two/b.md`.
- `Files.walk(root, 3)` adds `one/deep/c.log`.
- A directory exactly at `maxDepth` **can still be emitted**, though deeper children are not visited.

**Depth is not the number of directories in the absolute path.** It is measured relative to `start`. Even if `root` is `C:\work\project`, it itself is still at level **0**.

`Files.walk(root, 1)` does **not** mean "direct files only" because it also includes `root` itself and subdirectories. If you only want regular files, filter further with `Files.isRegularFile`.

## 3. Java Program: Testing Four Depth Levels

File `DepthMatrixDemo.java`:

```java
import java.io.IOException;
import java.nio.file.*;
import java.util.*;
import java.util.stream.Stream;

public class DepthMatrixDemo {
    static String rel(Path root, Path p) {
        Path r = root.relativize(p);
        return r.toString().isEmpty()
                ? "."
                : r.toString().replace('\\', '/');
    }

    static List<String> names(
            Path root, int depth) throws IOException {
        try (Stream<Path> paths = Files.walk(root, depth)) {
            return paths.map(p -> rel(root, p))
                    .sorted()
                    .toList();
        }
    }

    static void cleanup(Path root) throws IOException {
        try (Stream<Path> paths = Files.walk(root)) {
            for (Path p : paths.sorted(
                    Comparator.reverseOrder()).toList()) {
                Files.deleteIfExists(p);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("walk-depth-");
        try {
            Files.createDirectories(root.resolve("one/deep"));
            Files.createDirectories(root.resolve("two"));
            Files.writeString(root.resolve("root.txt"), "r");
            Files.writeString(root.resolve("one/a.txt"), "a");
            Files.writeString(root.resolve("one/deep/c.log"), "c");
            Files.writeString(root.resolve("two/b.md"), "b");

            System.out.println(
                    "depth 0 = " + names(root, 0));
            System.out.println(
                    "depth 1 = " + names(root, 1));
            System.out.println(
                    "depth 2 = " + names(root, 2));
            System.out.println(
                    "depth 3 = " + names(root, 3));
        } finally {
            cleanup(root);
        }
    }
}
```

```bash
javac -encoding UTF-8 DepthMatrixDemo.java
java DepthMatrixDemo
```

```text
depth 0 = [.]
depth 1 = [., one, root.txt, two]
depth 2 = [., one, one/a.txt, one/deep, root.txt, two, two/b.md]
depth 3 = [., one, one/a.txt, one/deep, one/deep/c.log, root.txt, two, two/b.md]
```

**The dot in the output represents `root` itself**, not an extra directory name. `root.relativize(root).toString()` yields an empty string, which `rel` turns into `.` for readability. `replace('\\','/')` normalizes relative output so results look the same on Windows and Linux.

The `Path` items are sorted via `sorted()` so stdout does not depend on filesystem order. **Do not infer that `Files.walk` sorts by name automatically.** The cleanup helper deletes only the temporary tree created by the program, from child files up to parent directories.

## 4. Depth Limiting Is Different from Filtering Results

The two operations act at two distinct layers:

```java
try (Stream<Path> paths = Files.walk(root, 2)) {
    paths.filter(Files::isRegularFile)
         .filter(p -> p.getFileName()
                 .toString().endsWith(".txt"))
         .forEach(System.out::println);
}
```

- `Files.walk(root, 2)` determines **which paths may be visited during traversal**.
- `filter(Files::isRegularFile)` excludes directories from the **output**, yet directories at depth less than 2 are still opened to traverse deeper.
- `endsWith(".txt")` filters by filename suffix.
- `forEach` is the terminal operation that starts consuming the stream.
- Neither `filter` **prunes branches**.

Even if directory `one` is excluded by `isRegularFile`, `one/a.txt` can still appear. It belongs to the same traversal tree and lies within the depth limit. Only paths exceeding `maxDepth` are not visited by the source.

## 5. Java Program: Finding `.txt` Files at Each Depth

File `SearchAtDepthDemo.java`:

```java
import java.io.IOException;
import java.nio.file.*;
import java.util.*;
import java.util.stream.Stream;

public class SearchAtDepthDemo {
    static String rel(Path root, Path p) {
        return root.relativize(p)
                .toString()
                .replace('\\', '/');
    }

    static List<String> txt(
            Path root, int depth) throws IOException {
        try (Stream<Path> paths = Files.walk(root, depth)) {
            return paths.filter(Files::isRegularFile)
                    .filter(p -> p.getFileName()
                            .toString().endsWith(".txt"))
                    .map(p -> rel(root, p))
                    .sorted().toList();
        }
    }

    static void cleanup(Path root) throws IOException {
        try (Stream<Path> ps = Files.walk(root)) {
            for (Path p : ps.sorted(
                    Comparator.reverseOrder()).toList()) {
                Files.deleteIfExists(p);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("walk-filter-");
        try {
            Files.createDirectories(root.resolve("a/b"));
            Files.writeString(root.resolve("top.txt"), "x");
            Files.writeString(root.resolve("a/near.txt"), "a");
            Files.writeString(root.resolve("a/b/deep.txt"), "b");
            Files.writeString(root.resolve("a/ignore.md"), "n");

            System.out.println(
                    "txt depth 1 = " + txt(root, 1));
            System.out.println(
                    "txt depth 2 = " + txt(root, 2));
            System.out.println(
                    "txt depth 3 = " + txt(root, 3));
        } finally {
            cleanup(root);
        }
    }
}
```

```bash
javac -encoding UTF-8 SearchAtDepthDemo.java
java SearchAtDepthDemo
```

```text
txt depth 1 = [top.txt]
txt depth 2 = [a/near.txt, top.txt]
txt depth 3 = [a/b/deep.txt, a/near.txt, top.txt]
```

The `.txt` suffix check is case-sensitive. `file.TXT` will not pass `endsWith(".txt")`. If business logic requires case-insensitive matching, normalize the name (typically with `toLowerCase(Locale.ROOT)`) or specify an appropriate filesystem `PathMatcher`.

Key point: `depth=1` finds files directly under `root`; `depth=2` also finds files inside one subdirectory; `depth=3` reaches files inside two nested subdirectories.

## 6. `start` Can Be a Regular File

`Files.walk` does not require `start` to be a directory:

```java
try (Stream<Path> s = Files.walk(filePath, 0)) {
    System.out.println(s.count());
}
```

If `filePath` is an existing file, the result is 1: that file itself. Using `Files.walk(filePath,99)` still produces one entry because a file has no directory children.

Conversely, `Files.walk(directory,0)` emits only that directory; it **does not emit** all direct children.

If `start` does not exist, permission is denied, or the filesystem fails, `Files.walk` can throw `IOException` right when creating the stream. On standard local disks, a missing path usually produces `NoSuchFileException`, but **do not treat a specific subtype as an absolute guarantee across all providers**.

## 7. `maxDepth` Must Not Be Negative

`Files.walk(start, -1)` throws `IllegalArgumentException`. In a service accepting depth from a client, validate beforehand:

```java
if (depth < 0 || depth > configuredMaxDepth) {
    throw new IllegalArgumentException("Invalid depth");
}
try (Stream<Path> paths = Files.walk(root, depth)) {
    // Consume the bounded stream.
}
```

This is a snippet with `root`, `depth`, and `configuredMaxDepth` defined by the application. The upper bound is a **custom policy**, not a hardcoded limit enforced by the JDK.

With the overload without depth, `Files.walk(start)` behaves as traversing up to `Integer.MAX_VALUE`. This is a limit on expressing level count, **not a guarantee of sufficient resources to traverse a tree with millions of files**.

## 8. Java Program: Edge Cases and Negative Values

File `WalkEdgeCasesDemo.java`:

```java
import java.io.IOException;
import java.nio.file.*;
import java.util.*;
import java.util.stream.Stream;

public class WalkEdgeCasesDemo {
    static void cleanup(Path root) throws IOException {
        try (Stream<Path> ps = Files.walk(root)) {
            for (Path p : ps.sorted(
                    Comparator.reverseOrder()).toList()) {
                Files.deleteIfExists(p);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("walk-edge-");
        try {
            Path f = Files.writeString(
                    root.resolve("only.txt"), "Hello");

            try (Stream<Path> ps = Files.walk(f, 0)) {
                System.out.println(
                        "file start depth 0 count = " +
                                ps.count());
            }
            try (Stream<Path> ps = Files.walk(f, 99)) {
                System.out.println(
                        "file start depth 99 count = " +
                                ps.count());
            }

            try {
                Files.walk(root, -1);
                System.out.println("negative unexpected success");
            } catch (IllegalArgumentException ex) {
                System.out.println(
                        "negative depth = IllegalArgumentException");
            }

            try {
                Files.walk(root.resolve("missing"), 0);
                System.out.println("missing unexpected success");
            } catch (NoSuchFileException ex) {
                System.out.println(
                        "missing start = NoSuchFileException");
            }
        } finally {
            cleanup(root);
        }
    }
}
```

```bash
javac -encoding UTF-8 WalkEdgeCasesDemo.java
java WalkEdgeCasesDemo
```

```text
file start depth 0 count = 1
file start depth 99 count = 1
negative depth = IllegalArgumentException
missing start = NoSuchFileException
```

This is a self-created fixture on the default filesystem, tested and verified. In a real application, handle `IOException` broadly rather than only `NoSuchFileException`. With a negative input, the exception occurs before any stream exists to close.

## 9. The Stream Is Lazy, Not a Pre-Built List

`Files.walk` returns a stream whose file tree is traversed gradually as elements are consumed:

```java
try (Stream<Path> paths = Files.walk(root, 3)) {
    long count = paths
            .filter(Files::isRegularFile)
            .count();
    System.out.println(count);
}
```

- `filter` and `map` are intermediate operations.
- `count`, `forEach`, `findFirst`, and `toList` are terminal operations.
- Simply calling `Files.walk` does not mean every directory has already been read.
- When traversing after the call, the stream may open new directories and perform I/O.
- `limit(n)` or `findFirst` can stop consumption early, but is not a complete safety mechanism for all resources or deadlines.
- If the tree is modified during traversal, results can change.
- A stream that has been consumed or closed cannot be reused as a new stream.

**Lazy does not mean resource-free.** It can hold open directory handles and read attributes on each entry. That is why `try-with-resources` is an essential practical requirement.

## 10. Must Close the Stream with try-with-resources

The Javadoc specifies that the stream returned by `Files.walk` holds references to **one or more open directories**. Use:

```java
try (Stream<Path> paths = Files.walk(root, maxDepth)) {
    paths.forEach(this::handle);
}
```

This is an illustrative snippet in a class with `handle(Path)` and `maxDepth` defined. It requires `import java.nio.file.*;`, `import java.util.stream.Stream;`, and checked `IOException` handling. When exiting the block, Java automatically calls `close()` even if processing throws an exception.

Do not write simply:

```java
Stream<Path> paths = Files.walk(root);
// ... process without closing: EASILY LEAKS directory handles.
```

Returning an open stream from a method is not strictly wrong if **close ownership** is explicitly transferred to the caller; however, if the API fails to document close responsibility, file descriptors can be held too long and on Windows may block modifying/deleting directories.

Even if the stream only counts a few entries or uses `findFirst()`, close it because early termination can still leave open directories.

## 11. How Does `Files.list` Differ from `Files.walk(root,1)`?

Both can provide information about direct children, but:
- `Files.list(root)` **excludes `root`** from the stream; it only includes direct child entries, non-recursively.
- `Files.walk(root,1)` **includes `root` at level 0** and then direct child entries at level 1.
- `Files.walk(root,2)` also includes files one level deeper inside subdirectories.
- `Files.list` is also a **resource-backed Stream** and must be closed.

Choose `Files.list` if you only want to "list this directory"; choose `Files.walk` if you need **`root` or multi-level traversal**. For very shallow trees, `Files.list` usually makes intent clearer.

## 12. Java Program: list, walk, and a Closed Stream

File `CloseAndListDemo.java`:

```java
import java.io.IOException;
import java.nio.file.*;
import java.util.*;
import java.util.stream.Stream;

public class CloseAndListDemo {
    static String rel(Path root, Path p) {
        return root.relativize(p)
                .toString()
                .replace('\\', '/');
    }

    static void cleanup(Path root) throws IOException {
        try (Stream<Path> ps = Files.walk(root)) {
            for (Path p : ps.sorted(
                    Comparator.reverseOrder()).toList()) {
                Files.deleteIfExists(p);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("walk-close-");

        try {
            Files.createDirectories(root.resolve("sub"));
            Files.writeString(root.resolve("top.txt"), "t");
            Files.writeString(
                    root.resolve("sub/deep.txt"), "d");

            try (Stream<Path> list = Files.list(root)) {
                System.out.println(
                        "list immediate = " +
                                list.map(p -> rel(root, p))
                                        .sorted().toList());
            }

            try (Stream<Path> walk = Files.walk(root, 2)) {
                System.out.println(
                        "walk full = " +
                                walk.map(p -> rel(root, p))
                                        .map(s -> s.isEmpty() ? "." : s)
                                        .sorted().toList());
            }

            Stream<Path> paths = Files.walk(root, 2);
            paths.close();

            try {
                paths.count();
            } catch (IllegalStateException ex) {
                System.out.println(
                        "closed stream = IllegalStateException");
            }
        } finally {
            cleanup(root);
        }
    }
}
```

```bash
javac -encoding UTF-8 CloseAndListDemo.java
java CloseAndListDemo
```

```text
list immediate = [sub, top.txt]
walk full = [., sub, sub/deep.txt, top.txt]
closed stream = IllegalStateException
```

Using the stream after `close` is an **intentional counterexample**, not a production pattern. With `Files.walk`, a Stream that has been closed or has executed a terminal operation cannot be reused to traverse the tree a second time. To read again, open a new stream and ensure it is closed as well.

## 13. `IOException` on Creation and `UncheckedIOException` During Consumption

According to the Javadoc, if the **starting path** cannot be accessed, `Files.walk` can throw `IOException` immediately when called. If **after returning the stream** an I/O error occurs while accessing a deeper directory, Java wraps the error in **`UncheckedIOException`**, thrown from the active stream operation.

Distinguishing pattern:

```java
try (Stream<Path> paths = Files.walk(root, 3)) {
    paths.forEach(this::process);
} catch (UncheckedIOException ex) {
    IOException cause = ex.getCause();
    reportWalkFailure(cause);
} catch (IOException ex) {
    reportOpenFailure(ex);
}
```

This is a snippet in a class where `process(Path)`, `reportWalkFailure`, and `reportOpenFailure` are implemented by the application, not a standalone runnable program. `IOException` is declared or caught; `UncheckedIOException` is an unchecked wrapper so it can arise when `count`, `forEach`, `sorted`, or `toList` continues traversing.

Do not catch `Exception` and report "scan completed" if the stream failed halfway through. The system must record **scan incomplete** and apply a skip, retry, or fail policy according to business needs.

## 14. `FOLLOW_LINKS` and Symbolic Links

By default, `Files.walk` **does not automatically follow symbolic directory links** during traversal. If needed, pass:

```java
try (Stream<Path> paths =
        Files.walk(root, 3, FileVisitOption.FOLLOW_LINKS)) {
    paths.forEach(System.out::println);
}
```

Illustrative snippet inside a method with `root`, `import java.nio.file.*;`, and `import java.util.stream.Stream;`. The `FOLLOW_LINKS` option allows the API to traverse through a symlink to its target directory, even if the target **lies outside `root` by real path**.

When `FOLLOW_LINKS` is enabled:
- A symlink may **cycle back to an ancestor directory**.
- The API detects cycles and treats them as an I/O error, typically `FileSystemLoopException`; errors occurring during stream traversal can be wrapped in `UncheckedIOException`.
- If the target's attributes cannot be read, the API may attempt to read the attributes of the link itself.
- Permission to create/read symlinks depends on OS, filesystem, and permissions.
- Depth only limits **traversal levels**, **not a security sandbox**.

Do not use `FOLLOW_LINKS` arbitrarily on untrusted user-supplied paths. A path that appears inside `root` can lead through a link to another area of the system. Enforce file access policies/OS permissions and validate targets appropriately.

## 15. `Files.isRegularFile` and Separate `LinkOption`

Even though traversal does not follow symbolic directory links by default, filtering with:

```java
paths.filter(Files::isRegularFile);
```

uses the rules of **`Files.isRegularFile`**, which by default may follow symbolic links to check the **target's** type. This attribute-reading operation is independent of the `FileVisitOption` passed to `Files.walk`.

To check the link itself **without following the target**:

```java
paths.filter(p ->
        Files.isRegularFile(p, LinkOption.NOFOLLOW_LINKS));
```

These snippets assume `paths` is an open `Stream` with `import java.nio.file.*`. `NOFOLLOW_LINKS` affects this attribute query; it is not a complete security switch for all paths or all file-opening calls.

An application with security requirements should control **symlink traversal, path resolution, TOCTOU, mount points, and OS permissions**, not just a single boolean.

## 16. `Files.find` Receives `BasicFileAttributes` for Filtering

`Files.find` (Java 8+) has the form:

```java
try (Stream<Path> found =
        Files.find(root, 2,
                (path, attrs) ->
                        attrs.isRegularFile()
                        && attrs.size() >= 1024)) {

    found.forEach(System.out::println);
}
```

`attrs` is the `BasicFileAttributes` already read during traversal. If your pipeline needs to inspect file type, size, or metadata, `Files.find` can avoid re-reading attributes compared to a `Files.walk(...).filter(p -> Files.size(p)...)` chain.

However, `Files.find` **does not** automatically prune subtrees via the matcher. It has `maxDepth` like `Files.walk`, and also returns a resource-backed stream that must be closed. Weigh the differences when file metadata is needed rather than assuming one method is always faster than another.

## 17. Java Program: Files.find and Depth Limits

File `FindAttributesDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.stream.Stream;

public class FindAttributesDemo {
    static String rel(Path root, Path p) {
        return root.relativize(p)
                .toString()
                .replace('\\', '/');
    }

    static void cleanup(Path root) throws IOException {
        try (Stream<Path> ps = Files.walk(root)) {
            for (Path p : ps.sorted(
                    Comparator.reverseOrder()).toList()) {
                Files.deleteIfExists(p);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("walk-find-");

        try {
            Files.createDirectories(root.resolve("nested"));
            Files.writeString(
                    root.resolve("small.txt"),
                    "xy", StandardCharsets.UTF_8);
            Files.writeString(
                    root.resolve("nested/big.txt"),
                    "abcdef", StandardCharsets.UTF_8);
            Files.writeString(
                    root.resolve("nested/no.md"),
                    "123456789", StandardCharsets.UTF_8);

            try (Stream<Path> ps =
                    Files.find(root, 2,
                            (p, a) -> a.isRegularFile()
                                    && a.size() >= 5
                                    && p.toString()
                                            .endsWith(".txt"))) {
                System.out.println(
                        "find large txt = " +
                                ps.map(p -> rel(root, p))
                                        .sorted().toList());
            }

            try (Stream<Path> ps = Files.walk(root, 1)) {
                System.out.println(
                        "walk depth 1 = " +
                                ps.map(p -> rel(root, p))
                                        .filter(s -> !s.isEmpty())
                                        .sorted().toList());
            }
        } finally {
            cleanup(root);
        }
    }
}
```

```bash
javac -encoding UTF-8 FindAttributesDemo.java
java FindAttributesDemo
```

```text
find large txt = [nested/big.txt]
walk depth 1 = [nested, small.txt]
```

`nested/big.txt` is at depth 2 with 6 bytes and matches the suffix. `nested/no.md` has 9 bytes but the wrong suffix, while `small.txt` has 2 bytes. `walk depth 1` emits only directory `nested` and direct file `small.txt`. This clearly illustrates depth boundaries and matcher conditions.

## 18. `Files.walkFileTree` to Actually Skip Subtrees

`Files.walk` walks directories up to `depth` and returns a `Stream`. A `filter` on the stream **does not** decide to skip opening/traversing subdirectories.

Counterexample:

```java
try (Stream<Path> paths = Files.walk(root)) {
    paths.filter(p ->
            !p.getFileName().toString().equals("skip"))
         .forEach(System.out::println);
}
```

`skip/hidden.txt` can still appear because the final name component of that path is `hidden.txt`, not `skip`. Even if the filter checks the full path to drop children of `skip` from output, traversal may still have **entered that branch**, so I/O cost and error risk do not decrease as desired.

To prune **as soon as a directory is encountered**: use `Files.walkFileTree` and return `FileVisitResult.SKIP_SUBTREE` from `preVisitDirectory`.

```java
Files.walkFileTree(root,
        new SimpleFileVisitor<Path>() {
    @Override
    public FileVisitResult preVisitDirectory(
            Path dir, BasicFileAttributes attrs) {
        if (dir.equals(root.resolve("skip"))) {
            return FileVisitResult.SKIP_SUBTREE;
        }
        return FileVisitResult.CONTINUE;
    }
});
```

This is a snippet inside a method with imports `java.nio.file.*` and `java.nio.file.attribute.BasicFileAttributes`, handling `IOException`. `SKIP_SUBTREE` only prunes branches when returned from the `preVisitDirectory` callback.

## 19. Java Program: `Files.walk` vs. Pruning Visitor

File `WalkVsVisitorDemo.java`:

```java
import java.io.IOException;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.*;
import java.util.stream.Stream;

public class WalkVsVisitorDemo {
    static String rel(Path root, Path p) {
        Path r = root.relativize(p);
        return r.toString().isEmpty()
                ? "."
                : r.toString().replace('\\', '/');
    }

    static void cleanup(Path root) throws IOException {
        try (Stream<Path> ps = Files.walk(root)) {
            for (Path p : ps.sorted(
                    Comparator.reverseOrder()).toList()) {
                Files.deleteIfExists(p);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("walk-visitor-");

        try {
            Files.createDirectories(root.resolve("keep"));
            Files.createDirectories(root.resolve("skip"));

            Files.writeString(root.resolve("top.txt"), "t");
            Files.writeString(root.resolve("keep/a.txt"), "a");
            Files.writeString(
                    root.resolve("skip/hidden.txt"), "h");

            try (Stream<Path> ps = Files.walk(root, 3)) {
                System.out.println(
                        "walk all = " +
                                ps.map(p -> rel(root, p))
                                        .sorted().toList());
            }

            List<String> found = new ArrayList<>();
            Files.walkFileTree(root,
                    new SimpleFileVisitor<Path>() {

                @Override
                public FileVisitResult preVisitDirectory(
                        Path dir, BasicFileAttributes attrs) {

                    if (dir.equals(root.resolve("skip"))) {
                        return FileVisitResult.SKIP_SUBTREE;
                    }
                    found.add(rel(root, dir));
                    return FileVisitResult.CONTINUE;
                }

                @Override
                public FileVisitResult visitFile(
                        Path file, BasicFileAttributes attrs) {

                    found.add(rel(root, file));
                    return FileVisitResult.CONTINUE;
                }
            });

            Collections.sort(found);
            System.out.println(
                    "pruned visitor = " + found);
        } finally {
            cleanup(root);
        }
    }
}
```

```bash
javac -encoding UTF-8 WalkVsVisitorDemo.java
java WalkVsVisitorDemo
```

```text
walk all = [., keep, keep/a.txt, skip, skip/hidden.txt, top.txt]
pruned visitor = [., keep, keep/a.txt, top.txt]
```

`walkFileTree` never enters `skip` because the visitor returns `SKIP_SUBTREE` upon encountering that directory. `Files.walk(root,3)` still emits both `skip` and its child file.

When business logic needs to **skip `node_modules`, `.git`, or a huge cache directory**, `walkFileTree` fits better than a filter that merely removes results from output.

## 20. Callbacks and Error Policies of `walkFileTree`

A `FileVisitor` provides these callbacks:
- `preVisitDirectory(dir, attrs)`: before entering a directory.
- `visitFile(file, attrs)`: when encountering a file.
- `visitFileFailed(file, error)`: when an entry cannot be accessed.
- `postVisitDirectory(dir, error)`: after traversing a directory or reporting an error during traversal.

`FileVisitResult` has options `CONTINUE`, `SKIP_SUBTREE`, `SKIP_SIBLINGS`, and `TERMINATE`. Pick the appropriate value for the context and specific requirements. `Files.walkFileTree` has an overload accepting `Set<FileVisitOption>` and `maxDepth` to bound levels; very useful when pruning and handling per-entry errors.

The difference from `Files.walk` is not merely "callback API vs. stream": a visitor lets you decide **before descending into a subtree**, which `filter` on `Stream<Path>` cannot do.

## 21. Weak Consistency and Files Changing Mid-Scan

According to the documentation, `Files.walk` is **weakly consistent**: it does not freeze the directory tree at a single instant. During traversal:
- Files may be created, deleted, or renamed.
- The stream may or may not see changes.
- An emitted `Path` might no longer exist when code opens it.
- `Files.exists(path)` can return `true` and the very next operation can still fail (TOCTOU).
- `Files.walk` does not create a transactional directory snapshot.
- Sibling entry order is not guaranteed to be identical across runs.

If backup/mirroring requires high consistency, add filesystem snapshot strategies, access permissions, retries/reconciliation, or appropriate policies. **Bounded depth does not mean consistent data.**

## 22. Limiting Depth Does Not Limit File Count

A directory directly beneath `root` can contain millions of files. Thus `Files.walk(root,1)`, though shallow, can still be slow and I/O-heavy.

Practical limits to consider simultaneously:
- `maxDepth` and allowed root.
- Maximum number of files/entries.
- Total bytes to read.
- Timeouts/deadlines and cancellation.
- Access permissions and filesystem boundaries.
- Symbolic link rules.
- Memory allocated for `sorted` or `toList`.
- Concurrency level if processing contents of each file.
- Policy when a scan fails mid-way.

`limit(100)` in a stream only caps consumed results, without creating a sandbox or byte budget. When filtering before `limit`, the source may still have to walk many entries to find 100 matching results.

## 23. Considering `parallel()`

Using `Files.walk(root).parallel()` is not necessarily faster:
- Directory iteration and file metadata are I/O.
- Source traversal may not split workload as evenly as an in-memory collection.
- Parallel file reads can overload storage or network mounts.
- If callbacks have side effects, ordering and resource lifecycle become more complex.
- Exceptions in a parallel pipeline must be carefully handled and recorded.

Prefer sequential traversal with clear depth/budgets. If each file needs heavy CPU or I/O work, consider a **bounded `ExecutorService`** processing individual paths, with queueing/backpressure and error logging. Benchmark on real workloads before claiming speedups.

## 24. Querying Untrusted Paths and Security

`Files.walk` is not a security sandbox. For user-entered paths:
1. Only allow roots within authorized boundaries.
2. Have a policy for symlinks/junctions and out-of-scope traversal.
3. Do not enable `FOLLOW_LINKS` by default unless needed.
4. Account for filesystem changes between checking and opening files.
5. Limit depth, total entries, time, and bytes.
6. Do not rely on `Path.normalize()` alone as a complete solution for symlinks/TOCTOU.
7. Do not automatically delete/copy real data from unvalidated scan results.
8. Rely on OS permissions, boundary controls, and proper file-access APIs.

`maxDepth` itself only limits traversal levels; **it cannot prevent a valid symlink from pointing to an unauthorized location** if `FOLLOW_LINKS` is enabled. The root directory must also be validated prior to scanning.

## 25. Typical Query Code in a Service

Problem: obtain a list of `.txt` files within at most two levels from `root`.

```java
List<Path> result;

try (Stream<Path> paths = Files.walk(root, 2)) {
    result = paths
            .filter(Files::isRegularFile)
            .filter(p -> p.getFileName()
                    .toString().endsWith(".txt"))
            .sorted()
            .toList();
}
```

This is a Java 17+ snippet in a method with `Path root`, `import java.nio.file.*`, `java.util.*`, `java.util.stream.*`, and `IOException` handling. It accurately enforces the depth rule, but **is not a complete service security policy**: validate `root`, cap output, classify errors, and handle file-tree modifications.

For large trees, avoid collecting every file into a `List` unnecessarily. You can process sequentially per path/batch inside the terminal operation and close the stream as early as possible.

## 26. Version Differences: Java 8 and Java 17+

| API | Version introduced | Role |
| --- | --- | --- |
| `Files.walk` | Java 8 | Lesson focus, still current |
| `Files.find` | Java 8 | Finds paths using attributes and `maxDepth` |
| `Files.list` | Java 8 | Lists one level |
| `Files.walkFileTree` | Java 7 | Tree traversal via visitor, still current |
| `Files.writeString` | Java 11 | Creates simple fixture data in examples |
| `Path.of` | Java 11 | Convenient `Path` factory |
| `Stream.toList()` | Java 16 | Collects stream results in modern JDKs |

If code must compile on **Java 8**, use `Files.write(path, content.getBytes(StandardCharsets.UTF_8))` and `stream.collect(Collectors.toList())`. If code runs on JDK 17+ like the six sample programs, the newer APIs above are valid.

Do not follow old guides based on `java.io.File.listFiles()` and hand-written recursion loops as the default when `java.nio.file.Files.walk` or `walkFileTree` solves the task directly; those older `java.io` APIs still exist, but NIO.2 choices usually express traversal, attributes, and error handling better.

## 27. Common Mistakes and Fixes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Thinking depth 0 is empty | Root sits at level 0 | `Files.walk(root,0)` returns root |
| Thinking depth 1 contains only files | Root and subdirectories are also included | Filter `isRegularFile` |
| Confusing `Files.list` with `Files.walk(root,1)` | `list` does not return root | Pick the right API |
| Confusing relative depth with absolute path depth | Root is counted as 0 | Count edges from `start` |
| Wanting depth-3 files but passing 2 | Exceeds limit | Choose depth 3 |
| Only `filter`ing out a directory to skip it | Does not prune source traversal | `walkFileTree` + `SKIP_SUBTREE` |
| Not closing the stream | Directory handles can remain open | Try-with-resources |
| Catching only checked `IOException` | Post-creation stream errors can be unchecked | Handle `UncheckedIOException` |
| Assuming stable sibling order | Providers do not guarantee it | `sorted` if deterministic output is needed |
| Using `FOLLOW_LINKS` on untrusted roots | Cycles and traversal outside root | Symlink policy and OS permissions |
| Thinking `isRegularFile` also implies `NOFOLLOW` | Attribute queries have their own logic | Pass `LinkOption.NOFOLLOW_LINKS` |
| Treating `maxDepth` as an entry-count limit | Shallow directories can be wide | Entry/time/byte budgets |
| Using `sorted` on entire huge trees | Memory increases | Streaming/limits |
| Using `parallel` without measuring | I/O and contention can be worse | Benchmark, bounded workers |
| Using a stream after terminal op or close | Streams are not reusable | Open a new stream |
| Treating results as a fixed snapshot | File tree is weakly consistent | Retry/reconciliation |
| Using `Path.normalize()` as a sandbox | Symlinks and TOCTOU still exist | Proper boundaries, OS controls |
| Picking an API by name without considering pruning | Filter does not prune subtrees | Visitor for pruning |
| Using `Files.writeString` on a Java 8 runtime | Java 11+ API | `Files.write` |
| Using `Stream.toList` in Java 8 | Java 16+ API | `Collectors.toList` |

## 28. Self-Check Exercises

**Q1.** What does `Files.walk(root,0)` return?  
**Answer:** `root` itself (if accessed successfully).

**Q2.** Does `Files.walk(root,1)` include `root`?  
**Answer:** Yes, along with direct entries.

**Q3.** What depth is `root/a/b.txt` relative to `root`?  
**Answer:** Depth 2.

**Q4.** Does a directory at exactly `maxDepth` appear?  
**Answer:** It can appear, though deeper children are not traversed.

**Q5.** How many levels does the overload `Files.walk(root)` traverse by default?  
**Answer:** Equivalent to `Integer.MAX_VALUE`, not a small limit like 1 or 2.

**Q6.** What does `maxDepth=-1` cause?  
**Answer:** `IllegalArgumentException`.

**Q7.** If `start` is a regular file, does increasing `maxDepth` to 99 yield more entries?  
**Answer:** No, still just that single file.

**Q8.** Does `filter(Files::isRegularFile)` prevent opening subdirectories?  
**Answer:** No, it only filters output.

**Q9.** How do you skip an entire subtree?  
**Answer:** `Files.walkFileTree` and `SKIP_SUBTREE` from `preVisitDirectory`.

**Q10.** How do you list only direct child entries without including `root`?  
**Answer:** `Files.list(root)`.

**Q11.** Why does `Files.walk` need try-with-resources?  
**Answer:** The stream may hold open directory handles.

**Q12.** Can an `IOException` occur after `Files.walk` returns the stream?  
**Answer:** Yes, wrapped as `UncheckedIOException` while the stream traverses.

**Q13.** Does the returned stream sort by filename?  
**Answer:** No, use `sorted` if needed.

**Q14.** If the tree changes during traversal, is the result a snapshot?  
**Answer:** No, the stream is weakly consistent.

**Q15.** Does it follow symbolic links by default?  
**Answer:** Not during traversal, unless `FOLLOW_LINKS` is enabled.

**Q16.** Can `FOLLOW_LINKS` encounter cycles?  
**Answer:** Yes; it can throw `FileSystemLoopException`.

**Q17.** Can `maxDepth` replace a security sandbox?  
**Answer:** No. Symlinks, permissions, and path resolution require dedicated policies.

**Q18.** What advantage does `Files.find` provide?  
**Answer:** Provides `BasicFileAttributes` in the matcher, avoiding extra attribute reads.

**Q19.** Can `Files.walk(root,1)` still traverse very many files?  
**Answer:** Yes, if `root` has very many direct child entries.

**Q20.** Are `Files.writeString` and `Stream.toList()` from Java 8?  
**Answer:** No; they were added in Java 11 and Java 16.

## 29. Summary

- `Files.walk` is a Java 8 API still applicable for tree traversal via `Stream<Path>`.
- **Depth is measured from `start`, with root at 0**, not from the absolute filesystem root.
- `maxDepth=0` returns `start`, `maxDepth=1` returns `start` and direct entries, and deeper levels require corresponding depths.
- `Files.walk(start)` without a depth parameter is equivalent to searching down to `Integer.MAX_VALUE`.
- **Filters only alter output and do not prune subtrees**; to prune branches, use `walkFileTree` and `SKIP_SUBTREE`.
- The stream is **lazy, weakly consistent, and resource-backed**; close it with try-with-resources.
- Distinguish `IOException` when opening from `UncheckedIOException` during traversal.
- Directory symlinks are not followed by default; `FOLLOW_LINKS` requires cycle and boundary handling.
- `Files.list` is for one level, `Files.find` filters with attributes, and `walkFileTree` provides callbacks and branch pruning.
- Do not treat `maxDepth` as a limit on entry counts, bytes, time, or as a sandbox. Apply appropriate budgets and security/synchronization policies.

### Official API Documentation

- [Oracle Java SE 25 — `Files`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): `walk`, `list`, `find`, `walkFileTree`, depth, lazy streams, exceptions, closing resources.
- [Oracle Java SE 25 — `FileVisitOption`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/FileVisitOption.html): `FOLLOW_LINKS` option.
- [Oracle Java SE 25 — `FileVisitResult`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/FileVisitResult.html): `CONTINUE`, `SKIP_SUBTREE`, `SKIP_SIBLINGS`, `TERMINATE`.
- [Oracle Java SE 25 — `Path`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Path.html): `resolve`, `relativize`, and path handling.
- [Oracle Java SE 25 — `LinkOption`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/LinkOption.html): `NOFOLLOW_LINKS` with attribute checks.
- [Oracle Java SE 25 — `UncheckedIOException`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/UncheckedIOException.html): I/O exceptions occurring during stream traversal.
