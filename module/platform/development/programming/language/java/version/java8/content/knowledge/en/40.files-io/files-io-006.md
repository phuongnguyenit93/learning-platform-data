# FOLLOW_LINKS and Symbolic Link Loops During File Traversal in Java

When traversing a directory tree with Java NIO.2, a symbolic link (*symlink*) can point to a file, another directory, or even back to an **ancestor directory** of the path currently being traversed. If a program recurses on its own without a link-following strategy and cycle detection, it may read duplicate files, escape the allowed directory, run for a very long time, or enter an infinite loop.

Current `java.nio.file` APIs provide the `FileVisitOption.FOLLOW_LINKS` option when walking trees via `Files.walkFileTree`, `Files.walk`, or `Files.find`. **By default, these traversals do not follow symbolic links automatically**. When `FOLLOW_LINKS` is enabled, Java has a mechanism to detect **cycles pointing back to an ancestor directory** and represents that condition with `FileSystemLoopException`.

Example directory tree:

~~~text
demo/
└── child/
    └── back -> ..

Path "demo/child/back" is a symbolic link.
Target ".." is resolved relative to the directory containing the link: "demo/child".
Therefore back points back to "demo", an ancestor of "child".
~~~

When `FOLLOW_LINKS` is enabled and traversing from `demo`, entering `child/back` points back to `demo`. That is a **symbolic link loop**. With `walkFileTree`, Java calls `visitFileFailed` with `FileSystemLoopException`. With `Files.walk`, the error raised while the stream is consumed may be wrapped in `UncheckedIOException`.

**Early takeaway:** enable `FOLLOW_LINKS` only when you genuinely need to read content behind links and have defined policies for **loop handling, depth limits, directory boundaries, permissions, resource cleanup, and concurrently changing data**. Do not call `Path.normalize()` and assume all symlinks are resolved.

This lesson belongs to Java 8 **Files and I/O**, focusing directly on **FOLLOW_LINKS and symbolic link loops**, with an API comparison table, detection mechanisms, runnable Java examples, error handling, security, traversal limits, and a checklist. All presented APIs have existed since Java 7/8 and **remain supported in modern JDKs**; no obsolete techniques are included.

## 1. What Is a Symbolic Link?

A symbolic link is a special filesystem object storing a **reference to a target path**. It differs from a regular directory and differs from a file copy. When an application opens a link in a way that **follows** it, the filesystem typically forwards the operation to the target the link points to.

Three common cases:

~~~text
A. Link to a file:
project/config-current -> config-v3.properties

B. Link to a directory:
project/deps -> ../shared-libs

C. Link creating a loop:
project/src/back -> ..
~~~

**Links can be absolute or relative.** For a relative link target, the target is interpreted relative to the **directory containing the link itself**, not relative to the Java application's working directory by default.

Example:

~~~java
Path target = Files.readSymbolicLink(link);
// target can be a relative Path like Paths.get("..")
~~~

This is **illustrative code**, where `link` is an externally supplied `Path`. `Files.readSymbolicLink` returns the path stored inside the link; it **does not** guarantee returning a fully resolved real path to the target.

### 1.1. A Symbolic Link Is Not a Hard Link

A **hard link** is another directory entry referencing the same file object on supporting filesystems. A symbolic link holds a path-based reference and can point across volumes or to a target that does not yet exist. This lesson discusses **symbolic links**; do not conflate symlink loop mechanics with hard links.

### 1.2. Broken / Dangling Symbolic Links

If the target no longer exists, a symlink can still exist as a special file:

~~~java
boolean existsFollow = Files.exists(link);
boolean existsLink = Files.exists(
    link, LinkOption.NOFOLLOW_LINKS);
boolean isLink = Files.isSymbolicLink(link);
~~~

This is illustrative code; actual results depend on filesystem state and permissions. When the target is missing, `existsFollow` can be `false` while `existsLink` and `isLink` are `true`.

Do not assume `Files.exists(...) == false` lets you definitively conclude the path does not exist: the documentation notes that a check may simply be unable to verify existence. File status results can also go stale as soon as the check returns.

## 2. Distinguishing `FileVisitOption.FOLLOW_LINKS` and `LinkOption.NOFOLLOW_LINKS`

These two enums have similar names but are used in **different API contexts**:

| Enum | Key value | Where is it used? | Meaning |
| --- | --- | --- | --- |
| `FileVisitOption` | `FOLLOW_LINKS` | `Files.walkFileTree`, `Files.walk`, `Files.find` | Allows traversal to **follow** symlinks when walking a tree |
| `LinkOption` | `NOFOLLOW_LINKS` | `Files.isDirectory`, `Files.readAttributes`, `Files.exists`, `Path.toRealPath`, and supporting attribute APIs | When supported by the check/operation, inspects the **link itself** rather than its target |

**Wrong API type:**

~~~java
// COUNTEREXAMPLE: LinkOption is not a FileVisitOption.
// Files.walk(start, LinkOption.NOFOLLOW_LINKS);
~~~

**Correct usage:**

~~~java
// Do not follow symlinks by default:
Files.walk(start);

// Explicitly opt in to following symlinks:
Files.walk(start, FileVisitOption.FOLLOW_LINKS);

// Check attributes of the link itself:
Files.isDirectory(path, LinkOption.NOFOLLOW_LINKS);
~~~

This is **illustrative code**; `start`/`path` must be provided, and the stream created by `Files.walk` must be closed with try-with-resources. Do not pass `LinkOption.NOFOLLOW_LINKS` to `Files.walk`; to avoid following links, simply **omit `FOLLOW_LINKS`**.

### 2.1. `Files.isSymbolicLink`, `isDirectory`, and `NOFOLLOW_LINKS`

~~~java
Files.isSymbolicLink(path); // Checks if path itself is a symlink.
Files.isDirectory(path);    // Usually follows links by default.
Files.isDirectory(path, LinkOption.NOFOLLOW_LINKS);
~~~

For a link `back` pointing to a **real directory**:

