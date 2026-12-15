# Integrated Practice: Writing a File Tree Search, Copy, and Statistics Tool in Java

## 1. Objectives and Final Deliverable

You will build **a Java 17+ command-line program** that operates on a directory tree using the **NIO.2** API in `java.nio.file`. The program accepts three commands:

```text
java TreeTool find  <root-dir> <filename-glob>
java TreeTool stats <root-dir>
java TreeTool copy  <source-dir> <new-destination-dir>
```

- **`find`:** locates **regular files** in the directory tree matching a name pattern (glob), printing relative paths and the matched file count.
- **`stats`:** counts directories, regular files, symbolic links, other entry types, and computes the **total logical byte size** of regular files.
- **`copy`:** copies the directory structure and file contents into **a destination directory that does not yet exist**, without overwriting. The program does not follow symbolic links and **stops if it encounters a link or special entry** so the user knows the copy is incomplete.

This lesson practices combining `Path`, `Files`, `SimpleFileVisitor`, `BasicFileAttributes`, `FileVisitResult`, `PathMatcher`, and `IOException` handling. These APIs were introduced in Java 7 and **remain supported and widely used in Java 17+**. The example runs on Java 17+ to use modern `switch` syntax; it avoids writing manual recursion with `java.io.File`.

After this lesson, you will understand **why you must decide policies on following symbolic links, destination paths, per-entry failures, and the impact of the file tree changing during traversal**.

## 2. Design Thinking Before Writing Code

A *file tree* has a root directory, subdirectories, files, and possibly symbolic links or special entries.

```text
demo-tree/
├── docs/
│   └── readme.txt       (6 bytes)
└── notes.txt            (5 bytes)

Statistics result:
- directories: 2  (demo-tree and docs)
- regular files: 2
- symbolic links: 0
- other entries: 0
- logical file size: 11 bytes
```

The program must establish consistent policies:

| Decision | Approach used in lesson | Rationale |
| --- | --- | --- |
| Tree traversal | Depth-first `Files.walkFileTree(root, visitor)` | Provides pre/post directory callbacks, auto-closes directory streams, and reports I/O errors |
| Symbolic link traversal | **Do not enable** `FOLLOW_LINKS` | Avoids escaping the source tree; prevents symlink loops |
| Search | Regular files only, glob matched against **final filename** | Simple to use: `"*.txt"` or `"App?.java"` |
| Copy | Regular files and directories only; error on links/special entries | Prevents silently turning links into out-of-scope copies or quietly omitting data |
| Overwrite | Forbid existing destination; no `REPLACE_EXISTING` | Reduces risk of destroying existing data |
| Destination inside source | Forbidden | Prevents recursively copying into the tree being traversed |
| Permissions/errors | Stop and report a specific error | Never report "success" if a branch could not be read |
| Metadata | Copy **file contents** only; no promise to preserve ACL, owner, timestamps | Clear, cross-platform consistent policy |
| Size stats | Sum `BasicFileAttributes.size()` of regular files using `long` | Measures logical size, does not infer physical disk allocation |

**Atomicity note:** this practice tool does not create a consistent snapshot and has no rollback. If a file is modified while running or copying fails midway, results may not represent a single point in time and the destination directory may hold a partial copy. Production extensions address this separately.

## 3. Core NIO.2 APIs to Master

### `Path` and `Files`

- `Path.of("data", "docs")` constructs a path using the current OS conventions.
- `toAbsolutePath().normalize()` converts a path to absolute form and eliminates lexical segments like `.` and `..`; this operation **does not verify symbolic links**.
- `toRealPath()` requires the path to exist, inspects the actual filesystem, and resolves symbolic links by default; useful for resolving the source directory and the destination's parent.
- `root.relativize(file)` builds a relative path from root to file; `destination.resolve(relative)` maps it onto the destination tree.
- `Files.createDirectory(path)` creates **a single** new directory and fails if it already exists. `Files.createDirectories(path)` creates missing parent directories as needed; this lesson picks `createDirectory` during copy to catch collisions.
- `Files.copy(source, target, options...)` copies **one entry**; if passed a directory path, it **does not recursively copy its children**.
- `Files.isDirectory(path)` or `Files.exists(path)` performs a quick check, though the result can become stale immediately if another process modifies the filesystem (*time-of-check to time-of-use*, TOCTOU).

### `FileVisitor` and `SimpleFileVisitor`

`Files.walkFileTree(root, visitor)` traverses a tree depth-first, **not following symbolic links** by default, and invokes callbacks:

