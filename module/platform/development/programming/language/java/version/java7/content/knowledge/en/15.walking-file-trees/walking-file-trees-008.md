# Limiting Depth and Link-Following Options When Walking File Trees in Java

## 1. Problem and Objectives

When traversing a directory in Java, we often do not want to visit everything at every level. For example:

- Scan configuration files only in the root directory and **two child levels**.
- Search for `.json` files under a project directory without descending infinitely.
- Count or filter files in a directory tree subject to a depth limit.
- Choose whether to follow **symbolic links** (*symlinks*) or merely treat a link as an entry discovered in the tree.
- Avoid link cycles leading back to an ancestor directory and avoid accidentally traversing outside the intended scope.

Java NIO.2 provides two key API groups:

~~~java
// Traverse with Stream<Path>; remember to close the stream:
Files.walk(start, maxDepth);

// Traverse with FileVisitor with limits and options:
Files.walkFileTree(start, options, maxDepth, visitor);
~~~

This snippet is **illustrative syntax**, assuming `start` is a `Path`, `maxDepth` is a non-negative `int`, `options` is a `Set<FileVisitOption>`, and `visitor` is a `FileVisitor<? super Path>`. Both `Files.walk` and `Files.walkFileTree` can traverse with depth limits, though **their return types and error handling differ**.

**Core takeaway:** `maxDepth` is **the number of levels downward from `start`**, whereas `FOLLOW_LINKS` is **the rule for handling symbolic links**. Depth limits and link-following decisions are **two independent configuration dimensions**.

**Learning objectives:**

1. Accurately determine depths `0`, `1`, `2` and the inclusion of the start path.
2. Distinguish the overloads of `walk`, `find`, and `walkFileTree`.
3. Understand the default **no-follow symbolic links** behavior and how to use `FileVisitOption.FOLLOW_LINKS`.
4. Know that depth limits are not limits on file count, I/O, or security boundaries.
5. Understand `FileSystemLoopException` when following links forms a cycle.
6. Handle `Stream`, `IOException`, `UncheckedIOException`, `FileVisitor` callbacks, and cases where directories mutate mid-traversal.
7. Write runnable Java 21 code with exact output, tested on a temporary filesystem, requiring no special privileges for the main example.

**Version note:** `FileVisitOption.FOLLOW_LINKS` and `Files.walkFileTree` have existed since Java 7; `Files.walk` and `Files.find` were added in Java 8. **All remain supported APIs on modern JDKs.** Examples use Java 21 and avoid legacy APIs.

## 2. The Concept of Depth: Starting from 0

Suppose a directory tree has the following structure, with `root` as the traversal starting point:

~~~text
root/                         depth = 0
├── root.txt                  depth = 1
└── team/                     depth = 1
    ├── member.txt            depth = 2
    └── deep/                 depth = 2
        └── details.txt       depth = 3
~~~

Any name reached via `start.resolve(...)` has a depth equal to **the number of additional name components from `start`** in an unchanged tree. Therefore:

| `maxDepth` | Elements Seen When Using `Files.walk(root, maxDepth)` |
| --- | --- |
| `0` | Only `root`, no children |
| `1` | `root`, `root.txt`, `team` |
| `2` | Level 0 and 1 items, plus `team/member.txt`, `team/deep` |
| `3` | Level 0–2 items, plus `team/deep/details.txt` |
| `Integer.MAX_VALUE` | Very large limit; typically used to indicate traversing the whole tree |

**Reference baseline:** `start` is at **depth 0**, even if `start` itself sits deep on disk. `maxDepth=1` includes **direct children**, not just child files; directories at depth 1 still appear in the results.

Two common mistakes:

- Thinking `maxDepth=1` will traverse one more level beneath subdirectories. In reality, subdirectories are **discovered** at depth 1, yet **not opened** to traverse their children.
- Thinking `maxDepth=0` yields nothing. By `Files.walk`'s contract, the stream still contains **the `start` element**, provided `start` is accessible.

**A depth limit does not mean a maximum item count.** A directory with millions of direct child files can still generate immense work even at `maxDepth=1`. `maxDepth` is also not a byte-size limit or runtime limit.

### 2.1. Negative Values

`Files.walk(start, -1)` and `Files.walkFileTree(start, options, -1, visitor)` throw `IllegalArgumentException`: `maxDepth` must be non-negative. If the value comes from configuration or user input, validate it upfront instead of treating negative numbers as "unlimited".

## 3. `Files.walk`: Traversing with a Depth-Bounded Stream

Syntax:

~~~java
try (Stream<Path> stream = Files.walk(start, 2)) {
    stream.forEach(System.out::println);
}
~~~

Illustrative snippet requiring imports for `java.nio.file.Files`, `Path`, `java.util.stream.Stream`, and `IOException` handling.

**Key contract:**

- Returns `Stream<Path>`, including `start`.
- The stream is **lazily populated** depth-first as it is consumed.
- By default **does not follow symbolic links**.
- You can pass `FOLLOW_LINKS` to descend into directory symlink targets.
- Order among child entries **is not guaranteed** to be alphabetical. When reproducible output is needed for tests, call `sorted()` after converting to stable names.
- The stream holds open directory resources; **it must be closed with try-with-resources**.
- The stream is **weakly consistent** and does not freeze the tree; concurrent modifications during traversal may or may not be reflected.
- An I/O error opening `start` can be thrown as a checked `IOException`; errors arising during lazy iteration after the method returns can be wrapped in `UncheckedIOException`.

