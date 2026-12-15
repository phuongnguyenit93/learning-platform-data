# Walking File Trees in Java: Designing Tree Search, Statistics, and Directory Copy

## 1. The Problem: One Directory Tree, Three Distinct Tasks

Suppose a Java tool needs to traverse a project directory to:

1. **Search:** list Markdown (`.md`) files or a file type matching specific criteria.
2. **Statistics:** count directories, files, symbolic links, and sum total logical size.
3. **Copy:** create a copy of the directory structure and file contents—while preserving empty directories—at a new location.

All three tasks share a single foundation—**walking a file tree**—yet require separating responsibilities:

```text
                   Source directory (Path)
                            |
              +-------------+-------------+
              |                           |
        Read information              Modify data
              |                           |
       walkFileTree(...)             walkFileTree(...)
              |                           |
       preVisitDirectory             preVisitDirectory
       visitFile                     visitFile
       visitFileFailed               postVisitDirectory
              |                           |
      +-------+-------+             Copy entries and
      |               |             required metadata
    Search        Statistics              |
      |               |              Verify copy
      +-------+-------+
              |
        Report results
```

With Java 17+, the standard APIs used are:

- `java.nio.file.Path`: represents filesystem paths.
- `java.nio.file.Files`: reads attributes, traverses trees, creates directories, copies, and compares files.
- `Files.walkFileTree`: visitor-based tree traversal.
- `SimpleFileVisitor<Path>`: implements callbacks without having to write every `FileVisitor` method.
- `BasicFileAttributes`: file type, size, and timestamp information.
- `PathMatcher`: matches names/paths using `glob` or `regex`.
- `StandardCopyOption.COPY_ATTRIBUTES` and `LinkOption.NOFOLLOW_LINKS`: control copy targets at the API level.
- `Files.mismatch` (Java 12+): compares byte contents of two files.

Core traversal and copy APIs belong to NIO.2 from Java 7 and **remain in active use today**. The standalone example in this lesson targets **JDK 17+**, using `Path.of`, `Files.writeString`, `Files.mismatch`, and newer utilities.

**Key reminder:** Successful statistics do not guarantee a successful copy; an API-level successful copy does not guarantee the data is a consistent snapshot; finding a filename does not guarantee the caller has permission to open the file. Good design separates each kind of guarantee clearly.

## 2. Starting with an Input and Output Contract

Before writing a tree-traversal loop, answer the following questions:

| Decision | Question to Answer | Example for This Practice |
| --- | --- | --- |
| **Source** | Which path to traverse from? Is it a real directory? | Newly created `source` directory |
| **Depth** | One level or the whole tree? | Whole tree |
| **Entry types** | Count symlinks and special files? | Count symlinks separately; exclude from regular files |
| **Search** | Match final name or relative path? | `glob:*.md` on `getFileName()` |
| **Statistics** | Include the root directory in the count? | **Yes**, include `root` |
| **Size** | Total logical bytes or allocated disk space? | Sum of `BasicFileAttributes.size()` for regular files |
| **Copy** | Copy full tree or only filtered matches? | Copy all regular files and all directories |
| **Symbolic links** | Follow, preserve link, or reject? | Do not follow; count links; **reject links during copy** |
| **Destination** | Does it already exist; is overwriting allowed? | Must **not exist yet** |
| **Errors** | Skip unreadable files or fail? | Stop and report error; avoid fake "complete" results |
| **Verification** | Compare counts, contents, or metadata? | Compare entry counts, sizes, and bytes of every file |
| **Cleanup** | Who deletes incomplete temp/target data? | In the demo, delete only the program's own temp workspace |

An explicit contract makes programs testable. For example, if a backup tool requires **preserving symbolic links**, you cannot casually swap one line in a visitor to `Files.copy` and assume all scenarios are handled. You must decide on link target semantics, cycles, symlinks escaping `root`, and destination filesystem support.

### 2.1. Tree Model Used in This Lesson

```text
source/
├── README.md              6 bytes: "Readme"
├── docs/
│   ├── intro.md           5 bytes: "Intro"
│   └── guides/
│       ├── setup.md       5 bytes: "Setup"
│       └── draft.txt      5 bytes: "Draft"
├── assets/
│   └── logo.png           4 bytes: 01 02 03 04
└── empty/
    (no files)
```

If **including `root`**, totals are:

- **5 directories:** `source`, `docs`, `guides`, `assets`, and `empty`.
- **5 regular files:** `README.md`, `intro.md`, `setup.md`, `draft.txt`, `logo.png`.
- **25 logical bytes:** `6+5+5+5+4`.
- **3 Markdown files:** `README.md`, `docs/intro.md`, and `docs/guides/setup.md`.

The empty directory `empty` is especially important: a copy routine that only iterates over files without handling directories will **miss it**.

## 3. Why Choose `Files.walkFileTree`?

`Files.walkFileTree(start, visitor)` is the right API when you need **tree-structured events**, especially for copying where **directories must be created before child files** and directory metadata may need to be applied **after child contents are created**.

Basic callback flow:

```text
preVisitDirectory(source)
    preVisitDirectory(source/docs)
        visitFile(source/docs/intro.md)
        preVisitDirectory(source/docs/guides)
            visitFile(source/docs/guides/setup.md)
            visitFile(source/docs/guides/draft.txt)
        postVisitDirectory(source/docs/guides)
    postVisitDirectory(source/docs)
    preVisitDirectory(source/assets)
        visitFile(source/assets/logo.png)
    postVisitDirectory(source/assets)
    preVisitDirectory(source/empty)
    postVisitDirectory(source/empty)
    visitFile(source/README.md)
postVisitDirectory(source)
```

This is **one illustrative order**, not a guarantee that filesystem names are visited in this order. Traversal APIs do not promise that every OS returns names in the same order.

The four callbacks of `FileVisitor`:

| Callback | When Does It Run? | Used For What Goal? |
| --- | --- | --- |
| `preVisitDirectory(dir, attrs)` | Before entering directory entries | Count directories, create target directory, decide to skip branch |
| `visitFile(file, attrs)` | When visiting a file/link entry not traversed as a directory | Filter names, sum bytes, copy regular file |
| `visitFileFailed(file, exc)` | When an entry cannot be accessed | Stop, log error, or handle per policy |
| `postVisitDirectory(dir, exc)` | After visiting child entries of a directory | Delete directory after children, update directory timestamps after copy |

`SimpleFileVisitor<Path>` provides default implementations; override only the callbacks you need. By default, it **rethrows I/O errors** when a file cannot be visited or directory traversal fails, preventing fake success results.

### 3.1. Two Ways of Viewing a Tree

**Walking to observe** can accumulate results without changing the filesystem:

```java
Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
    @Override
    public FileVisitResult visitFile(
            Path file, BasicFileAttributes attrs) {

        if (attrs.isRegularFile()) {
            System.out.println(file);
        }
        return FileVisitResult.CONTINUE;
    }
});
```

This is an illustrative snippet inside a `throws IOException` method, with `root` declared and imports for `java.nio.file.*` and `BasicFileAttributes`.