| Callback | When invoked | Use in this lesson |
| --- | --- | --- |
| `preVisitDirectory(dir, attrs)` | Before visiting directory children | Count directories; create matching destination directory |
| `visitFile(file, attrs)` | On entries not traversed as directories | Match glob, tally size/links, or copy file |
| `visitFileFailed(file, exc)` | Unable to read attributes or open entry | Report error with path |
| `postVisitDirectory(dir, exc)` | After finishing children or on traversal error | Check for directory iteration errors |

**Callback results:** `CONTINUE` proceeds; `SKIP_SUBTREE` skips children of a directory in `preVisitDirectory`; `SKIP_SIBLINGS` skips remaining sibling entries; `TERMINATE` halts traversal. Callbacks **must not return `null`**. In this lesson, all successful steps return `CONTINUE`.

**Why use `SimpleFileVisitor<Path>`?** It is a base class providing sensible default callbacks, allowing you to override only what is needed. Instead of manually holding a `Stream<Path>`, it lets you create destination directories at the exact moment before visiting the files inside them.

### `BasicFileAttributes`

Inside callbacks, `attrs` provides:

- `attrs.isDirectory()`, `attrs.isRegularFile()`, `attrs.isSymbolicLink()`, `attrs.isOther()`;
- `attrs.size()`: logical file length reported by the filesystem;
- `attrs.lastModifiedTime()`, `attrs.creationTime()`, `attrs.fileKey()` if extending further.

Use the attributes **already supplied for that visit**, avoiding unnecessary separate `Files.size()` calls per file. Still, this is point-in-time data; a file can change between attribute reading and copying.

### `PathMatcher` and globs

`FileSystems.getDefault().getPathMatcher("glob:" + pattern)` creates a path matcher using glob syntax on the current filesystem provider. Examples: `*.txt`, `Main?.java`, and `report-*.csv`. In our code, the matcher is applied to `file.getFileName()`: it checks **the filename**, not the full subpath, so `**/*.txt` is **not** an appropriate choice for this version of the tool.

Case sensitivity, path separators, and certain glob details depend on the filesystem/provider; do not assume identical behavior across Windows and Linux. When typing in a shell, **quote the glob** so the shell does not expand filenames before Java processes them.

## 4. Command-Line Interface and Output Design

The three commands have clear semantics:

```bash
java TreeTool find demo-tree "*.txt"
java TreeTool stats demo-tree
java TreeTool copy demo-tree copied-tree
```

**`find`** prints each matched file's relative path, then the total count. File order depends on the order returned by the filesystem and is **not guaranteed to be sorted**; programs consuming the output as data should parse it explicitly rather than assuming order.

**`stats`** prints fields in fixed order: `Directories`, `Files`, `Symlinks`, `Other`, `Bytes`. Directory count **includes the root**. `Bytes` covers regular files only, excluding directory overhead, allocated blocks, links, or metadata.

**`copy`** requires the destination's parent directory to exist, while **the destination directory itself must not yet exist**. For example, `copied-tree` does not exist yet while the current working directory does. Copying into `demo-tree/backup` is rejected because the destination lies inside the source.

On any error, the program prints `Error: ...` to stderr and exits with code 1. With missing arguments, it also prints usage instructions. A file tree with permission errors or symbolic links causes `copy` to fail rather than silently claiming a complete copy.

## 5. Complete Java 17+ Program: `TreeTool.java`

Save **all** of the following code in a file named exactly **`TreeTool.java`**. This is a standalone program that compiles on Java 17+ and uses current NIO.2 APIs.

