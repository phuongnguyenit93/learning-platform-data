# Files.list and Direct Children in Java

**Topic:** Java 8 → Files and I/O → Files.list and direct children.

In Java, when you want to inspect **the files and directories located directly inside a directory**, the appropriate API is **`java.nio.file.Files.list(Path dir)`**. This method returns a **`Stream<Path>`** to process with the Stream API (`filter`, `map`, `sorted`, `count`, `forEach`, `collect`...). It was introduced in **Java 8** and remains supported in current Java.

Example structure:

~~~text
workspace/
├── a.txt
├── b.log
├── config/
│   └── app.properties
└── images/
    └── logo.png
~~~

When calling `Files.list(workspace)`, the stream consists of **three? No: four** direct child elements: `a.txt`, `b.log`, `config`, and `images`. The files `config/app.properties` and `images/logo.png` **do not appear** in that stream. `workspace` itself is also **not** a returned element.

**Most important thing to remember:**

> `Files.list(dir)` lists **only one direct level**, without recursing. It returns a stream backed by a system resource tied to the directory, so **you must close the stream using try-with-resources** even after calling a terminal operation.

**Listing entries does not mean reading file contents.** The stream returns **paths (`Path`)**, not file content strings.

The standalone programs in this lesson use **Java 17+** and can be compiled and run with `javac`/`java`. `Files.list`, `Path`, `Stream`, and `try-with-resources` themselves can all be used in Java 8. Conveniences like `Files.writeString`, `Path.of`, and `Stream.toList` were introduced **after Java 8** and will be noted clearly.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the `Files.list(Path)` signature and its `Stream<Path>` result.
2. Distinguish **direct children** from **multi-level descendants**.
3. Correctly write `try (Stream<Path> entries = Files.list(dir)) { ... }`.
4. Know why `count()`, `forEach()`, and `collect()` **do not automatically substitute for `close()`**.
5. Use `Path.getFileName`, `filter`, `map`, `sorted`, `findFirst`, `count`, and `toList`.
6. Understand that **listing order is not guaranteed**, and produce deterministic output by sorting when needed.
7. Filter regular files, subdirectories, and extensions, and handle symlinks using `LinkOption.NOFOLLOW_LINKS`.
8. Distinguish `IOException` when opening the listing from `UncheckedIOException` during traversal.
9. Understand **lazy** and **weakly consistent** semantics when a directory changes concurrently.
10. Properly compare `Files.list`, `Files.walk`, `Files.find`, and `Files.newDirectoryStream`.
11. Avoid holding file descriptors open too long, and avoid returning closed or leaked streams.
12. Design tests using temporary directories, deterministic results, and properly ordered cleanup.

## 2. Signature and Contract of Files.list

Signature:

~~~java
public static Stream<Path> list(Path dir) throws IOException
~~~

This is an abbreviated API signature for explanation, not a standalone program.

**The `dir` parameter** is a `Path` pointing to the directory to list. **The return value** is a `Stream<Path>` whose elements are **lazily populated**.

Each element of type `Path` represents a direct child entry obtained as if by `dir.resolve(entryName)`. Example:

~~~java
Path dir = Path.of("workspace");
Path child = dir.resolve("a.txt");

// child is the Path corresponding to workspace/a.txt
// (actual separator depends on the operating system).
~~~

This is a Java 17+ snippet requiring `import java.nio.file.Path`.

### 2.1. Which Entries Appear?

For a typical directory, results may include:

- Regular files (`report.csv`, `notes.txt`).
- Subdirectories (`archive`, `images`).
- Symbolic links if the filesystem supports them.
- Other entry types represented by `Path` by the filesystem provider.
- Hidden files/directories, **unless you add a dedicated filter**.

**Dot-prefixed files are not excluded by default.** Whether an entry counts as hidden depends on the filesystem; a `.env` entry on Unix and hidden attributes on Windows do not follow the exact same rules. `Files.list` **does not filter hidden entries by default**.

**There are no `.` or `..` entries** representing the current directory or parent directory; the API documentation notes that such special links are not included in the result.

### 2.2. What Does Not Appear?

- **Does not** include `dir` as the first element.
- **Does not** automatically enter files inside subdirectories deeper than one level.
- **Does not** provide byte/string contents of files.
- **Does not** sort by name, timestamp, size, or entry type in any guaranteed order.
- **Does not** create an atomic snapshot if the directory is modified during listing.

### 2.3. Files.list Does Not Replace the Full Path with Path.getFileName()

A `Path p` element can be used for:

~~~java
Path nameOnly = p.getFileName();
Path absolute = p.toAbsolutePath();
boolean isDir = Files.isDirectory(p);
~~~

This is an illustrative snippet requiring `import java.nio.file.Files` and `import java.nio.file.Path`.

`getFileName()` retrieves the final name component of the path. If you only want to print the name, use `p.getFileName().toString()`. If you want to open or process the entry, keep the full `Path p`; do not manually concatenate `"dir/" + name` because separators are OS-dependent.

## 3. One-Level Diagram: Visual Comparison

Structure:

~~~text
root/
├── a.txt
├── b.log
├── sub/
│   └── deep.txt
└── assets/
    └── icon.svg
~~~

`Files.list(root)` returns:

~~~text
a.txt
b.log
sub
assets
~~~

(Listed here in order for readability; **actual order is not guaranteed**.)

`Files.list(root)` **does not** return:

~~~text
root
sub/deep.txt
assets/icon.svg
.
..
~~~

**Why?** The method lists **directory entries of `root` itself**, without performing tree traversal.

If the requirement is the **entire directory tree**, consider `Files.walk(root)` or `Files.find(...)`, rather than trying to treat `Files.list` as a recursive API.

## 4. First Complete Example: Direct Listing and Temp Directory Cleanup

The example creates a temporary directory independent of the learner's machine paths, creates two files and a subdirectory with a deeper file, then calls `Files.list`. Afterward, it deletes what was created in order: **deep file → subdirectory → outer files → root directory**.

Save as **`DirectChildrenDemo.java`**:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