**Walking to copy** must create target directories in `preVisitDirectory` and copy regular files in `visitFile`. Calling `Files.copy(sourceDirectory, targetDirectory)` alone **is not recursive**: if `source` is a directory, a single call only creates an empty destination directory.

### 3.2. Traversal Control Results

`FileVisitResult` has four values:

- `CONTINUE`: continue traversing normally.
- `SKIP_SUBTREE`: skip entries inside the current directory (useful in `preVisitDirectory`).
- `SKIP_SIBLINGS`: skip remaining unvisited sibling entries at the same level.
- `TERMINATE`: terminate traversal.

For example, finding a file and stopping on a condition can use `TERMINATE`. When **gathering statistics for a whole tree** or **doing a full copy**, however, do not stop early: results will miss entries. If intentionally skipping a `build` branch, explicitly state that statistics cover **only the traversed portion**, not all data under `root`.

## 4. Designing Search: Match Filename Only or Position in the Tree?

### 4.1. `PathMatcher` for File Extensions

To find every name ending in `.md`:

```java
PathMatcher markdown = root.getFileSystem()
        .getPathMatcher("glob:*.md");
```

With a visitor:

```java
@Override
public FileVisitResult visitFile(
        Path file, BasicFileAttributes attrs) {

    if (attrs.isRegularFile()
            && markdown.matches(file.getFileName())) {
        System.out.println(root.relativize(file));
    }
    return FileVisitResult.CONTINUE;
}
```

This is **illustrative code belonging to a visitor class**, with `markdown` and `root` available.

Why use `file.getFileName()`?

- `glob:*.md` matches a **filename**, without crossing directory separators automatically.
- The `file` delivered to the visitor usually has a path including `root` and parent directories.
- Matching the whole `file` against `glob:*.md` will **fail to match** nested files even if their final name is `setup.md`.

`PathMatcher` only tests a pattern against a `Path`; it **does not find files by itself**. Search is built from **traversal + predicate/matcher**.

### 4.2. Filtering by Directory Branch

When the condition is "all Markdown files under `docs`", you can:

1. Walk the tree starting from `root.resolve("docs")` if that is a permitted scope and genuinely exists.
2. Or match `root.relativize(file)` against a pattern describing the relative path.

```java
Path relative = root.relativize(file);
// Example: docs/guides/setup.md
```

Do not expect a pattern on **the final name** to know whether a file sits in `docs` or `assets`. When only the extension matters, matching the final name is usually easier to maintain; when directory context matters, match relative paths and verify the provider's separator rules.

### 4.3. Storing Results in Relative Form

```java
String shown = root.relativize(file).toString();
```

Storing relative path names instead of absolute paths keeps output independent of random temp directories or developer machine paths. Note that `Path.toString()` may use `\` on Windows and `/` on Unix.

The standalone example in this lesson converts separators to `/` **only to print comparable output**, never using the converted string to open or write files. In real applications, keep `Path` as the data type for filesystem operations.

### 4.4. Deterministic Result Ordering

`walkFileTree` does not promise returning items in alphabetical order. If a UI, report, or test requires fixed ordering:

```java
Collections.sort(relativeNames);
```

on a `List<String>` formatted with a consistent display convention. Never rely on natural traversal order to assume which file is "first" across machines.

For huge trees, collecting all names into a `List` for sorting can consume significant memory. When ordering is unnecessary, process items directly inside the visitor for a lighter footprint.

## 5. Statistics: Define "File Count" and "Total Bytes" Clearly

### 5.1. Counting Directories in `preVisitDirectory`

```java
long directories = 0L;

// Inside preVisitDirectory:
// directories++;
```

This is illustrative code; the variable belongs in a state-holding object or mutable visitor field.

Under this lesson's contract, **the root directory is also counted**. If a tool wants only **subdirectories**, subtract 1 after successful traversal, or count only when `!dir.equals(root)`. Never silently change the definition across reports.

### 5.2. Counting Regular Files in `visitFile`

`BasicFileAttributes` provides `isRegularFile()`, `isDirectory()`, `isSymbolicLink()`, `isOther()`, and `size()`.

```java
if (attrs.isRegularFile()) {
    files++;
    totalBytes = Math.addExact(totalBytes, attrs.size());
} else if (attrs.isSymbolicLink()) {
    links++;
}
```

This snippet goes inside a visitor callback, with fields belonging to the statistics object.

**Regular file count is not the same as entry count:** a symbolic link can appear as a separate entry without being counted in `files`. Special files like sockets/FIFOs (if supported by the provider) are also not regular files. Every category requires an explicit accounting policy.

### 5.3. `attrs.size()` Is Logical Bytes, Not Physical Disk Usage

`BasicFileAttributes.size()` returns the size per basic file attribute semantics. For regular files, it is normally the **logical** size in bytes.

It does not guarantee:

- Physical bytes allocated on the hard drive.
- Actual blocks occupied on the filesystem.
- Disk space of compressed or sparse files under allocation rules.
- Actual backup size after compression.
- An immutable snapshot if the file is modified mid-traversal.

Therefore, name the metric **`totalLogicalBytes`** rather than something vague like `diskUsage`.

### 5.4. Avoiding Overflow When Summing Bytes

`attrs.size()` is of type `long`. When summing an extremely large data tree:

```java
totalBytes = Math.addExact(totalBytes, attrs.size());
```

`Math.addExact` throws `ArithmeticException` if summing overflows `long`, preventing negative wraparound from being reported as a valid total. Applications must handle overflow per policy, switching to `BigInteger` if totals can genuinely exceed `long`.

Also consider file and directory counts: using `long` instead of `int` reduces overflow risk, though counts are still not infinite.

### 5.5. How Hard Links and Symlinks Affect Statistics

- **Hard links:** two distinct paths can point to the same underlying file data; the visitor sees two entries and can add the size twice. This count represents **total logical size by filename**, not necessarily unique physical storage.
- **Symbolic links:** when not following links, the visitor can see symlink entries via `attrs.isSymbolicLink()` and count them separately. If `FOLLOW_LINKS` is enabled, traversal can step outside `root` or hit cycles.
- **Files being written:** metadata observed during traversal is not a concurrent snapshot of the entire tree.

If you need accurate physical storage stats or unique-file counts, define what "unique" means, account for `fileKey()` (which may be `null`) and provider limitations, rather than blindly summing `attrs.size()`.

## 6. Designing Copy: Directories First, Files Next, Directory Attributes Last

### 6.1. Using `root.relativize(file)` to Map to the Destination

Suppose:

```text
sourceRoot = /workspace/source
targetRoot = /workspace/backup
file       = /workspace/source/docs/guides/setup.md