Example filtering **regular files** within two levels:

~~~java
try (Stream<Path> entries = Files.walk(start, 2)) {
    List<Path> regularFiles = entries
            .filter(p -> Files.isRegularFile(p, LinkOption.NOFOLLOW_LINKS))
            .toList();
}
~~~

This is an **illustrative snippet**; `List` and `LinkOption` must be imported and `start` declared beforehand. `Files.isRegularFile` performs an attribute check at invocation time; the tree can change mid-traversal. For more efficient attribute filtering, `Files.find` passes `BasicFileAttributes` directly to the predicate.

### 3.1. Close the Stream Even When Taking Only a Subset

Even with `limit(10)` or `findFirst()`, you must still close the stream:

~~~java
try (Stream<Path> entries = Files.walk(start, 3)) {
    entries.limit(10).forEach(System.out::println);
}
~~~

This is an illustrative example. `limit(10)` only bounds **the number of elements emitted** downstream; it does not replace `maxDepth` and provides no security boundary. Neither `findFirst()` nor `limit(...)` automatically closes streams holding I/O resources.

### 3.2. `Files.find` When Filtering by Attributes

~~~java
try (Stream<Path> matches = Files.find(
        start, 2,
        (path, attrs) -> attrs.isRegularFile())) {
    matches.forEach(System.out::println);
}
~~~

This is an illustrative snippet requiring `start` and imports for `Stream`, `Path`, and `Files`. `Files.find` traverses similarly to `Files.walk`, yet accepts a `BiPredicate<Path, BasicFileAttributes>`. It can avoid re-reading attributes during a `filter` step. Rules for **`maxDepth`**, default **no-follow**, I/O errors, and **closing the `Stream`** still apply.

Even when using `find`, checking attributes is only an observation: files can be modified, deleted, or swapped for links right afterward, so actual read/write operations still need exception handling.

## 4. `Files.walkFileTree`: Using FileVisitor for Callback Control

Two main overloads:

~~~java
Files.walkFileTree(start, visitor);

// With options and maxDepth:
Files.walkFileTree(start, options, maxDepth, visitor);
~~~

Illustrative snippet; `visitor` implements `FileVisitor` or subclasses `SimpleFileVisitor`, and `options` is `Set<FileVisitOption>`.

Unlike `Files.walk`:

- `walkFileTree` actively **invokes the visitor** during traversal instead of returning `Stream<Path>`.
- `preVisitDirectory(dir, attrs)` runs before entering child entries of directories opened strictly below the depth limit.
- `visitFile(file, attrs)` runs for files or entries not descended into further.
- `postVisitDirectory(dir, exc)` runs after completing traversal inside an opened directory.
- `visitFileFailed(file, exc)` handles failures to read attributes, open directories, or link-loop errors.
- The visitor returns `FileVisitResult.CONTINUE`, `SKIP_SUBTREE`, `SKIP_SIBLINGS`, or `TERMINATE` to control execution.
- If a callback throws an unhandled `IOException`, `walkFileTree` stops and propagates the exception to the caller. `SimpleFileVisitor.visitFileFailed` rethrows errors by default.

### 4.1. A Critical Detail Right at `maxDepth`

Per Javadoc, in `Files.walkFileTree(start, options, maxDepth, visitor)`, **a directory at exactly `depth == maxDepth` is reported via `visitFile`**, **not** via `preVisitDirectory` to traverse children.

Example tree:

~~~text
root/                     depth 0
└── team/                 depth 1
    └── deep/             depth 2
        └── details.txt   depth 3
~~~

If calling `walkFileTree(root, emptyOptions, 2, visitor)`:

- `root` (depth 0) and `team` (depth 1) receive `preVisitDirectory`.
- `deep` (depth 2) is **not** opened for traversal, yet receives `visitFile`; its attributes will have `attrs.isDirectory() == true`.
- `details.txt` (depth 3) is **not** visited.

This contradicts the misconception that "`visitFile` can only receive regular files". At the `maxDepth` boundary, `visitFile` **can receive directories**.

To identify the entry type, inspect the `BasicFileAttributes` provided to the callback. When writing copy or delete logic, never treat every `visitFile` invocation as a regular file without checking.

### 4.2. Skipping a Specific Branch with `SKIP_SUBTREE`

Illustrative example inside a `SimpleFileVisitor<Path>`:

~~~java
@Override
public FileVisitResult preVisitDirectory(
        Path dir, BasicFileAttributes attrs) throws IOException {
    if (!dir.equals(start)
            && dir.getFileName().toString().equals(".git")) {
        return FileVisitResult.SKIP_SUBTREE;
    }
    return FileVisitResult.CONTINUE;
}
~~~

This is an **illustrative callback**, not a standalone class: it requires a `Path start` variable in scope. `SKIP_SUBTREE` skips a directory and its children, complementing the global `maxDepth` limit. To skip **remaining sibling directories**, use `SKIP_SIBLINGS` per the visitor contract; `TERMINATE` halts traversal.