- `Files.isSymbolicLink(back)` → `true`.
- `Files.isDirectory(back)` → `true` when the target is accessible.
- `Files.isDirectory(back, NOFOLLOW_LINKS)` → `false` because the `back` entry itself is a link, not a directory.

A `false` from `isDirectory` calls can also happen if attributes cannot be determined or permission is denied; do not interpret the error kind from a boolean alone. When detailed info or exceptions are needed, use `Files.readAttributes`.

## 3. Tree Traversal Approaches: `walkFileTree`, `walk`, and `find`

| API | Return type | Direct callback for I/O/cycle errors? | Resource management |
| --- | --- | --- | --- |
| `Files.walkFileTree(start, visitor)` | `Path` after traversal finishes | Yes: `FileVisitor.visitFileFailed` | NIO closes directory handles during traversal |
| `Files.walkFileTree(start, options, maxDepth, visitor)` | `Path` | Yes: `visitFileFailed` and `postVisitDirectory` | NIO manages opening/closing directories during traversal |
| `Files.walk(start, options...)` | `Stream<Path>` | No `FileVisitor`; lazy traversal errors can be `UncheckedIOException` | **Caller must close stream** |
| `Files.walk(start, maxDepth, options...)` | `Stream<Path>` | I/O errors during stream consumption can be wrapped | **try-with-resources** |
| `Files.find(start, maxDepth, matcher, options...)` | `Stream<Path>` | Receives `BasicFileAttributes` along with `Path` in matcher | **try-with-resources** |

**`walkFileTree` has existed since Java 7**, and `Files.walk` and `Files.find` were added in **Java 8**. All remain appropriate in modern Java. Do not use Java 9+/21+ APIs and mistakenly label them as Java 8 compatible examples.

### 3.1. `Files.walkFileTree` Does Not Follow by Default

~~~java
Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
    @Override
    public FileVisitResult visitFile(
            Path file, BasicFileAttributes attrs) {
        if (attrs.isSymbolicLink()) {
            System.out.println("Link: " + file);
        }
        return FileVisitResult.CONTINUE;
    }
});
~~~

This is **illustrative code**, requiring `java.nio.file` classes and `BasicFileAttributes`; `root` is a real `Path`. Without following by default, a symlink to a directory is treated as **a single entry** passed to `visitFile`, rather than automatically descending into the target.

If the callback needs target information, it must explicitly call appropriate read operations with an error policy; `attrs` under default no-follow describes the **link entry** itself.

### 3.2. `Files.walkFileTree` with `FOLLOW_LINKS`

~~~java
Files.walkFileTree(
    root,
    EnumSet.of(FileVisitOption.FOLLOW_LINKS),
    Integer.MAX_VALUE,
    visitor
);
~~~

This is illustrative code where `visitor` is a constructed `FileVisitor<Path>`. The signature requires `Set<FileVisitOption>` and `maxDepth`; do not replace `EnumSet` with `LinkOption.NOFOLLOW_LINKS`.

When a directory symlink points to another directory, traversal can enter the target. However, Java tracks identifiers for directories along the **current traversal path** to check if an entry points back to an **ancestor directory**.

### 3.3. `Files.walk` Returning `Stream<Path>`

~~~java
try (Stream<Path> paths =
         Files.walk(root, FileVisitOption.FOLLOW_LINKS)) {
    paths.filter(Files::isRegularFile)
         .forEach(System.out::println);
}
~~~

This is **illustrative code** requiring `import java.util.stream.Stream;` and a supplied `root`. The stream is populated **lazily** when consumed rather than reading the entire tree at the `walk` call. It can hold **open directory handles**, so it must be closed with try-with-resources.

If traversal hits a loop during consumption, the pipeline can throw `UncheckedIOException` with cause `FileSystemLoopException`. Do not merely put a `catch (IOException)` around the `Files.walk` call and believe every error in `forEach` is handled.

### 3.4. `Files.find` and Attribute-Receiving Matchers

~~~java
try (Stream<Path> paths = Files.find(
        root,
        12,
        (path, attrs) -> attrs.isRegularFile(),
        FileVisitOption.FOLLOW_LINKS)) {
    paths.forEach(System.out::println);
}
~~~

This is an illustrative snippet requiring `import Stream` and a supplied `root`. The matcher receives `BasicFileAttributes` for each entry, avoiding repeated `Files.readAttributes` calls compared to `walk(...).filter(path -> Files.isRegularFile(path))`.

**However, `Files.find` still adheres to the same link-handling and cycle rules as the corresponding tree walk.** It is not a search immune to cycles. The stream must also be closed.

## 4. How Does a Symbolic Link Loop Form?

Picture this:

~~~text
backup/
└── current/
    ├── manifest.txt
    └── back -> ..

Traversal:
backup -> current -> back -> backup -> current -> back -> ...
~~~

Here `back` is a link with relative target `..`. Without bounds or cycle detection, a naive hand-written recursive algorithm could loop forever.

### 4.1. Cycle Back to an Ancestor

The `Files.walkFileTree` Javadoc describes a cycle when an entry inside a directory leads to an **ancestor** directory of the current traversal path. With `FOLLOW_LINKS` enabled, Java tracks directories already entered along that path. Detection uses:

- `BasicFileAttributes.fileKey()` when the filesystem provider supplies a suitable key, or
- `Files.isSameFile(...)` when no file key is available to determine whether a directory is the same object as an ancestor.

When detected, the behavior is standardized as **an I/O error of type `FileSystemLoopException`**.

### 4.2. Not Every Symlink Is a Cycle

~~~text
root/
├── shared/
│   └── data.txt
├── folderA/
│   └── sharedLink -> ../shared
└── folderB/
    └── anotherLink -> ../shared
~~~

Two links pointing to the same `shared` directory do not necessarily form an **ancestor cycle during traversal**. They can cause the same content to be observed **along multiple paths**. Cycle detection is not a guarantee that **each physical file is visited only once globally**.

If an application needs deduplication by file identity (for example, computing disk usage without double-counting), it must design its own identity tracking using file keys or `Files.isSameFile`/canonical identity, taking providers, permissions, and concurrent file changes into account.