relative   = docs/guides/setup.md
destination= /workspace/backup/docs/guides/setup.md
```

Using the `Path` API:

```java
Path relative = sourceRoot.relativize(file);
Path targetFile = targetRoot.resolve(relative);
```

**Never use `String.replace(sourceRoot.toString(), targetRoot.toString())` to transform paths.** That is fragile text manipulation that can misbehandle matching prefixes, separators, and providers. `Path.relativize`/`resolve` expresses component relationships accurately.

### 6.2. Creating Destination Directories in `preVisitDirectory`

```java
@Override
public FileVisitResult preVisitDirectory(
        Path dir, BasicFileAttributes attrs)
        throws IOException {

    Path mapped = targetRoot.resolve(
            sourceRoot.relativize(dir));

    Files.createDirectory(mapped);
    return FileVisitResult.CONTINUE;
}
```

This is an **illustrative method inside a visitor**, with `sourceRoot` and `targetRoot` available.

For the source root itself, `sourceRoot.relativize(sourceRoot)` is an empty path, so `mapped` equals `targetRoot`. Thus `targetRoot` must **not exist yet** when the example uses `Files.createDirectory`. Choosing `createDirectory` over always calling `createDirectories` makes the copy fail explicitly if the destination already exists, avoiding silently mixing old and new files.

**Why create directories first?** By the time the visitor reaches `docs/guides/setup.md`, `preVisitDirectory` for `docs` and `guides` has already run, so the destination parent directories exist.

### 6.3. Copying Regular Files in `visitFile`

```java
@Override
public FileVisitResult visitFile(
        Path file, BasicFileAttributes attrs)
        throws IOException {

    if (!attrs.isRegularFile()) {
        throw new IOException("Unsupported entry: " + file);
    }

    Path mapped = targetRoot.resolve(
            sourceRoot.relativize(file));

    Files.copy(
            file,
            mapped,
            StandardCopyOption.COPY_ATTRIBUTES,
            LinkOption.NOFOLLOW_LINKS);

    return FileVisitResult.CONTINUE;
}
```

This is illustrative code inside a visitor for an **application whose policy rejects special files and symlinks**. `NOFOLLOW_LINKS` emphasizes not following source symlinks; on a link, the code rejects it before copying. Neither option by itself makes copying completely atomic or portable.

`COPY_ATTRIBUTES` asks Java to **attempt copying attributes**; which attributes are actually preserved depends on the source and target file stores. At minimum, last-modified time is copied when supported by both stores, though timestamp precision can still be lost.

### 6.4. Setting Directory Timestamps in `postVisitDirectory`

If you set a destination directory's timestamp **right when it is created**, subsequent writes of child files can alter that directory's modification time. When business rules require preserving directory `lastModifiedTime`, apply it in the callback **after child entries have been copied**:

```java
@Override
public FileVisitResult postVisitDirectory(
        Path dir, IOException error) throws IOException {

    if (error != null) {
        throw error;
    }

    Path mapped = targetRoot.resolve(
            sourceRoot.relativize(dir));

    Files.setLastModifiedTime(
            mapped,
            Files.getLastModifiedTime(
                    dir, LinkOption.NOFOLLOW_LINKS));

    return FileVisitResult.CONTINUE;
}
```

This snippet does not guarantee all timestamps, ACLs, or ownership are preserved. If a provider does not support or permit setting timestamps, Java can throw `IOException`. When attributes are **mandatory**, read them back and compare within supported resolution.

### 6.5. Preserving Empty Directories

A design that only calls `Files.walk` and filters `Files.isRegularFile` to copy will fail to create `empty`. With a visitor, `preVisitDirectory` still runs for `empty` even with zero child files, recreating the exact structure.

This is a key distinction between "copying discovered files" and "copying a **directory tree**".

## 7. Never Place the Copy Destination Inside the Source Tree

### 7.1. The Trap of Copying `source` to `source/backup`

Flawed design:

```text
source/
├── docs/
└── backup/       ← destination sits right inside source!
```

While traversal is running and creates `backup`, that directory can itself be visited as part of **the source tree**, causing the program to copy its newly created copy recursively: `backup/backup/...`. Consequences include infinite looping, runaway disk usage, or I/O failures.

Before copying, you can perform a *lexical* check:

```java
Path from = source.toAbsolutePath().normalize();
Path to = destination.toAbsolutePath().normalize();

if (to.startsWith(from)) {
    throw new IllegalArgumentException(
            "Destination cannot be inside source");
}
```

**Important note:** this is only a **path-name structure** check. It does not block symlinks, mount aliases, hard links, or concurrent filesystem modifications. Applications accepting untrusted paths require separate root, permission, symlink, and race policies; never treat `startsWith` as a complete sandbox.

### 7.2. When the Destination Already Exists

In the practice example, the target is a fresh nonexistent name. `Files.createDirectory(target)` fails if the target already exists; `Files.copy` for files omits `REPLACE_EXISTING` to avoid silently overwriting old files.

For synchronization or incremental backup features, a different policy might allow an existing destination. In that case, you must define:

- Which files to overwrite vs. preserve?
- Whether to delete old files at destination that no longer exist in source?
- How to roll back if copying fails halfway?
- Whether to copy ACLs, ownership, and timestamps?
- How to handle symlinks in source or destination?
- How to prevent copying a tree into itself via an alias path?

Never just change `Files.createDirectory` to `Files.createDirectories` and think you have a complete sync engine.

## 8. Policies for Symbolic Links and Special Files

### 8.1. By Default `walkFileTree` Does Not Follow Symlinks

With the simple overload:

```java
Files.walkFileTree(root, visitor);
```

without passing `FileVisitOption.FOLLOW_LINKS`, traversal **does not automatically follow symbolic links** into external directories as subtrees. For a symlink, `visitFile` can receive `BasicFileAttributes.isSymbolicLink() == true`.

Policy in our demo program:

- In **statistics**, regular files are counted separately; symbolic links increment `links`.
- In **copy**, if `visitFile` encounters any non-regular-file entry, the code **throws an error and stops**. Thus the program neither silently copies through symlinks nor silently omits links from the copy.
- The source root must be **a real directory**, not a symlink to a directory (checked via `Files.isDirectory(root, NOFOLLOW_LINKS)`).

This is an intentional choice for the lesson, **not a mandatory policy for every copy program**.

### 8.2. Three Available Policies

| Policy | Meaning | Things to Watch |
| --- | --- | --- |
| No follow, **reject** symlinks | Back up only when source tree consists of regular files + directories | Clear, avoids silent data loss |
| No follow, **copy the link itself** | Preserve the symlink entry if provider supports it | Relative link targets may change meaning at the new location |
| **`FOLLOW_LINKS`** | Traverse into symlink targets | Risk of cycles, escaping root, duplicate traversal, races |

To copy a link itself, `Files.copy(sourceLink, targetLink, LinkOption.NOFOLLOW_LINKS)` is the relevant API, though provider-dependent; copying link metadata may not be fully supported. For archival apps, determine whether relative link targets remain valid at the target location.

### 8.3. Avoid Claiming "No-Follow" Is Absolute Security

Even when not following links during traversal, a source or path component can be swapped by another process between reading attributes and copying. Lexical checks and `NOFOLLOW_LINKS` are not a race-proof sandbox.

Consider filesystem permissions, app-owned directories, user boundaries, and specialized APIs like `SecureDirectoryStream` where supported if the threat model genuinely requires defense against path manipulation.

## 9. Error Handling: Never Return "Complete" Stats or Copies If Entries Were Missed

### 9.1. Common Error Types

| Error | When It Can Appear | Handling Approach |
| --- | --- | --- |
| `NoSuchFileException` | File/directory disappeared during scan | Report error or mark scan incomplete |
| `AccessDeniedException` | Insufficient read/write permission | Follow security policy; never skip silently and report success |
| `FileAlreadyExistsException` | Target exists despite requiring fresh target | Stop without overwriting |
| `DirectoryNotEmptyException` | Deleting/overwriting non-empty directory | Do not delete data outside ownership |
| `FileSystemLoopException` | Following symlinks detected a cycle | Stop or skip link per policy |
| `IOException` | Any I/O error, quota exceeded, read/write failure | Preserve original cause and copy state |
| `ArithmeticException` | Total bytes overflowed `long` with `addExact` | Never emit wrapped/corrupted stats |
| `UnsupportedOperationException` | Provider does not support option or attribute | Report unsupported or use designed fallback |

Specific exceptions vary by filesystem/provider and context. Do not hardcode a single subclass as representing "all copy errors".

### 9.2. `visitFileFailed` Should Have an Explicit Decision

Example stopping on error:

```java
@Override
public FileVisitResult visitFileFailed(
        Path file, IOException error) throws IOException {
    throw error;
}
```

If business rules permit skipping a file, you can log it and return `CONTINUE`; **however, the report must include the skipped count and reason** and mark the copy or stats as **incomplete**. Returning `CONTINUE` does not turn a failed file into a copied file.

### 9.3. Incomplete Copies Require Cleanup Responsibility

`Files.copy` **is not an atomic operation**. If copying the fourth file fails, the first three files and several directories may already exist at the target. The example program uses a dedicated temporary workspace so both `source` and `backup` are deleted when the test finishes, even if copying throws inside `try`.

In real applications:

- If a target must be published as a complete copy, copy into an app-owned **staging directory**.
- Publish only after verifying structure, contents, and required attributes.
- On failure, have a plan to clean up staging; never confuse an incomplete copy with success.
- If cleanup also fails, preserve the primary error and track cleanup errors (e.g., via suppressed exceptions or explicit policy).
- Never automatically delete an entire user directory just because a copy failed; clean up only **trees created and owned by the job**.

## 10. Verifying the Copy: Counts, Structure, Contents, and Attributes

Finishing the copy is only the first step; applications may also need **verification**.

### 10.1. Matching Entry Counts and Bytes

```java
boolean sameNumbers =
        before.directories == after.directories
        && before.files == after.files
        && before.bytes == after.bytes;