```java
import java.io.IOException;
import java.nio.file.FileSystems;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.PathMatcher;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;

public final class TreeTool {
    private TreeTool() { }

    public static void main(String[] args) {
        if (args.length == 0) {
            usage();
            return;
        }

        try {
            switch (args[0]) {
                case "find" -> {
                    requireCount(args, 3);
                    find(existingRoot(args[1]), args[2]);
                }
                case "stats" -> {
                    requireCount(args, 2);
                    stats(existingRoot(args[1]));
                }
                case "copy" -> {
                    requireCount(args, 3);
                    copy(existingRoot(args[1]), args[2]);
                }
                default -> throw new IllegalArgumentException(
                        "Unknown command: " + args[0]);
            }
        } catch (IOException | IllegalArgumentException ex) {
            System.err.println("Error: " + ex.getMessage());
            usage();
            System.exit(1);
        }
    }

    private static void usage() {
        System.err.println(
                "Usage: java TreeTool find <root> <glob>");
        System.err.println(
                "       java TreeTool stats <root>");
        System.err.println(
                "       java TreeTool copy <source> <new-destination>");
    }

    private static void requireCount(String[] args, int expected) {
        if (args.length != expected) {
            throw new IllegalArgumentException(
                    "Expected " + (expected - 1)
                    + " argument(s) after " + args[0]);
        }
    }

    private static Path existingRoot(String raw) throws IOException {
        Path root = Path.of(raw).toRealPath();
        if (!Files.isDirectory(root)) {
            throw new IOException("Not a directory: " + root);
        }
        return root;
    }

    private static void find(Path root, String glob)
            throws IOException {
        PathMatcher matcher = FileSystems.getDefault()
                .getPathMatcher("glob:" + glob);
        long[] count = {0};

        Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
            @Override
            public FileVisitResult visitFile(
                    Path file, BasicFileAttributes attrs) {
                if (attrs.isRegularFile()
                        && matcher.matches(file.getFileName())) {
                    System.out.println(root.relativize(file));
                    count[0]++;
                }
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult visitFileFailed(
                    Path file, IOException exc) throws IOException {
                throw new IOException(
                        "Cannot visit: " + file, exc);
            }

            @Override
            public FileVisitResult postVisitDirectory(
                    Path dir, IOException exc) throws IOException {
                if (exc != null) {
                    throw exc;
                }
                return FileVisitResult.CONTINUE;
            }
        });

        System.out.println("Matched files: " + count[0]);
    }

    private static final class StatsVisitor
            extends SimpleFileVisitor<Path> {
        private long directories;
        private long files;
        private long symlinks;
        private long other;
        private long bytes;

        @Override
        public FileVisitResult preVisitDirectory(
                Path dir, BasicFileAttributes attrs) {
            directories++;
            return FileVisitResult.CONTINUE;
        }

        @Override
        public FileVisitResult visitFile(
                Path file, BasicFileAttributes attrs) {
            if (attrs.isSymbolicLink()) {
                symlinks++;
            } else if (attrs.isRegularFile()) {
                files++;
                bytes = Math.addExact(bytes, attrs.size());
            } else {
                other++;
            }
            return FileVisitResult.CONTINUE;
        }

        @Override
        public FileVisitResult visitFileFailed(
                Path file, IOException exc) throws IOException {
            throw new IOException("Cannot visit: " + file, exc);
        }

        @Override
        public FileVisitResult postVisitDirectory(
                Path dir, IOException exc) throws IOException {
            if (exc != null) {
                throw exc;
            }
            return FileVisitResult.CONTINUE;
        }

        private void print() {
            System.out.println("Directories: " + directories);
            System.out.println("Files: " + files);
            System.out.println("Symlinks: " + symlinks);
            System.out.println("Other: " + other);
            System.out.println("Bytes: " + bytes);
        }
    }

    private static void stats(Path root) throws IOException {
        StatsVisitor visitor = new StatsVisitor();
        Files.walkFileTree(root, visitor);
        visitor.print();
    }

    private static void copy(Path source, String destinationName)
            throws IOException {
        Path destination = Path.of(destinationName)
                .toAbsolutePath().normalize();
        Path parent = destination.getParent();

        if (parent == null || !Files.isDirectory(parent)) {
            throw new IOException(
                    "Destination parent must already exist: " + parent);
        }

        // Resolve links on parent directory to detect if real
        // destination lies inside the source tree itself.
        Path realDestination = parent.toRealPath()
                .resolve(destination.getFileName());

        if (realDestination.startsWith(source)) {
            throw new IOException(
                    "Destination must be outside source tree");
        }
        if (Files.exists(destination, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException(
                    "Destination already exists: " + destination);
        }

        // CREATE_NEW semantics for directory: fail if already present.
        Files.createDirectory(destination);
        long[] copied = {0};

        try {
            Files.walkFileTree(source, new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult preVisitDirectory(
                        Path dir, BasicFileAttributes attrs)
                        throws IOException {
                    Path relative = source.relativize(dir);
                    if (!relative.toString().isEmpty()) {
                        Files.createDirectory(
                                destination.resolve(relative));
                    }
                    return FileVisitResult.CONTINUE;
                }

                @Override
                public FileVisitResult visitFile(
                        Path file, BasicFileAttributes attrs)
                        throws IOException {
                    if (attrs.isSymbolicLink()) {
                        throw new IOException(
                                "Symbolic link not copied: " + file);
                    }
                    if (!attrs.isRegularFile()) {
                        throw new IOException(
                                "Unsupported entry type: " + file);
                    }

                    Path relative = source.relativize(file);
                    Path target = destination.resolve(relative);

                    // Neither REPLACE_EXISTING nor dereferencing
                    // source symbolic links during copy.
                    Files.copy(file, target, LinkOption.NOFOLLOW_LINKS);
                    copied[0]++;
                    return FileVisitResult.CONTINUE;
                }

                @Override
                public FileVisitResult visitFileFailed(
                        Path file, IOException exc) throws IOException {
                    throw new IOException(
                            "Cannot visit: " + file, exc);
                }

                @Override
                public FileVisitResult postVisitDirectory(
                        Path dir, IOException exc) throws IOException {
                    if (exc != null) {
                        throw exc;
                    }
                    return FileVisitResult.CONTINUE;
                }
            });
        } catch (IOException exc) {
            throw new IOException(
                    "Copy failed; partial destination remains at "
                    + destination + ": " + exc.getMessage(), exc);
        }

        System.out.println("Copied files: " + copied[0]);
    }
}
```