### 4.3. Not All Filesystems Support Symlinks Identically

The ability to create or follow links depends on the filesystem provider, operating system, sandbox, and privileges. On Windows, creating a symbolic link can be restricted by configuration or process privileges. On filesystems that do not support links, `Files.createSymbolicLink` can throw `UnsupportedOperationException`; I/O or permission errors can be reported as `IOException` or `SecurityException`.

**Do not write tests assuming symlink creation always succeeds on every CI machine.** The full example below includes a branch reporting when the environment forbids link creation, and was compiled and verified on an environment supporting symlinks.

## 5. Where Does `FileSystemLoopException` Appear?

`FileSystemLoopException` is a checked exception in package `java.nio.file`, extending `FileSystemException` → `IOException`. However, how the API **reports** the exception to the caller differs.

### 5.1. `walkFileTree`: `visitFileFailed`

~~~java
FileVisitor<Path> visitor = new SimpleFileVisitor<Path>() {
    @Override
    public FileVisitResult visitFileFailed(
            Path file, IOException exc) throws IOException {
        if (exc instanceof FileSystemLoopException) {
            System.out.println("Cycle: " + file);
            return FileVisitResult.CONTINUE;
        }
        throw exc;
    }
};

Files.walkFileTree(
    root,
    EnumSet.of(FileVisitOption.FOLLOW_LINKS),
    Integer.MAX_VALUE,
    visitor
);
~~~

This is an illustrative snippet (requiring `root` and imports). When a directory symlink pointing to an ancestor is found, Java invokes `visitFileFailed` with `FileSystemLoopException`. The callback can **handle it specifically** and return `CONTINUE` to proceed to other entries, or rethrow to stop traversal.

**Note:** `SimpleFileVisitor.visitFileFailed` **rethrows the `IOException` by default**. To skip a loop and continue, you must override this method. Do not place `catch (FileSystemLoopException)` outside and expect fine-grained loop handling like inside the callback.

### 5.2. `Files.walk`: Error Can Arise While the Stream Is Running

~~~java
try (Stream<Path> stream =
         Files.walk(root, FileVisitOption.FOLLOW_LINKS)) {
    stream.forEach(path -> {
        // Process discovered path.
    });
} catch (UncheckedIOException error) {
    IOException cause = error.getCause();
    if (cause instanceof FileSystemLoopException) {
        System.err.println("Cycle found: " + cause.getMessage());
    } else {
        throw error;
    }
}
~~~

This is illustrative code (requiring imports). When an I/O error arises during stream consumption, `Files.walk` can wrap it in `UncheckedIOException`. Distinguish loop errors from permission errors, directory read errors, unreachable mounts, or other I/O errors; **do not catch every `UncheckedIOException` and silently treat it as a loop**.

**When opening the stream**, `Files.walk(...)` still declares `throws IOException`, e.g., when the starting file cannot be accessed. In the illustrative snippet, the enclosing method must declare or handle this `IOException`. Thus two layers require control:

1. **`IOException` when starting traversal**.
2. **`UncheckedIOException` while the stream is lazily traversed**.

### 5.3. Why Is `walkFileTree` Better When Loops Need to Be Skipped?

`walkFileTree` provides the `visitFileFailed` callback per entry and lets you return `CONTINUE`. You can log each detected loop and proceed to valid siblings.

Conversely, once a `Files.walk` stream throws `UncheckedIOException` during a terminal operation, **catching the error does not allow you to reliably continue traversing the remainder using that same stream**. When an application needs to **skip individual failures and continue scanning**, a visitor is the clearer choice.

## 6. Broken Links Differ from Link Loops

Suppose:

~~~text
root/
├── broken -> missing-target
└── sub/
    └── back -> ..
~~~

Two distinct scenarios:

- **`broken`:** target does not exist or cannot be read.
- **`back`:** target is an ancestor directory along traversal, creating a cycle.

The `walkFileTree` Javadoc specifies that when `FOLLOW_LINKS` is enabled and the **target's** attributes cannot be read, the API attempts to read `BasicFileAttributes` of the **link itself**. If successful, `visitFile` may be called with the link's attributes—it does **not necessarily invoke `visitFileFailed`** merely because the target does not exist.

Therefore, do not write rigid rules claiming "broken symlinks always throw `FileSystemLoopException`" or "every failing symlink target goes to `visitFileFailed`". Inspect the error type, link state, and attributes.

### 6.1. Distinguishing I/O Errors and Skip Policies

~~~java
@Override
public FileVisitResult visitFileFailed(
        Path file, IOException exc) throws IOException {
    if (exc instanceof FileSystemLoopException) {
        logLoop(file);
        return FileVisitResult.CONTINUE;
    }
    throw exc;
}
~~~

The snippet above is an **illustrative method inside a visitor**, with `logLoop` supplied by the application. It illustrates a policy of "skip loops, but **do not hide other errors**". In a critical backup tool, you might choose `TERMINATE` or rethrow even on loops; the policy must match your data goals.

## 7. `FileVisitor` and Traversal Control Results

`FileVisitor<Path>` has four callbacks:

| Callback | When is it called? | Common purpose |
| --- | --- | --- |
| `preVisitDirectory(dir, attrs)` | Before traversing contents of a directory | Decide whether to descend, exclude folders, control scope |
| `visitFile(file, attrs)` | Upon encountering a file or an entry not descended as a directory | Process files and unfollowed links |
| `visitFileFailed(file, exc)` | When a file/directory cannot be visited; includes detected loops | Handle/log error and decide next step |
| `postVisitDirectory(dir, exc)` | After traversing children or if directory iteration fails | Clean up resources/finalize directory info, handle iteration errors |

`FileVisitResult` values:

- `CONTINUE`: continue traversal.
- `SKIP_SUBTREE`: used in `preVisitDirectory` to skip descendants of the current directory.
- `SKIP_SIBLINGS`: skip remaining siblings per visitor contract.
- `TERMINATE`: stop traversal.