```

This is an illustrative snippet with two statistics objects.

This check is helpful yet **insufficient to prove identical contents**: two files can have the same size with different bytes; filenames can also differ while counts match.

### 10.2. Verifying Relative Paths

Walk `source` again; for each entry:

```java
Path relative = sourceRoot.relativize(file);
Path copiedFile = targetRoot.resolve(relative);
```

For directories, verify `Files.isDirectory(copiedDirectory, NOFOLLOW_LINKS)`. For regular files, verify matching target type and bytes.

### 10.3. `Files.mismatch` for Byte Comparison

Since Java 12, `Files.mismatch(a, b)` returns:

- `-1L` if the two files have no differing bytes.
- The position of the first differing byte if they differ.

```java
boolean sameBytes =
        Files.mismatch(sourceFile, copiedFile) == -1L;
```

This is **illustrative code** with `Path` variables declared and `IOException` handled.

Never rely solely on `Files.size` for content integrity. For very large files, `Files.mismatch` avoids calling `Files.readAllBytes` to load entire files into RAM. If the system needs a checksum manifest, use `MessageDigest` per contract, noting that checksums alone still do not verify ACLs or symlinks.

### 10.4. Metadata Requires Separate Verification

`StandardCopyOption.COPY_ATTRIBUTES` only **attempts** to copy attributes; actual preserved metadata depends on the provider. If preserving `lastModifiedTime` on both files and directories is required, check it after copying within supported resolution. If POSIX/DOS permissions, ACLs, or ownership are required, inspect source and target attribute views per contract. Do not treat `sameContents == true` as proving metadata also matches.

### 10.5. Concurrent Source Mutations Cause Mismatches

Suppose stats are collected at 10:00, copy runs at 10:01, and verification runs at 10:02. If someone adds or edits a file at 10:01:30, **the three passes can observe three different states**.

`walkFileTree` is not a global snapshot. If business rules require consistent backups, coordinate locks, filesystem/storage snapshots, or versioned writes. A copy that "visited all seen entries" is not automatically a transactional snapshot.

## 11. Standalone Java 17+ Example: Search, Statistics, Copy, and Verification

The program below creates a small file tree completely **inside its own dedicated temporary directory**. It never deletes or overwrites user directories.

Design intent:

1. `inventory` uses a visitor to **count 5 directories, 5 regular files, and 25 bytes** and collect filenames matching `glob:*.md`.
2. `copyTree` creates destination directories in `preVisitDirectory`, copies files in `visitFile`, and restores destination directory `lastModifiedTime` in `postVisitDirectory`.
3. `sameContents` re-walks `source`, maps to `destination`, and uses `Files.mismatch` to compare bytes.
4. `copyTree` rejects targets inside `source` at the lexical level, guarding against the most common pitfall where a target is nested inside the tree being scanned.
5. `deleteTree` cleans up only the demo's workspace afterward. If any step throws an exception, `finally` still attempts cleanup.
6. Printed lines contain no random paths or OS-specific separators.

Create the file **`TreeSearchStatsCopyDemo.java`**:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.*;

public final class TreeSearchStatsCopyDemo {

    static final class Inventory {
        long directories;
        long files;
        long bytes;
        long links;
        final List<String> markdown = new ArrayList<>();
    }

    static String display(Path path) {
        return path.toString().replace('\\', '/');
    }

    static Inventory inventory(Path root, PathMatcher markdown)
            throws IOException {

        Inventory result = new Inventory();

        Files.walkFileTree(root, new SimpleFileVisitor<Path>() {

            @Override
            public FileVisitResult preVisitDirectory(
                    Path dir, BasicFileAttributes attrs) {
                result.directories++;
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult visitFile(
                    Path file, BasicFileAttributes attrs) {

                if (attrs.isRegularFile()) {
                    result.files++;
                    result.bytes = Math.addExact(
                            result.bytes, attrs.size());

                    if (markdown.matches(file.getFileName())) {
                        result.markdown.add(
                                display(root.relativize(file)));
                    }
                } else if (attrs.isSymbolicLink()) {
                    result.links++;
                }

                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult visitFileFailed(
                    Path file, IOException cause) throws IOException {
                throw cause;
            }
        });

        Collections.sort(result.markdown);
        return result;
    }

    static void copyTree(Path source, Path destination)
            throws IOException {

        Path from = source.toAbsolutePath().normalize();
        Path to = destination.toAbsolutePath().normalize();

        if (!Files.isDirectory(
                from, LinkOption.NOFOLLOW_LINKS)) {
            throw new IllegalArgumentException(
                    "Source must be a real directory");
        }

        if (to.startsWith(from)) {
            throw new IllegalArgumentException(
                    "Destination cannot be inside source");
        }

        Files.walkFileTree(from, new SimpleFileVisitor<Path>() {

            @Override
            public FileVisitResult preVisitDirectory(
                    Path dir, BasicFileAttributes attrs)
                    throws IOException {

                Files.createDirectory(
                        to.resolve(from.relativize(dir)));

                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult visitFile(
                    Path file, BasicFileAttributes attrs)
                    throws IOException {

                if (!attrs.isRegularFile()) {
                    throw new IOException(
                            "Unsupported source entry: " + file);
                }

                Files.copy(
                        file,
                        to.resolve(from.relativize(file)),
                        StandardCopyOption.COPY_ATTRIBUTES,
                        LinkOption.NOFOLLOW_LINKS);

                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult visitFileFailed(
                    Path file, IOException cause)
                    throws IOException {
                throw cause;
            }

            @Override
            public FileVisitResult postVisitDirectory(
                    Path dir, IOException cause)
                    throws IOException {

                if (cause != null) {
                    throw cause;
                }

                Files.setLastModifiedTime(
                        to.resolve(from.relativize(dir)),
                        Files.getLastModifiedTime(
                                dir, LinkOption.NOFOLLOW_LINKS));

                return FileVisitResult.CONTINUE;
            }
        });
    }

    static boolean sameContents(Path source, Path destination)
            throws IOException {

        final boolean[] equal = {true};

        Files.walkFileTree(source, new SimpleFileVisitor<Path>() {

            @Override
            public FileVisitResult preVisitDirectory(
                    Path dir, BasicFileAttributes attrs) {

                if (!Files.isDirectory(
                        destination.resolve(
                                source.relativize(dir)),
                        LinkOption.NOFOLLOW_LINKS)) {
                    equal[0] = false;
                }

                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult visitFile(
                    Path file, BasicFileAttributes attrs)
                    throws IOException {

                Path copied = destination.resolve(
                        source.relativize(file));

                if (!attrs.isRegularFile()
                        || !Files.isRegularFile(
                                copied, LinkOption.NOFOLLOW_LINKS)
                        || Files.mismatch(file, copied) != -1L) {
                    equal[0] = false;
                }

                return FileVisitResult.CONTINUE;
            }
        });

        return equal[0];
    }

    static void deleteTree(Path root) throws IOException {
        Files.walkFileTree(root, new SimpleFileVisitor<Path>() {

            @Override
            public FileVisitResult visitFile(
                    Path file, BasicFileAttributes attrs)
                    throws IOException {

                Files.delete(file);
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult postVisitDirectory(
                    Path dir, IOException cause)
                    throws IOException {

                if (cause != null) {
                    throw cause;
                }

                Files.delete(dir);
                return FileVisitResult.CONTINUE;
            }
        });
    }

    static void check(boolean pass, String name) {
        if (!pass) {
            throw new AssertionError(name);
        }
    }

    public static void main(String[] args) throws IOException {
        Path workspace = Files.createTempDirectory("tree-lesson-");

        try {
            Path source = Files.createDirectory(
                    workspace.resolve("source"));

            Path docs = Files.createDirectory(
                    source.resolve("docs"));

            Path guides = Files.createDirectory(
                    docs.resolve("guides"));

            Path assets = Files.createDirectory(
                    source.resolve("assets"));

            Files.createDirectory(source.resolve("empty"));

            Files.writeString(
                    source.resolve("README.md"),
                    "Readme", StandardCharsets.UTF_8);

            Files.writeString(
                    docs.resolve("intro.md"),
                    "Intro", StandardCharsets.UTF_8);

            Files.writeString(
                    guides.resolve("setup.md"),
                    "Setup", StandardCharsets.UTF_8);

            Files.writeString(
                    guides.resolve("draft.txt"),
                    "Draft", StandardCharsets.UTF_8);

            Files.write(
                    assets.resolve("logo.png"),
                    new byte[]{1, 2, 3, 4});

            PathMatcher markdown = source.getFileSystem()
                    .getPathMatcher("glob:*.md");

            Inventory before = inventory(source, markdown);

            System.out.println(
                    "source.directories=" + before.directories);
            System.out.println(
                    "source.files=" + before.files);
            System.out.println(
                    "source.bytes=" + before.bytes);
            System.out.println(
                    "source.markdown="
                            + String.join(", ", before.markdown));

            Path destination = workspace.resolve("backup");
            copyTree(source, destination);

            Inventory after = inventory(destination, markdown);

            System.out.println(
                    "copied.directories=" + after.directories);
            System.out.println(
                    "copied.files=" + after.files);
            System.out.println(
                    "copied.bytes=" + after.bytes);

            boolean equal = sameContents(source, destination);
            boolean sameSearch =
                    before.markdown.equals(after.markdown);
            boolean emptyDir = Files.isDirectory(
                    destination.resolve("empty"));

            System.out.println(
                    "copied.contentsEqual=" + equal);
            System.out.println(
                    "copied.matchesEqual=" + sameSearch);
            System.out.println(
                    "copied.emptyDir=" + emptyDir);

            boolean rejected = false;

            try {
                copyTree(
                        source,
                        source.resolve("nested-backup"));
            } catch (IllegalArgumentException expected) {
                rejected = true;
            }

            System.out.println(
                    "nestedDestinationRejected=" + rejected);

            check(before.directories == 5
                    && before.files == 5
                    && before.bytes == 25
                    && before.markdown.size() == 3,
                    "inventory source");

            check(after.directories == before.directories
                    && after.files == before.files
                    && after.bytes == before.bytes,
                    "inventory copy");

            check(equal && sameSearch && emptyDir && rejected,
                    "copy verification");

            System.out.println("checks=PASS");
        } finally {
            deleteTree(workspace);
        }

        System.out.println(
                "workspace.cleaned=" + !Files.exists(workspace));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 TreeSearchStatsCopyDemo.java
java TreeSearchStatsCopyDemo
```