**Do not assume:** `SKIP_SUBTREE` does not constrain other branches unless the callback returns the corresponding status. `maxDepth` is the global depth limit.

## 5. Complete Java 21 Program: Testing Depth and Boundary Callbacks

The following example **requires no symlink-creation privileges**, so it runs on any normal filesystem. The program creates a dedicated temp tree, writes sample files, traverses at depths `0–3`, filters regular files via `Files.find`, records `walkFileTree` callbacks at depth 2, tests negative input, and cleans up the temp files it created.

To keep stdout identical on Windows and Linux, the code uses `root.relativize(path)`, replaces separators with `/` **only for printing**, and calls `sorted()` **only for deterministic presentation order**. Traversal itself does not promise sorting by name.

Create the file `src/main/java/demo/TreeDepthExample.java`:

~~~java
package demo;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileVisitOption;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumSet;
import java.util.List;
import java.util.stream.Stream;

public final class TreeDepthExample {
    private TreeDepthExample() {}

    private static String label(Path root, Path path) {
        if (root.equals(path)) {
            return ".";
        }
        return root.relativize(path).toString().replace('\\', '/');
    }

    static List<String> walkNames(Path root, int maxDepth) throws IOException {
        try (Stream<Path> entries = Files.walk(root, maxDepth)) {
            return entries.map(p -> label(root, p)).sorted().toList();
        }
    }

    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("tree-depth-");
        Path team = root.resolve("team");
        Path deep = team.resolve("deep");
        try {
            Files.createDirectories(deep);
            Files.writeString(root.resolve("root.txt"), "root", StandardCharsets.UTF_8);
            Files.writeString(team.resolve("member.txt"), "member", StandardCharsets.UTF_8);
            Files.writeString(deep.resolve("details.txt"), "details", StandardCharsets.UTF_8);

            System.out.println("depth0=" + walkNames(root, 0));
            System.out.println("depth1=" + walkNames(root, 1));
            System.out.println("depth2=" + walkNames(root, 2));
            System.out.println("depth3=" + walkNames(root, 3));

            try (Stream<Path> files = Files.find(root, 2,
                    (path, attrs) -> attrs.isRegularFile())) {
                List<String> found = files.map(p -> label(root, p)).sorted().toList();
                System.out.println("regular2=" + found);
            }

            List<String> events = new ArrayList<>();
            boolean[] boundaryWasVisitFile = {false};
            Files.walkFileTree(root,
                    EnumSet.noneOf(FileVisitOption.class),
                    2,
                    new SimpleFileVisitor<>() {
                        @Override
                        public FileVisitResult preVisitDirectory(Path dir, BasicFileAttributes attrs) {
                            events.add("D:" + label(root, dir));
                            return FileVisitResult.CONTINUE;
                        }

                        @Override
                        public FileVisitResult visitFile(Path file, BasicFileAttributes attrs) {
                            events.add("F:" + label(root, file));
                            if (file.equals(deep) && attrs.isDirectory()) {
                                boundaryWasVisitFile[0] = true;
                            }
                            return FileVisitResult.CONTINUE;
                        }
                    });
            System.out.println("visitorDepth2=" + events.stream().sorted().toList());
            System.out.println("boundaryDirViaVisitFile=" + boundaryWasVisitFile[0]);

            try {
                Files.walk(root, -1);
            } catch (IllegalArgumentException ex) {
                System.out.println("negativeDepth=IllegalArgumentException");
            }
        } finally {
            try (Stream<Path> cleanup = Files.walk(root)) {
                for (Path path : cleanup.sorted(Comparator.reverseOrder()).toList()) {
                    Files.deleteIfExists(path);
                }
            }
        }
    }
}
~~~

Run with JDK 21 from the directory containing `src/`:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/TreeDepthExample.java
java -cp out demo.TreeDepthExample
~~~

**Exact stdout** on the tested filesystem environment:

~~~text
depth0=[.]
depth1=[., root.txt, team]
depth2=[., root.txt, team, team/deep, team/member.txt]
depth3=[., root.txt, team, team/deep, team/deep/details.txt, team/member.txt]
regular2=[root.txt, team/member.txt]
visitorDepth2=[D:., D:team, F:root.txt, F:team/deep, F:team/member.txt]
boundaryDirViaVisitFile=true
negativeDepth=IllegalArgumentException
~~~

### Detailed Output Explanation

1. **`depth0=[.]`:** `Files.walk(root,0)` returns only `root` itself. `label` displays it as `.`.
2. **`depth1`:** adds `root.txt` and directory `team`. Does not enter `team` to see `member.txt`.
3. **`depth2`:** adds `team/member.txt` and `team/deep`. Directory `deep` at the boundary is seen, yet its child `details.txt` does not appear.
4. **`depth3`:** adds `team/deep/details.txt` because descending to level 3 is now permitted.
5. **`regular2`:** `Files.find(root,2, (p,attrs) -> attrs.isRegularFile())` selects only the two regular files at depth ≤ 2, excluding directories.
6. **`visitorDepth2`:** `D` indicates `preVisitDirectory`, `F` indicates `visitFile`. `team/deep` is a directory yet passes through `visitFile` at the maximum depth.
7. **`boundaryDirViaVisitFile=true`:** the program verifies `isDirectory()` on `team/deep` inside `visitFile`; never assume the visitor only delivers regular files.
8. **`negativeDepth=IllegalArgumentException`:** negative depth values are rejected.

