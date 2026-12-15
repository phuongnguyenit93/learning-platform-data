# Walking a File Tree with `Files.walkFileTree` in Java (Java 7+)

> **Scope:** `java.nio.file.Files.walkFileTree` is an NIO.2 API introduced in **Java 7** and remains the right tool in Java 17+ for traversing a directory tree depth-first, processing each file/directory, controlling which branches to skip, limiting depth, and handling I/O errors. This lesson focuses on using `FileVisitor`/`SimpleFileVisitor`, callbacks, and `FileVisitResult`, without delving into legacy APIs. The standalone runnable programs below target **JDK 17**; `Path.of` and `Files.writeString/readString` were added in Java 11, while the core `walkFileTree`, `Path`, and `FileVisitor` have existed since Java 7.

## 1. When Do You Need to Walk a File Tree?

A **file tree** consists of a root directory, subdirectories, and the files inside them. When you only need to list **direct** entries of a directory, `Files.list(...)` suffices. However, when you need to inspect subdirectories as well, you may need **recursive** traversal:

```text
project/
  README.md
  src/
    main/
      App.java
    test/
      AppTest.java
  build/
    app.class
```

Example questions:

- How many `.java` regular files are under `src`?
- What is the total size of regular files in a tree?
- Should we **skip** the `build` directory when gathering source statistics?
- How do we copy a tree to another directory while preserving the name hierarchy?
- If reading an entry's metadata fails, should we stop or continue?
- How do we traverse at most two levels deep without descending further?

`walkFileTree` handles the **navigation and event notification** part of that process. Whenever it encounters a directory or file, the API calls the corresponding callback method. The application decides what to do with the current item and returns a `FileVisitResult` to direct the next step.

**Never assume "every entry is a regular file".** You can encounter directories, symbolic links, special files, and I/O failures. `BasicFileAttributes` helps classify the entry type before applying calculations or operations.

## 2. Core API and Common Imports

There are two core overloads:

```java
Files.walkFileTree(Path start, FileVisitor<? super Path> visitor);

Files.walkFileTree(
        Path start,
        Set<FileVisitOption> options,
        int maxDepth,
        FileVisitor<? super Path> visitor
);
```

These are **abbreviated call/signature references for learning**, not two methods you need to define yourself. In Java SE 17 they belong to `java.nio.file.Files`.

| Parameter | Role | Things to Note |
| --- | --- | --- |
| `start` | Starting point for traversal | A `Path` reference; may be a file or a directory |
| `visitor` | Object receiving events | Often an anonymous class extending `SimpleFileVisitor<Path>` |
| `options` | Traversal options | Most notable is `FOLLOW_LINKS` |
| `maxDepth` | Maximum levels from `start` | Root is depth 0; must be non-negative |
| Return value | `Path start` on normal completion | Not a result list; results are collected by the visitor |

Imports needed for most tasks:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.FileVisitResult;
import java.nio.file.FileVisitOption;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.EnumSet;
```

**A simple traversal:**

```java
Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
    @Override
    public FileVisitResult visitFile(Path file, BasicFileAttributes attrs)
            throws IOException {
        System.out.println(file);
        return FileVisitResult.CONTINUE;
    }
});
```

This is a **snippet** inside a method with `throws IOException`, `Path root`, and appropriate imports. It prints visited files/entries as dictated by the API callbacks; sibling ordering is not guaranteed to be the same across operating systems. By default, **it does not follow symbolic links**.

### 2.1. Why Use `SimpleFileVisitor`?

`FileVisitor<T>` is an interface with **four methods** that any implementing class must define. `SimpleFileVisitor<T>` provides sensible default behavior so you only override the callbacks you need.

For example, if you only want file statistics, you usually only override `visitFile`; the default callbacks continue through directories. When an I/O error occurs, `SimpleFileVisitor` by default **rethrows the exception** in `visitFileFailed` and in `postVisitDirectory` if `exc` is non-null. Thus it **does not silently discard errors**.

For tasks needing a custom error-handling policy, override `visitFileFailed` and/or `postVisitDirectory`.

### 2.2. `Path.of` and Java 7

The snippets below use `Path.of(...)` because they target Java 17. If writing a program that must stay compatible with **Java 7**, construct `Path`s with `java.nio.file.Paths.get(...)`:

```java
Path path = java.nio.file.Paths.get("data", "reports");
```

`Path.of(...)` appeared in Java 11. Changing how `Path` is constructed does not affect the currency of `walkFileTree` from Java 7.

## 3. Traversal Model: Depth-First Walk

`walkFileTree` performs a **depth-first traversal**: upon encountering a directory, it can descend into child entries before completing the callback for that directory.

A walk through a simple branch:

```text
root/
  sub/
    inner/
      item.txt
```

Events if the visitor continues at every step:

```text
preVisitDirectory(root)
  preVisitDirectory(sub)
    preVisitDirectory(inner)
      visitFile(item.txt)
    postVisitDirectory(inner)
  postVisitDirectory(sub)
postVisitDirectory(root)
```

Key characteristics:

1. `preVisitDirectory` is called **before** the directory's entries are traversed.
2. `visitFile` is called when a file/entry with readable attributes is visited; a directory at the `maxDepth` limit is also passed to `visitFile`.
3. `postVisitDirectory` is called **after** traversing the directory's entries finishes or terminates early per API semantics, provided the directory was opened/traversed as specified.
4. `visitFileFailed` receives cases where the API could not read attributes/open a directory, or certain other traversal errors.
5. **The order among sibling entries at the same level is not guaranteed.** Do not write logic assuming `a.txt` is always visited before `b.txt`.

If the program needs results sorted by name, **collect and sort** after traversal; do not assume the filesystem supplies that order.

## 4. The Four Callbacks of `FileVisitor`

A complete visitor has four overridable callbacks:

| Callback | When Called | Key Parameters | Common Uses |
| --- | --- | --- | --- |
| `preVisitDirectory(Path dir, BasicFileAttributes attrs)` | Before traversing directory contents | Directory path and attributes | Create matching target directory, pre-log, skip branch |
| `visitFile(Path file, BasicFileAttributes attrs)` | When visiting a file/entry with read attributes | Path and attributes | Count, filter by extension, check size |
| `visitFileFailed(Path file, IOException exc)` | When an entry cannot be visited | Path and I/O error | Rethrow, record and continue, or stop per policy |
| `postVisitDirectory(Path dir, IOException exc)` | After traversing directory or when iteration stops early | Path and directory traversal error if any | Finalize post-processing, check errors, delete directory |

### 4.1. `preVisitDirectory`

Typically used to:
- Record "entering" a directory.
- Create the corresponding destination directory during a **tree copy**.
- Return `SKIP_SUBTREE` if the directory does not need to be traversed.
- Stop if encountering a scope the application is not permitted to continue into.

If the method returns `CONTINUE`, the walker inspects the directory's entries. If it returns `SKIP_SUBTREE`, child entries are not visited and `postVisitDirectory` is not called for the skipped directory. If it returns `SKIP_SIBLINGS` from `preVisitDirectory`, both that subtree and remaining siblings at that level are skipped.

### 4.2. `visitFile`

This method receives `BasicFileAttributes attrs`. Example:

```java
@Override
public FileVisitResult visitFile(Path file, BasicFileAttributes attrs) {
    if (attrs.isRegularFile() && file.toString().endsWith(".txt")) {
        System.out.println(file + " bytes=" + attrs.size());
    }
    return FileVisitResult.CONTINUE;
}
```

This is a **snippet inside a `SimpleFileVisitor<Path>` class**, not a standalone program.

`attrs.isRegularFile()` prevents treating every entry as a regular file. `attrs.size()` is the size from metadata read at traversal time; the file may change afterward. When comparing paths or extensions, pay attention to filename and extension rules per application; do not assume all operating systems handle case sensitivity identically.

### 4.3. `visitFileFailed`

The default `SimpleFileVisitor` **rethrows the I/O error**. For best-effort statistics, you can explicitly log the error and continue:

```java
@Override
public FileVisitResult visitFileFailed(Path file, IOException exc) {
    System.err.println("Could not inspect: " + file.getFileName());
    return FileVisitResult.CONTINUE;
}
```

This is a **snippet**; consider sensitivity when logging paths. A `CONTINUE` policy may be acceptable for a report saying "skipped 2 entries due to errors", yet it is **inappropriate** if the application requires a complete audit for verification or compliance.

### 4.4. `postVisitDirectory`

This method receives `IOException exc`, which is `null` if iteration completed normally. A fail-fast approach:

```java
@Override
public FileVisitResult postVisitDirectory(Path dir, IOException exc)
        throws IOException {
    if (exc != null) throw exc;
    return FileVisitResult.CONTINUE;
}
```

This is a snippet. For a **tree deletion** operation, the post-visit callback is usually needed because child entries must be deleted before the directory is empty; however, deleting data is dangerous and must never be applied casually just because you saw a traversal example. In this lesson, the programs delete only temporary resources **created by the test itself**.

## 5. Program 1: Traversing and Summarizing Files, Directories, and Sizes

Save as `WalkTreeSummaryDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.*;