**Exact stdout verified with `javac` and `java` on JDK 17+:**

```text
source.directories=5
source.files=5
source.bytes=25
source.markdown=README.md, docs/guides/setup.md, docs/intro.md
copied.directories=5
copied.files=5
copied.bytes=25
copied.contentsEqual=true
copied.matchesEqual=true
copied.emptyDir=true
nestedDestinationRejected=true
checks=PASS
workspace.cleaned=true
```

**Scope of results:** The program uses a self-created file tree on the default filesystem, with small files unchanging during execution and no symbolic links created. If the filesystem disallows setting `lastModifiedTime` or lacks permission to create/delete temp files, operations can throw `IOException`; this does not imply Java automatically guarantees copy failure or success across every storage provider.

### 11.1. Reading Statistics Output

- `source.directories=5` counts **both the root directory** and `empty`.
- `source.files=5` counts only regular files created by the demo.
- `source.bytes=25` is the total **logical size** of the regular files, not filesystem allocation.
- `source.markdown` contains 3 relative filenames, sorted for deterministic stdout.

### 11.2. Reading Copy Output

- `copied.directories=5` and `copied.emptyDir=true` confirm **empty directories** were not lost.
- `copied.files=5` and `copied.bytes=25` confirm basic metrics match.
- `copied.contentsEqual=true` was computed by walking `source` and using `Files.mismatch` on each corresponding regular file.
- `copied.matchesEqual=true` confirms the relative Markdown file lists match.
- `nestedDestinationRejected=true` proves the code lexically rejects a destination placed inside `source`.
- `checks=PASS` is printed only when all internal program assertions pass.
- `workspace.cleaned=true` confirms the program's temporary workspace was deleted after a successful run.