This is a **controlled test** that does not intentionally create symlinks or dangerous loops. Print order is `sorted()` after traversal, because filesystem entry ordering is not what is under test here.

## 6. Default Behavior: **Do Not Follow Symbolic Links**

A **symbolic link** is a filesystem object holding a path to another file or directory. Upon encountering a symlink to a directory, a program has two distinct choices:

- **Do not follow links (default):** the symlink can appear as an element in the results, yet **its target directory's children are not traversed** through it.
- **Follow links (`FOLLOW_LINKS`):** traversal can step through the symlink into the target directory and continue deeper, within `maxDepth`.

Example:

~~~text
/work/root/
  link -> /other/archive/
               record.json
~~~

This is a conceptual diagram, not Java symlink-creation syntax. If `start=/work/root`:

| Call | Link-Related Result |
| --- | --- |
| `Files.walk(start, 1)` | Can see `link` at depth 1; does not see `link/record.json` |
| `Files.walk(start, 2)` | Still does not cross `link` without `FOLLOW_LINKS` |
| `Files.walk(start, 1, FOLLOW_LINKS)` | Sees `link` at depth 1; cannot enter children due to depth limit |
| `Files.walk(start, 2, FOLLOW_LINKS)` | Can see `link/record.json` at depth 2 |
| `Files.walkFileTree(start, Set.of(FOLLOW_LINKS), 2, visitor)` | Can enter target directory via link and invoke visitor for children at depth 2 |

Actual results require the file/link to exist, provider support for links, and sufficient permissions. **`FOLLOW_LINKS` does not lift the depth limit**; it only changes whether links are traversed.

### 6.1. Proper Configuration Syntax for Both APIs

With `Files.walk`, options are **`FileVisitOption...` varargs**:

~~~java
try (Stream<Path> entries = Files.walk(
        start, 2, FileVisitOption.FOLLOW_LINKS)) {
    entries.forEach(System.out::println);
}
~~~

With `Files.walkFileTree`, options are a **`Set<FileVisitOption>`**:

~~~java
Files.walkFileTree(
        start,
        EnumSet.of(FileVisitOption.FOLLOW_LINKS),
        2,
        visitor);
~~~

Both are illustrative snippets with valid inputs and `IOException` handling.

**Do not confuse:** `LinkOption.NOFOLLOW_LINKS` is used for attribute/path query APIs supporting `LinkOption` (such as `Files.isDirectory`, `Files.readAttributes`, or `Path.toRealPath`). It is **not** a `FileVisitOption` passed to `Files.walk`. For traversal, **not following links is already the default**; the only public `FileVisitOption` constant in Java 21 is `FOLLOW_LINKS`.

### 6.2. `Files.isDirectory` and Observing Symlinks

Given `link` pointing to an existing directory:

~~~java
boolean directoryThroughLink = Files.isDirectory(link);
boolean linkItselfIsDirectory =
        Files.isDirectory(link, LinkOption.NOFOLLOW_LINKS);
boolean symbolicLink = Files.isSymbolicLink(link);
~~~

This is an illustrative snippet requiring `Path link`. Typically:

- `directoryThroughLink` is `true` because the check follows the link to the target directory by default.
- `linkItselfIsDirectory` is `false` because without following links, the inspected object is a symlink, not a regular directory.
- `symbolicLink` is `true`.

Note: these checks reflect state **at the moment of the call**; links or targets can change before traversal or before opening a file.

## 7. Optional Java 21 Program: Testing a Link Pointing Outside the Start Tree

This section requires a filesystem and account with **permission to create symbolic links**. Some Windows environments or filesystems do not allow it; the program **skips the link test separately** if link creation fails, rather than pretending to have verified link-following in that case.

The example creates a temp space containing `start/` and `outside/`, places `secret.txt` in `outside/`, and creates `start/alias` as a symlink to `outside/`. Both directories sit inside **program-created temp space**, yet `outside` lies **outside the traversal root `start`**.

Create the file `src/main/java/demo/SymlinkDepthExample.java`:

~~~java
package demo;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileVisitOption;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Stream;

public final class SymlinkDepthExample {
    private SymlinkDepthExample() {}

    static List<String> names(Path root, int depth, FileVisitOption... options)
            throws IOException {
        try (Stream<Path> entries = Files.walk(root, depth, options)) {
            return entries.map(p -> root.equals(p)
                    ? "." : root.relativize(p).toString().replace('\\', '/'))
                    .sorted()
                    .toList();
        }
    }