public class WalkTreeSummaryDemo {
    static String name(Path root, Path path) {
        Path relative = root.relativize(path);
        String s = relative.toString().replace('\\', '/');
        return s.isEmpty() ? "." : s;
    }

    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("tree-summary-");
        Path docs = root.resolve("docs");
        Path cache = root.resolve("cache");
        Path note = docs.resolve("a.txt");
        Path bytes = cache.resolve("b.bin");
        Path readme = root.resolve("readme.txt");
        try {
            Files.createDirectory(docs);
            Files.createDirectory(cache);
            Files.writeString(note, "hello", StandardCharsets.UTF_8);
            Files.write(bytes, new byte[] {1, 2});
            Files.writeString(readme, "R", StandardCharsets.UTF_8);

            List<String> folders = new ArrayList<>();
            List<String> files = new ArrayList<>();
            long[] bytesTotal = {0};
            Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult preVisitDirectory(Path dir, BasicFileAttributes attrs) {
                    folders.add(name(root, dir));
                    return FileVisitResult.CONTINUE;
                }

                @Override
                public FileVisitResult visitFile(Path file, BasicFileAttributes attrs) {
                    if (attrs.isRegularFile()) {
                        files.add(name(root, file));
                        bytesTotal[0] += attrs.size();
                    }
                    return FileVisitResult.CONTINUE;
                }
            });
            Collections.sort(folders);
            Collections.sort(files);
            System.out.println("dirs=" + folders);
            System.out.println("files=" + files);
            System.out.println("fileCount=" + files.size());
            System.out.println("totalBytes=" + bytesTotal[0]);
        } finally {
            Files.deleteIfExists(note);
            Files.deleteIfExists(bytes);
            Files.deleteIfExists(readme);
            Files.deleteIfExists(docs);
            Files.deleteIfExists(cache);
            Files.deleteIfExists(root);
        }
    }
}
```

Compile and run with JDK 17:

```bash
javac -encoding UTF-8 --release 17 WalkTreeSummaryDemo.java
java WalkTreeSummaryDemo
```

Stdout **verified with the actual program**:

```text
dirs=[., cache, docs]
files=[cache/b.bin, docs/a.txt, readme.txt]
fileCount=3
totalBytes=8
```

### 5.1. Why Is the Output Deterministic?

- The test creates a **dedicated temporary directory** and reads no real user directories.
- The root directory is represented as `"."` when `root.relativize(root)` returns an empty `Path`, avoiding printing a random temp name suffix.
- For display, the code replaces `\` with `/`; that is output formatting, **not how paths are built for the filesystem**.
- Lists are sorted via `Collections.sort` **after traversal**; `walkFileTree` does not guarantee sibling order.
- The demo creates three regular files: `readme.txt` = 1 byte, `a.txt` containing `hello` = 5 bytes, `b.bin` = 2 bytes. Total = **8 bytes**.
- The directories `root`, `docs`, and `cache` are recorded in `preVisitDirectory` and are not counted as regular files.
- `finally` cleans up the exact temporary files and directories created by the demo, rather than executing a recursive delete on arbitrary input.

### 5.2. Why Use `BasicFileAttributes` Instead of Always Calling `Files.size(file)`?

`walkFileTree` has already read `BasicFileAttributes` to inspect the current item and passes them into `visitFile`. Using `attrs.size()` avoids an extra metadata query when the needed information is already available. Still, attributes reflect a **point-in-time observation**; if another program modifies the file right afterward, the result is not an atomic snapshot of the entire tree.

If computing sizes that **could exceed `long`**, consider overflow as well. The demo uses a `long[]` for convenient mutation from an anonymous visitor; it is not a synchronized counter for multithreaded environments.

## 6. Program 2: Observing the Callback Lifecycle

To produce output independent of sibling ordering, the demo creates a tree with **only one branch**:

```text
root/
  sub/
    inner/
      item.txt
```

Save as `WalkTreeCallbacksDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.*;

public class WalkTreeCallbacksDemo {
    static String rel(Path root, Path item) {
        String text = root.relativize(item).toString().replace('\\', '/');
        return text.isEmpty() ? "." : text;
    }

    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("tree-events-");
        Path sub = root.resolve("sub");
        Path inner = sub.resolve("inner");
        Path file = inner.resolve("item.txt");
        try {
            Files.createDirectory(sub);
            Files.createDirectory(inner);
            Files.writeString(file, "x", StandardCharsets.UTF_8);

            List<String> events = new ArrayList<>();
            Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult preVisitDirectory(Path dir, BasicFileAttributes attrs) {
                    events.add("pre:" + rel(root, dir));
                    return FileVisitResult.CONTINUE;
                }

                @Override
                public FileVisitResult visitFile(Path item, BasicFileAttributes attrs) {
                    events.add("file:" + rel(root, item));
                    return FileVisitResult.CONTINUE;
                }

                @Override
                public FileVisitResult postVisitDirectory(Path dir, IOException exc)
                        throws IOException {
                    if (exc != null) throw exc;
                    events.add("post:" + rel(root, dir));
                    return FileVisitResult.CONTINUE;
                }
            });
            System.out.println("events=" + events);
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(inner);
            Files.deleteIfExists(sub);
            Files.deleteIfExists(root);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 WalkTreeCallbacksDemo.java