### 11.3. Why Does `Inventory` Have `links` Even Though the Demo Tree Has No Links?

`links` lets an application record symlinks separately when a real tree contains them, even though `files` counts only regular files. Here, no links are created so the code runs on environments lacking symlink support or privileges.

A production system should **output `links` as well and report unsupported entry types** to present a complete picture of tree state; the demo focuses on directory/file/byte counts and search results as outlined.

### 11.4. What Guarantees the Program Actually Provides

This is an **algorithm design** example, not a full transactional/snapshot backup program. Specifically:

- `copyTree` is not atomic.
- If copying fails, the target may be partially created; in the demo, `finally` deletes its dedicated workspace.
- `sameContents` checks **matching source structure and byte contents**, while `inventory` compares counts; it does not audit all permissions/ACLs or protect against concurrent source mutations.
- Checking `to.startsWith(from)` is not completely safe against symlinks, path aliases, or races on untrusted paths.
- `COPY_ATTRIBUTES` and `setLastModifiedTime` depend on provider capabilities.

When building real backups, add staging, metadata verification, snapshot consistency, and policies for special entries.

## 12. When to Choose `Files.walk`, `Files.find`, `Files.list`, or `walkFileTree`?

| API | When to Use | Things to Remember |
| --- | --- | --- |
| `Files.list(dir)` | List **direct single-level** entries | Returns `Stream<Path>` needing closure; not recursive |
| `Files.walk(root)` | Deep traversal with stream `filter/map` | Can raise `IOException`/`UncheckedIOException`; stream must be closed |
| `Files.find(root, maxDepth, matcher)` | Walk tree and test a predicate receiving `Path` + `BasicFileAttributes` | Stream must be closed; supports depth limits |
| `Files.walkFileTree(root, visitor)` | Need structural callbacks, subtree skipping, detailed error handling, tree copy/delete | Visitor returns `FileVisitResult`, not a stream |
| `Files.newDirectoryStream(dir, glob)` | Direct listing of one directory with name filter | Not recursive; `DirectoryStream` must be closed |

If the task is simply "print `.md` files", `Files.walk(root)` can be concise:

```java
PathMatcher md = root.getFileSystem()
        .getPathMatcher("glob:*.md");

try (var stream = Files.walk(root)) {
    stream.filter(p ->
                    Files.isRegularFile(
                            p, LinkOption.NOFOLLOW_LINKS))
          .filter(p -> md.matches(p.getFileName()))
          .forEach(System.out::println);
}
```

This is a **Java 17+ illustrative snippet** inside a method handling `IOException`. `Files.walk` returns a stream holding filesystem resources, so it must be closed. If an I/O error occurs **while consuming the stream**, `UncheckedIOException` can appear.

If you want to gather statistics and copy in proper **directories-before-files** order, `walkFileTree` is more convenient than a linear stream pipeline. A single visitor could also compute stats and copy simultaneously, yet this lesson separates the passes for easier verification, rollback, and separation of concerns.

### 12.1. Trade-Off: Single Pass vs. Multiple Passes?

**Single pass** can count and find files simultaneously:

- Fewer filesystem traversal operations.
- Suits very large sources when a separate snapshot is unnecessary.
- However, mixing too many responsibilities can make the visitor harder to understand and test.

**Multiple passes** like the demo:

- `inventory(source)` → `copyTree(source, target)` → `inventory(target)` → `sameContents(source, target)`.
- Easier to inspect per-stage results and verify.
- Costs more I/O; **does not provide snapshot consistency** if the tree changes between passes.

Choose based on real requirements: for large files, a pipeline computing checksums during the copy or using storage snapshots can fit better than re-reading all data multiple times.

## 13. Architecture for Real Projects: Separating Search, Statistics, and Copy

### 13.1. Separating Result Types

An application API can return:

```java
record TreeStats(
        long directories,
        long regularFiles,
        long symbolicLinks,
        long totalLogicalBytes) { }
```

This is a **Java 17+ illustration** (records appeared in Java 16). There is no need for an untyped `Map<String, Object>` for all stat values when the data model is stable.

Search can return a relative `List<Path>`, while copy can return a separate report:

```java
record CopyReport(
        long copiedFiles,
        long copiedDirectories,
        boolean verified) { }
```

Avoid using just a `boolean success` to describe multiple states such as copied contents, preserved timestamps, missing ACLs, and skipped files.

### 13.2. Decoupling Policy from Traversal

In large applications, the following choices should become **explicit parameters or strategies**:

- `Predicate<Path>` selecting target files.
- Filter of directories allowed to be entered.
- Whether to follow symlinks.
- Whether special files are allowed.
- Whether to copy metadata.
- Whether to overwrite existing targets.
- Whether to try continuing when a file read fails.
- Whether to enforce total bytes, file count, or depth limits.
- Whether to sort results or keep streaming processing.
- What level of checksum/ACL/owner verification is required.

These options do not necessarily require complex class hierarchies, yet they should be **named and tested** rather than buried inside a monolithic visitor with no clear contract.

### 13.3. Relationship Between Search and Copy

Never automatically copy **only matched search results** if the user's goal is copying the **entire tree**. When genuinely performing a filtered copy, define whether directories containing matched files are created, whether empty directories are kept, and whether relative path relationships are preserved.

Example copying only `.md`:

```text
source/docs/intro.md        -> target/docs/intro.md
source/docs/guides/setup.md -> target/docs/guides/setup.md
source/assets/logo.png      -> not copied
source/empty/               -> keep or drop? per policy
```

This is a **selective copy** problem, not equivalent to a full tree copy. In the program in Section 11, the Markdown filter is used solely for **search**, while copying transfers **all regular files**.

## 14. Atomicity and How Copies Are Published

### 14.1. Copying into a Staging Directory

For applications consuming the copy right after completion, readers should never observe a partially written destination as a complete result. A strategy can be:

```text
source/
   |
   | copy tree
   v
staging-unique/       (unpublished)
   |
   | verify content / metadata / size
   v
published-backup/     (published only when contract is satisfied)
```