public class DirectChildrenDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("direct-list-");
        Path sub = root.resolve("sub");
        Path a = root.resolve("a.txt");
        Path b = root.resolve("b.log");
        Path deep = sub.resolve("deep.txt");

        try {
            Files.createDirectory(sub);
            Files.writeString(a, "A");
            Files.writeString(b, "B");
            Files.writeString(deep, "DEEP");

            try (Stream<Path> entries = Files.list(root)) {
                entries
                        .map(p -> p.getFileName().toString())
                        .sorted()
                        .forEach(System.out::println);
            }

            System.out.println(
                    "nestedListed=" +
                    Files.exists(root.resolve("deep.txt")));
        } finally {
            Files.deleteIfExists(deep);
            Files.deleteIfExists(sub);
            Files.deleteIfExists(a);
            Files.deleteIfExists(b);
            Files.deleteIfExists(root);
        }
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 DirectChildrenDemo.java
java DirectChildrenDemo
~~~

**Stdout:**

~~~text
a.txt
b.log
sub
nestedListed=false
~~~

**Explanation:**

1. `Files.createTempDirectory` creates an isolated test space without hardcoded absolute paths.
2. `Files.createDirectory(sub)` creates the subdirectory.
3. `Files.writeString(...)` creates a file and writes content. **`Files.writeString` is available from Java 11+**, appropriate when running Java 17+.
4. `Files.list(root)` opens a stream listing **only the three direct child entries**.
5. `map(p -> p.getFileName().toString())` turns `Path` into a readable name.
6. `sorted()` ensures stdout lines follow a chosen name order instead of relying on filesystem ordering.
7. `deep.txt` is at `sub/deep.txt`, not `root/deep.txt`, so `nestedListed=false` reinforces that it did not descend.
8. The stream is closed **before deletion** thanks to try-with-resources; the `finally` cleanup runs even if part of the example throws an error.

**Note:** `Files.exists(root.resolve("deep.txt"))` only checks a path at the wrong level, not asserting that `sub/deep.txt` doesn't exist. The deeper file still exists before cleanup. It is the listing `a.txt`, `b.log`, `sub` that demonstrates the single-level scope.

### 4.1. Do Not Predict Natural Order

If you remove `sorted()`, you might see:

~~~text
sub
b.log
a.txt
~~~

or another order. Never assume results follow creation order, alphabetical order, or inode order.

**If you want deterministic output:** sort explicitly before printing or feeding into a report. For case-sensitive filenames, define the comparison rule explicitly instead of assuming `sorted()` satisfies business rules.

## 5. Try-with-Resources Is Mandatory for Proper Usage

Standard example:

~~~java
try (Stream<Path> entries = Files.list(dir)) {
    entries.forEach(System.out::println);
}
~~~

This is an illustrative snippet with an already-assigned `Path dir`.

**Why must you close it?** The stream returned by `Files.list` holds a reference to the **open directory**. By Java's contract, the directory is closed when **the stream is closed**.

Terminal operations such as:

- `forEach`
- `collect`
- `count`
- `findFirst`
- `anyMatch`
- `reduce`
- `toList`

**do not automatically call `close()`** on the stream. They only finish consuming the pipeline.

### 5.1. Wrong Pattern: Forgetting to Close

~~~java
// Anti-pattern:
Files.list(dir)
        .filter(Files::isRegularFile)
        .forEach(System.out::println);
~~~

Results may look fine in small runs, but the directory-backed stream is not reliably closed. Doing this inside a request loop or across many directories risks leaking file handles and causing resource exhaustion errors.

### 5.2. Correct Pattern: Closed Even When Processing Fails

~~~java
try (Stream<Path> entries = Files.list(dir)) {
    entries
            .filter(Files::isRegularFile)
            .forEach(System.out::println);
}
~~~

If `forEach` or the filter throws an exception, try-with-resources still closes the stream. In real applications, combine this with handling `IOException` and `UncheckedIOException` per contract.

### 5.3. Even When Taking Only One Element, You Must Close

~~~java
try (Stream<Path> entries = Files.list(dir)) {
    return entries.findFirst();
}
~~~

This is an **illustrative snippet of a method returning `Optional<Path>`**, not a complete program.

`findFirst()` is a **short-circuit terminal operation**. It can finish before reading the entire directory. Because the stream holds a directory handle, it must still be closed upon early exit.

**Do not rely on the garbage collector or finalization to close handles promptly.** Use `try-with-resources`.

## 6. Lazy Stream, Not an Immutable List

`Files.list` returns a `Stream<Path>` populated as consumed. "Lazy" means the API does not require collecting every entry into a `List<Path>` at stream creation time.

Example:

~~~java
try (Stream<Path> entries = Files.list(dir)) {
    long count = entries.count();
    System.out.println(count);
}
~~~

This is an illustrative snippet. `count` must traverse the necessary entries and is not guaranteed to be O(1).

### 6.1. A Stream Is Consumed Only Once

~~~java
// Anti-pattern:
try (Stream<Path> entries = Files.list(dir)) {
    long count = entries.count();
    entries.forEach(System.out::println); // Invalid.
}
~~~

Once a terminal operation consumes the stream, the pipeline cannot be reused. The second call can throw `IllegalStateException`.

**Solution A:** open a new stream for the new operation (and close each stream).

**Solution B:** if the directory is small/medium and you genuinely need multiple passes, materialize the list before closing:

~~~java
List<Path> children;

try (Stream<Path> entries = Files.list(dir)) {
    children = entries.toList(); // Java 16+
}

System.out.println(children.size());
children.forEach(System.out::println);
~~~

This is a Java 17+ illustrative snippet. `Stream.toList()` was added in **Java 16** and returns an unmodifiable `List`. To compile on Java 8, use `entries.collect(Collectors.toList())`.

### 6.2. List<Path> Is Only a Snapshot of Observed Path Names

Materializing a list helps **close the directory handle and reuse the `Path` objects**. It does not freeze the filesystem. Afterward, files can still be deleted, renamed, or have their contents modified.

**Do not confuse:**
- *A Java `List` snapshot of collected `Path` instances*.
- *An atomic snapshot of the entire directory/filesystem state*.

`Files.list` has **weakly consistent** semantics when the directory changes during traversal, so it is not guaranteed to be an atomic point-in-time snapshot of all entries.