**Do not return `null`**: the `walkFileTree` Javadoc states that a visitor returning `null` causes `NullPointerException`.

### 7.1. Restricting Directories in `preVisitDirectory`

~~~java
@Override
public FileVisitResult preVisitDirectory(
        Path dir, BasicFileAttributes attrs) throws IOException {
    if (shouldSkip(dir)) {
        return FileVisitResult.SKIP_SUBTREE;
    }
    return FileVisitResult.CONTINUE;
}
~~~

This is an illustrative method where `shouldSkip` is an application predicate. With `FOLLOW_LINKS`, a directory reached via a symlink can lead **outside the logical root**. To verify confinement, you need real paths and security policies; `SKIP_SUBTREE` is a traversal-control tool and **does not prove a path is within allowed bounds**.

### 7.2. `postVisitDirectory` Must Watch for Exceptions

~~~java
@Override
public FileVisitResult postVisitDirectory(
        Path dir, IOException exc) throws IOException {
    if (exc != null) {
        throw exc;
    }
    return FileVisitResult.CONTINUE;
}
~~~

This is an illustrative method. When reading entries inside a directory hits an I/O error, `postVisitDirectory` can receive an exception; do not ignore `exc` and report that the entire tree was read successfully. For backups/exports, record errors explicitly before declaring "complete data".

## 8. `maxDepth` Limits Depth, Not Loop Control

Both `walkFileTree` and `walk` allow setting `maxDepth`:

~~~java
Files.walkFileTree(
    root,
    EnumSet.of(FileVisitOption.FOLLOW_LINKS),
    4,
    visitor
);
~~~

This is illustrative code. **Root is at depth 0.** When `maxDepth=0`, only the starting path is visited. Files **and directories** at `maxDepth` are handled as leaves per contract without descending into their descendants.

### 8.1. What Does `maxDepth` Do?

- Reduces the number of directory layers entered.
- Bounds work in very deep trees or untrusted data.
- Avoids unbounded stack growth from hand-written recursion on deep structures.

### 8.2. What Does `maxDepth` Not Do?

- Does not guarantee "no symlink escapes outside root".
- Does not guarantee every path is unique by file identity.
- Does not limit **the number of entries at a single level**; a very wide directory can still consume heavy resources.
- Does not limit total bytes read, backup volume, or CPU.
- Does not create a fixed snapshot when the filesystem changes concurrently.

**When symlink cycles exist**, you still must understand and handle `FileSystemLoopException`. Do not raise `maxDepth` to `Integer.MAX_VALUE` and expect Java never to fail; Java **detects cycles** rather than magically turning every symlink topology into an acyclic tree.

## 9. `Path.normalize`, `toRealPath`, and `isSameFile`: Three Different Things

### 9.1. `Path.normalize()` Is Purely a Syntactic Path Operation

~~~java
Path normalized =
    Paths.get("a", "b", "..", "file.txt").normalize();
~~~

This is illustrative code. `normalize()` removes redundant `.`/`..` segments lexically **without accessing the filesystem**.

**Important:** if `b` is a symlink, stripping `b/..` syntactically can produce a path pointing to a **different** file than when the filesystem resolves the real symlink. Do not treat `normalize()` as "safe canonicalization" or "proof of staying inside an allowed root".

### 9.2. `Path.toRealPath()` Queries the Real Path

~~~java
Path actual = path.toRealPath();
Path linkItself = path.toRealPath(
    LinkOption.NOFOLLOW_LINKS);
~~~

This is illustrative code; `path` must exist and be accessible. `toRealPath()` by default **follows symlinks** and returns a real path representing the same file; `toRealPath(NOFOLLOW_LINKS)` does not follow symlinks per provider contract.

`toRealPath()` can throw `IOException` if the path does not exist or an error occurs, and cannot guarantee another writer does not modify the path right after resolution.

### 9.3. `Files.isSameFile()` Compares Identity, Not Text

~~~java
boolean same = Files.isSameFile(
    someSymlink,
    targetDirectory
);
~~~

This is illustrative code; `someSymlink` and `targetDirectory` must be valid `Path`s. `Files.isSameFile` can follow symlinks to check whether two paths point to the same file and can throw `IOException`. Two different path strings **can** point to the same directory.

That is why `walkFileTree` cycle detection uses `fileKey` or `isSameFile` when needed: comparing paths as `String`s is insufficient when aliases/symlinks exist.

### 9.4. Is `fileKey` Available on Every Filesystem?

No. `BasicFileAttributes.fileKey()` can return `null` if the provider lacks an identifying key. Do not build portable designs assuming every `fileKey` is non-null or shares the same type across providers.

If you write global deduplication yourself, define what identity means: **same physical file**, same symlink target, same real path, or same content? Each definition has trade-offs when filesystems have hard links, mounts, network shares, and concurrent edits.

## 10. Complete Java Example: Creating a Real Link Loop and Handling It with Both APIs

Save the following program as **`FollowLinksCycleDemo.java`**. The program:

1. Creates a temporary directory, a `child` directory, and a symbolic link `child/back -> ..` (`back` pointing to `root`).
2. Checks `Files.isSymbolicLink`, `Files.isDirectory` with/without `NOFOLLOW_LINKS`, `readSymbolicLink`, and `isSameFile`.
3. Uses `walkFileTree` **without `FOLLOW_LINKS`** to count the link as an entry.
4. Uses `walkFileTree` **with `FOLLOW_LINKS`** and overrides `visitFileFailed` to record the loop and return `CONTINUE`.
5. Uses `Files.walk` with `FOLLOW_LINKS` inside try-with-resources; catches `UncheckedIOException` with cause `FileSystemLoopException`.
6. Cleans up the entire temporary directory using `walkFileTree` **without following links** so it never deletes unintended targets.
7. Includes a branch handling environments that do not support or allow creating symlinks.

**The code uses APIs available since Java 8** and compiles/runs on JDK 17+. The example was **compiled and tested on OpenJDK 21** in an environment permitting symbolic link creation.

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.EnumSet;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