java WalkTreeCallbacksDemo
```

Verified stdout:

```text
events=[pre:., pre:sub, pre:sub/inner, file:sub/inner/item.txt, post:sub/inner, post:sub, post:.]
```

**Reading the output:**

- `pre:.` begins the walk at the root.
- `pre:sub` and `pre:sub/inner` occur **before** the visitor visits files beneath them.
- `file:sub/inner/item.txt` occurs when reaching the regular file.
- `post:sub/inner`, `post:sub`, and `post:.` occur **in reverse entry order** as each subtree finishes.

This resembles tree traversal with **preorder on entering directories** and **postorder on finishing directories**. Do not infer that `postVisitDirectory` is always called for every directory if the visitor previously returned `SKIP_SUBTREE` or `TERMINATE`.

## 7. `FileVisitResult`: Controlling the Traversal Path

`FileVisitor` returns one of four values from the enum `java.nio.file.FileVisitResult`:

| Value | Typical Meaning | Most Important Where |
| --- | --- | --- |
| `CONTINUE` | Continue normally | All callbacks |
| `SKIP_SUBTREE` | Do not enter entries of the current directory | `preVisitDirectory` |
| `SKIP_SIBLINGS` | Skip remaining sibling entries at the same level | E.g., `visitFile` or `preVisitDirectory` |
| `TERMINATE` | Terminate the entire traversal | When enough results are found or on stop policy |

**Important nuances from the Javadoc:**

1. `SKIP_SUBTREE` **only has special meaning** when returned from `preVisitDirectory`. In other callbacks, it is treated as `CONTINUE`.
2. `SKIP_SIBLINGS` from `preVisitDirectory` also skips the current subtree, and `postVisitDirectory` is not called for the skipped directory.
3. `SKIP_SIBLINGS` does not mean **stop the entire tree**; it affects remaining siblings in the current directory context.
4. `TERMINATE` stops the entire traversal. If the visitor wants to signal an error the caller must know about, **throw an exception** rather than returning `TERMINATE` and letting the caller think the walk completed fully.

### 7.1. Skipping `build`/`cache` Directories

```java
@Override
public FileVisitResult preVisitDirectory(Path dir, BasicFileAttributes attrs) {
    Path name = dir.getFileName();
    if (name != null && name.toString().equals("build")) {
        return FileVisitResult.SKIP_SUBTREE;
    }
    return FileVisitResult.CONTINUE;
}
```

This is a **snippet** inside `SimpleFileVisitor<Path>`. It skips entering any directory whose final name is `build`, even across multiple levels. If you only want to skip one specific branch, compare the **exact `Path`** instead of matching any identically named directory.

Note: skipping a branch does not mean "its files were checked and confirmed safe"; it means the files underneath were **never visited**.

### 7.2. Stopping After Finding a File

```java
@Override
public FileVisitResult visitFile(Path file, BasicFileAttributes attrs) {
    if (attrs.isRegularFile() &&
            file.getFileName().toString().equals("wanted.txt")) {
        found[0] = file;
        return FileVisitResult.TERMINATE;
    }
    return FileVisitResult.CONTINUE;
}
```

This is a snippet with `Path[] found` already defined. Returning `TERMINATE` fits "finding a single match is enough". If you need **all** files with that name, continue traversing without stopping early.

### 7.3. `SKIP_SIBLINGS` Is Not `SKIP_SUBTREE`

Suppose a directory currently holds multiple sibling files: when the visitor returns `SKIP_SIBLINGS` from the first `visitFile`, remaining siblings at that level are skipped. Traversal can continue at the parent level as appropriate. Conversely, `SKIP_SUBTREE` is returned from `preVisitDirectory` to avoid entering **descendants of that directory** while still allowing other sibling directories to be traversed.

**Do not assign full-stop meaning to `SKIP_SIBLINGS`.** To stop the whole traversal, use `TERMINATE`.

## 8. Limiting Depth with the `maxDepth` Overload

Multi-parameter form:

```java
Files.walkFileTree(
        root,
        EnumSet.noneOf(FileVisitOption.class),
        1,
        visitor
);
```

This is a snippet with `root` and `visitor` already available. `EnumSet.noneOf(...)` means `FOLLOW_LINKS` is not enabled, and `maxDepth=1` allows visiting `root` at **depth 0** and direct entries of `root` at **depth 1**.

**An important detail often overlooked:** upon reaching the depth limit, if an entry is a **directory**, `walkFileTree` invokes `visitFile` for that directory instead of descending and calling `preVisitDirectory`. Therefore, when using a depth limit, **`visitFile` does not guarantee that attributes represent a regular file**.

Example:

```java
@Override
public FileVisitResult visitFile(Path file, BasicFileAttributes attrs) {
    if (attrs.isDirectory()) {
        // Directory at maxDepth visited as an entry without descending further.
    } else if (attrs.isRegularFile()) {
        // Regular file.
    }
    return FileVisitResult.CONTINUE;
}
```

This is a snippet inside `SimpleFileVisitor<Path>`. A program gathering file statistics should include the `attrs.isRegularFile()` condition.

### 8.1. Depth 0 and Valid Bounds

- `maxDepth=0` inspects only `start`; if `start` is a directory, `visitFile` may receive `start` itself at the limit.
- `maxDepth=1` inspects `start` and direct entries of `start`.
- `maxDepth=2` adds one more level of descendants.
- Use `Integer.MAX_VALUE` to traverse as deep as the API representation allows.
- Negative `maxDepth` is invalid and throws `IllegalArgumentException`.

Do not confuse **depth** with total entry count: `maxDepth=1` can still visit millions of files if `root` has millions of direct children. If total work must be bounded, count entries yourself and return `TERMINATE` or apply an appropriate timeout/business limit.

## 9. Program 3: `SKIP_SUBTREE`, `maxDepth`, `SKIP_SIBLINGS`, `TERMINATE`

Save as `WalkTreeControlDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.*;