## 7. Filtering Regular Files Only, Subdirectories Only, and by Extension

`Files.list` returns both files and directories; use `filter` to select the kind you want.

### 7.1. Regular Files Only

~~~java
try (Stream<Path> entries = Files.list(dir)) {
    List<Path> regularFiles = entries
            .filter(Files::isRegularFile)
            .toList();
}
~~~

This is a Java 17+ illustrative snippet. `Files.isRegularFile(p)` **may follow symbolic links by default** to inspect the target. If you only want entries that are regular files themselves, without following symlinks, use:

~~~java
.filter(p -> Files.isRegularFile(
        p, LinkOption.NOFOLLOW_LINKS))
~~~

This is an abbreviated snippet requiring `import java.nio.file.LinkOption`.

**Warning:** `Files.isRegularFile` returns `false` when status cannot be determined due to an I/O error; if you need to distinguish "not a regular file" from "cannot read attributes", use `Files.readAttributes` with `BasicFileAttributes` and handle `IOException`.

### 7.2. Subdirectories Only

~~~java
try (Stream<Path> entries = Files.list(dir)) {
    entries
            .filter(Files::isDirectory)
            .forEach(System.out::println);
}
~~~

**No recursion:** this only includes **direct directory entries of `dir`**, without opening them to search deeper levels.

Use `Files.isDirectory(p, LinkOption.NOFOLLOW_LINKS)` if you need to classify entries that are actual directories without treating a symlink to a directory as a directory.

### 7.3. Filtering by Extension

~~~java
try (Stream<Path> entries = Files.list(dir)) {
    entries
            .filter(Files::isRegularFile)
            .filter(p -> p.getFileName()
                    .toString()
                    .endsWith(".txt"))
            .forEach(System.out::println);
}
~~~

This suffix check is **case-sensitive**. A file named `REPORT.TXT` will not match `.txt` directly.

To ignore case as an intentional application rule, convert the name with `toLowerCase(Locale.ROOT)` before checking the suffix. **Do not infer that the host filesystem has the same case-sensitivity behavior as Java `String` comparison.**

## 8. Complete Example: Filtering `.txt`, Classifying, and Counting Direct Children