public final class FollowLinksCycleDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("link-walk-demo-");

        try {
            Path child = Files.createDirectory(
                root.resolve("child"));
            Path link = child.resolve("back");

            try {
                // Relative target "..": from child up to root.
                Files.createSymbolicLink(link, Paths.get(".."));
            } catch (UnsupportedOperationException
                    | SecurityException | IOException ex) {
                System.out.println("linkAvailable=false");
                return;
            }

            System.out.println("linkAvailable=true");
            System.out.println("isSymbolicLink="
                + Files.isSymbolicLink(link));
            System.out.println("isDirectoryFollow="
                + Files.isDirectory(link));
            System.out.println("isDirectoryNoFollow="
                + Files.isDirectory(
                    link, LinkOption.NOFOLLOW_LINKS));
            System.out.println("target="
                + Files.readSymbolicLink(link));
            System.out.println("sameFile="
                + Files.isSameFile(link, root));

            AtomicInteger seenLinks = new AtomicInteger();

            // Without FOLLOW_LINKS: link is visited as a file.
            Files.walkFileTree(root,
                new SimpleFileVisitor<Path>() {
                    @Override
                    public FileVisitResult visitFile(
                            Path file, BasicFileAttributes attrs) {
                        if (attrs.isSymbolicLink()) {
                            seenLinks.incrementAndGet();
                        }
                        return FileVisitResult.CONTINUE;
                    }
                });

            System.out.println("defaultVisitorSeesLinks="
                + seenLinks.get());

            AtomicInteger loopCount = new AtomicInteger();

            // FOLLOW_LINKS: back points to ancestor directory.
            Files.walkFileTree(
                root,
                EnumSet.of(FileVisitOption.FOLLOW_LINKS),
                Integer.MAX_VALUE,
                new SimpleFileVisitor<Path>() {
                    @Override
                    public FileVisitResult visitFileFailed(
                            Path file, IOException exc)
                            throws IOException {
                        if (exc instanceof FileSystemLoopException) {
                            loopCount.incrementAndGet();
                            return FileVisitResult.CONTINUE;
                        }
                        throw exc;
                    }
                });

            System.out.println("fileVisitorLoops="
                + loopCount.get());

            boolean loopWrapped = false;

            // Stream traversal reports errors lazily.
            try (Stream<Path> paths = Files.walk(
                    root, FileVisitOption.FOLLOW_LINKS)) {
                paths.forEach(path -> { });
            } catch (UncheckedIOException exc) {
                if (!(exc.getCause()
                        instanceof FileSystemLoopException)) {
                    throw exc;
                }
                loopWrapped = true;
            }

            System.out.println("streamLoopWrapped="
                + loopWrapped);

        } finally {
            // Do not FOLLOW_LINKS during cleanup: delete only the link,
            // do not recurse back into root through the link.
            Files.walkFileTree(root,
                new SimpleFileVisitor<Path>() {
                    @Override
                    public FileVisitResult visitFile(
                            Path file, BasicFileAttributes attrs)
                            throws IOException {
                        Files.delete(file);
                        return FileVisitResult.CONTINUE;
                    }

                    @Override
                    public FileVisitResult postVisitDirectory(
                            Path dir, IOException exc)
                            throws IOException {
                        if (exc != null) {
                            throw exc;
                        }
                        Files.delete(dir);
                        return FileVisitResult.CONTINUE;
                    }
                });

            System.out.println("cleanup=true");
        }
    }
}
~~~

### Compile and Run

~~~bash
javac -encoding UTF-8 FollowLinksCycleDemo.java
java FollowLinksCycleDemo
~~~

### Output on a Filesystem Allowing Symlinks

~~~text
linkAvailable=true
isSymbolicLink=true
isDirectoryFollow=true
isDirectoryNoFollow=false
target=..
sameFile=true
defaultVisitorSeesLinks=1
fileVisitorLoops=1
streamLoopWrapped=true
cleanup=true
~~~

**This output was verified on OpenJDK 21 on a filesystem supporting links.** It does not print random temporary paths, so the lines are deterministic for the test structure regardless of the directory name chosen by `createTempDirectory`.

### Output When Symbolic Links Cannot Be Created

~~~text
linkAvailable=false
cleanup=true
~~~

This branch handles environments that do not support symlinks or do not grant link-creation privileges. It **does not mean the JDK lacks `FOLLOW_LINKS` support**; the restriction may come from the filesystem or OS/CI permissions.

### Explanation of Key Output Lines

- **`isSymbolicLink=true`**: the `back` entry itself is a symbolic link.
- **`isDirectoryFollow=true`**: when following the link, target `..` is the root directory.
- **`isDirectoryNoFollow=false`**: when not following, the entry itself is a link rather than a directory.
- **`target=..`**: `readSymbolicLink` returns the stored target as a relative path without converting it to absolute.
- **`sameFile=true`**: `back`'s target is the `root` directory itself, showing a path alias back to an ancestor.
- **`defaultVisitorSeesLinks=1`**: default traversal treats the link as a file-like entry in `visitFile`.
- **`fileVisitorLoops=1`**: with `FOLLOW_LINKS`, the visitor receives one `FileSystemLoopException` for `child/back`. Code increments the counter and returns `CONTINUE`.
- **`streamLoopWrapped=true`**: when consuming `Files.walk(..., FOLLOW_LINKS)`, the error is thrown lazily with cause `FileSystemLoopException`.
- **`cleanup=true`**: cleanup does not enable `FOLLOW_LINKS`, so it deletes `back` as a link, then deletes `child` and `root`; no loop is traversed.

### What the Program Does Not Claim

- Does not claim every provider allows creating symlinks.
- Does not use `Thread.sleep` or filesystem entry order to guess output.
- Does not claim loops throw directly from `Files.walk` terminal operations; streams can wrap them in `UncheckedIOException`.
- Does not read or delete any application directory outside the temp space created by the example.
- Does not prove symlink scanning is always safe on attacker-controlled directories; real environments need permission policies and TOCTOU defenses.

## 11. Why Should You Close `Stream<Path>`?