    public static void main(String[] args) throws IOException {
        Path space = Files.createTempDirectory("walk-link-");
        Path start = space.resolve("start");
        Path outside = space.resolve("outside");
        try {
            Files.createDirectories(start);
            Files.createDirectories(outside);
            Files.writeString(outside.resolve("secret.txt"), "data", StandardCharsets.UTF_8);

            Path link = start.resolve("alias");
            boolean supported = true;
            try {
                Files.createSymbolicLink(link, outside);
            } catch (UnsupportedOperationException | SecurityException | IOException ex) {
                supported = false;
            }

            if (!supported) {
                System.out.println("symlinks=unavailable");
            } else {
                System.out.println("nofollow-depth2=" + names(start, 2));
                System.out.println("follow-depth1="
                        + names(start, 1, FileVisitOption.FOLLOW_LINKS));
                System.out.println("follow-depth2="
                        + names(start, 2, FileVisitOption.FOLLOW_LINKS));
                System.out.println("is-link=" + Files.isSymbolicLink(link));
                System.out.println("is-dir-follow=" + Files.isDirectory(link));
                System.out.println("is-dir-no-follow="
                        + Files.isDirectory(link, LinkOption.NOFOLLOW_LINKS));
                System.out.println("outside-when-followed="
                        + !link.resolve("secret.txt").toRealPath()
                                .startsWith(start.toRealPath()));
            }
        } finally {
            try (Stream<Path> paths = Files.walk(space)) {
                for (Path path : paths.sorted(Comparator.reverseOrder()).toList()) {
                    Files.deleteIfExists(path);
                }
            }
        }
    }
}
~~~

Run just like the main example:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/SymlinkDepthExample.java
java -cp out demo.SymlinkDepthExample
~~~

**If creating symbolic links is not permitted in the test environment**, the output is:

~~~text
symlinks=unavailable
~~~

This was also the observed outcome in the Windows environment used to test this example: it compiles cleanly and exits safely without claiming to have traversed real symlinks.

**If the filesystem allows creating and following symlinks** as described, the output for the corresponding checks is:

~~~text
nofollow-depth2=[., alias]
follow-depth1=[., alias]
follow-depth2=[., alias, alias/secret.txt]
is-link=true
is-dir-follow=true
is-dir-no-follow=false
outside-when-followed=true
~~~

Keep this distinction clear: the output above represents **the expected result per test structure when links are actually created**, not stdout observed in an environment without link-creation permissions.

Meaning: by default links are not followed, so only `alias` is seen; enabling `FOLLOW_LINKS` with depth 2 reveals `alias/secret.txt`. The real target of that path **resides outside `start`**, even though `root.relativize(...)` makes it look like a child file.

## 8. Following Links Can Create **Cycles**

Suppose:

~~~text
root/
  dir/
    back -> root/
~~~

If `FOLLOW_LINKS` is enabled, paths could form `root/dir/back/dir/back/...` if traversal lacked cycle detection.

Per Javadoc, when `FOLLOW_LINKS` is enabled, Java tracks ancestors of traversed directories to detect **cycles back to an ancestor directory**. It may use `file-key` or `Files.isSameFile` if keys are unavailable.

- With `Files.walkFileTree`, a cycle is reported to `visitFileFailed` as a `FileSystemLoopException`.
- With `Files.walk` / `Files.find`, an I/O error occurring during lazy iteration can surface as `UncheckedIOException` whose cause is `FileSystemLoopException`.
- Cycle detection prevents traversal from looping infinitely through ancestors, yet **does not guarantee** that link graphs with multiple cross-references are visited **only once**. A non-ancestor file or directory can be reached through multiple aliases.

Illustrative example inside a visitor:

~~~java
@Override
public FileVisitResult visitFileFailed(Path file, IOException exc)
        throws IOException {
    if (exc instanceof FileSystemLoopException) {
        System.err.println("Cycle: " + file);
        return FileVisitResult.CONTINUE;
    }
    throw exc;
}
~~~

This is an **illustrative callback** requiring imports for `FileSystemLoopException`, `IOException`, `Path`, and `FileVisitResult`, placed inside a class extending `SimpleFileVisitor<Path>`. Only `CONTINUE` if application policy permits skipping cycles; other access errors should be reported or handled transparently.

**Never use `FOLLOW_LINKS` unconditionally in programs that copy, delete, or scan untrusted files.** It can lead traversal outside the root directory; cycle detection **does not replace** scope security policies.

## 9. `maxDepth` **Is Not a Sandbox**

A dangerous misconception is: "Since I limited depth to 2, nothing outside my chosen directory can possibly be accessed."

False. If `start/alias` is a symlink to `/outside`, enabling `FOLLOW_LINKS` allows reaching `alias/file` at depth 2 even though **the real target** lies outside `start`. Depth measures **traversal path steps**, not real-path filesystem boundaries.

Therefore, when handling untrusted data:

1. Decide explicitly whether symlinks should be followed. **Not following by default** is usually safer for indexing/copying/deleting trees where escaping scope is unacceptable.
2. If following is mandatory, define valid **real-directory scopes**, verify link targets, and enforce permissions in actual file-operation architecture.
3. Do not treat `Path.normalize()` or `Path.startsWith(root)` on lexical paths as proof that a path cannot escape root.
4. If an attacker can swap links between check and file open, **TOCTOU** can occur. Even `toRealPath` only verifies at call time; stronger protections like permission isolation or directory-handle APIs are needed where appropriate.
5. `maxDepth` does not bound item count, CPU, total bytes, or runtime. If a *budget* is required, add explicit item/size/time counters and stop policies.