The staging directory should reside in app-owned space with appropriate permissions and quotas. The publish target must avoid accidental overwrites.

### 14.2. Limits of `Files.move(..., ATOMIC_MOVE)`

`StandardCopyOption.ATOMIC_MOVE` is an option for `Files.move`, **not an option guaranteeing atomic copying in `Files.copy`**.

```java
Files.move(
        staging,
        published,
        StandardCopyOption.ATOMIC_MOVE);
```

This is illustrative code with two appropriate `Path`s. A provider may throw `AtomicMoveNotSupportedException`. Whether atomic moves work and how existing targets are handled depend on the provider. Across different trees or file stores, there is no universal guarantee that a large tree can be swapped as a full transaction.

**Never silently fall back** to a non-atomic move if the contract mandates atomic publishing. If a fallback is chosen, explicitly communicate the status and risks to the caller.

### 14.3. Atomicity vs. Durability and Consistency

- **Atomicity:** observers do not see an intermediate state the provider promises to prevent.
- **Durability:** data is persisted durably against power loss or crashes.
- **Consistency:** the whole copy reflects a single source point in time and preserves metadata invariants.

A successful `ATOMIC_MOVE` **does not by itself guarantee** every item on disk was fsynced as desired, and `walkFileTree` does not create a snapshot. Rigorous backups require dedicated design for all three properties.

## 15. Performance and Resource Limits for Large Trees

### 15.1. Complexity

With `N` entries in a tree:

- `walkFileTree` traversal for counting/search: roughly `O(N)` entry visits, excluding I/O to open file contents.
- Copying contents: must transfer data at least proportional to **total bytes** copied.
- Byte verification with `Files.mismatch`: can re-read all bytes, incurring extra I/O.
- Sorting `M` matched filenames: typically `O(M log M)` plus memory to hold the names.

No pattern matcher makes walking an entire filesystem free; to **avoid opening** irrelevant subtrees, structure traversal to skip at parent directories.

### 15.2. Avoid Holding All Files in RAM Unnecessarily

`walkFileTree` invokes callbacks per entry, allowing immediate processing; buffer a list of matching files only when the application needs to return or sort a list. For summary statistics, only a few `long` counters are needed—no `List<Path>` of the whole tree.

In the demo, the Markdown list is tiny; with millions of matches, paginate, stream to a sink, or build a search index instead of keeping everything on the heap.

### 15.3. Quotas and Cancellation

Applications reading trees from untrusted locations can encounter:

- Millions of small files.
- Extremely large files.
- Extreme directory depth.
- Unreadable directories.
- Slow or disconnecting network filesystems.
- Concurrently modified symlinks.
- Mid-operation user cancellation.

Enforce limits on **file count, bytes, duration, and depth** plus a cancellation mechanism coordinated with traversal. When a copy is cancelled, partial targets may remain and must follow cleanup policy.

### 15.4. Avoid Catching Errors and Continuing Unconditionally

For example, `visitFileFailed` printing `System.err.println(error)` and returning `CONTINUE` may suit a best-effort inspector, yet is **inappropriate** when the caller requires proof that every file was backed up. When skipping errors, statistics must carry a **partial** status and a list of unhandled entries.

## 16. Filesystem Safety: Risks Beyond the Visitor Algorithm

### 16.1. Do Not Turn Path Names into Access Permissions

A path matching `glob:*.md` does not mean a user is permitted to read that file's contents. Search/filtering, authorization, and I/O are independent steps.

Never concatenate `root` with a user-supplied path and open it without guarding against absolute paths, `..`, symlinks, and access permissions. `Path.normalize()` is only a lexical transformation; `Path.startsWith(root)` does not fully protect against symlinks or races.

### 16.2. Do Not Delete Recklessly During Rollback

`deleteTree(root)` is a destructive operation. Use it only on **staging directories created and owned by the job itself** or under clearly authorized conditions. Never lift the example method verbatim and call it on `Path.of(".")`, a project directory, or user-supplied paths just for "quick cleanup".

The sample program calls `deleteTree(workspace)` only on a fresh temporary directory created by `Files.createTempDirectory`.

### 16.3. Running Concurrent Jobs

Two copy jobs targeting the same destination can race on creating names, overwriting, or deleting staging. Use unique targets/staging paths, publish coordination, job IDs, and ownership policies. Checking `Files.exists` before `Files.createDirectory` does not make the two operations atomic; code must handle the target appearing in between.

### 16.4. Do Not Use Statistics as Authorization to Delete

Counting 5 files does not mean a program can conclude all 5 belong to the job and can be deleted. Ownership must never be inferred from counts, pattern matches, or residing under a lexical path. It must be defined by application contracts and data-protection rules.

## 17. Common Mistakes

| Mistake | Consequence | Right Way |
| --- | --- | --- |
| Calling `Files.copy(sourceDir, targetDir)` expecting recursive copy | Target is just an empty directory | `walkFileTree`, create directories and copy each file |
| Copying regular files without creating directories | Loses structure and empty directories | Create each directory in `preVisitDirectory` |
| Setting directory timestamp before copying contents | Creating child files can overwrite timestamp | Apply directory timestamp in `postVisitDirectory` |
| Placing destination inside source | Can copy destination recursively, growing endlessly | Choose destination outside source tree; check and handle aliases |
| Matching `glob:*.md` against multi-component absolute path | Misses files with matching extension | Match `file.getFileName()` |
| Failing to specify whether `root` is counted | Directory count off by 1 | Document definition and test |
| Reading size on every entry type as if regular file | Meaningless bytes on symlinks/special files | Check `attrs.isRegularFile()` |
| Summing bytes with `int` | Overflows on large files | Use `long`, `Math.addExact` if needed |
| Treating total bytes as real disk usage | Wrong for sparse files/dedup | Name it `totalLogicalBytes` |
| Forgetting `visitFileFailed` | Can report false complete results | Stop or return partial with errors reported |
| Enabling `FOLLOW_LINKS` casually | Can escape root or hit cycles | Define symlink policy first |
| Copying symlinks like regular files without choosing policy | Copy alters link semantics | Reject, preserve link, or follow intentionally |
| Comparing only file counts and bytes after copy | Misses differing bytes or wrong filenames | Map relative paths and check with `Files.mismatch` |
| Assuming `COPY_ATTRIBUTES` preserves every ACL/permission | Metadata depends on file stores | Read back required attributes |
| Assuming tree copy is atomic | Target can be half-written | Stage, verify, publish |
| Deleting shared target on copy failure | Risks losing another job's or user's data | Clean up only job-owned trees |
| Relying on visitor visit order | Tests break across OSes/providers | Sort when needed |
| Using `Path.toString().replace(...)` for real paths | Can corrupt path meaning | Keep `Path`; normalize only for display |
| Treating `walkFileTree` as a source snapshot | Files can change between callbacks | Use snapshots/locking if needed |
| No quotas or timeouts | Huge trees run forever and fill disk | Bound scope, bytes, and support cancellation |

## 18. Recommended Test Suite Before Production Use

### 18.1. Happy-Path Tests