public class WalkTreeControlDemo {
    static String rel(Path root, Path path) {
        return root.relativize(path).toString().replace('\\', '/');
    }

    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("tree-control-");
        Path keep = root.resolve("keep");
        Path ignored = root.resolve("ignored");
        Path one = keep.resolve("one.txt");
        Path hidden = ignored.resolve("hidden.txt");
        Path top = root.resolve("top.txt");
        Path onlyFiles = Files.createTempDirectory("tree-siblings-");
        Path a = onlyFiles.resolve("a.txt");
        Path b = onlyFiles.resolve("b.txt");
        Path c = onlyFiles.resolve("c.txt");
        try {
            Files.createDirectory(keep);
            Files.createDirectory(ignored);
            Files.writeString(one, "1", StandardCharsets.UTF_8);
            Files.writeString(hidden, "H", StandardCharsets.UTF_8);
            Files.writeString(top, "T", StandardCharsets.UTF_8);

            List<String> included = new ArrayList<>();
            Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult preVisitDirectory(Path dir, BasicFileAttributes attrs) {
                    if (dir.equals(ignored)) return FileVisitResult.SKIP_SUBTREE;
                    return FileVisitResult.CONTINUE;
                }
                @Override
                public FileVisitResult visitFile(Path file, BasicFileAttributes attrs) {
                    included.add(rel(root, file));
                    return FileVisitResult.CONTINUE;
                }
            });
            Collections.sort(included);
            System.out.println("withoutIgnored=" + included);

            List<String> atOne = new ArrayList<>();
            Files.walkFileTree(root, EnumSet.noneOf(FileVisitOption.class), 1,
                    new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult visitFile(Path file, BasicFileAttributes attrs) {
                    atOne.add((attrs.isDirectory() ? "D:" : "F:") + rel(root, file));
                    return FileVisitResult.CONTINUE;
                }
            });
            Collections.sort(atOne);
            System.out.println("depthOne=" + atOne);

            Files.writeString(a, "a", StandardCharsets.UTF_8);
            Files.writeString(b, "b", StandardCharsets.UTF_8);
            Files.writeString(c, "c", StandardCharsets.UTF_8);
            int[] skipped = {0};
            Files.walkFileTree(onlyFiles, new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult visitFile(Path file, BasicFileAttributes attrs) {
                    skipped[0]++;
                    return FileVisitResult.SKIP_SIBLINGS;
                }
            });
            System.out.println("skipSiblingsVisits=" + skipped[0]);

            int[] terminated = {0};
            Files.walkFileTree(onlyFiles, new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult visitFile(Path file, BasicFileAttributes attrs) {
                    terminated[0]++;
                    return FileVisitResult.TERMINATE;
                }
            });
            System.out.println("terminateVisits=" + terminated[0]);
        } finally {
            Files.deleteIfExists(one);
            Files.deleteIfExists(hidden);
            Files.deleteIfExists(top);
            Files.deleteIfExists(keep);
            Files.deleteIfExists(ignored);
            Files.deleteIfExists(root);
            Files.deleteIfExists(a);
            Files.deleteIfExists(b);
            Files.deleteIfExists(c);
            Files.deleteIfExists(onlyFiles);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 WalkTreeControlDemo.java
java WalkTreeControlDemo
```

Verified stdout:

```text
withoutIgnored=[keep/one.txt, top.txt]
depthOne=[D:ignored, D:keep, F:top.txt]
skipSiblingsVisits=1
terminateVisits=1
```

### 9.1. Why Does `withoutIgnored` Not Include `hidden.txt`?

In `preVisitDirectory`, when the visitor receives `ignored`, it returns `SKIP_SUBTREE`, so the API **does not visit** `ignored/hidden.txt`. The `keep` branch is still traversed, and direct files of `root` are still inspected. After sorting, only `keep/one.txt` and `top.txt` remain.

This is a suitable pattern for skipping `build`, `cache`, or `output` directories when collecting source statistics. **Do not** assume `SKIP_SUBTREE` deletes or locks permissions on the skipped directory; it only controls the current traversal.

### 9.2. Why Does `depthOne` Still Show Two Directories?

With `maxDepth=1`, `keep` and `ignored` sit right at the depth limit. They are passed to `visitFile` with `attrs.isDirectory() == true`, so the demo prefixes them with `D:`. The file `top.txt` is at the same level and gets `F:`.

Nothing under `keep`/`ignored`—namely `one.txt` and `hidden.txt`—appears because those files sit at depth 2. The demo uses entry type attributes rather than filenames to determine the type.

### 9.3. Why Don't the `SKIP_SIBLINGS` and `TERMINATE` Demos Print a Specific Filename?

In `onlyFiles`, there are three regular files at the same level. Sibling order **is not guaranteed**, so which file is visited first can vary across runs.

- The first visitor returns `SKIP_SIBLINGS` after the first file, skipping the remaining siblings, so `skipSiblingsVisits=1`.
- The second visitor returns `TERMINATE` after the first file, stopping the entire walk, so `terminateVisits=1`.

The counts are deterministic in this test fixture; the name of the "first file" is not hardcoded.

## 10. I/O Errors During Traversal: Rethrow or Ignore?

Errors can happen when:
- A file or directory was modified or deleted after receiving input.
- Permission to read metadata or open a directory is denied.
- A disk or network filesystem disconnects.
- Following a symbolic link causes a loop or an unreadable state.
- The application's own callback throws `IOException`.

### 10.1. Two Different Places Where Errors Are Handled

**`visitFileFailed(Path, IOException)`** is called when an entry cannot be visited normally—for example, when attributes cannot be read or a directory cannot be opened.

**`postVisitDirectory(Path, IOException)`** is called after traversing a directory or when its iteration terminates early per contract. If reading the directory stream hits an I/O error, `exc` can be **non-null**.

This is not a promise that every exception from every callback routes through `visitFileFailed`. If your own code throws `IOException` inside `visitFile`, it can **propagate out of `walkFileTree`** and abort the walk. Design error handling for the layer where the error originates.

### 10.2. Fail-Fast Policy

Use the default `SimpleFileVisitor` or override and rethrow:

```java
@Override
public FileVisitResult visitFileFailed(Path file, IOException exc)
        throws IOException {
    throw exc;
}
```

Appropriate when missing a file in a scan is unacceptable, such as building a strictly complete manifest.

### 10.3. Best-Effort Policy

For example, a scan for preliminary display might skip some entries, yet should **count errors**, reporting how many files succeeded and how many could not be processed:

```java
@Override
public FileVisitResult visitFileFailed(Path file, IOException exc) {
    failures.add(file);
    return FileVisitResult.CONTINUE;
}
```

This is a snippet with `Collection<Path> failures` already available. **Do not claim a "complete scan"** when `failures` is non-empty. Limit logging raw paths containing sensitive information if they appear in public messages.

### 10.4. Loops and Bad Starting Points

If `start` was deleted before calling `walkFileTree`, `visitFileFailed` may receive a `NoSuchFileException`. If the visitor returns `CONTINUE`, the walk may finish normally without **visiting any file**. This matches best-effort semantics; if existence must be verified, **rethrow** it.

## 11. Program 4: Verifying `visitFileFailed` and Visitor-Thrown Exceptions

Save as `WalkTreeFailureDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;

public class WalkTreeFailureDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("tree-errors-");
        Path missing = root.resolve("not-here.txt");
        Path file = root.resolve("exists.txt");
        try {
            boolean[] failedVisited = {false};
            Path returned = Files.walkFileTree(missing, new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult visitFileFailed(Path path, IOException error) {
                    failedVisited[0] = true;
                    System.out.println("failedType=" + error.getClass().getSimpleName());
                    return FileVisitResult.CONTINUE;
                }
            });
            System.out.println("handledFailure=" + failedVisited[0]);
            System.out.println("returnedStart=" + returned.equals(missing));

            try {
                Files.walkFileTree(missing, new SimpleFileVisitor<Path>() {});
                throw new AssertionError("Missing root should fail");
            } catch (NoSuchFileException expected) {
                System.out.println("defaultHandler=" + expected.getClass().getSimpleName());
            }

            Files.writeString(file, "X", StandardCharsets.UTF_8);
            try {
                Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
                    @Override
                    public FileVisitResult visitFile(Path path, BasicFileAttributes attrs)
                            throws IOException {
                        throw new IOException("simulated visitor failure");
                    }
                });
                throw new AssertionError("Visitor exception should propagate");
            } catch (IOException expected) {
                System.out.println("visitorError=" + expected.getMessage());
            }
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(root);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 WalkTreeFailureDemo.java
java WalkTreeFailureDemo
```

Stdout on the tested provider:

```text
failedType=NoSuchFileException
handledFailure=true
returnedStart=true
defaultHandler=NoSuchFileException
visitorError=simulated visitor failure
```

### 11.1. Explaining the Cases

- `missing` is a file that was never created. The first visitor overrides `visitFileFailed`, receives `NoSuchFileException`, and returns `CONTINUE`, so the walk finishes under the error-skipping policy.
- `returnedStart=true` confirms `walkFileTree` returns `start` when the callback allowed completion; it does **not** mean the missing file was visited successfully.
- The second visitor keeps the default `SimpleFileVisitor`, so the missing-file error is not ignored: `NoSuchFileException` is thrown to the caller.
- In the third walk, `visitFile` throws `IOException("simulated visitor failure")` itself. That error propagates to the caller rather than turning into a normal `CONTINUE`.

**Portability:** the specific subclass `NoSuchFileException` for a missing file was observed on the tested provider and is commonly returned by the API; other filesystems may provide a different corresponding I/O error. Check the contract and do not write applications accepting only one subclass if multiple providers must be supported.

### 11.2. Do Not Ignore Errors in Consequential Operations

If you are copying an entire tree for backup, yet `visitFileFailed` returns `CONTINUE`, the resulting backup may **be missing files** while the program still terminates normally. When creating backups, compliance inventories, or integrity checks, fail-fast or return an explicit **partial success** report.

## 12. Copying a Small Tree with a Visitor

`Files.walkFileTree` does not copy by itself: it **emits traversal events**, while the visitor performs `Files.createDirectories` and `Files.copy`.

Conceptual pattern:

- `preVisitDirectory(dir)`: create the corresponding directory at the destination.
- `visitFile(file)`: compute the relative path `source.relativize(file)`, derive the target path, and copy the file.
- `postVisitDirectory(dir, exc)`: if needed, update directory attributes/timestamps after descendants are done.
- `visitFileFailed(file, exc)`: decide fail-fast vs. partial success.

**Important containment principle:** the target directory must lie **outside** the source subtree; otherwise copying can generate new content during traversal or loop awkwardly. For untrusted inputs, checking permissions, symlink policy, data/paths, and concurrency are separate problems.

## 13. Program 5: Copying a Program-Created Sample Tree

Save as `WalkTreeCopyDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.*;