### 9.1. Reading, Copying, and Deleting Trees Have Different Goals

- **Traversing for display:** symlinks can be listed as entries without following them.
- **Searching for files:** define a clear policy on whether to include link targets and whether the same file may appear under multiple aliases.
- **Copying trees:** if following, decide whether to copy target contents or the link itself, and account for escaping root, cycles, and metadata. Never infer from names.
- **Deleting trees:** following links can traverse and delete contents **outside** the intended cleanup directory. Never blindly copy `FOLLOW_LINKS` examples into production deletion code.

**An API option does not replace a security policy.** Even though Java detects ancestor loops, it does not determine for you which data is authorized to be read or deleted.

## 10. Different `IOException` Handling Between Stream and FileVisitor

### 10.1. `Files.walk` and `Files.find`

Separate the two phases:

~~~java
try (Stream<Path> paths = Files.walk(start, 3)) {
    paths.forEach(System.out::println);
}
~~~

This is an illustrative snippet. `Files.walk(...)` can throw checked `IOException` immediately when creating the stream if accessing `start` fails. After creation succeeds, `forEach` can throw **`UncheckedIOException`** when an error happens during lazy iteration.

Pattern distinguishing both:

~~~java
try (Stream<Path> paths = Files.walk(start, 3)) {
    paths.forEach(System.out::println);
} catch (UncheckedIOException ex) {
    IOException cause = ex.getCause();
    // Handle I/O error occurring during lazy traversal.
} catch (IOException ex) {
    // Handle error opening start / checked errors from Files.walk/close.
}
~~~

This is an illustrative snippet requiring imports for `java.io.UncheckedIOException` and `java.io.IOException`. Depending on the use case, you may let errors propagate instead of catching inside the pipeline.

**Do not forget try-with-resources:** even if the `Stream` throws inside a terminal operation, the directory handles it owns still need timely closure.

### 10.2. `Files.walkFileTree`

With a visitor:

~~~java
Files.walkFileTree(start, options, maxDepth, new SimpleFileVisitor<>() {
    @Override
    public FileVisitResult visitFileFailed(Path file, IOException exc)
            throws IOException {
        throw exc;
    }
});
~~~

This is an illustrative snippet. On attribute errors, directory-open failures, or symlink loops, the visitor can decide:

- **Report error:** rethrow `exc`.
- **Intentional skip:** log/record and return `CONTINUE` if policy permits.
- **Stop traversal:** return `TERMINATE` when stopping is warranted.

Do not ignore all errors and treat results as a "complete scan". Ignoring permission errors can drop files from results; this decision must be reflected in application reports/telemetry.

### 10.3. `postVisitDirectory` and Directory Traversal Errors

If all entries in a directory could not be read, `postVisitDirectory(dir, exc)` can be invoked with `exc != null`. Scanning applications must record or rethrow that error; do not handle only `visitFileFailed` and assume the rest of traversal was guaranteed error-free.

## 11. Optimizing Scope and Performance

`maxDepth` is a tool to shrink the traversed region, though not sufficient for every optimization case:

| Requirement | Recommendation |
| --- | --- |
| Inspect only root directory | `Files.walk(root, 0)` |
| Inspect only direct children | `Files.walk(root, 1)` |
| Inspect only two child levels | `Files.walk(root, 2)` |
| Need attributes and filtering | `Files.find(root, depth, predicate)` |
| Need to skip `.git` and control callbacks | `walkFileTree` + `SKIP_SUBTREE` |
| Need per-element error handling | `walkFileTree` + `visitFileFailed` |
| Genuinely need to follow symlinks | `FileVisitOption.FOLLOW_LINKS`, with real-path/cycle policies |
| Want symlinks treated only as entries | Omit `FOLLOW_LINKS` |
| Want only a fixed number of results | `limit(n)` or custom counter; **do not substitute `maxDepth`** |
| Want to exclude all files outside permitted directory | Do not rely on depth alone; enforce real access bounds |

Avoid defaulting to `Files.walk(root, Integer.MAX_VALUE)` everywhere. On large trees, this can incur heavy cost and hold open directories while the stream is consumed. When deep traversal is unneeded, set the smallest appropriate `maxDepth`.

### 11.1. Traversal Order vs. Display Order

Traversal is **depth-first**, yet Javadoc does not promise alphabetical listing within each directory. In tests, `sorted()` produces reproducible stdout; in production apps, `sorted()` on a stream may buffer many elements before emitting, consuming memory.

If data is huge and ordering is needed, consider sorting per directory per use case or writing results to an index; do not assume the entire tree fits comfortably in `sorted().toList()`.

### 11.2. Tree Mutating Mid-Scan

`Files.walk` is **weakly consistent**, not an immutable snapshot. A newly created file may or may not appear, and a newly deleted file may cause an error or vanish. Therefore:

- Do not use a single walk to guarantee a complete file manifest under concurrent writes, unless storage provides snapshots or locking.
- When opening a file returned by the walker, still handle `IOException`: the file may have vanished or changed.
- Do not treat `Files.isDirectory(path)` prior to traversal as guaranteeing the directory still exists.

## 12. Edge Cases and Important Misconceptions