Compile:

```bash
javac -encoding UTF-8 TreeTool.java
```

General usage:

```bash
java TreeTool find "path/to/source" "*.java"
java TreeTool stats "path/to/source"
java TreeTool copy "path/to/source" "path/to/new-copy"
```

Replace the paths with your actual paths. In PowerShell, Command Prompt, or Unix shells, path syntax and separators may differ; quote paths containing spaces. This is a CLI example requiring no external dependencies beyond Java SE and using no legacy libraries.

### Explaining Each Part of the Program

**(1) `existingRoot(...)` normalizes a real starting point.** `toRealPath()` resolves an existing path, resolves symbolic links along the source path, and fails if the root does not exist. `Files.isDirectory(...)` then confirms the entry type. A symlink passed **directly as the root** is resolved by `toRealPath()`; inside subtrees, traversal does not follow symlinks by default.

**(2) `find(...)` traverses once and prints matches.** `PathMatcher` is constructed before traversal and only tested on entries where `attrs.isRegularFile()`. `root.relativize(file)` preserves relative filenames and structure without printing full absolute paths unnecessarily. The program does not buffer all results in a `List`, so heap usage generally does not scale with total matched file count.

**(3) `StatsVisitor` aggregates metrics using `long`.** `Math.addExact` catches integer overflow when summing bytes; real data rarely overflows `long`, yet this prevents silent negative totals. `Symlinks` are counted separately without adding the size of their targets. Directories are counted in `preVisitDirectory`, including the root.

**(4) `copy(...)` relies on relative paths.** Before copying, the program checks the destination parent, resolves the real destination location, and blocks destinations inside the source. It forbids overwriting and creates a fresh destination root. Whenever a subdirectory is encountered, `preVisitDirectory` creates the matching directory. For regular files, `visitFile` invokes `Files.copy` at the corresponding relative path.

**(5) Links and special entries.** `walkFileTree` does not follow symbolic links by default; thus `visitFile` receives links as entries to handle explicitly. `find` skips links because it looks only for regular files; `stats` counts links; `copy` **fails** if a link or special entry appears. No link target content is automatically copied or traversed outside the source under normal logic.

**(6) Errors propagate rather than being hidden.** `visitFileFailed` and `postVisitDirectory` throw `IOException` when a branch cannot be read. If copying fails after some files were already created, the message explicitly notes **partial destination**. The program **does not automatically delete** destination data on error; inspect it before manual removal.

**(7) Limitations of the practice version.** Does not preserve POSIX permissions, Windows ACLs, ownership, timestamps, or hard-link identity; does not guarantee an atomic snapshot; does not fully prevent symlink races in a filesystem maliciously modified by a third party; does not support incremental sync, resume, exclude rules, checksums, or retries.

## 6. Creating a Fixture to Test and Verify Stdout