`Files.walk` and `Files.find` can hold one or more open directory handles while the stream is not yet exhausted. A stream is a lazily evaluated pipeline, not a list already read completely into RAM at creation time.

**Correct approach:**

~~~java
try (Stream<Path> paths = Files.walk(root)) {
    long number = paths.count();
    System.out.println(number);
}
~~~

This is illustrative code; the enclosing method must handle/declare `IOException`. Try-with-resources invokes `close` even if the terminal operation throws an exception.

**Resource-leaking approach:**

~~~java
Stream<Path> paths = Files.walk(root);
return paths.filter(Files::isRegularFile).count();
// No finally/try-with-resources to guarantee closing.
~~~

This is a counterexample. If you must return a stream from a method, closing responsibility must be designed and made clear to the caller, though it is usually simpler and safer to consume within try-with-resources.

`Files.walkFileTree` uses a visitor and manages open directories internally during traversal. You do not create and manually close a stream for `walkFileTree` itself.

## 12. Beware of TOCTOU and Untrusted Paths

TOCTOU (*time of check to time of use*) means **filesystem state can change between the check and the actual use**. An application might verify `path` lies inside an allowed root, yet before opening, an attacker swaps a symlink so it points outside.

### 12.1. Why Is `Path.startsWith` Insufficient as a Sandbox?

~~~java
Path allowedRoot = Paths.get("/srv/allowed");
Path requested = allowedRoot.resolve("upload/data.txt");

if (requested.normalize().startsWith(allowedRoot)) {
    // STILL DOES NOT prove requested
    // does not traverse through a symlink outside allowedRoot.
}
~~~

This is pseudocode for a Unix-separator filesystem; real paths depend on the OS. `normalize` processes path components syntactically only. An intermediate segment like `upload` could be a symlink pointing to another filesystem.

### 12.2. How Does Checking Real Paths Help?

~~~java
Path rootReal = allowedRoot.toRealPath();
Path candidateReal = requested.toRealPath();

if (!candidateReal.startsWith(rootReal)) {
    throw new SecurityException("outside allowed root");
}
~~~

This is a **best-effort** illustration, not a complete security mechanism. It resolves symlinks at the **time of check**, yet an attacker can still swap links or directories between check and open. To handle untrusted paths with high assurance, design OS permissions, filesystem isolation, directory-handle-relative operations, and consider `SecureDirectoryStream` **if the provider supports it**; do not assume every provider supports secure directory operations.

### 12.3. Security Policies Still Matter Even Without `FOLLOW_LINKS`

Not following links during traversal prevents automatic recursion across symlinked directories, yet application actions **inside `visitFile`** can still follow links when reading contents, copying, or opening files with default APIs. If a file is a link to a sensitive resource, the callback must not accidentally read the target.

For example, a backup tool wanting to store symbolic links as metadata instead of copying targets must apply `NOFOLLOW_LINKS` policies at **every supporting read/copy operation**, not just during traversal. With `Files.copy`, the relevant `CopyOption` values have specific semantics; check the method documentation rather than assuming all APIs take the same option.

## 13. Resource Limits When Following Links

A tree can contain an enormous number of files, many cross-links, or links to network filesystems. Even when Java detects ancestor cycles, a program can still face heavy load due to **valid but duplicated traversal** or blocking I/O.

Limits to consider:

| Risk | Mitigation |
| --- | --- |
| Tree too deep | Set an appropriate `maxDepth` |
| One directory has too many entries | Count/cap processed entries; define a stop policy |
| Link pointing outside root | Do not follow by default; if following, enforce confinement + OS permissions/secure ops |
| Duplicate files across aliases | Define file identity/dedup as needed |
| Slow network directory | Application-level timeouts/task management; do not assume streams have built-in deadlines |
| Permission denied | Handle `visitFileFailed`/`UncheckedIOException`, distinct from loops |
| File disappears mid-traversal | Treat filesystem as mutable; handle `NoSuchFileException` or appropriate `IOException` |
| Symlink cycle | `FileSystemLoopException` and continue/stop policy |
| Data changes while reading | Do not treat traversal as a transactional snapshot |
| Many open handles | Always close streams; avoid holding many streams open concurrently |
| Callback performs heavy I/O | Design queues/concurrency/backpressure; do not spawn unbounded threads |

**Note:** `Files.walk` is documented as **weakly consistent**. It does not freeze the directory tree. Changes made after obtaining the stream **may or may not be observed**, so a single scan does not guarantee "every file that existed during that window was seen".

## 14. Following Links Can Cause Duplicate Processing Even Without Loops

Example tree:

~~~text
root/
├── shared/data.txt
├── alpha/sharedRef -> ../shared
└── beta/sharedRef -> ../shared
~~~

When `FOLLOW_LINKS` is enabled, `data.txt` can appear under multiple paths:

~~~text
root/shared/data.txt
root/alpha/sharedRef/data.txt
root/beta/sharedRef/data.txt
~~~

They can be the **same physical file** under different lexical paths. `FileSystemLoopException` does not necessarily occur because the aliases to `shared` do not point to an ancestor on each path.

### 14.1. Implications for Disk-Usage Tools