**Case 1 — `maxDepth=0`.** The stream contains only `start`. With `walkFileTree`, a `start` directory at depth 0 is delivered to `visitFile` at the boundary rather than entering `preVisitDirectory` for children.

**Case 2 — `maxDepth=1`.** The stream contains `start` and direct children. A directory link at depth 1 still appears, yet its children are not entered even when `FOLLOW_LINKS` is enabled.

**Case 3 — Link to a regular file.** Even when following links, a link to a file does not become a directory; traversal has no "children" to descend into. Checking whether the entry is a symbolic link versus inspecting the target's attributes is a question of choosing the right `FileVisitOption` and `LinkOption`.

**Case 4 — Dangling symlink.** When `FOLLOW_LINKS` is set yet the target is unreadable, Javadoc states the walker attempts to read the attributes of **the link itself**; if readable, `visitFile` may be called for the link rather than always immediately throwing `NoSuchFileException`. If attributes cannot be read, `visitFileFailed` or an iteration error occurs per API.

**Case 5 — Symlink loop.** Enabling `FOLLOW_LINKS` can trigger `FileSystemLoopException`. With stream walkers, the error can be wrapped in `UncheckedIOException`; with visitors, it is reported via `visitFileFailed`.

**Case 6 — Nonexistent start path.** `Files.walk` can throw `IOException` when accessing `start`. `Files.walkFileTree` can report the error via the visitor. Do not assume every walk returns an empty stream.

**Case 7 — Negative depth.** Throws `IllegalArgumentException`, rather than meaning "entire tree".

**Case 8 — Depth alone does not limit item count.** A million files directly under `root` can all be found at depth 1. Enforce separate resource budgets if needed.

**Case 9 — Filesystem providers and privileges.** Some environments disallow creating symbolic links or do not support them. Code should not fail just because an auxiliary example requires special privileges; isolate optional symlink tests and distinguish skipped tests from confirmed follow-links runs.

**Case 10 — No-follow does not mean "immune to races".** If an actor can swap paths mid-traversal, any file operation must still handle volatility and corresponding safety policies.

## 13. Common Mistakes and Fixes

| Mistake | What Actually Happens | Right Approach |
| --- | --- | --- |
| Thinking depth 0 means "traverse nothing" | `start` is still visited | Remember `start` is at level 0 |
| Thinking depth 2 means "2 levels below grandchildren" | Level 0 is `start`, level 1 children, level 2 grandchildren | Draw the tree and label levels |
| Using `walkFileTree` assuming `visitFile` only receives regular files | Directories right at `maxDepth` also enter `visitFile` | Check `attrs.isDirectory()` |
| Thinking the walker follows symlinks automatically | Default is no-follow | Enable `FOLLOW_LINKS` only when needed |
| Passing `LinkOption.NOFOLLOW_LINKS` to `Files.walk` | Wrong option enum | Omit option for no-follow; pass `FileVisitOption.FOLLOW_LINKS` to follow |
| Using `FOLLOW_LINKS` without considering loops | Can trigger `FileSystemLoopException` | Handle visitor failure or `UncheckedIOException` |
| Trusting `maxDepth` to keep data inside real root | Symlinks can reach files outside root | Design real-directory security separately |
| Forgetting to close `Files.walk`/`find` Stream | Keeps directory resources open | Use `try-with-resources` |
| Catching only `IOException` after stream creation | Lazy iteration can throw `UncheckedIOException` | Handle both phases |
| Thinking traversal is always alphabetical | No guaranteed sorted naming | Sort explicitly if needed |
| Assuming the file set cannot change mid-walk | Stream is weakly consistent | Use snapshots/locking/error handling as needed |
| Using `find` while ignoring provided `attrs` | May unnecessarily re-read attributes | Use `BasicFileAttributes` in the predicate |
| Using `maxDepth` to limit file count or bytes | Does not enforce resource budgets | Add explicit count/size/time limits |
| Forgetting error handling in `postVisitDirectory` | Can mistakenly treat scan as complete | Inspect `exc` and report errors when needed |
| Following links when deleting arbitrary trees | Can affect contents outside root | Do not follow unless strictly safe and authorized |

## 14. Exercises and Answers

**Exercise 1.** A tree has `root/a/b/file.txt`, with `root` at depth 0. Does `Files.walk(root, 2)` return `file.txt`?

**Answer:** No. `a` is at depth 1, `b` at depth 2, and `file.txt` at depth 3. With `maxDepth` 2, `b` can appear, yet its children are not entered.

**Exercise 2.** What does `Files.walk(root, 0)` return if `root` exists and is accessible?

**Answer:** A stream containing only `root` itself, with no child entries.

**Exercise 3.** A visitor bounded by `maxDepth=2` receives a directory at depth 2 via which callback?

**Answer:** `visitFile`, not `preVisitDirectory` for that directory; its children are not traversed.

**Exercise 4.** Can `LinkOption.NOFOLLOW_LINKS` be passed as a `FileVisitOption` parameter to `Files.walk`?

**Answer:** No. The two enums serve different purposes; `Files.walk` already defaults to not following links. To follow links, pass `FileVisitOption.FOLLOW_LINKS`.