To obtain uniform inputs across Windows/Linux/macOS, create a small Java program **`MakeDemoTree.java`**. Run it in a working directory that **does not yet contain** `demo-tree`; each command runs once unless you intentionally switch to a fresh working directory.

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class MakeDemoTree {
    public static void main(String[] args) throws Exception {
        Path root = Path.of("demo-tree");
        Files.createDirectory(root);
        Files.createDirectory(root.resolve("docs"));

        Files.writeString(
                root.resolve("docs").resolve("readme.txt"),
                "hello\n",
                StandardCharsets.UTF_8,
                StandardOpenOption.CREATE_NEW);
        Files.writeString(
                root.resolve("notes.txt"),
                "java\n",
                StandardCharsets.UTF_8,
                StandardOpenOption.CREATE_NEW);

        System.out.println("Demo tree ready");
    }
}
```

Compile and initialize:

```bash
javac -encoding UTF-8 TreeTool.java MakeDemoTree.java
java MakeDemoTree
```

Exact stdout when fixture creation succeeds:

```text
Demo tree ready
```

The input contains **two ASCII-only UTF-8 files**: `hello\n` is 6 bytes and `java\n` is 5 bytes. That is why the exact logical total size is 11 bytes. If `demo-tree` already exists, `Files.createDirectory` fails intentionally so existing data is not overwritten.

### 6.1. Testing Search

```bash
java TreeTool find demo-tree "*.txt"
```

Output contains **two relative path lines** and a summary line:

```text
docs/readme.txt
notes.txt
Matched files: 2
```

The order of the two paths is **not guaranteed**, and Windows may print `docs\readme.txt` instead of `docs/readme.txt`. The summary `Matched files: 2` is always exact for the unmodified fixture.

Test a non-matching pattern:

```bash
java TreeTool find demo-tree "*.csv"
```

Exact stdout:

```text
Matched files: 0
```

### 6.2. Testing Statistics

```bash
java TreeTool stats demo-tree
```

Exact stdout:

```text
Directories: 2
Files: 2
Symlinks: 0
Other: 0
Bytes: 11
```

**Explanation:** the root counts as one directory and `docs` is the second; the two regular files have 6 and 5 bytes. Output measures **logical size**, excluding space used for directory entries and metadata.

### 6.3. Testing Copy and Cross-Checking Results

```bash
java TreeTool copy demo-tree copied-tree
java TreeTool stats copied-tree
```

When `copied-tree` does not exist yet and no I/O error occurs, stdout is:

```text
Copied files: 2
Directories: 2
Files: 2
Symlinks: 0
Other: 0
Bytes: 11
```

Re-running `copy` with the same destination reports `Destination already exists` and returns an error exit code; it **does not** alter the previously created destination contents. You can open `copied-tree/docs/readme.txt` and `copied-tree/notes.txt` to compare contents against the source.

**A stronger verification:** use `Files.mismatch(source, target)` in a separate verification tool to compare the byte contents of each file pair. A return value of `-1` means the two files match byte-for-byte. `Files.mismatch` has been available since Java 12 and works on Java 17+. Equal file counts and total byte counts **do not by themselves prove byte-for-byte equality**.

## 7. Complexity and Memory Usage Analysis

Let `N` be the total entries traversed, `D` the maximum depth of the tree, `M` the number of matched files, and `B` the total bytes of file content to copy.

| Command | Approximate time | Auxiliary memory | Dominant factors |
| --- | --- | --- | --- |
| `find` | `O(N)` plus filename matching cost | Around `O(D)` for traversal, does not store `M` results | Filesystem/network latency, glob matching |
| `stats` | `O(N)` | Around `O(D)` | Reading metadata, permissions, entry count |
| `copy` | `O(N + B)` in terms of traversal and byte transfer | Does not hold entire file contents in heap in typical copy APIs | I/O, disk/network throughput, destination capacity |

These are **model estimates**, not exact guarantees about internal memory of every filesystem provider or native buffers. The key complexity point: the program **does not call `Files.readAllBytes` to hold the entire tree in RAM**; `walkFileTree` streams entries sequentially and `Files.copy` copies files using provider mechanisms.

With millions of entries, metadata reads, directory opens, permission checks, and network round trips can outweigh Java processing time. For large files, `Files.copy` can leverage OS/provider optimizations, though zero-copy should not be assumed across all environments.

## 8. Important Error Scenarios to Test

| Scenario | Expected outcome in this version | Why |
| --- | --- | --- |
| Root does not exist | Error from `toRealPath()` | Does not assume an empty tree |
| Root is a regular file | Reports `Not a directory` | These three commands require a directory root |
| Malformed glob syntax | Reports `IllegalArgumentException`/glob error | Pattern is validated when creating `PathMatcher` |
| Unreadable directory | `visitFileFailed`/`postVisitDirectory` fails | Avoids reporting incomplete stats as complete |
| Destination already exists | Rejected before creation | Avoids overwriting data |
| Destination lies under source | Rejected when checking resolved destination parent | Prevents copying into the source tree itself |
| Destination parent does not exist | Rejected | This version requires an existing parent |
| Source contains symbolic links | `find` skips, `stats` counts, `copy` fails | Explicit per-command policy, never follows links |
| Out of disk space/permission during copy | Fails, destination may be partial | Never treats partial copy as complete |
| File deleted between visit and copy | Reports I/O error | Filesystem tree is not snapshotted |
| Name collision across filesystems | May throw `FileAlreadyExistsException` | Case sensitivity/normalization differences across filesystems |
| Tree spans multiple mount points | May descend into another filesystem | `walkFileTree` is not restricted to a single `FileStore` by default |

### Not following symbolic links is a deliberate choice

By default, `Files.walkFileTree(root, visitor)` **does not enter symbolic directories pointing elsewhere**. This prevents many issues such as infinite loops or pulling in data outside the scope the user intended to copy.

If links must be followed, an overload accepts `EnumSet.of(FileVisitOption.FOLLOW_LINKS)`. Doing so requires redesigning policies for cycles and destination paths. Java can detect certain cycles and throw `FileSystemLoopException`, yet **enabling link following does not automatically make copying safe**. Do not enable this flag casually in general-purpose tools.

### Why should `copy` reject links instead of silently skipping them?

A backup that silently skips symbolic links can look complete while actually missing entries. Conversely, copying **the target of a link** can accidentally pull in entire directories outside the source tree. In this practice tool, the safe, verifiable decision is to **fail explicitly** so the user chooses an appropriate policy. Real backup systems may support copying symlinks as symlinks or recording link metadata in a manifest.

### Why avoid `REPLACE_EXISTING`?

If a source contains many files and a user accidentally passes an important data directory as the destination, `REPLACE_EXISTING` can destroy data. The lesson uses `createDirectory` for the destination root and `Files.copy` without `REPLACE_EXISTING`, making destination collisions a detectable error. This is **protection for normal operation**, not sufficient against races or maliciously altered filesystems.

## 9. Security and Correctness Limitations to Know

### 9.1. TOCTOU and symbolic-link races

Combining `toRealPath`, `normalize`, `exists`, and `startsWith` checks state **at call time**. Another process can still swap a symbolic link, rename a directory, or move a file between check and use. When running over untrusted trees or directories an attacker can modify concurrently, this example is **not strong enough to guarantee strict confinement**.

To design production tools in hostile environments:

- consider `SecureDirectoryStream` where supported by the filesystem provider to operate relative to a directory handle, mitigating certain races;
- place source/destination inside locations whose write permissions the application controls, isolated from untrusted actors;
- verify file identity/metadata where appropriate rather than trusting path strings alone;
- verify specific filesystem symlink support and behavior;
- run with least privilege.

Never claim "all path traversal is prevented" merely because `normalize()` and `startsWith()` appear in code.

### 9.2. Output can be inconsistent if the tree is mutating

Suppose another application writes to `orders.log` while `copy` runs. `stats` may read the size before the file grows; `Files.copy` may copy a different state. Even when `copy` succeeds without error, byte totals from an earlier `stats` run may differ from the copy made afterward.

For serious backups, use filesystem/storage snapshots when available, or quiesce writers during a consistency window. Consider a manifest recording path, length, hash, timestamp, and operation status for post-copy verification. Across systems, timestamps are not proof of matching content.

### 9.3. Partial copies and atomic publish

The example creates the destination directory before copying. If the disk fills up at 80%, the program leaves a **partial destination** and reports failure. Real-world copy tools typically:

1. Create a staging directory with a fresh name outside the source tree.
2. Copy into staging and collect errors.
3. Verify file count, byte count, hashes, or manifest as required.
4. Publish staging to the final destination via an appropriate rename/move if the filesystem permits.
5. Manage cleanup/retries explicitly without accidentally deleting user data.

**`StandardCopyOption.ATOMIC_MOVE` applies only to the move operation when supported by the filesystem**; it does not turn a long copy sequence into a transaction. If unsupported, `AtomicMoveNotSupportedException` may be thrown; production programs must design explicit conditional fallbacks.

### 9.4. Special files and hard links

Unix systems have FIFOs, sockets, or device entries; a Java filesystem provider may classify them under `isOther()`. Reading/copying them like regular files can hang or cause unintended side effects. This tool aborts copying on unsupported types, and `stats` counts them under `Other`.

**Hard links** differ from symbolic links: multiple path names can reference the same physical content. `BasicFileAttributes.fileKey()` can help detect some file identities, though it is not guaranteed to exist or carry identical semantics across every provider. `stats` currently counts **each regular file path** and sums its logical bytes, so it may count the same physical data multiple times across hard links. `copy` produces independent destination files rather than recreating hard-link relationships.

## 10. Extending Search Functionality

A practical version might add:

- `--max-depth=N`: limit depth using `Files.walkFileTree(root, options, maxDepth, visitor)`.
- `--type=file|dir|link`: select entry kinds to match.
- `--min-size`/`--max-size`: filter by `BasicFileAttributes.size()` for regular files.
- `--modified-after=<timestamp>`: compare `FileTime`.
- `--relative-glob="**/*.java"`: apply `PathMatcher` to `root.relativize(file)` instead of `file.getFileName()`.
- `--max-results=N`: once enough results are found, return `TERMINATE` to shorten traversal.
- `--json`: stable machine-parseable output with escaped paths and explicit metadata.
- Sorting: collect results and sort with a deterministic comparator; the trade-off is RAM proportional to result count, or external sorting for very large sets.

**Distinguishing filename vs. file content:** this `find` tool searches **by name**, not by reading text inside files. To grep content, add file reading with an explicit charset, handle binary files, and enforce size limits and decoding errors. Never call `Files.readAllBytes` on arbitrarily large files.

## 11. Extending Copy and Statistics Functionality

### Copying metadata

If some attributes must be preserved, `Files.copy` supports `StandardCopyOption.COPY_ATTRIBUTES`. However, support for owner, permissions, DOS flags, and ACLs varies by platform; copying across different filesystems may not preserve every attribute. For directory timestamps, they typically must be applied **after copying children** (in `postVisitDirectory`), since creating files inside updates the destination directory's modification time.

Do not assume `Files.copy` preserves full ACLs/timestamps by default; the example intentionally promises only **regular file content and directory structure**.

### Resume/incremental copy

A real backup tool should compare source and destination state to copy only new or changed files, with an explicit policy for deleted files. Relying solely on size/mtime can miss modifications; hashing verifies content at higher I/O cost. For long-running copies, persist a progress manifest and idempotent retry logic instead of blindly overwriting.

### Deeper reporting and statistics

You can aggregate statistics by extension, byte totals per directory, largest file, maximum depth, permission error count, and elapsed time. If adopting a "skip errors" mode, **count and clearly report errors**—never print "complete" when data was missed.

When grouping by extension, pay attention to files without dots, dotfiles, names with multiple dots, and case sensitivity. Never treat file extensions as MIME or content security checks.

### Cancellation and resource limits

If the tool runs inside a service/API, it must support cancellation, cap file/byte counts and execution time, prevent scanning out-of-scope directories, and avoid logging sensitive paths publicly. For large directories over network shares, account for transient network failures and connection throttling.

## 12. Why Not Solve Everything with a Single `Files.walk(...)`?

`Files.walk(root)` returns a `Stream<Path>`, very handy for short queries; it must be wrapped in `try (Stream<Path> s = Files.walk(root))` to close directory resources. It also does not copy a tree by itself.

In this lesson, `walkFileTree` was chosen because:

1. `preVisitDirectory` lets you **create destination directories in order**;
2. `postVisitDirectory` is useful for preserving metadata after copying or handling traversal errors;
3. `visitFileFailed` provides an explicit path for I/O error handling;
4. `FileVisitResult` lets you decide whether to continue, skip a subtree, or terminate;
5. there is no need to accumulate all paths in RAM.

Both APIs are current. Choose based on the operation rather than which API feels "newer".

## 13. Common Mistakes in This Practice

1. **Copying a directory with `Files.copy(sourceDir, targetDir)` thinking it copies the whole tree.** You must traverse children to copy recursively.
2. **Placing the destination inside the source.** This can loop or generate extra entries mid-traversal; block it up front.
3. **Enabling `FOLLOW_LINKS` without understanding scope.** Links may point outside the tree; loops and I/O errors remain possible.
4. **Not overriding `visitFileFailed`.** A failing branch may be handled contrary to desired policy.
5. **Ignoring `postVisitDirectory(..., exc)`.** Errors occurring while iterating a directory can be missed.
6. **Using `int` to sum bytes.** Easily overflows on large datasets; use `long` and check overflow if needed.
7. **Assuming `size()` is physical disk bytes occupied.** It is the logical file size reported by the filesystem provider.
8. **Assuming output order.** `walkFileTree` makes no ordering guarantees among siblings.
9. **Believing `normalize` resolves all symbolic links.** `normalize` is lexical, not a filesystem check or race protection.
10. **Adding `REPLACE_EXISTING` just to avoid exceptions.** Can destroy destination data.
11. **Leaving partial copies unexplained.** If copying fails midway, never report success.
12. **Holding all search matches in an `ArrayList` when sorting is unnecessary.** Wastes memory when matching millions of files.
13. **Assuming globs behave 100% identically across OSes.** Test patterns and special characters on target filesystems.
14. **Verifying only file count and total bytes after copy.** Counts can match even if file contents differ; use checksums or byte comparisons when assurance is required.
15. **Running backups on a continuously mutating tree and calling the result a snapshot.** There is no consistency guarantee without coordinating filesystem/storage or writers.

## 14. Advanced Exercises with Verification Criteria

### Exercise A — Statistics by file extension

Extend `StatsVisitor` to print counts of `.txt`, `.java`, `.csv`, and other types. Decide explicitly whether `.TXT` and `.txt` are distinct. **Pass** when the sum across groups equals `Files`, and files without extensions are categorized properly.

### Exercise B — Searching by relative path glob

Add `find-path` accepting patterns like `**/*.java` and applying `matcher.matches(root.relativize(file))`. **Pass** when two identically named files in different folders are matched by relative path rather than basename alone.

### Exercise C — Largest file statistics

Use `BasicFileAttributes.size()`, tracking the `Path` and largest `long` size. **Pass** when an empty tree causes no errors and the largest file size is accurate. Note that ties in size need a deterministic tie-breaker if stable output is desired.

### Exercise D — Safe resumable copy

Design `copy --resume` using a manifest recording completed files, checksums, and copy state. **Pass** when stopping midway and resuming neither overwrites wrong files nor reports completion while failed files remain. Implement only after defining a policy for source files modified in the meantime.

### Exercise E — Copying trees containing links

Design an explicit mode: reject links, skip and report them, or copy the link itself if the filesystem supports it. **Pass** when a link pointing outside the tree never causes the program to copy external data; test on a platform permitting symlink creation.

## 15. Checklist Before Reusing in a Project

- [ ] Root and symbolic-link resolution strategy clearly defined; no unchecked globs on sensitive paths.
- [ ] Search: clear whether filtering **basename** or **relative path**, and whether sorted output is needed.
- [ ] Statistics: distinguishes logical bytes from allocated disk bytes, and hard links from symbolic links.
- [ ] Copy: no unintended overwrites, no copying inside source, no assumed snapshots.
- [ ] Error-reporting callbacks present instead of silent skipping; partial destinations never treated as valid copies.
- [ ] Does not hold all file bytes in heap; checks permissions, disk space, and I/O speed for large datasets.
- [ ] Test fixtures cover: empty tree, Unicode names, deeply nested directories, links, denied directory, existing destination, missing root.
- [ ] For production: appropriate staging/manifest/verification/atomic publish and TOCTOU mitigations added.
- [ ] Tested on Windows/Linux/macOS or actual target filesystems supported by the project.
- [ ] Uses current Java SE `java.nio.file` APIs instead of relying on obsolete methods.

## 16. Self-Check Questions

1. Why is `Files.copy(directory, target)` insufficient to clone a directory tree?
2. What roles do `preVisitDirectory` and `visitFile` play when constructing the destination tree?
3. Why does `stats` count symlinks without adding the size of the targets they point to?
4. When should `PathMatcher` be applied to `getFileName()`, and when to `root.relativize(file)`?
5. Why are `normalize` and `startsWith` not an absolute safety guarantee when the filesystem mutates concurrently?
6. Copying fails after half the files: why can we neither report success nor silently delete everything in the destination?
7. Why might two files with identical size and timestamp still differ in content?
8. What changes are required if an application must back up a large file tree being continuously written?

## Current References

- [Oracle Java SE 26 — `Files`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): `walkFileTree`, `copy`, `exists`, `createDirectory`, and symbolic link behavior.
- [Oracle Java SE 26 — `SimpleFileVisitor`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/SimpleFileVisitor.html): default behavior and file tree callbacks.
- [Oracle Java SE 26 — `FileVisitor`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/FileVisitor.html): callback contracts and `FileVisitResult`.
- [Oracle Java SE 26 — `Path`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Path.html): `resolve`, `relativize`, `normalize`, `toRealPath`.
- [Oracle Java SE 26 — `PathMatcher`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/PathMatcher.html): glob matching and filesystem provider interaction.
- [Oracle Java SE 26 — `BasicFileAttributes`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/attribute/BasicFileAttributes.html): file attributes, type predicates, and logical size.
- [Oracle Java SE 26 — `LinkOption`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/LinkOption.html): `NOFOLLOW_LINKS`.
- [Oracle Java SE 26 — `SecureDirectoryStream`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/SecureDirectoryStream.html): directory-handle-relative operations when safer race mitigation is required.