Save as **DirectFilterDemo.java**:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class DirectFilterDemo {
    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("filter-list-");

        Path x = dir.resolve("x.txt");
        Path z = dir.resolve("z.txt");
        Path log = dir.resolve("b.log");
        Path folder = dir.resolve("docs.txt");

        try {
            Files.createFile(x);
            Files.createFile(z);
            Files.createFile(log);
            Files.createDirectory(folder);

            try (Stream<Path> entries = Files.list(dir)) {
                String names = entries
                        .filter(p -> Files.isRegularFile(
                                p, LinkOption.NOFOLLOW_LINKS))
                        .map(p -> p.getFileName().toString())
                        .filter(name -> name.endsWith(".txt"))
                        .sorted()
                        .collect(Collectors.joining(","));

                System.out.println("txtFiles=" + names);
            }

            try (Stream<Path> entries = Files.list(dir)) {
                System.out.println(
                        "directCount=" + entries.count());
            }

            try (Stream<Path> entries = Files.list(dir)) {
                String categories = entries
                        .map(p -> {
                            String type =
                                    Files.isDirectory(
                                            p,
                                            LinkOption.NOFOLLOW_LINKS)
                                            ? "DIR:"
                                            : Files.isRegularFile(
                                            p,
                                            LinkOption.NOFOLLOW_LINKS)
                                            ? "FILE:"
                                            : "OTHER:";

                            return type + p.getFileName();
                        })
                        .sorted()
                        .collect(Collectors.joining("|"));

                System.out.println("categories=" + categories);
            }
        } finally {
            Files.deleteIfExists(x);
            Files.deleteIfExists(z);
            Files.deleteIfExists(log);
            Files.deleteIfExists(folder);
            Files.deleteIfExists(dir);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 DirectFilterDemo.java
java DirectFilterDemo
~~~

**Stdout:**

~~~text
txtFiles=x.txt,z.txt
directCount=4
categories=DIR:docs.txt|FILE:b.log|FILE:x.txt|FILE:z.txt
~~~

**Explanation:**

1. The root directory contains three files and one directory ending with `.txt`.
2. Filtering with `isRegularFile(..., NOFOLLOW_LINKS)` excludes the `docs.txt` directory even though its name looks like a text file.
3. `endsWith(".txt")` matches `x.txt` and `z.txt`.
4. `count()` counts **direct entries**, yielding 4 rather than 3.
5. With `.sorted()` on the mapped strings, stdout order is deterministic.
6. Each terminal operation uses **a fresh stream, and every stream is closed**.

**Do not combine all three terminal operations on the same stream.** Once consumed, a stream cannot have `count()` called a second time or `forEach()` run on it.

## 9. Files.list vs. Files.walk, Files.find, and DirectoryStream

All four APIs are useful, but they solve different requirements.

| API | Scope | Result type | Resource to close? |
|---|---|---|---|
| **Files.list(dir)** | Direct children of `dir` | `Stream<Path>` | **Yes** |
| **Files.walk(start)** | Entire tree, depth-first recursion | `Stream<Path>` | **Yes** |
| **Files.walk(start, maxDepth)** | Root and descendants up to allowed depth | `Stream<Path>` | **Yes** |
| **Files.find(start, depth, matcher)** | Tree traversal matching on `Path` + attributes | `Stream<Path>` | **Yes** |
| **Files.newDirectoryStream(dir)** | Direct children using `DirectoryStream<Path>` | `DirectoryStream<Path>` | **Yes** |

### 9.1. Common Pitfall: walk(root, 1) Includes root

Given:

~~~text
root/
├── a.txt
└── sub/
    └── deep.txt
~~~

**Files.list(root)** contains elements:

~~~text
a.txt
sub
~~~

**Files.walk(root, 1)** contains:

~~~text
root
a.txt
sub
~~~

**Files.walk(root)** or `Files.walk(root, Integer.MAX_VALUE)` descends into `sub/deep.txt` via tree traversal.

**Do not treat `Files.walk(root, 1)` as completely identical to `Files.list(root)`**: `walk` includes `root` itself and has different metadata-reading/traversal policies.

### 9.2. Files.find

`Files.find(start, maxDepth, (path, attrs) -> ...)` traverses the tree with a filter using `BasicFileAttributes`. Use it when searching for files by type, size, or attribute-based conditions rather than listing a single level.

**No need for `Files.find` if the task is simply showing direct child names**. `Files.list` is the simpler choice.

### 9.3. Files.newDirectoryStream

`Files.newDirectoryStream(dir)` returns a `DirectoryStream<Path>`. It is well suited for iterating entry by entry, even with very large directories. There is an overload accepting a glob such as `newDirectoryStream(dir, "*.java")`.

Like `Files.list`, `DirectoryStream` must be closed with try-with-resources. If you need race-resistant operations on directory entries in high-security environments, also look into `SecureDirectoryStream` when supported by the filesystem provider.

### 9.4. java.io.File.listFiles() Still Exists, but Uses a Different Model

`java.io.File.listFiles()` returns a `File[]` array rather than a lazy `Stream<Path>`, and has different error semantics (for example, it can return `null`). It is **not a removed API**, but when writing new code with NIO `Path`/`Stream`, `Files.list` or `DirectoryStream` is generally more appropriate.

**Do not carry assumptions from `File.listFiles()` over to `Files.list`**: `Files.list` throws `IOException` when the directory cannot be opened, rather than returning `File[]` or `null`.

## 10. Complete Example: Observing Differences Between list and walk

Save as **ListVersusWalkDemo.java**:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class ListVersusWalkDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("list-walk-");
        Path a = root.resolve("a.txt");
        Path sub = root.resolve("sub");
        Path deep = sub.resolve("deep.txt");

        try {
            Files.createFile(a);
            Files.createDirectory(sub);
            Files.createFile(deep);

            try (Stream<Path> paths = Files.list(root)) {
                String value = paths
                        .map(p -> p.getFileName().toString())
                        .sorted()
                        .collect(Collectors.joining(","));

                System.out.println("list=" + value);
            }

            try (Stream<Path> paths = Files.walk(root, 1)) {
                String value = paths
                        .map(p -> p.equals(root)
                                ? "ROOT"
                                : p.getFileName().toString())
                        .sorted()
                        .collect(Collectors.joining(","));

                System.out.println("walkDepth1=" + value);
            }

            try (Stream<Path> paths = Files.walk(root)) {
                long count = paths.count();
                System.out.println("walkAllCount=" + count);
            }
        } finally {
            Files.deleteIfExists(deep);
            Files.deleteIfExists(sub);
            Files.deleteIfExists(a);
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 ListVersusWalkDemo.java
java ListVersusWalkDemo
~~~

**Stdout:**

~~~text
list=a.txt,sub
walkDepth1=ROOT,a.txt,sub
walkAllCount=4
~~~

**Explanation:** Given four Paths `root`, `root/a.txt`, `root/sub`, `root/sub/deep.txt`:

- `list` receives the 2 direct children.
- `walk(root, 1)` receives `root` and the 2 children.
- `walk(root)` receives all 4 Paths.

**Note:** `Files.walk` by default does not follow symbolic links into deeper levels unless `FileVisitOption.FOLLOW_LINKS` is used. With `Files.list`, the listing itself is only one level, so there is no recursion into any entry.

## 11. Handling Listing Order

**No uniform listing order is guaranteed by `Files.list`.** Factors such as the filesystem provider, filesystem type, directory changes, and operating system can affect order.

### 11.1. Sorting Names When Deterministic Output Is Needed

~~~java
try (Stream<Path> entries = Files.list(dir)) {
    entries
            .map(p -> p.getFileName().toString())
            .sorted()
            .forEach(System.out::println);
}
~~~

This sorts `String` values by natural order, not automatically by locale-specific collation order.

If you have names like `A.txt`, `a.txt`, accented characters, or need a user-expected order, consider a specific comparator:

~~~java
Comparator<Path> byName =
        Comparator.comparing(
                p -> p.getFileName().toString());

try (Stream<Path> entries = Files.list(dir)) {
    entries.sorted(byName).forEach(System.out::println);
}
~~~

This snippet requires `import java.util.Comparator`.

### 11.2. Limit Before vs. After Sort Means Different Things

~~~java
entries.limit(10);
~~~

Takes at most 10 entries in the stream's encounter order; **does not promise those are the first ten alphabetically**.

~~~java
entries.sorted(byName).limit(10);
~~~

Must inspect the entire list first to determine the first ten elements according to the comparator, which can take more memory/time on large directories.

**Do not simultaneously demand "top 10 alphabetically" and drop the sort**, and do not claim `limit(10)` is automatically fast when a stateful `sorted()` operation sits ahead of it.

## 12. Hidden Files and Symbolic Links

`Files.list` does not default to "show only non-hidden regular files". It lists **directory entries**, and the program decides how to filter.

### 12.1. Hidden Files

`Files.isHidden(path)` returns `boolean` but **can throw `IOException`** depending on the filesystem provider. The concept of hidden differs across platforms:

- On many Unix systems, a leading dot in the filename is commonly considered hidden.
- On Windows, the hidden attribute follows its own system rules.
- Other providers may have different semantics.

If you only want to exclude **names starting with a dot** as an application rule, use:

~~~java
.filter(p -> !p.getFileName()
        .toString()
        .startsWith("."))
~~~

This is **name filtering**, not the definition of hidden on all systems. If true filesystem semantics are required, use `Files.isHidden` and handle `IOException` appropriately.

### 12.2. Symbolic Links

A symbolic link can appear in the direct children list, but `Files.list(root)` **does not automatically open the link's target directory to recurse**.

When classifying:

~~~java
Files.isSymbolicLink(path);
Files.isDirectory(path);
Files.isDirectory(path, LinkOption.NOFOLLOW_LINKS);
~~~

- `isSymbolicLink` checks whether the entry itself is a link.
- `isDirectory(path)` by default may follow the link to inspect its target.
- `isDirectory(path, NOFOLLOW_LINKS)` inspects the entry itself, helping distinguish a link pointing to a directory from an actual directory.

The same applies to `isRegularFile`.

**Do not write tests requiring symlink creation assuming it is always allowed on Windows or every filesystem.** Some environments restrict privileges for creating symbolic links. The primary runnable examples in this lesson intentionally do not depend on symlink privileges.

### 12.3. Links and Path Safety

`Path.normalize()` only removes syntactically redundant path segments; **it does not check the filesystem or protect against link traversal**. If a directory path comes from user input, enforce clear sandbox/authorization rules, potentially using real-path resolution, link policies, and provider-safe operations.

Do not let users access arbitrary paths on a server simply because the code calls `Files.list` with a superficial name check.

## 13. Handling IOException and UncheckedIOException

`Files.list(Path)` declares `throws IOException` when **opening the directory**. You may encounter:

- Path does not exist (`NoSuchFileException` on supporting providers).
- Path points to a regular file rather than a directory (`NotDirectoryException` is an optional specialized exception depending on provider).
- Access permission errors or other I/O failures.
- Transient issues on the filesystem/network filesystem.

**Do not assume every provider throws the exact same specialized `IOException` subclass**; the documentation notes `NotDirectoryException` is provider-optional.

### 13.1. Errors After the Stream Has Opened

Because the stream is lazy, I/O can fail **during consumption** after `Files.list` has returned. In this case, the Java documentation states that the checked `IOException` is wrapped in **`UncheckedIOException`**, then thrown by the stream operation that triggered access.

~~~java
try (Stream<Path> entries = Files.list(dir)) {
    entries.forEach(System.out::println);
} catch (IOException ex) {
    System.err.println("Could not open directory: "
            + ex.getMessage());
} catch (UncheckedIOException ex) {
    System.err.println("Failed while listing: "
            + ex.getCause());
}
~~~

This is an illustrative snippet inside a method with a valid `Path dir` and appropriate imports.

**Do not catch only `IOException` and assume all traversal errors are handled.** `UncheckedIOException` is a `RuntimeException` and requires its own policy when a lazy pipeline hits I/O failures.

If inside a lambda you call `Files.size(p)` or `Files.readAttributes(p, ...)` (APIs with checked `IOException`), you must handle/propagate those errors according to their semantics. `Stream.filter` does not allow throwing checked `IOException` directly without a suitable wrapper.

### 13.2. Do Not Mask Every Error with a Default Value

An anti-pattern:

~~~java
// Anti-pattern:
try (Stream<Path> entries = Files.list(dir)) {
    return entries.count();
} catch (IOException ex) {
    return 0L;
}
~~~

Returning 0 prevents the caller from distinguishing a **truly empty directory** from **missing list permissions** or an I/O failure.

If business logic intends to ignore errors, there must be a clear reason and feedback. In critical APIs, return a domain error, log with context, or surface the failure to the caller.

### 13.3. Error Example When Path Is a File, Not a Directory

Save as **ListErrorDemo.java**:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

public class ListErrorDemo {
    public static void main(String[] args) throws IOException {
        Path file = Files.createTempFile(
                "not-a-directory-", ".txt");

        try {
            try (Stream<Path> ignored = Files.list(file)) {
                System.out.println("unreachable");
            } catch (IOException ex) {
                System.out.println("rejected=true");
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 ListErrorDemo.java
java ListErrorDemo
~~~

**Stdout with a standard JDK filesystem provider:**

~~~text
rejected=true
~~~

**Explanation:** `Files.list` requires a directory path. A regular file does not qualify, so opening the directory stream fails with `IOException` or an appropriate subclass. The program prints only a boolean without depending on a specialized exception class name. On unusual providers, the application still needs to rely on the official contract and check errors properly.

## 14. Empty Directory: Empty Stream, Not null

An existing but empty directory has zero entries:

~~~java
try (Stream<Path> entries = Files.list(emptyDir)) {
    long count = entries.count(); // 0
}
~~~

**`Files.list` does not return `null`** to signal an empty directory. The return value is a stream, and terminal operations can yield 0 or `Optional.empty()` if there are no elements.

Example:

~~~java
try (Stream<Path> entries = Files.list(emptyDir)) {
    Optional<Path> first = entries.findFirst();
    // first.isEmpty() is true on Java 11+.
}
~~~

This is a Java 17+ illustrative snippet. `Optional.isEmpty()` was added in Java 11; when compiling on Java 8, use `!first.isPresent()`.

**Do not infer directory existence from count being greater than 0.** An empty directory still exists and can be completely valid.

## 15. Turning Stream<Path> into Safe Return Data from a Service

A method may want to supply a **list of names** to a caller:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

public class DirectoryNames {
    public static List<String> directNames(Path directory)
            throws IOException {

        try (Stream<Path> entries = Files.list(directory)) {
            return entries
                    .map(p -> p.getFileName().toString())
                    .sorted()
                    .toList();
        }
    }
}
~~~

This is a Java 17+ class (without `main`). `Stream.toList()` was introduced in Java 16; for Java 8 replace it with `.collect(Collectors.toList())`.

**Why is returning `List<String>` better than returning a closed Stream?** The caller receives materialized data, the stream is already closed, and the directory handle has been released.

### 15.1. Anti-pattern: Returning a Stream Inside a try Block

~~~java
// Anti-pattern:
Stream<Path> directChildren(Path dir) throws IOException {
    try (Stream<Path> entries = Files.list(dir)) {
        return entries;  // Closed before the caller uses it!
    }
}
~~~

When returning from the scope, try-with-resources closes the stream. The caller cannot treat it as an open source to traverse.

### 15.2. Returning a Raw Stream Without Specifying Ownership Is Also Risky

~~~java
Stream<Path> directChildren(Path dir) throws IOException {
    return Files.list(dir);
}
~~~

This can be intentional if the API contract states that **the caller must close the stream**. However, if the caller forgets, handles can leak.

For simple public APIs, consider returning a materialized list when size is moderate, or provide a callback/iterator API with clearly managed lifecycle.

**A `Path` object collected into a `List` does not keep the directory stream open**; however, the actual content that the `Path` points to can still change afterward.

## 16. Files.list and Very Large Directories

With hundreds of thousands or millions of entries, distinguish between:

1. **Iterating sequentially and processing each `Path`:** keeps extra memory low.
2. **`.toList()` / `collect(toList())`:** materializes every element, costing memory proportional to entry count.
3. **`.sorted()`** before a terminal operation: generally needs to hold many elements to sort, consuming memory and time.
4. **`.count()`**: may still have to traverse many entries; do not treat it as an O(1) metadata lookup.
5. **`.limit(10)`** without sorting: can stop early, but does not guarantee "the first 10 entries alphabetically".
6. **`newDirectoryStream`**: useful when you want direct iteration management and can use a filename glob filter.

### 16.1. Traversing Without Retaining the Entire List

~~~java
try (Stream<Path> entries = Files.list(dir)) {
    entries
            .filter(Files::isRegularFile)
            .forEach(this::processFile);
}
~~~

This is an illustrative snippet in an instance method that has `processFile(Path)`.

**Warning:** `forEach` runs processing inline in the pipeline and can throw exceptions. If `processFile` retains the `Path` for asynchronous use later, the file may change or be deleted. If processing takes long, the directory stream can hold the handle open for a long time; consider materializing a batch and closing early.

### 16.2. Do Not Assume `parallel()` Is Better

~~~java
// Do not assume this is optimal:
Files.list(dir).parallel().forEach(...);
~~~

Besides **not closing the stream**, filesystem traversal is often bounded by I/O/provider limits and is not guaranteed to improve throughput with a parallel stream. If concurrency is needed, design an executor/concurrency limit, resource management, and error policy tailored to the workload rather than tacking on `.parallel()`.

### 16.3. DirectoryStream for Lifecycle Control

~~~java
try (DirectoryStream<Path> entries =
             Files.newDirectoryStream(dir)) {

    for (Path p : entries) {
        // Process each entry.
    }
}
~~~

Requires `import java.nio.file.DirectoryStream`. `Files.newDirectoryStream(dir, "*.txt")` can filter by filename glob, yet still does not recurse into subdirectories.

## 17. Weak Consistency When a Directory Is Changing

Oracle describes the stream from `Files.list` as **weakly consistent**. That means:

- The stream does not freeze the directory.
- An entry created after the stream is opened **may or may not appear**.
- An entry deleted or renamed during traversal **may produce different observations**.
- There is no guarantee that the full set of elements represents an atomic filesystem snapshot.
- Traversal being "thread-safe" per API description does **not** mean the application gets filesystem transactions.

### 17.1. TOCTOU — Time of Check to Time of Use Gap

Example:

~~~java
try (Stream<Path> entries = Files.list(dir)) {
    entries
            .filter(Files::isRegularFile)
            .forEach(path -> {
                // File may have been deleted between filter and processing!
                process(path);
            });
}
~~~

This is an illustrative snippet with `process(Path)`. If another process modifies the directory, an entry's state can change after `isRegularFile` returns `true`.

When opening files, reading contents, or performing security-sensitive actions, **the actual operation step must handle `IOException`, races, and permission checks per contract**. `Files.list` does not lock entries or guarantee they still exist.

### 17.2. What If You Truly Need a Snapshot?

A `List` of `Path`s collected from `Files.list` is still not a transactional snapshot. If strong consistency is required, you may need to:

- Coordinate writers using locks/protocols within your own application.
- Traverse from a supported filesystem snapshot.
- Use a database or transactional store as the authoritative listing.
- Use `SecureDirectoryStream` when supported by the provider for certain race-resistant operations (not a whole-tree transaction solution).

**Do not conclude `Files.list` creates a snapshot just because you called `collect(toList())`.**

## 18. Practical Application Scenarios

### 18.1. Displaying Uploaded Files in a Directory

~~~java
List<String> names;

try (Stream<Path> entries = Files.list(uploadDir)) {
    names = entries
            .filter(Files::isRegularFile)
            .map(p -> p.getFileName().toString())
            .sorted()
            .toList();
}
~~~

**Production additions needed:** verify view permissions, never let callers pick arbitrary paths, cap result counts, and paginate if directories grow large.

### 18.2. Finding Direct Subdirectories

~~~java
try (Stream<Path> entries = Files.list(projectDir)) {
    List<String> subfolders = entries
            .filter(p -> Files.isDirectory(
                    p, LinkOption.NOFOLLOW_LINKS))
            .map(p -> p.getFileName().toString())
            .sorted()
            .toList();
}
~~~

`NOFOLLOW_LINKS` avoids treating a symlink pointing to a directory as an actual directory, if that matches your policy.

### 18.3. Counting Config Files at the Root Level

~~~java
try (Stream<Path> entries = Files.list(configDir)) {
    long count = entries
            .filter(p -> Files.isRegularFile(
                    p, LinkOption.NOFOLLOW_LINKS))
            .filter(p -> p.getFileName()
                    .toString().endsWith(".properties"))
            .count();
}
~~~

This snippet **counts only config files at the root level**, not `.properties` files inside subdirectories.

### 18.4. Finding the First Filename in Order

~~~java
Optional<String> name;

try (Stream<Path> entries = Files.list(dir)) {
    name = entries
            .map(p -> p.getFileName().toString())
            .sorted()
            .findFirst();
}
~~~

Here `sorted().findFirst()` gets the smallest name in natural `String` order, **unlike** `.findFirst()` alone on a stream with no guaranteed listing order.

### 18.5. Glob Filtering Interface

If users want only `*.json` entries, you can use `Files.newDirectoryStream(dir, "*.json")` or `Files.list(dir).filter(...)` with a dedicated matcher. When using globs, know that they match against names/`Path` per the specific API and filesystem provider; do not assume every glob pattern is Java regex.

## 19. Filesystems, Permissions, and Security

When a path originates from an HTTP parameter or user input, `Files.list` can leak system filenames. You must:

- **Authenticate and authorize** before listing.
- Restrict the allowed root directory.
- Validate/constrain user-specified paths.
- Define a policy for symbolic links.
- Do not rely solely on `String.startsWith` to verify a path lies within a root; use Path-aware checks and account for symlinks/TOCTOU.
- Limit the number of returned entries, especially for huge directories.
- Do not log or return absolute paths or sensitive filenames unnecessarily.
- Handle files disappearing or permissions changing between listing and reading.

**`Path.normalize()` is a syntactic transformation, not a security guarantee**: a symlink can point outside the root even if the `Path` name is normalized. For high-assurance operations, design authorization and filesystem operations around appropriate provider/OS mechanisms.

### 19.1. Files.isReadable Does Not Prove the Next Operation Will Succeed

Like `Files.exists`, status checks can go stale immediately. Do not check and then assume the file remains unchanged; handle errors on the real I/O operation.

## 20. Common Mistakes to Avoid

1. **Mistaking `Files.list` for recursive traversal.** It lists only one level.
2. **Thinking the stream includes the root directory itself.** `Files.list` contains only entries inside; `Files.walk` includes `start`.
3. **Forgetting try-with-resources.** Directory handles can leak.
4. **Believing terminal operations auto-close.** `forEach`, `count`, `collect`, and `findFirst` do not guarantee closing.
5. **Returning a closed stream from inside try-with-resources.** The caller cannot use an open pipeline.
6. **Returning a raw stream without specifying that the caller must close it.** Easy resource leak.
7. **Consuming a `Stream` twice.** Open a new stream or materialize and reuse.
8. **Assuming alphabetical order.** Use `.sorted()` with an explicit policy.
9. **Using `.limit(10)` and advertising "first 10 files alphabetically".** Without sorting, there is no guarantee.
10. **Using `sorted().limit(10)` thinking only 10 entries are read.** Sorting may have to read many entries.
11. **Using `.toList()` on massive directories without checking memory.** Can consume excessive RAM.
12. **Calling `Files.list` and thinking file contents were read.** The stream holds only `Path` objects.
13. **Using `getFileName()` and losing directory context when opening files.** Keep the original `Path` for file operations.
14. **Counting files with `.count()` without filtering out directories.** `count` counts every direct entry.
15. **Filtering only by `.txt` suffix without checking file type.** A directory can also be named `docs.txt`.
16. **Assuming hidden files are always excluded.** `Files.list` has no default hidden filter.
17. **Assuming symbolic links are always excluded.** They can be returned as entries; classification needs an explicit policy.
18. **Using `Files.isRegularFile` thinking I/O errors always throw `IOException`.** The method can return `false` when undetermined.
19. **Catching `IOException` on open while forgetting `UncheckedIOException` during lazy traversal.**
20. **Masking I/O errors by returning an empty list.** Callers cannot distinguish errors from an empty directory.
21. **Assuming the list is an atomic snapshot while a writer is active.** The stream is weakly consistent.
22. **Checking `exists`/`isRegularFile` and failing to handle errors in subsequent usage.** Subject to TOCTOU.
23. **Using `Files.walk(root, 1)` instead of `list` without handling `root`.** `walk` includes `root`.
24. **Copying newer API syntax into a project targeting Java 8.** `Files.writeString` is Java 11+, `Stream.toList` is Java 16+, `Path.of` is Java 11+.
25. **Switching to a parallel stream without managing lifecycle and I/O.** Not guaranteed to improve performance.
26. **Deleting a temporary directory before closing the stream.** Can cause handle issues depending on OS, especially on Windows.
27. **Creating test fixtures inside real user directories.** Use `Files.createTempDirectory` and clean up only created entries.
28. **Using `String` paths for access control.** Use Path-aware/real-path policies and prevent symlink traversal.
29. **Thinking `newDirectoryStream(dir)` is recursive.** It also lists direct directory entries only.
30. **Calling `Files.list` in a hot request loop and forgetting to bound result counts.** Can exhaust file handles, I/O, and memory.

## 21. Production Code Checklist

- [ ] Input is a valid **directory `Path`** and authorized for access.
- [ ] Only **direct children** are desired, not recursive traversal.
- [ ] Uses `try (Stream<Path> stream = Files.list(dir))`.
- [ ] Handles `IOException` when opening the directory and `UncheckedIOException` during consumption if needed.
- [ ] Stream is not used after a terminal operation or after close.
- [ ] When returning results to a caller, ownership and materialization are cleanly defined.
- [ ] If stable names are needed for display/tests, explicitly sorted.
- [ ] Filters regular files/directories/links properly, considering `NOFOLLOW_LINKS`.
- [ ] Distinguishes a directory ending in `.txt` from a `.txt` regular file.
- [ ] Explicitly decides whether to include or exclude hidden entries.
- [ ] Evaluates large directories before calling `.sorted()` or `.toList()`.
- [ ] Does not treat the `Path` list as an atomic snapshot while the filesystem changes.
- [ ] When processing entries after listing, handles deleted/renamed files and permission changes.
- [ ] For user-provided paths, enforces authorization and an appropriate symlink policy.
- [ ] Tests use temporary directories and close streams before cleanup.
- [ ] Snippets match the project's JDK: Java 8 core, Java 11+ `writeString`, Java 16+ `toList`.
- [ ] No assumptions about native directory listing order.

## 22. Practice Exercises

### Exercise 1 — Direct Children

Create the structure:

~~~text
sandbox/
├── readme.md
├── settings.json
└── nested/
    └── hidden-inside.txt
~~~

Write a single `Files.list(sandbox)` call and print names alphabetically. Predict the element count and explain why `nested/hidden-inside.txt` is absent from the output.

### Exercise 2 — Regular Files Only

Create file `report.txt` and directory `backup.txt` directly inside a root directory. Use `Files.isRegularFile(..., LinkOption.NOFOLLOW_LINKS)` so only `report.txt` is accepted.

### Exercise 3 — Closing the Stream

Write a method `List<String> directFileNames(Path dir)` using try-with-resources and `.toList()` compiling on Java 17+. Explain why returning a closed `Stream` is bad practice.

### Exercise 4 — Counting Direct Entries

A directory has 3 files and 2 subdirectories. What number does `Files.list(dir).count()` yield? How must the pipeline change to count only regular files?

### Exercise 5 — Files.list vs. Files.walk

Compare the elements of `Files.list(root)`, `Files.walk(root, 1)`, and `Files.walk(root)` on a 3-level-deep tree. Which API includes `root` itself?

### Exercise 6 — Ordering

A directory has `z.txt`, `a.txt`, and `m.txt`. Is it valid to assert `Files.list` returns them in alphabetical order? How should the test be fixed?

### Exercise 7 — Lazy Errors

A filesystem provider hits an I/O error after the stream has been returned and while iterating. Which exception should be handled at stream creation and which during consumption?

### Exercise 8 — Weak Consistency

A producer creates a new file while a reader is traversing `Files.list`. Is the new file guaranteed to appear? Why not?

### Exercise 9 — Symlinks

If `link-to-directory` is a symbolic link inside a directory, explain the difference between `Files.isDirectory(path)` and `Files.isDirectory(path, NOFOLLOW_LINKS)`.

### Exercise 10 — Large Listings

Compare memory usage of `.forEach(...)` and `.sorted().toList()` on a directory with millions of entries. What happens if `.limit(10)` is placed after `.sorted()`?

### Exercise 11 — Safe Paths

Explain why `Path.normalize()` and `Files.exists()` do not by themselves prevent symlink traversal or TOCTOU when a user specifies a directory to list.

### Exercise 12 — Handling Changing Files

An API obtains a file list and then reads their contents one by one. The second file is deleted between the two steps. Write a strategy to catch `IOException`, report that it is gone, and avoid leaking streams.

## 23. Self-Check Questions

**1. What type does `Files.list(dir)` return?** — `Stream<Path>`.

**2. Is it recursive?** — No, only one level.

**3. Does it return `dir` itself?** — No.

**4. Does it return direct subdirectories?** — Yes, as `Path` entries; it does not descend into their contents.

**5. Does it exclude hidden files by default?** — No.

**6. Does it sort by name by default?** — No guarantee.

**7. Why use try-with-resources?** — To close the stream and the directory handle.

**8. Does `count()` close the stream automatically?** — There is no guarantee of automatic resource closure.

**9. What can `findFirst()` return for an empty directory?** — `Optional.empty()`.

**10. Can you reuse a stream after `count()`?** — No.

**11. Can `.toList()` be used for Java 8?** — No; `Stream.toList` is from Java 16. Use `Collectors.toList` in Java 8.

**12. Has `Files.writeString` existed since Java 8?** — No, since Java 11.

**13. Has `Path.of` existed since Java 8?** — No, since Java 11; Java 8 has `Paths.get(...)`.

**14. How do `Files.list` and `Files.walk(root,1)` differ?** — `walk` includes `root`, whereas `list` includes only direct children.

**15. Does `Files.walk` descend deeply by default?** — Yes, if depth is unlimited and accessible.

**16. Does `Files.list` return file contents?** — No, it returns `Path`s.

**17. What does `p.getFileName()` return?** — The final name component of the `Path`.

**18. Can `Files.isRegularFile` follow symlinks by default?** — Yes; `NOFOLLOW_LINKS` changes this behavior.

**19. Does `Files.isHidden` have the exact same meaning on Windows and Unix?** — No; it depends on the filesystem/provider.

**20. Does a directory named `docs.txt` pass an `endsWith(".txt")` filter?** — Yes if filtering only by name; you need `isRegularFile` to exclude it.

**21. What does `Files.list` throw if it cannot open the directory?** — `IOException` or an appropriate subclass.

**22. What happens if I/O fails while consuming the stream?** — It can throw `UncheckedIOException`.

**23. What does weakly consistent mean?** — The stream does not freeze the directory; concurrent changes may or may not be reflected.

**24. Does `Files.list` create an atomic filesystem snapshot?** — No.

**25. Is `Files.newDirectoryStream` recursive?** — No, also direct children only.

**26. Can `sorted().limit(10)` use more memory than `limit(10)`?** — Yes, because sorting needs to inspect many elements.

**27. If `Files.list` returns a list of names and a file is then deleted, is the `Path` still guaranteed valid to read?** — Not guaranteed; subsequent read operations can fail.

**28. Are `File.listFiles` and `Files.list` completely identical?** — No; they differ in API, return values, and error/lifecycle semantics.

**29. What should you consider when directories are large?** — Avoid unbounded materializing/sorting, process sequentially/in batches, and close handles early.

**30. Can you list a user-entered folder without permission checks?** — No; authorization and path validation are required.

## 24. Summary

**`Files.list(Path)` is the current API for listing directory entries located one level directly below a directory.** It is simple and integrates well with the Stream API, with three key characteristics to keep in mind together:

- **Non-recursive:** retrieves only direct children; excludes root and deeper levels.
- **Resource-backed:** always use try-with-resources for `Stream<Path>`, even when calling `count`, `collect`, or `findFirst`.
- **Not an atomic snapshot:** results are lazy and weakly consistent, with no guaranteed native ordering when the directory changes.

Good habits:

1. Use `Path.getFileName()` when you need the name; keep the full `Path` when operating on files.
2. Sort explicitly for deterministic output/tests.
3. Filter entry types with `Files.isRegularFile`/`isDirectory`; specify symlink behavior with `NOFOLLOW_LINKS`.
4. Handle `IOException` on open and `UncheckedIOException` during traversal.
5. Do not reuse streams; materialize if you need results after closing.
6. Choose `Files.walk` for recursive traversal, and `newDirectoryStream` for direct iteration/globs.
7. For user-supplied paths, design authorization, symlink-traversal protection, and TOCTOU handling.
8. For large directories, control memory/handles and avoid unbounded `.sorted().toList()`.

### Official Oracle Documentation

- [Files — Java SE 26: list(Path), walk, find, isDirectory, isRegularFile](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html)
- [Path — Java SE 26: resolve, getFileName, relativize, toRealPath](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Path.html)
- [Stream — Java SE 26: terminal operations and close](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
- [DirectoryStream — Java SE 26: iterate entries, glob, and resource lifecycle](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/DirectoryStream.html)
- [LinkOption — Java SE 26: NOFOLLOW_LINKS](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/LinkOption.html)
- [UncheckedIOException — Java SE 26: wrapping I/O errors](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/UncheckedIOException.html)
- [BasicFileAttributes — Java SE 26: entry types and metadata](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/attribute/BasicFileAttributes.html)