- Tree with **empty root only**: 1 directory, 0 files, 0 bytes.
- Single file at root: verify relative name with no parent directory.
- Multiple nested directories: verify relative mapping.
- An **empty directory**: still present in copy.
- `.md` and `.txt` files: filter selects exact extension.
- Dot-prefixed filenames: Java glob does not exclude leading dots automatically.
- 0-byte files: counted as files, bytes do not increase.
- Binary files: copy raw bytes directly without converting to `String`.
- Fresh target: does not overwrite existing directories.

### 18.2. Error and Concurrency Tests

- Nonexistent source root or source is a regular file.
- Target already exists.
- Target is a descendant of source.
- Unreadable entries, missing permissions, or entries disappearing mid-scan.
- Out of disk space / quota during copy.
- Source containing symlinks and special files: verify reject/preserve/follow policy.
- Symlink cycle if app enables `FOLLOW_LINKS`.
- Source mutating between inventory and copy.
- Mid-copy failure: verify staging cleaned up or partial reported.
- Cleanup failure: both primary error and cleanup error recorded.
- Unicode filenames, deep nesting, large file counts.

### 18.3. Cross-Platform Tests

If the product runs on Windows, Linux, and network filesystems:

- Do not assert fixed display separators unless normalized.
- Test reading/writing/copying timestamps on real providers.
- Avoid assuming identical case sensitivity.
- If copying symlinks/ACLs/ownership is required, test on supporting filesystems.
- Separate demo tests (regular files only) from real-storage integration tests.
- Never extrapolate from a passing assertion on one machine to assume all providers share identical capabilities.

### 18.4. Verifying Each Goal Independently

A solid QA report should cover:

| Goal | Verification |
| --- | --- |
| Search | List of relative paths matching filter, sorted if needed |
| Statistics | Counts of dirs/files/links, total logical bytes, and policy for skipped entries |
| Structure copy | All directories exist, including empty directories |
| Contents | Each source file has a corresponding target file with identical bytes |
| Metadata | Truly required timestamps/permissions per provider capabilities |
| Errors | Never report full success after read/copy failures |
| Cleanup | Delete only owned workspaces/staging |
| Safety | No copying into source tree; no reading outside root via symlinks/user input |

## 19. Self-Check Questions

**Question 1.** To find all `.md` files at any depth, does `PathMatcher` traverse directories automatically?  
**Answer:** No. Walk the tree with `Files.walk` or `walkFileTree`, then check `markdown.matches(file.getFileName())` when matching only the final name.

**Question 2.** Why isn't `Files.copy(sourceDir, targetDir)` enough to back up a tree?  
**Answer:** When `source` is a directory, a single call only creates an empty target directory; you must traverse and copy child entries.

**Question 3.** Why is `preVisitDirectory` suited for creating target directories?  
**Answer:** It runs before child entries, so when copying a deeply nested file, its parent target directory already exists.

**Question 4.** Why is `postVisitDirectory` suited for restoring a directory's last-modified time?  
**Answer:** Because creating files/subdirectories inside alters the directory's timestamp; applying it last avoids subsequent copies overwriting it.

**Question 5.** Is the sum of `BasicFileAttributes.size()` the actual disk space used?  
**Answer:** Not necessarily. It reflects provider-reported logical file size, which does not necessarily reflect sparse allocation or deduplication.

**Question 6.** Should a symlink be counted as a regular file?  
**Answer:** Depends on the contract; the sample program does not follow symlinks, counts them separately in `links`, and excludes them from `files`/`bytes`.

**Question 7.** If `source` has 5 files and `target` also has 5 files with the same total bytes, does that prove the backup is correct?  
**Answer:** Not yet. Filenames or contents could differ. Verify relative paths and bytes of each file (e.g., `Files.mismatch`).

**Question 8.** Why must you not place the target at `source/backup`?  
**Answer:** Traversal can encounter the newly created target and copy recursively. Choose a target outside the source tree, with extra alias/symlink checks for untrusted input.

**Question 9.** Does `walkFileTree` guarantee a snapshot of `source` when others are writing files?  
**Answer:** No. Callbacks can observe different states over time. Consistent backups require snapshots or dedicated coordination.

**Question 10.** Does `COPY_ATTRIBUTES` guarantee preserving all permissions, ACLs, and timestamps?  
**Answer:** No. It requests attempting to copy attributes; the exact set and precision depend on the file stores. Re-read any mandatory attributes.

**Question 11.** If a file cannot be read, should you return statistics as if the entire tree was scanned?  
**Answer:** No. Either fail with an error, or report partial with a list of skipped items per policy.

**Question 12.** What does `Files.mismatch(a, b) == -1L` check?  
**Answer:** That no differing bytes were found between the two files at check time; it does not mean metadata or source state remain immutable.

## 20. Summary and Current Official Documentation

**Designing tree search, statistics, and directory copying** should start with a contract covering root, depth, file types, symlinks, errors, metadata, and ownership. Then:

1. Use `walkFileTree` with `SimpleFileVisitor` for clearly structured callbacks.
2. Use `PathMatcher` or predicates to search **filenames** or **relative paths** as intended.
3. Accumulate directory counts, regular file counts, and total logical bytes in the visitor; distinguish symbolic links and special files.
4. Copy trees by creating directories in `preVisitDirectory`, copying regular files in `visitFile`, and restoring directory metadata in `postVisitDirectory`.
5. Map source to destination with `Path.relativize` and `resolve`, never by manually editing path strings.
6. Verify copies by relative paths, counts, and **bytes**, never inferring integrity from file counts alone.
7. Handle errors, partial targets, symlinks, and concurrent modifications; use staging/snapshots if business rules require them.
8. Never assume tree copying is inherently atomic or that all metadata is preserved across every filesystem.

### Oracle and Dev.java References

- [Java SE 17 — `Files.walkFileTree`, `Files.copy`, `Files.mismatch`, and related methods](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): traversal, copying, and data comparison.
- [Java SE 17 — `SimpleFileVisitor`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/SimpleFileVisitor.html): `preVisitDirectory`, `visitFile`, `visitFileFailed`, and `postVisitDirectory` callbacks.
- [Java SE 17 — `FileVisitResult`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileVisitResult.html): `CONTINUE`, `SKIP_SUBTREE`, `SKIP_SIBLINGS`, `TERMINATE`.
- [Java SE 17 — `BasicFileAttributes`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/BasicFileAttributes.html): file types and basic sizes.
- [Java SE 17 — `Path`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html): `relativize`, `resolve`, `normalize`, `startsWith`.
- [Java SE 17 — `PathMatcher`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/PathMatcher.html) and [`FileSystem.getPathMatcher`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystem.html): glob/regex matching on `Path`.
- [Dev.java — Walking the File Tree](https://dev.java/learn/api/io/java-io/file-system/walking-tree/): guide on visitors and traversal handling.
- [Dev.java — Manipulating Files and Directories](https://dev.java/learn/api/io/java-io/file-system/move-copy-delete/): important considerations when copying, moving, and deleting.