**Exercise 5.** If `root/alias` points to a directory outside `root`, does enabling `FOLLOW_LINKS` with `maxDepth=2` guarantee all accessed data stays inside the real `root`?

**Answer:** No. The walker can reach `root/alias/file` at depth 2, whose real path is a file outside `root`. Depth is not a security boundary.

**Exercise 6.** A symlink at depth 1 points to a directory with child files. If `FOLLOW_LINKS` is enabled yet `maxDepth=1`, are the child files seen?

**Answer:** No. The link at depth 1 is visited, yet cannot be descended into further because the depth limit was reached.

**Exercise 7.** When does `FileSystemLoopException` occur and how should it be handled?

**Answer:** It can occur when `FOLLOW_LINKS` is enabled and a link leads to an ancestor directory. `walkFileTree` reports it via `visitFileFailed`; `Files.walk` can throw `UncheckedIOException` during iteration. Handle it intentionally; never swallow all errors.

**Exercise 8.** If a `Files.walk` stream only calls `findFirst()` and finishes, does it still need to be closed?

**Answer:** Yes. The stream holds directory resources; always close it with `try-with-resources` or an equivalent mechanism.

**Exercise 9.** How is `Files.find(root, depth, (path, attrs) -> attrs.isRegularFile())` better than `Files.walk(...).filter(p -> Files.isRegularFile(p))`?

**Answer:** `Files.find` passes `BasicFileAttributes` directly to the predicate, potentially avoiding re-reading attributes. You still must close the stream and handle I/O errors.

**Exercise 10.** Does `maxDepth=1` guarantee visiting at most 10 files?

**Answer:** No. It only limits depth levels; `root` may contain a huge number of direct files. Separate count/bytes/time limits are needed.

**Exercise 11.** Should `FOLLOW_LINKS` be used by default for a tool deleting a user-specified directory?

**Answer:** No. Links can lead outside the chosen tree. Without an explicit policy allowing it, keep the default no-follow behavior and design deletion safely against symlinks and races.

## 15. Checklist and Official Documentation

- [ ] Verify `start` is depth 0 and choose an appropriate `maxDepth >= 0`.
- [ ] Remember `Files.walk` includes `start` itself, not only child files.
- [ ] Choose `walk`/`find` when you want a stream; `walkFileTree` when callbacks and subtree/error control are needed.
- [ ] At the `maxDepth` boundary of `walkFileTree`, check directories inside `visitFile` via attributes.
- [ ] Do not follow symlinks by default; enable `FOLLOW_LINKS` only when genuinely needed.
- [ ] Do not confuse `FileVisitOption.FOLLOW_LINKS` with `LinkOption.NOFOLLOW_LINKS`.
- [ ] When following links, plan handling for `FileSystemLoopException` and targets outside `root`.
- [ ] Close every `Files.walk`/`find` stream with `try-with-resources`.
- [ ] Distinguish checked `IOException` on open from `UncheckedIOException` during lazy iteration.
- [ ] Never treat `maxDepth` as a limit on file count, bytes, runtime, or a sandbox.
- [ ] Never rely on filename order without sorting explicitly.
- [ ] Never assume traversal is an immutable snapshot of the filesystem.
- [ ] For copy/delete tools, enforce real scope, symlink, and permission controls via dedicated policies.
- [ ] Run the Java 21 example to observe depths 0–3 and the optional symlink test if supported by the provider.

**Official Documentation (APIs still apply on modern Java):**

- [Java SE 21 — Files.walk](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html#walk(java.nio.file.Path,int,java.nio.file.FileVisitOption...)): depth, lazy streams, `FOLLOW_LINKS`, and traversal errors.
- [Java SE 21 — Files.walkFileTree](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html#walkFileTree(java.nio.file.Path,java.util.Set,int,java.nio.file.FileVisitor)): callbacks, `maxDepth`, cycle handling, and boundary directories.
- [Java SE 21 — Files.find](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html#find(java.nio.file.Path,int,java.util.function.BiPredicate,java.nio.file.FileVisitOption...)): filtering with `BasicFileAttributes` and depth limits.
- [Java SE 21 — FileVisitOption](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/FileVisitOption.html): `FOLLOW_LINKS` enum.
- [Java SE 21 — FileVisitResult](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/FileVisitResult.html): `CONTINUE`, `SKIP_SUBTREE`, `SKIP_SIBLINGS`, `TERMINATE`.
- [Java SE 21 — SimpleFileVisitor](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/SimpleFileVisitor.html): default callbacks and failure handling.
- [Java SE 21 — FileSystemLoopException](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/FileSystemLoopException.html): cycle error when following links.
- [Java SE 21 — LinkOption](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/LinkOption.html): specifying no-follow policy when inspecting attributes/real paths.

**Conclusion:** `maxDepth` defines **the traversal levels starting from `start`**, whereas `FOLLOW_LINKS` determines whether to cross symbolic links to directories. Depth limits help control logical scope, yet **do not by themselves prevent out-of-root access via symlinks** and do not replace error handling, resource budgets, or security controls. In modern programs, use `Files.walk`/`find` with proper stream closure, or `walkFileTree` with an appropriate visitor, and follow links only when application policy permits.