~~~java
long bytes = Files.walk(root, FileVisitOption.FOLLOW_LINKS)
    .filter(Files::isRegularFile)
    .mapToLong(path -> {
        try {
            return Files.size(path);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    })
    .sum();
~~~

This is **illustrative code omitting try-with-resources**, intended to highlight a logic trap: without deduplicating file identity, a file reachable via multiple aliases gets counted multiple times. **In real code**, wrap the stream in try-with-resources and handle overflow and error policies.

### 14.2. Define Identity According to Need

You can use `Files.isSameFile` or `fileKey`/real paths to reduce duplicates, while accounting for:

- Symlinks and hard links.
- Providers returning `fileKey == null`.
- Files changed/replaced during traversal.
- Case-insensitive filesystems.
- Network storage latency/caching.
- Goal: deduplicating by physical file vs. by content—two distinct problems.

Do not use `Path.toString()` or `Path.normalize()` as the sole criterion for physical identity.

## 15. Common Error-Handling Scenarios

### 15.1. `visitFileFailed` Does Not Mean Cycle

~~~java
@Override
public FileVisitResult visitFileFailed(
        Path file, IOException exc) throws IOException {
    if (exc instanceof FileSystemLoopException) {
        // Ancestor loop detected.
        return FileVisitResult.CONTINUE;
    }
    // Other errors need their own policy.
    throw exc;
}
~~~

The example skips only loop errors, without silently ignoring `AccessDeniedException` or `NoSuchFileException`. In a best-effort scan product, you might log errors and continue overall; however, the result must be marked **incomplete**, never treated as a successful full backup.

### 15.2. Do Not Mask Every `IOException` in a Stream

~~~java
try (Stream<Path> stream =
         Files.walk(root, FileVisitOption.FOLLOW_LINKS)) {
    stream.forEach(System.out::println);
} catch (UncheckedIOException ex) {
    if (ex.getCause() instanceof FileSystemLoopException) {
        // Loop detected during consumption.
    } else {
        throw ex;
    }
}
~~~

This is illustrative code; the method must handle checked `IOException` from stream creation. A stream exception is not a signal to "close, reopen, and reliably resume from the exact same spot"; if per-entry error handling is needed, use a visitor.

### 15.3. Tree Cleanup Must Always Check Link Semantics

A tool deleting a temporary directory containing a link pointing to another directory must not arbitrarily run a callback that "follows links and deletes every file found". For cleanup, normally **do not enable `FOLLOW_LINKS`** so you delete the symbolic link entry itself and entries inside the application-owned tree. Still validate inputs, permissions, and ownership, as the filesystem can change concurrently.

### 15.4. Do Not Ignore `postVisitDirectory` Errors

If a directory opens yet reading entries triggers an I/O exception, `postVisitDirectory` may receive the error. For backup, reporting, or auditing apps, record the incomplete status and stop or continue per policy.

## 16. Common Programming Mistakes

1. **Enabling `FOLLOW_LINKS` everywhere.** Expands accessible filesystem surface area and risks escaping root, duplicate reads, or loops.
2. **Using `LinkOption.NOFOLLOW_LINKS` as a `FileVisitOption`.** Those are two different enums; `walkFileTree`/`walk` use `FileVisitOption.FOLLOW_LINKS` and do not follow by default.
3. **Thinking a symbolic link to a folder must always be descended.** Under default traversal, links are visited as file-like entries.
4. **Thinking link targets resolve from the working directory.** Relative targets resolve from the **directory containing the link**.
5. **Forgetting to override `visitFileFailed`.** By default `SimpleFileVisitor` rethrows the error; a loop can abort traversal.
6. **Catching every `IOException` as `FileSystemLoopException`.** Access errors, missing files, broken links, and cycles require different policies.
7. **Catching only `IOException` outside `Files.walk`.** Lazy read errors during terminal operations can become `UncheckedIOException`.
8. **Forgetting try-with-resources.** Streams can hold open directory handles and leak resources.
9. **Thinking `Path.normalize` resolves symlinks.** It is purely lexical, not filesystem resolution.
10. **Comparing paths by `String` to detect cycles.** Symlinks create aliases; file identity does not equal path strings.
11. **Assuming `fileKey` is always present.** Providers can return `null`; Java uses `isSameFile` as a fallback in cycle detection.
12. **Treating cycle detection as global deduplication.** Two aliases to the same directory that are not ancestor cycles can still be visited multiple times.
13. **Thinking `maxDepth` always prevents escapes.** It bounds traversal levels, not where a symlink target lives.
14. **Ignoring `postVisitDirectory(exc)`.** Errors reading directory entries can leave incomplete results.
15. **Using `Files.exists` and assuming state stays constant.** Subject to TOCTOU between check and open.
16. **Walking user-entered paths as a sandbox.** Requires OS permissions, confinement, and symlink handling across the entire operation chain.
17. **Using `parallelStream` on filesystem streams and ignoring resources.** Not automatically faster or safer; close streams and regulate I/O.
18. **Ignoring limits on entry count, bytes, and time.** Wide trees or network filesystems can exhaust resources even without cycles.
19. **Thinking `Files.walk` is a snapshot.** It is weakly consistent and does not freeze a tree being updated.
20. **Assuming symlink creation is always allowed on CI.** Write conditional tests or use an appropriate filesystem.
21. **Assuming deleting a link deletes its target.** Deleting a symbolic link via the proper API removes the link entry; following the link and deleting children can have severe consequences.
22. **Using `FOLLOW_LINKS` to sum sizes without deduplication.** The same file can be counted multiple times via aliases.

## 17. Testing: Verifying What the API Guarantees

A reliable test should:

- Create an **isolated temporary directory** instead of modifying real project trees.
- Create a directory, a symlink pointing to an **ancestor**, and optionally a link to another valid target.
- Include an **explicit skip branch** if the filesystem does not support or allow link creation.
- For **no-follow**, verify the link is reported as an entry and its target is not automatically descended.
- For `walkFileTree(..., FOLLOW_LINKS, ...)`, assert `visitFileFailed` receives `FileSystemLoopException`.
- For `Files.walk(..., FOLLOW_LINKS)`, consume the stream and catch `UncheckedIOException` with a loop cause; always close the stream.
- Do not hardcode entry order when the filesystem provides no guaranteed encounter order.
- Do not use `Thread.sleep` to "hold" the tree steady: use single-threaded fixture control or coordinated writers.
- Also test broken links, permission denied, `maxDepth=0/1`, symlink aliases pointing outside root, and callbacks throwing `IOException`.
- Test that cleanup **does not follow links** and touches no paths outside the temporary directory.
- In security tests, do not rely on lexical `normalize/startsWith` to claim confinement; use safe access mechanisms per threat model.

### 17.1. What Tests Should Not Assert

Do not assert:

- That every filesystem permits `createSymbolicLink`.
- That `Files.walk` always throws `FileSystemLoopException` directly without wrapping.
- That a broken link **always** invokes `visitFileFailed`; when following fails, Java attempts to read attributes of the link itself.
- That a physical file appears only once when cross-links do not form an ancestor cycle.
- That `Path.toRealPath` is a "security lock" preventing filesystem changes right after the check.
- That every active stream will observe all new mutations from another writer.

### 17.2. Additional Test on `maxDepth`

~~~java
try (Stream<Path> paths = Files.walk(
        root, 0, FileVisitOption.FOLLOW_LINKS)) {
    // Root is depth=0; starts at root only,
    // does not traverse children.
    paths.forEach(System.out::println);
}
~~~

This is illustrative; the method must declare/handle `IOException`. Setting `maxDepth=0` limits traversal in this example, yet **does not prove `root` is a safe path** if the starting path itself came from untrusted input.

## 18. Real-World Scenarios Requiring Explicit Policies

### 18.1. File Tree Backup

A backup program may choose to **preserve symlinks as metadata** instead of following them. This avoids duplicating the same data and accidentally crossing onto other mounts. If following is required, define rules for cycles, deduplication, limits, permissions, I/O errors, snapshot consistency, and partial failures.

If a backup hits a permission error on one directory and continues scanning the rest, mark the result clearly as a **partial backup**, never claiming full success.

### 18.2. Indexer / File Search

An indexer may need to follow symlinks into shared libraries. Without identity deduplication, however, a file can be indexed multiple times under alias paths, causing duplicate search results. Use `Files.find`/`walkFileTree` appropriately, store display paths and identity per policy, and control cycles and I/O limits.

### 18.3. Cleaning Upload Directories

For user-uploaded content, **not following symlinks by default** is usually safer, alongside policies rejecting/checking links before read/copy/delete operations. Never put `FOLLOW_LINKS` into a recursive deletion tool without evaluating the risk of links pointing outside owned directories.

### 18.4. Dependency Analysis Tools

A project may contain links to shared dependency directories to avoid copying data. Listing contents under `root` by directory names may require controlled following; measuring physical disk usage requires identity deduplication. Both are different problems, and no single flag solves everything.

### 18.5. Walking Network Filesystems

Network filesystems may not provide identical `fileKey`s, can have high latency, transient errors, or changing namespaces. Java falls back to `isSameFile` to check ancestor identity, yet applications still need timeouts, quotas, and observability. A successful walk on a local SSD does not prove stability across a network share.

## 19. Checklist Before Enabling `FOLLOW_LINKS` in Production

- [ ] Does business logic truly need to enter symlink targets, or only record the links?
- [ ] Have you distinguished `FileVisitOption.FOLLOW_LINKS` from `LinkOption.NOFOLLOW_LINKS`?
- [ ] Do you understand relative targets resolve from the directory containing the link?
- [ ] Have you chosen the APIs (`walkFileTree`, `walk`, `find`) and stream-closing responsibilities?
- [ ] If using a visitor, does `visitFileFailed` recognize `FileSystemLoopException`?
- [ ] Is the loop policy **CONTINUE**, **TERMINATE**, or throwing `IOException`? Are logs/metrics recorded?
- [ ] Are broken links, permission denied, missing paths, and cycles distinguished?
- [ ] Does `postVisitDirectory` handle `IOException` from directory iteration?
- [ ] Are `maxDepth`, total entries, time, and bytes to read bounded?
- [ ] Are symlinks prevented from pointing outside the allowed root? Is TOCTOU considered?
- [ ] Have you avoided relying on `normalize()` as safe symlink resolution?
- [ ] If identity/dedup is needed, does the `fileKey`/`isSameFile`/real-path policy match the filesystem?
- [ ] Do you understand ancestor cycle detection does not prevent global duplicate visits?
- [ ] Do read/copy/delete operations inside callbacks follow link policies?
- [ ] Are errors arising **lazily** from streams handled, not just creation-time errors?
- [ ] Is `Stream<Path>` closed with try-with-resources on both success and failure paths?
- [ ] Have you accounted for the file tree being **weakly consistent**, not an atomic snapshot?
- [ ] If implementing cleanup, do you avoid following symlinks during recursive deletion?
- [ ] Do Linux/Windows/CI tests include a branch when `createSymbolicLink` is restricted?
- [ ] When a scan is incomplete, is it reported as **partial/incomplete** rather than silently succeeding?

**Remember:** `FOLLOW_LINKS` is an **explicit opt-in** when walking directory trees with Java NIO; traversal does not follow symbolic links by default. When following, Java detects links leading back to an **ancestor directory** and reports `FileSystemLoopException`. Use `walkFileTree` if you need to handle each loop in `visitFileFailed` and continue; use `Files.walk`/`find` when stream pipelines fit, while **closing the stream** and handling `UncheckedIOException` during traversal. **Do not** turn cycle detection into assumptions like "cannot escape root", "no duplicate files", or "we have a stable snapshot". These principles remain applicable in modern Java.

## Official Documentation

- [Oracle Java SE 26 — Files.walkFileTree, Files.walk, Files.find, createSymbolicLink, readSymbolicLink, and cycle detection](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html)
- [Oracle Java SE 26 — FileVisitOption.FOLLOW_LINKS](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/FileVisitOption.html)
- [Oracle Java SE 26 — LinkOption.NOFOLLOW_LINKS](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/LinkOption.html)
- [Oracle Java SE 26 — FileVisitor and callbacks preVisitDirectory/visitFileFailed/postVisitDirectory](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/FileVisitor.html)
- [Oracle Java SE 26 — SimpleFileVisitor and default exception policy](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/SimpleFileVisitor.html)
- [Oracle Java SE 26 — FileSystemLoopException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/FileSystemLoopException.html)
- [Oracle Java SE 26 — Path.toRealPath and Path.normalize](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Path.html)
- [Oracle Java SE 26 — SecureDirectoryStream (when supported by filesystem provider)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/SecureDirectoryStream.html)
- [Oracle Java SE 26 — BasicFileAttributes.fileKey](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/attribute/BasicFileAttributes.html)