public class WalkTreeCopyDemo {
    public static void main(String[] args) throws IOException {
        Path source = Files.createTempDirectory("tree-copy-source-");
        Path dest = Files.createTempDirectory("tree-copy-dest-");
        Path sub = source.resolve("docs");
        Path text = sub.resolve("note.txt");
        Path top = source.resolve("readme.txt");
        Path targetSub = dest.resolve("docs");
        Path targetText = targetSub.resolve("note.txt");
        Path targetTop = dest.resolve("readme.txt");
        try {
            Files.createDirectory(sub);
            Files.writeString(text, "HELLO", StandardCharsets.UTF_8);
            Files.writeString(top, "TOP", StandardCharsets.UTF_8);

            List<String> copied = new ArrayList<>();
            Files.walkFileTree(source, new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult preVisitDirectory(Path dir, BasicFileAttributes attrs)
                        throws IOException {
                    Path relative = source.relativize(dir);
                    Files.createDirectories(dest.resolve(relative));
                    return FileVisitResult.CONTINUE;
                }
                @Override
                public FileVisitResult visitFile(Path file, BasicFileAttributes attrs)
                        throws IOException {
                    if (attrs.isSymbolicLink()) {
                        return FileVisitResult.CONTINUE;
                    }
                    Path relative = source.relativize(file);
                    Path target = dest.resolve(relative);
                    Files.copy(file, target);
                    copied.add(relative.toString().replace('\\', '/'));
                    return FileVisitResult.CONTINUE;
                }
            });
            Collections.sort(copied);
            System.out.println("copied=" + copied);
            System.out.println("noteContent=" +
                    Files.readString(targetText, StandardCharsets.UTF_8));
            System.out.println("sourceRemains=" + Files.exists(text));
        } finally {
            Files.deleteIfExists(text);
            Files.deleteIfExists(top);
            Files.deleteIfExists(sub);
            Files.deleteIfExists(source);
            Files.deleteIfExists(targetText);
            Files.deleteIfExists(targetTop);
            Files.deleteIfExists(targetSub);
            Files.deleteIfExists(dest);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 WalkTreeCopyDemo.java
java WalkTreeCopyDemo
```

Verified stdout:

```text
copied=[docs/note.txt, readme.txt]
noteContent=HELLO
sourceRemains=true
```

### 13.1. Why Create Directories in `preVisitDirectory`?

Because the walker enters a directory before its descendants, this callback is the right place to create its counterpart at the destination. `source.relativize(dir)` yields the relative path from the source root to the directory being processed. When `dir == source`, the result is an empty relative path, so `dest.resolve(relative)` evaluates to `dest`.

Afterward, `visitFile` copies each file to `dest.resolve(source.relativize(file))`, preserving names and hierarchy.

### 13.2. Why Omit `REPLACE_EXISTING`?

This simple example assumes a destination that does not already contain the target files. `Files.copy(file, target)` will not silently overwrite existing names the way you might casually expect. When writing real backup/sync code, define explicit policies for overwrites, versions, checksums, open files, permissions, and intermediate errors.

### 13.3. Why Skip Symbolic Links?

By default, `walkFileTree` does not follow symlinks; in `visitFile`, a symlink can appear as an entry with `attrs.isSymbolicLink() == true`. The demo intentionally **skips** links rather than copying the link target or recreating links unchecked. If a production app wants to copy symlinks, it needs an explicit policy, target checks, and appropriate copy options.

**Do not call this example a "secure backup" for trees an attacker can modify.** Races can occur between when the walker reads attributes and when `Files.copy` opens the file; permissions and links may change. Contents can be modified during copying, and `walkFileTree` does not create a globally consistent snapshot of the tree. The example's goal is learning visitor structure.

### 13.4. Cleanup in the Demo

`finally` deletes **only** the temporary files and directories created in specific variables. It does **not** take an arbitrary user-supplied path and delete it recursively. If a program fails mid-copy on files outside a pre-created list, real cleanup needs its own strategy; do not apply this snippet directly to production data.

## 14. Symbolic Links: Not Followed by Default; `FOLLOW_LINKS` Carries Risks

`Files.walkFileTree(start, visitor)` **does not automatically follow symbolic links by default**. Instead, a symlink may be passed to `visitFile` with attributes where `isSymbolicLink() == true`.

To follow links, the four-argument overload allows:

```java
Files.walkFileTree(
        root,
        EnumSet.of(FileVisitOption.FOLLOW_LINKS),
        Integer.MAX_VALUE,
        visitor
);
```

This is a snippet. When `FOLLOW_LINKS` is enabled:

- Traversal can reach directories **outside the lexical root** if a symlink in the tree points outward.
- A symlink pointing to an ancestor can create a **cycle**, which Java detects via loop detection.
- When a cycle is detected, `visitFileFailed` may receive `FileSystemLoopException`.
- If the link target cannot be read, the API specifies trying to read the link's own attributes and may pass the link to `visitFile` per contract.
- Permissions, filesystem provider behavior, and concurrent symlink changes must still be considered; a scan is not a transaction.

**Do not enable `FOLLOW_LINKS` just to "scan more thoroughly"** without an explicit policy and requirement. For file-deletion tools, ignoring or not following symlinks is often a critical decision to prevent acting outside the intended tree.

## 15. Program 6: Testing Symlinks When Supported by the OS

Save as `WalkTreeLinksDemo.java`:

```java
import java.io.IOException;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.EnumSet;

public class WalkTreeLinksDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("tree-links-");
        Path sub = root.resolve("sub");
        Path link = sub.resolve("back");
        try {
            Files.createDirectory(sub);
            try {
                Files.createSymbolicLink(link, root);
            } catch (IOException | UnsupportedOperationException | SecurityException unavailable) {
                System.out.println("symlink=SKIPPED");
                return;
            }

            int[] linksSeen = {0};
            Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult visitFile(Path file, BasicFileAttributes attrs) {
                    if (attrs.isSymbolicLink()) linksSeen[0]++;
                    return FileVisitResult.CONTINUE;
                }
            });
            System.out.println("noFollowLinks=" + linksSeen[0]);

            int[] loops = {0};
            Files.walkFileTree(root, EnumSet.of(FileVisitOption.FOLLOW_LINKS),
                    Integer.MAX_VALUE, new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult visitFileFailed(Path file, IOException error)
                        throws IOException {
                    if (error instanceof FileSystemLoopException) {
                        loops[0]++;
                        return FileVisitResult.CONTINUE;
                    }
                    throw error;
                }
            });
            System.out.println("loopFound=" + (loops[0] > 0));
        } finally {
            Files.deleteIfExists(link);
            Files.deleteIfExists(sub);
            Files.deleteIfExists(root);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 WalkTreeLinksDemo.java
java WalkTreeLinksDemo
```

**Expected branch if the provider permits creating symbolic links:**

```text
noFollowLinks=1
loopFound=true
```

**Branch actually observed on the test machine without link-creation privileges:**

```text
symlink=SKIPPED
```

Due to environmental permission/capability constraints, **do not claim the symlink branch PASSED**. The program can run validly down the `SKIPPED` branch; to verify actual link-loop handling, run it in an environment that supports and permits symlink creation.

### 15.1. Why Intentionally Create a Cycle in the Example?

`link` points from `root/sub/back` back to `root`, which is an ancestor already on the traversal path. When not following links, the walker simply sees the link as an entry. When `FOLLOW_LINKS` is enabled, attempting to enter the link leads back to an ancestor, creating a loop condition. `FileSystemLoopException` is delivered to `visitFileFailed`, letting the visitor decide whether to continue or fail.

This is an **error test on a temporary tree owned by the program**. Never create symlink cycles inside a real user working tree just to experiment.

### 15.2. Why Handle Other Errors Too?

`visitFileFailed` in the example only skips `FileSystemLoopException`, while other `IOException`s are **rethrown**. If an application catches every `IOException` and returns `CONTINUE`, it can miss read-permission failures or filesystem corruption and still report a successful scan. Be explicit about which errors are acceptable.

## 16. Caution with Concurrently Modifying Directories and Data

`walkFileTree` does not create a **consistent filesystem snapshot**. While walking the tree:

- A file may be newly created after its directory was listed.
- A file may be deleted or renamed before a callback processes it.
- Sizes or metadata may change between reading attributes and opening the file.
- A symbolic link may be modified or its target may disappear.
- A path may point to a different entry after checking, if another actor has permission to modify directory entries.

Therefore, `walkFileTree` is suited for **structuring traversal**, not for acting on its own as a consistent backup, a complete security scanner, or an atomic tree move.

If a snapshot or consistent backup is required, you need filesystem snapshots, locking, versioning, or post-scan verification suitable for the deployment system. Simply counting files in a visitor and assuming the whole tree was "immutable from start to finish" is a false assumption.

### 16.1. Path Traversal and Untrusted Sources

If `root` comes from user input, validate that `root` lies within an allowed area before traversing. If `FOLLOW_LINKS` is enabled, the presence of links can send traversal outside the initial lexical location. Do not treat `Path.normalize()` as sufficient to control symlinks.

In particular, **do not combine `walkFileTree` + `Files.delete` on untrusted input** without explicit permission, symlink, and containment policies. TOCTOU and access-control issues do not disappear just by returning `CONTINUE`.

### 16.2. Large Directories and Resource Limits

For very large trees, a single pass can consume significant time and I/O. Visitor-based traversal lets you process each entry without forcing the entire path list into memory. However, your **callback code** itself can accumulate data, such as the `List<String>`s in the examples; if you collect millions of entries and sort them, memory usage can still grow huge.

Measures to take when needed:
- Use `maxDepth` to bound depth.
- Use `SKIP_SUBTREE` for unneeded branches.
- Count processed entries and return `TERMINATE` when reaching a business limit.
- Send output to a bounded consumer, stream, or store instead of holding everything in RAM.
- Handle `IOException` according to policy; ensure the system has required read permissions.
- Measure performance on target filesystems, especially network drives.

**`maxDepth` limits depth, not the number of entries at the same level.** A directory with huge numbers of direct entries can still consume substantial resources even when `maxDepth` is 1.

## 17. Comparing `Files.walkFileTree`, `Files.walk`, and `Files.list`

Modern Java provides several options:

| API | Traversal | Return Object | When Typically Appropriate |
| --- | --- | --- | --- |
| `Files.list(dir)` | **Single level**, direct entries | `Stream<Path>` | Quick listing of directory contents |
| `Files.walk(start, depth)` | Recursive, stream-based | `Stream<Path>` | Pipeline-style `filter/map/collect` |
| `Files.find(start, depth, matcher)` | Recursive with attribute predicate | `Stream<Path>` | Finding files with attribute conditions |
| `Files.walkFileTree(start, visitor)` | Callback-based recursive | `Path start`, results depend on visitor | Copying trees, skipping subtrees, pre/post directory hooks, failure control |

`Files.walk`/`Files.find` have existed since **Java 8**, and `Files.list` since Java 8; all remain current today. When using streams from `Files.walk` or `Files.list`, you must **close the stream** because it holds system resources:

```java
try (java.util.stream.Stream<Path> paths = Files.walk(root)) {
    paths.filter(Files::isRegularFile).forEach(System.out::println);
}
```

This is a Java 8+ snippet with `Path root` and `Files` imported, **not a complete program**. The method reference `Files::isRegularFile` is compatible due to varargs options, yet the predicate reads filesystem state at execution time and can encounter races.

With `walkFileTree`, the walker manages directory traversal resources within the call; the caller does not receive a stream that must be closed. In return, you write a visitor and callback control rules instead of a pure pipeline.

### 17.1. Which API to Choose for Skipping an Entire Subtree?

`walkFileTree` usually expresses this most clearly:

```java
@Override
public FileVisitResult preVisitDirectory(Path dir, BasicFileAttributes attrs) {
    if (shouldSkip(dir)) return FileVisitResult.SKIP_SUBTREE;
    return FileVisitResult.CONTINUE;
}
```

This is a snippet assuming an application-defined `shouldSkip(Path)` method. With `Files.walk`, filtering after a path has already been emitted into the stream is not the same as controlling entry before opening and traversing an entire subtree. If the problem requires genuinely **not entering** a branch, a visitor gives clearer control.

### 17.2. Which API to Choose for Calculating Total Size?

If there is only one directory or a small file tree, `Files.walk` with `filter`/`mapToLong`/`sum` can be concise. However, `walkFileTree` allows finer-grained error handling and subtree skipping. Neither API automatically guarantees consistent size measurement when files change concurrently.

## 18. Common Mistakes

| Mistake | Why It Is Wrong | Right Usage |
| --- | --- | --- |
| Using `Files.list` and thinking all subdirectories were traversed | `list` only lists direct entries | `walkFileTree` or `walk` when recursion is needed |
| Thinking `FileVisitor` only has `visitFile` | There are 4 callbacks | Understand pre/post directory and failure hooks |
| Thinking `visitFile` always receives regular files | Can receive symlinks, other entries, and directories at `maxDepth` | Check `attrs.isRegularFile`/`isDirectory` |
| Using `getFileName` as the sole source for relative paths | Multiple directories can share filenames | `root.relativize(file)` |
| Trusting filesystem sibling order | No guarantee | Sort output or design order-independent logic |
| Returning `SKIP_SUBTREE` from `visitFile` to skip downward | Only meaningful from `preVisitDirectory` | Return from the right callback |
| Confusing `SKIP_SIBLINGS` with stopping the whole run | It skips siblings in context | `TERMINATE` to stop traversal |
| Thinking `maxDepth=1` traverses deep branches | Only root and level-1 entries | Increase depth as needed |
| Thinking `maxDepth` keeps directories out of `visitFile` | Directories at the boundary are passed to `visitFile` | Inspect `attrs` |
| Using default `SimpleFileVisitor` thinking all errors are ignored | Default rethrows I/O errors | Catch/override for best-effort |
| Overriding `visitFileFailed` to always `CONTINUE` and reporting complete results | Failing entries were skipped | Record partial result/failure count |
| Ignoring `exc` in `postVisitDirectory` | Can lose iteration errors | Check and throw/report |
| Enabling `FOLLOW_LINKS` without considering cycles | Can trigger `FileSystemLoopException` | Explicit symlink policy and error handling |
| Assuming not following symlinks is a full sandbox | Directory entries can still change concurrently | Real permissions and access model |
| Using `walkFileTree` expecting automatic copy/delete | The walker only invokes callbacks | Explicitly implement operations |
| Placing copy destination inside source tree | Can generate new content mid-traversal | Place destination outside source |
| Treating callback attributes as a system-wide snapshot | Metadata can change immediately afterward | Verify according to requirements |
| Using `Path.of` when targeting Java 7 | `Path.of` is from Java 11 | `Paths.get` if targeting Java 7 |
| Using `Files.writeString` when targeting Java 7 | Method is from Java 11 | `Files.write` or streams on Java 7 |
| Using absolute temp paths as portable expected stdout | Temp directories and separators differ | Use relative names and sort |
| No limits on huge untrusted trees | Can exhaust I/O and memory | Depth/entry limits, timeout/policy |
| Recursive `Files.delete` on unvalidated user input | Risk of deleting wrong data | Delete only controlled resources |

## 19. Notes on Performance and Error Handling

### 19.1. Do Not Call `Files.readAllBytes` on Every File Just to Get Size

If you only need metadata size, use `attrs.size()` in `visitFile`. Reading every file's contents incurs heavy I/O, consumes RAM, and can slow things down significantly. When you need hashes, content, or parsing, use streaming APIs, enforce size limits, and handle errors/malicious inputs.

### 19.2. Do Not Assume Directory Total Size Equals Actual Disk Allocation

`BasicFileAttributes.size()` reports a provider-defined size. For sparse files, compressed files, hard links, symbolic links, or network filesystems, summing `attrs.size()` does not necessarily equal **the physical blocks allocated on the device**. If the goal is quotas or billing, define the measurement model explicitly.

### 19.3. Do Not Hold a File `Path` Assuming It Still Exists

A `Path` passed to the visitor is only a reference to a filesystem location at that instant. If another process deletes or renames the file after the callback, subsequent operations can fail. Always handle `IOException` when actually opening/reading/copying, and never turn errors into fake successes.

### 19.4. Do Not Swallow Errors with `TERMINATE`

`TERMINATE` tells the walker the visitor wants to **end traversal**, without telling the caller why. If stopping after finding one match, that fits. If you need to report "scan failed due to missing permissions", throw a specific `IOException` or return an outcome carrying the error reason instead of returning `TERMINATE` and reporting completion.

### 19.5. Beware Implicit Concurrency Assumptions

A single `walkFileTree` call is a callback-driven traversal. It does not automatically parallelize per-file processing. If a callback submits tasks to an executor, you must manage lifecycle, completion order, thread safety, and I/O load. Specifically, `Files.walkFileTree(...)` returning does not mean async tasks you spawned have finished.

## 20. Visitor Review Checklist

1. Is the goal **single-level** listing or **full-tree** traversal?
2. Does `root` exist and does the caller have permission to visit it?
3. Is `FOLLOW_LINKS` needed? If yes, have loops and out-of-root scope been addressed?
4. Do you need to limit `maxDepth` or entry count?
5. Does `preVisitDirectory` handle skipping branches in the right place?
6. Does `visitFile` check `attrs.isRegularFile` before counting or copying?
7. Does `postVisitDirectory` check `exc` if overridden?
8. Does `visitFileFailed` throw or `CONTINUE`? Does the result distinguish **partial success**?
9. Is the difference between `SKIP_SIBLINGS` and `TERMINATE` understood?
10. Does logic depend on unguaranteed sibling ordering?
11. If copying, is the target **outside** the source tree?
12. If deleting, is the data genuinely authorized for deletion and is the scope controlled?
13. Are I/O errors and races handled when a file changes after the visitor receives its `Path`?
14. Is `root.relativize(file)` used to preserve naming structure at the destination?
15. Are all file paths being buffered in RAM? If too large, is streaming/batching needed?
16. Are there unit tests for skip, terminate, depth, and visitor errors?
17. Are there integration tests on target OS/providers with real permissions when symlinks matter?
18. Are Java 11 helper APIs in JDK 17 examples clearly noted rather than mistaken for Java 7 APIs?

## 21. Self-Check Questions and Answers

**Question 1.** In what order does `walkFileTree` traverse a tree?  
**Answer:** Depth-first (*depth-first*), with callbacks for entering directories, visiting files, and finishing directories per traversal rules.

**Question 2.** When is `preVisitDirectory` called?  
**Answer:** Before visiting entries inside a directory opened for traversal, unless constrained by `maxDepth` such that it is passed to `visitFile`.

**Question 3.** Why is `postVisitDirectory` needed?  
**Answer:** For post-processing after descendants have been visited, such as finalizing directory operations or checking iteration errors.

**Question 4.** Do you have to implement all four callbacks when using `SimpleFileVisitor`?  
**Answer:** No. Override only the methods you need; the remaining callbacks provide default behavior.

**Question 5.** What does `SimpleFileVisitor.visitFileFailed` do by default?  
**Answer:** Rethrows the `IOException` that prevented visiting the entry, rather than ignoring it.

**Question 6.** Returning `SKIP_SUBTREE` from which callback actually skips descendants?  
**Answer:** `preVisitDirectory`. Returned from other callbacks, the API treats it as `CONTINUE`.

**Question 7.** Does `SKIP_SIBLINGS` stop the entire walk?  
**Answer:** No. It skips remaining siblings in the current context; `TERMINATE` stops the whole walk.

**Question 8.** Why can `maxDepth=1` cause `visitFile` to receive a directory?  
**Answer:** Because a directory at the depth limit is not descended into and is passed to `visitFile` with directory attributes.

**Question 9.** Does `maxDepth=0` mean not even visiting the root?  
**Answer:** No. Root is at depth 0 and can be processed as an entry at the limit.

**Question 10.** Does `walkFileTree` follow symbolic links automatically?  
**Answer:** Not by default. It only follows them if `FileVisitOption.FOLLOW_LINKS` is passed in the options overload.

**Question 11.** With `FOLLOW_LINKS`, if a symlink points back to an ancestor, what can happen?  
**Answer:** `visitFileFailed` may receive `FileSystemLoopException` so the visitor can decide whether to stop or continue.

**Question 12.** Is an `IOException` thrown by a `visitFile` callback swallowed by `walkFileTree` to keep going?  
**Answer:** Not by default. The exception propagates to the caller and stops the walk, as demonstrated in the demo.

**Question 13.** Are files within the same directory guaranteed to appear in alphabetical order by name?  
**Answer:** No. If name order is needed for reports or tests, collect and sort.

**Question 14.** When the walker returns `Path start`, does that mean all files were visited?  
**Answer:** No. The visitor could have skipped branches, terminated early, or skipped errors per policy. Maintain separate outcome/stats.

**Question 15.** To copy a tree preserving structure, which method produces the relative path to an entry?  
**Answer:** `source.relativize(file)`, followed by `dest.resolve(relative)` to place the entry at the matching destination.

**Question 16.** Does walking and copying while others modify `source` produce a consistent backup?  
**Answer:** Not automatically. Snapshots, locking, or version verification are needed if consistency is required.

**Question 17.** How does `Files.walk` differ from `Files.walkFileTree` in resources and interface?  
**Answer:** `Files.walk` returns a `Stream` that must be closed; `walkFileTree` accepts a visitor and runs traversal in one call, offering pre/post directory hooks and fine-grained skipping.

**Question 18.** Were `Path.of` and `Files.writeString` introduced in Java 7?  
**Answer:** No. They were introduced in Java 11, whereas `Files.walkFileTree` has existed since Java 7. This lesson's programs target JDK 17.

### Practice A — Finding `.java` Files

Modify `WalkTreeSummaryDemo` to count only `attrs.isRegularFile()` entries whose names end in `.java`. Create a `Test.java` file in the temp tree and predict the count before running.

### Practice B — Skipping a `cache` Directory

In `WalkTreeControlDemo`, rename `ignored` to `cache`, and record the list of files from the remaining branch. Verify that `SKIP_SUBTREE` does not prevent traversing sibling directories.

### Practice C — Depths 0, 1, 2

Using the same fixture, test `maxDepth=0`, `1`, `2`. Count which directories are passed to `preVisitDirectory` and which directories go through `visitFile` at `maxDepth`.

### Practice D — Best-Effort vs. Strict

In `WalkTreeFailureDemo`, change `visitFileFailed` from `CONTINUE` to `throw error`. Compare how the caller receives the exception and the "scan completed" status.

### Practice E — Find One File and Stop

Create a small tree containing a file named `wanted.txt`; use `visitFile` returning `TERMINATE` as soon as it is encountered. Make no assumptions about sibling order. Explicitly return a `found` status to the caller.

### Practice F — Copying Without Overwriting

Run `WalkTreeCopyDemo`, then pre-create a destination file with the same name to observe the failure when `Files.copy` lacks `REPLACE_EXISTING`. Design a partial-copy/recovery message rather than deleting `source` or silently overwriting.

### Practice G — Symlink Capability

Run `WalkTreeLinksDemo` in an environment with symlink-creation privileges. If the result is `SKIPPED`, note it is due to missing capability and use a supporting CI/provider to test the real loop branch.

### Practice H — Error-Aware Report

Build a `ScanReport` class with `filesVisited`, `directoriesVisited`, `failedEntries`, and `terminatedEarly`. Never report "full success" when errors were skipped or `TERMINATE` was returned before finishing the tree.

## 22. Official Documentation for Reference

- [Java SE 17 — Files.walkFileTree](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html#walkFileTree(java.nio.file.Path,java.util.Set,int,java.nio.file.FileVisitor)): both overloads, depth, symlinks, errors, and traversal rules.
- [Java SE 17 — FileVisitor](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileVisitor.html): the four callbacks and each callback's contract.
- [Java SE 17 — SimpleFileVisitor](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/SimpleFileVisitor.html): default methods and how to override them to change policy.
- [Java SE 17 — FileVisitResult](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileVisitResult.html): `CONTINUE`, `SKIP_SUBTREE`, `SKIP_SIBLINGS`, `TERMINATE`.
- [Java SE 17 — FileVisitOption](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileVisitOption.html): `FOLLOW_LINKS`.
- [Java SE 17 — BasicFileAttributes](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/BasicFileAttributes.html): `isRegularFile`, `isDirectory`, `isSymbolicLink`, `size`.
- [Java SE 17 — FileSystemLoopException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystemLoopException.html): error on link-loop detection.
- [Dev.java — Walking the File Tree](https://dev.java/learn/api/io/java-io/file-system/walking-tree/): guide with official Java community examples.

**Conclusion:** `Files.walkFileTree` is a Java 7 API that remains well-suited for controlled file-tree traversal in modern Java. Choose callbacks matching the directory/file lifecycle, use `FileVisitResult` for intentional skipping or stopping, use `maxDepth` to bound traversal depth, enable `FOLLOW_LINKS` only after accounting for loops and security, and handle traversal errors explicitly rather than assuming every file is visited successfully. The examples use temporary directories, compile cleanly on Java 17, and produce clearly verified results.