# Keeping Extracted Entry Paths Within the Permitted Target Area (Java NIO.2 and ZIP)

> **Goal:** Prevent *Zip Slip* — a vulnerability allowing entry names inside a ZIP to make an extractor write files **outside the permitted target directory**. When receiving a ZIP from an untrusted source, you must validate each `ZipEntry`'s name, resolve the `Path` beneath a controlled root, prevent symbolic-link escapes, avoid accidental overwrites, enforce data quotas, and publish results only after the entire archive is verified. This lesson uses NIO.2 APIs from **Java 7** that remain current alongside utilities from **Java 11**, demonstrated with **JDK 17**. The objective is understanding the full security model rather than merely memorizing a single `normalize().startsWith(root)` expression.

## 1. The Problem with Untrusted Entry Names

A ZIP archive can contain entries such as:

```text
documents/readme.txt
images/icon.png
../escape.txt
../../secrets/config.txt
/absolute/path.txt
C:/Windows/system.ini
folder\..\escape.txt
```

A naive extractor builds the output path by joining the entry name onto the root:

```java
Path output = root.resolve(entry.getName());
Files.copy(zipInputStream, output);
```

This is a **wrong illustrative snippet**—never use it on user-supplied ZIPs. `../escape.txt` can climb into parent directories; an absolute name on some systems can discard `root`; `\` acts as a separator on Windows; and a parent folder inside `root` might be a symlink pointing elsewhere. Malicious payloads could overwrite configuration files, other users' files, or unauthorized locations.

### 1.1. Distinguish Three Types of Paths

| Path | Example | Meaning |
| --- | --- | --- |
| Archive host `Path` | `/tmp/upload.zip` | The ZIP file on the host filesystem |
| Entry name | `docs/readme.txt` | Name string stored inside the archive, **untrusted** |
| Output host `Path` | `/srv/app/staging/docs/readme.txt` | Permitted write location after validation |

When using the ZIP `FileSystem` (`jdk.zipfs`), `zipFs.getPath("/docs/readme.txt")` is a `Path` **inside the ZIP**, not a host `Path`. When copying a ZIP entry out to the host, you must build a new host `Path` under the permitted output root.

### 1.2. Conditions That Must Hold Simultaneously

1. Accept entry names strictly matching a defined grammar; **never trust raw strings**.
2. Entries must be relative, never absolute/drive/UNC.
3. Disallow any `..` or unwanted `.` segments; enforce rules for backslashes, colons, and device names.
4. Once resolved, the normalized `Path` must sit strictly beneath `root` by **Path components**, not string prefix.
5. Root/parent directories must be real directories, not exploited symlinks.
6. Attackers must be unable to swap root/parent entries during extraction, or directory-handle mechanisms must be used.
7. New output files must be created with `CREATE_NEW`; never overwrite by default.
8. Enforce caps on entry count, name depth, per-entry decompressed bytes, total bytes, and time.
9. Corrupt/invalid archives must be rejected; incomplete output stays inside **isolated staging**, never published.
10. Cleanup touches only resources **actually owned by the job**.

## 2. Two Common Pitfalls: String Prefix and Absolute `Path`

### 2.1. `String.startsWith` Does Not Check Directory Boundaries

Suppose `root` is `/var/app/extract` while `output` is `/var/app/extract-backup/private.txt`. The output string still starts with the characters `/var/app/extract` yet lies in a **sibling directory**.

```java
Path base = destination.toAbsolutePath().normalize();
Path candidate = base.resolve(relativeEntry).normalize();
if (!candidate.startsWith(base)) {
    throw new SecurityException("output escapes destination");
}
```

This is a snippet assuming `Path destination` and `relativeEntry` are declared and share the same provider. `Path.startsWith(Path)` checks prefixes by **name elements**, avoiding the sibling-prefix trap of string checks.

### 2.2. `Path.resolve` Has Special Rules for Absolute Arguments

Never just call `root.resolve(rawEntry)` and assume the result stays beneath `root`. If `rawEntry` is absolute, `resolve` can return that `Path` verbatim. On Windows, there are also drive roots, UNC shares, and special filename rules.

You must **block absolute/drive forms** before calling `resolve`, and also check the result after `normalize`. Both checks complement each other.

### 2.3. `normalize` Is Still Purely Lexical

`normalize` removes `.` and collapses `..` across name segments. It **performs no I/O**, does not resolve symbolic links, checks no permissions, and does not verify file existence. `root/shared/data.txt` may look inside `root`, yet `shared` could be a symlink pointing outside `root`.

Never call `normalize().startsWith(base)` a complete sandbox. It is a **name check**, not full filesystem control.

## 3. Choosing a Strict, Portable ZIP Entry Grammar

Standard ZIP names use `/` as separator. To interpret names consistently across Windows and Unix, this lesson chooses a **strict profile**:

- Reject null/empty; reject leading `/` or `\`.
- Forbid all `\`, since it acts as a path separator on Windows yet a regular character on Unix.
- Forbid `:`, reducing ambiguity with Windows drives and alternate data streams.
- Forbid NUL/control characters.
- Forbid `//`, empty segments, `.`, and `..`.
- Allow a single trailing `/` when the entry is a directory.
- Forbid segments ending in a dot or space to reduce Windows naming differences.
- Forbid `CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9`, `LPT1`–`LPT9`, including with extensions.
- Build a relative `Path` using **`root`'s filesystem**, resolve against `root`, and normalize.
- Reject targets equal to `root` itself or outside `root`.
- Finally, execute guarded I/O steps: inspect parent directories, open files with `CREATE_NEW`, and enforce data budgets.

**This is a conservative application policy**, not the entire ZIP specification. Valid ZIPs following looser conventions may still be rejected. When business rules require complex Unicode names, multi-OS paths, or legacy archives, define an explicit mapping policy and test real collisions instead of dropping validation to "make it run."

### 3.1. Why Reject Even `docs/../inside.txt`?

Although `normalize` places it inside `root`, `..` complicates semantics in the presence of symlink ancestors, provider differences, or differing pre/post-canonicalization handling. A strict policy **disallows `..` everywhere**, staying simpler and easier to audit.

### 3.2. Why Is `.hidden.txt` Permitted While `.` Is Not?

`.hidden.txt` is an ordinary filename segment, unlike the `.` segment meaning "current directory." The policy distinguishes the two cases.

## 4. Program 1: Pure `Path`-Level ZIP Entry Name Validation

Requires no symlink privileges or real ZIP files. Save as `ZipEntryPathPolicyDemo.java`:

```java
import java.nio.file.Path;
import java.util.Locale;

public class ZipEntryPathPolicyDemo {
    static Path resolveEntry(Path root, String name, boolean directory) {
        if (name == null || name.isEmpty() || name.startsWith("/")
                || name.indexOf('\\') >= 0 || name.indexOf(':') >= 0
                || name.indexOf('\0') >= 0 || name.contains("//")) {
            throw new IllegalArgumentException("unsafe name");
        }
        if (directory != name.endsWith("/")) {
            throw new IllegalArgumentException("entry type mismatch");
        }
        String trimmed = directory ? name.substring(0, name.length() - 1) : name;
        if (trimmed.isEmpty()) throw new IllegalArgumentException("empty path");
        for (String part : trimmed.split("/", -1)) {
            String upper = part.toUpperCase(Locale.ROOT);
            if (part.isEmpty() || part.equals(".") || part.equals("..")
                    || part.endsWith(".") || part.endsWith(" ")
                    || upper.matches("(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(\\..*)?")
                    || part.chars().anyMatch(c -> c < 32 || c == 127)) {
                throw new IllegalArgumentException("unsafe segment");
            }
        }
        Path base = root.toAbsolutePath().normalize();
        Path relative = base.getFileSystem().getPath(trimmed);
        if (relative.isAbsolute() || relative.getRoot() != null) {
            throw new IllegalArgumentException("absolute entry");
        }
        Path output = base.resolve(relative).normalize();
        if (!output.startsWith(base) || output.equals(base)) {
            throw new IllegalArgumentException("outside root");
        }
        return output;
    }

    public static void main(String[] args) {
        Path root = Path.of("safe-extract").toAbsolutePath().normalize();
        String[] entries = {
            "docs/readme.txt", "img/icons/", "../escape.txt",
            "docs/../../outside.txt", "/absolute.txt", "C:/Windows/win.ini",
            "docs\\backslash.txt", "docs//duplicate.txt",
            "./hidden.txt", "docs/../inside.txt", "CON.txt",
            ".hidden.txt", "docs/trailing. ", "docs/note.txt"
        };
        for (String name : entries) {
            try {
                boolean directory = name.endsWith("/");
                Path dest = resolveEntry(root, name, directory);
                System.out.println("ALLOW " + name + " -> " +
                        root.relativize(dest).toString().replace('\\', '/'));
            } catch (IllegalArgumentException denied) {
                System.out.println("REJECT " + name.replace('\\', '/'));
            }
        }
    }
}
```

Run with JDK 17:

```bash
javac -encoding UTF-8 --release 17 ZipEntryPathPolicyDemo.java
java ZipEntryPathPolicyDemo
```

**Tested** stdout:

```text
ALLOW docs/readme.txt -> docs/readme.txt
ALLOW img/icons/ -> img/icons
REJECT ../escape.txt
REJECT docs/../../outside.txt
REJECT /absolute.txt
REJECT C:/Windows/win.ini
REJECT docs/backslash.txt
REJECT docs//duplicate.txt
REJECT ./hidden.txt
REJECT docs/../inside.txt
REJECT CON.txt
ALLOW .hidden.txt -> .hidden.txt
REJECT docs/trailing. 
ALLOW docs/note.txt -> docs/note.txt
```

### 4.1. Why Does the Test Print `docs/backslash.txt` on the `REJECT` Line?

Because the print statement applies `replace('\\','/')` to **keep output formatting consistent**. The original input containing `\` was rejected. Do not mistake that print formatting for a sanitizer turning malicious input into valid input.

### 4.2. Trailing Slash Rule

Directory entries may end with `/`. The policy strips that trailing slash to inspect segments and then create the host directory. File entries cannot end with `/` under the chosen convention. Never allow empty names or `/` to write onto `root` itself.

### 4.3. This Is Not Yet a Complete Extractor

`resolveEntry` only computes a **syntactically** valid `Path`. It does not prove real directories exist, check symlinks, prevent overwrites, enforce quotas, or prevent concurrent modification of the target tree between checking and writing.

## 5. Choosing an Application-Owned Staging Root

A strong safeguard is never extracting directly into live user-data directories. Instead, each upload/job uses a **fresh, dedicated staging directory** writable only by the trusted process:

```java
Path work = Files.createTempDirectory("extract-");
Path stage = Files.createDirectory(work.resolve("stage"));
```

This is a snippet using `Files`/`Path` inside a method handling `IOException`.

Do not assume `Files.createTempDirectory` alone guarantees permission isolation across all platforms. Production deployments must verify parent-directory ACLs/permissions, sandbox/container/tenant isolation, and service-account privileges. The goal is **preventing attackers from modifying entries/staging concurrently**.

### 5.1. Recommended Lifecycle Flow

```text
Receive archive
   |
   v
Create isolated staging + verify permissions
   |
   v
Read entry -> validate name -> validate output Path
   |
   v
Verify parent directories -> create new file -> bounded stream
   |
   v
On any error: abort + close streams + clean staging, DO NOT publish
   |
   v
If all succeed: business/integrity checks
   |
   v
Publish results per explicit policy
```

Extracting multiple files is not automatically a transaction. `ATOMIC_MOVE` may be unsupported across filesystems or specific folders; never promise atomic multi-file publishing without designing for it.

### 5.2. Why Create New Staging Before Checking the Archive?

If the 100th entry is malicious, the first 99 files may already have been written. Inside isolated staging, they never become published data. If extracting directly into primary output, a program could leave partial files or overwrite other data before detecting the bad archive.

## 6. Parent Symlinks: A Problem `normalize` Cannot Solve

Suppose:

```text
/app/extract/
   reports -> /outside/private/
```

The entry name `reports/data.txt` after `normalize` still begins with `/app/extract`. Yet if file writes follow the `reports` symlink, they can land in `/outside/private/data.txt`.

### 6.1. Inspecting Parent Directories with `NOFOLLOW_LINKS`

`Files.readAttributes(dir, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS)` inspects the **directory entry itself** without following symlinks. For each component from `root` to the file's parent:
- If the component does not exist, create a new directory under `root`.
- If it already exists, confirm it is a real directory, **not a symbolic link**.
- If it is a regular file or symlink, reject.
- Ensure root/ancestors cannot be replaced by an untrusted actor during extraction, or use handle-based approaches.

`Files.createDirectories(parent)` alone is not an anti-symlink solution: if a directory path already exists as a link to another directory, the method can follow the link or treat the target as a directory depending on the API/provider. That is why code inspects each component individually.

### 6.2. `NOFOLLOW_LINKS` on the Final File Does Not Protect Every Ancestor

`Files.newOutputStream(target, CREATE_NEW, WRITE, NOFOLLOW_LINKS)` governs creating the **final target file**. It does not forbid `target.getParent()` from being a symlink. Combine directory ownership/permissions, parent inspection, and—if your threat model includes concurrent attackers—directory-handle APIs.

### 6.3. What Is TOCTOU?

A program can read metadata and verify a parent is a real directory at time T1. If a user has permission to replace it with a symlink before opening the file at T2, the outcome changes. This is *time-of-check to time-of-use*. `toRealPath` likewise proves the real path **only at the moment of the call**, without freezing the directory entry.

Never advertise per-component directory checks as absolute protection on a tree where an attacker has concurrent write access.

## 7. Program 2: Safe Extractor Under an Isolated-Staging Threat Model

The program below:
- creates one valid ZIP and one ZIP containing `../escape.txt`;
- creates two isolated staging roots inside a temp directory it owns;
- validates each entry's name **before writing**;
- verifies the root and parent directories using `NOFOLLOW_LINKS` metadata;
- uses `CREATE_NEW` and `NOFOLLOW_LINKS` for new files;
- caps per-file/total bytes and entry counts;
- rejects the archive immediately upon encountering a dangerous entry name;
- does not publish staging on failure;
- cleans up only the temporary files created by the demo.

Save as `ZipSlipSafeExtractionDemo.java`:

```java
import java.io.IOException;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.Comparator;
import java.util.Locale;
import java.util.stream.Stream;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;
import java.util.zip.ZipOutputStream;

public class ZipSlipSafeExtractionDemo {
    static Path destination(Path root, ZipEntry entry) {
        String name = entry.getName();
        if (name == null || name.isEmpty() || name.startsWith("/")
                || name.indexOf('\\') >= 0 || name.indexOf(':') >= 0
                || name.indexOf('\0') >= 0 || name.contains("//")) {
            throw new IllegalArgumentException("unsafe entry");
        }
        String[] parts = name.split("/", -1);
        int count = entry.isDirectory() ? parts.length - 1 : parts.length;
        if (count == 0 || (entry.isDirectory() && !parts[parts.length - 1].isEmpty())) {
            throw new IllegalArgumentException("empty entry");
        }
        for (int i = 0; i < count; i++) {
            String part = parts[i];
            String upper = part.toUpperCase(Locale.ROOT);
            if (part.isEmpty() || part.equals(".") || part.equals("..")
                    || part.endsWith(".") || part.endsWith(" ")
                    || upper.matches("(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(\\..*)?")
                    || part.chars().anyMatch(c -> c < 32 || c == 127)) {
                throw new IllegalArgumentException("unsafe segment");
            }
        }
        Path relative = root.getFileSystem().getPath(String.join("/",
                java.util.Arrays.copyOf(parts, count)));
        Path resolved = root.resolve(relative).normalize();
        if (relative.isAbsolute() || resolved.equals(root) || !resolved.startsWith(root)) {
            throw new IllegalArgumentException("escapes root");
        }
        return resolved;
    }

    static void makeDirectoriesNoLinks(Path root, Path dir) throws IOException {
        Path current = root;
        for (Path part : root.relativize(dir)) {
            current = current.resolve(part);
            try {
                Files.createDirectory(current);
            } catch (FileAlreadyExistsException alreadyThere) {
                // Verify the existing entry below, without following a symbolic link.
            }
            BasicFileAttributes attrs = Files.readAttributes(
                    current, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
            if (!attrs.isDirectory() || attrs.isSymbolicLink()) {
                throw new IOException("unsafe directory entry");
            }
        }
    }

    static void writeEntry(ZipOutputStream out, String name, String text)
            throws IOException {
        out.putNextEntry(new ZipEntry(name));
        out.write(text.getBytes(StandardCharsets.UTF_8));
        out.closeEntry();
    }

    static void makeArchive(Path zip, boolean malicious) throws IOException {
        try (ZipOutputStream out = new ZipOutputStream(Files.newOutputStream(zip))) {
            writeEntry(out, "good/data.txt", "DATA");
            writeEntry(out, "good/sub/nested.txt", "NESTED");
            if (malicious) writeEntry(out, "../escape.txt", "BAD");
        }
    }

    static int extract(Path archive, Path root) throws IOException {
        BasicFileAttributes base = Files.readAttributes(root,
                BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
        if (!base.isDirectory() || base.isSymbolicLink()) {
            throw new IOException("root is not a real directory");
        }
        int files = 0;
        int entryCount = 0;
        int totalBytes = 0;
        try (ZipInputStream in = new ZipInputStream(Files.newInputStream(archive))) {
            ZipEntry entry;
            while ((entry = in.getNextEntry()) != null) {
                if (++entryCount > 20) throw new IOException("entry limit reached");
                Path dest = destination(root, entry); // Reject before writing or skipping data.
                if (entry.isDirectory()) {
                    makeDirectoriesNoLinks(root, dest);
                } else {
                    makeDirectoriesNoLinks(root, dest.getParent());
                    OutputStream created = Files.newOutputStream(dest,
                            StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE,
                            LinkOption.NOFOLLOW_LINKS);
                    boolean complete = false;
                    try {
                        try (OutputStream out = created) {
                            int fileBytes = 0;
                            byte[] buffer = new byte[512];
                            int count;
                            while ((count = in.read(buffer)) != -1) {
                                fileBytes += count;
                                totalBytes += count;
                                if (fileBytes > 64 || totalBytes > 128) {
                                    throw new IOException("uncompressed-size limit");
                                }
                                out.write(buffer, 0, count);
                            }
                        }
                        complete = true;
                    } finally {
                        if (!complete) Files.deleteIfExists(dest);
                    }
                    files++;
                }
                in.closeEntry();
            }
        }
        return files;
    }

    static void deleteOwnedTree(Path root) throws IOException {
        try (Stream<Path> paths = Files.walk(root)) {
            for (Path p : (Iterable<Path>)
                    paths.sorted(Comparator.reverseOrder())::iterator) {
                Files.deleteIfExists(p);
            }
        }
    }

    public static void main(String[] args) throws IOException {
        Path work = Files.createTempDirectory("safe-extract-");
        try {
            Path safeZip = work.resolve("safe.zip");
            Path badZip = work.resolve("bad.zip");
            Path safeRoot = Files.createDirectory(work.resolve("safe-stage"));
            Path badRoot = Files.createDirectory(work.resolve("bad-stage"));
            makeArchive(safeZip, false);
            makeArchive(badZip, true);

            System.out.println("safeFiles=" + extract(safeZip, safeRoot));
            System.out.println("safeData=" +
                    Files.readString(safeRoot.resolve("good/data.txt")));
            System.out.println("safeNested=" +
                    Files.readString(safeRoot.resolve("good/sub/nested.txt")));

            boolean blocked = false;
            try {
                extract(badZip, badRoot);
            } catch (IllegalArgumentException expected) {
                blocked = true;
            }
            System.out.println("unsafeArchiveBlocked=" + blocked);
            System.out.println("escapedFileExists=" +
                    Files.exists(work.resolve("escape.txt")));
        } finally {
            deleteOwnedTree(work); // Only the temporary directory made by this demo.
        }
    }
}
```

Run:

```bash
javac -encoding UTF-8 --release 17 ZipSlipSafeExtractionDemo.java
java ZipSlipSafeExtractionDemo
```

Stdout run on JDK 17:

```text
safeFiles=2
safeData=DATA
safeNested=NESTED
unsafeArchiveBlocked=true
escapedFileExists=false
```

### 7.1. Why Is the Valid File Count 2?

`safe.zip` holds two file entries: `good/data.txt` and `good/sub/nested.txt`. The program creates the needed parent directories and counts only written files. Contents are verified via `Files.readString`.

### 7.2. Why Was the Bad Archive Rejected?

`bad.zip` has two valid files followed by `../escape.txt`. Upon reaching the dangerous entry, `destination` catches the `..` segment and throws `IllegalArgumentException` before opening output for that entry. Thus `unsafeArchiveBlocked=true` and no file escapes the root.

The two earlier files **may already reside in `bad-stage`**. That is why the archive is not published upon failure; the program deletes the entire workspace in `finally`. A service must purge broken staging or keep it isolated with expiry/audit policies, never exposing partial outputs.

### 7.3. Why Not "Skip" Malicious Entries and Continue?

`ZipInputStream.closeEntry()` can read/consume remaining payload bytes to advance to the next entry. With ZIP bombs, skipping can still consume heavy CPU/I/O. When encountering an invalid entry name from an untrusted archive, **failing fast and closing the stream** is much safer to control.

### 7.4. What Does the Directory-Creation Helper Do?

`makeDirectoriesNoLinks` walks segment by segment from `root` to `parent`, attempting to create a new directory or—if the entry already exists—reading `NOFOLLOW_LINKS` attributes to reject regular files/symlinks. It reduces the chance of following an existing parent symlink.

**Limitation:** if an attacker is able to swap a parent path right after the metadata check, a race still exists. The example assumes the stage is application-owned and untrusted actors **cannot modify the stage**.

### 7.5. Demo Byte Limits

`64 bytes/entry`, `128 bytes/job`, and `20 entries` are small illustrative limits. Real applications define counts/bytes/depth/time limits per business requirements. Do not adopt lesson numbers as production defaults.

### 7.6. Cleanup Can Throw Errors

If I/O or closing streams fails, cleanup can fail too; production code must log full root causes rather than reporting success. Delete only staging owned by the job; never call cleanup on an arbitrary root from a request.

## 8. Writing New Files Without Overwriting: `CREATE_NEW`

An error-prone pattern:

```java
if (!Files.exists(target)) {
    Files.newOutputStream(target);
}
```

This is **not safe enough**: another process can create the file after the check; opening the stream with default options can truncate an existing file. `Files.exists` is also not an absolute verification, and does not lock the directory entry.

A better approach:

```java
try (OutputStream out = Files.newOutputStream(
        target,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE,
        LinkOption.NOFOLLOW_LINKS)) {
    // Write payload within checked limits.
}
```

This is a snippet with `OutputStream`, `Path target`, inside a method handling `IOException` with already-protected parent directories. `CREATE_NEW` checks existence and creates the file atomically at the filesystem level, reducing races on the **final name**. `NOFOLLOW_LINKS` does not by itself forbid symlinks on **parent directories**.

### 8.1. If Opening with `CREATE_NEW` Fails

Never delete `target` in `catch`, because `target` may be a pre-existing file belonging to someone else. In the sample extractor, `created` exists only after `newOutputStream` **succeeds**. Only if writing **the newly created file owned by ourselves** fails does `finally` delete that file. This is a critical distinction between valid cleanup and accidentally deleting existing data.

## 9. Program 3: Preventing Overwrites with `CREATE_NEW` and `NOFOLLOW_LINKS`

Save as `CreateNewNoFollowDemo.java`:

```java
import java.io.IOException;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;

public class CreateNewNoFollowDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("create-new-");
        Path target = root.resolve("report.txt");
        try {
            try (OutputStream out = Files.newOutputStream(target,
                    StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE,
                    LinkOption.NOFOLLOW_LINKS)) {
                out.write("SAFE".getBytes(StandardCharsets.UTF_8));
            }
            System.out.println("created=" + Files.readString(target));
            try (OutputStream ignored = Files.newOutputStream(target,
                    StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE,
                    LinkOption.NOFOLLOW_LINKS)) {
                System.out.println("overwriteBlocked=false");
            } catch (FileAlreadyExistsException expected) {
                System.out.println("overwriteBlocked=true");
            }
            System.out.println("rootIsDirectory=" +
                    Files.isDirectory(root, LinkOption.NOFOLLOW_LINKS));
        } finally {
            Files.deleteIfExists(target);
            Files.deleteIfExists(root);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 CreateNewNoFollowDemo.java
java CreateNewNoFollowDemo
```

Verified stdout:

```text
created=SAFE
overwriteBlocked=true
rootIsDirectory=true
```

The first `CREATE_NEW` open creates `SAFE`. The second open on the same name is rejected with `FileAlreadyExistsException` instead of truncating data. This code does not replace checking root and parent directories.

## 10. Parent Directory Symbolic Links Can Bypass Lexical Containment

Suppose `root/shared` is a symlink pointing to `/other/private`. `root.resolve("shared/data.txt").normalize().startsWith(root)` can evaluate to `true`, yet opening it actually reaches `/other/private/data.txt`.

Separate:
- **Lexical containment**: `Path` by name lies under `root`.
- **Entry inspection**: parent entries are real directories, not symlinks.
- **Filesystem authorization**: where the caller is permitted to write.
- **Race resistance**: whether anyone has permission to swap entries between check and use.

`Path.toRealPath()` helps inspect an existing path after resolving links, yet it also reflects only **the moment of the check** without freezing the filesystem.

## 11. Program 4: Demonstrating Parent Symlinks and Testing Limitations

Save as `SymlinkParentGuardDemo.java`:

```java
import java.io.IOException;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;

public class SymlinkParentGuardDemo {
    public static void main(String[] args) throws IOException {
        Path work = Files.createTempDirectory("symlink-guard-");
        Path out = work.resolve("out");
        Path other = work.resolve("elsewhere");
        Path link = out.resolve("shared");
        try {
            Files.createDirectory(out);
            Files.createDirectory(other);
            try {
                Files.createSymbolicLink(link, other);
            } catch (IOException | UnsupportedOperationException | SecurityException unavailable) {
                System.out.println("symlink=SKIPPED");
                return;
            }
            Path target = out.resolve("shared/data.txt").normalize();
            boolean lexicalInside = target.startsWith(out);
            BasicFileAttributes attr = Files.readAttributes(
                    link, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
            boolean parentSymlink = attr.isSymbolicLink();
            boolean realParentInside =
                    link.toRealPath().startsWith(out.toRealPath());
            System.out.println("symlink=CREATED");
            System.out.println("lexicalInside=" + lexicalInside);
            System.out.println("parentIsSymlink=" + parentSymlink);
            System.out.println("realParentInside=" + realParentInside);
            System.out.println("rejectParent=" + parentSymlink);
        } finally {
            Files.deleteIfExists(link);
            Files.deleteIfExists(other);
            Files.deleteIfExists(out);
            Files.deleteIfExists(work);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 SymlinkParentGuardDemo.java
java SymlinkParentGuardDemo
```

If the provider permits creating symbolic links, expected output is:

```text
symlink=CREATED
lexicalInside=true
parentIsSymlink=true
realParentInside=false
rejectParent=true
```

**Actual result on tested permission-restricted Windows:**

```text
symlink=SKIPPED
```

The test compiled and ran, yet the real symlink branch **was not empirically exercised** on this machine. Never report the `CREATED` branch as PASS; run it in a CI/test environment with symbolic-link creation privileges.

## 12. `SecureDirectoryStream` and TOCTOU

`java.nio.file.SecureDirectoryStream` has existed since Java 7 and remains relevant for race-sensitive applications. It supports I/O operations relative to an **open directory handle**, helping prevent races when directory names are swapped mid-operation.

Capability detection example:

```java
try (DirectoryStream<Path> stream = Files.newDirectoryStream(root)) {
    if (stream instanceof SecureDirectoryStream<?>) {
        // Can design traversal using open directory handles.
    } else {
        // Reject race-resistant mode or use a permission-locked root.
    }
}
```

This is a **snippet** importing `DirectoryStream`, `SecureDirectoryStream`, `Files`, and `Path` inside a method handling `IOException`; it is not a complete extractor.

`SecureDirectoryStream` provides:
- `newDirectoryStream(relativeChild, NOFOLLOW_LINKS)`;
- `newByteChannel(relativeName, options, attrs)`;
- `deleteFile(relativeName)`, `deleteDirectory(relativeName)`;
- `move(relativeName, targetStream, targetName)`;
- `getFileAttributeView(...)`.

When supported by the provider, these operations resolve entries relative to the directory handle, reducing reliance on external path names that could be renamed. Still, **an `instanceof` check alone does not automatically secure an entire extractor**. You must design per-component traversal, open handles with `NOFOLLOW_LINKS`, check permissions, manage handles, and fail if required security capabilities are absent.

If an attacker can modify staging concurrently and `SecureDirectoryStream` is unsupported, never silently downgrade to check-then-write on path strings and claim race freedom. Change the permission/root-isolation model or reject the operation.

## 13. Limiting Size When Streaming a ZIP

A valid entry name can still belong to a ZIP bomb. A small compressed ZIP size does not prove the decompressed data is small.

### 13.1. `ZipEntry.getSize()` Can Be `-1`

Per the Javadoc, `getSize()` returns the uncompressed size, **or `-1` if unknown**. Metadata may only become known after processing the entry; thus you cannot simply read `getSize()` and run an unbounded `Files.copy`.

Rules:
- use a fixed buffer;
- count bytes **actually read from the ZIP input**;
- cap bytes per entry and total bytes;
- cap file count, name length, and depth;
- account for time/CPU, compression ratio, infrastructure, and memory quotas.

### 13.2. When Limits Are Exceeded, Stop—Do Not Just "Skip"

`ZipInputStream.closeEntry()` may consume remaining data to reach the next entry. For untrusted archives, exceeding a limit should terminate extraction, close streams, and purge staging; do not keep reading.

## 14. Program 5: Enforcing a Byte Budget

Save as `ZipStreamBudgetDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.Arrays;
import java.util.zip.*;
import java.io.ByteArrayOutputStream;

public class ZipStreamBudgetDemo {
    static byte[] limitedRead(ZipInputStream in, int maxBytes) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buf = new byte[256];
        int n;
        while ((n = in.read(buf)) != -1) {
            if (out.size() + n > maxBytes) throw new IOException("too large");
            out.write(buf, 0, n);
        }
        return out.toByteArray();
    }

    public static void main(String[] args) throws IOException {
        Path zip = Files.createTempFile("zip-budget-", ".zip");
        try {
            try (ZipOutputStream out = new ZipOutputStream(Files.newOutputStream(zip))) {
                out.putNextEntry(new ZipEntry("huge.txt"));
                byte[] huge = new byte[4096];
                Arrays.fill(huge, (byte)'A');
                out.write(huge);
                out.closeEntry();

                out.putNextEntry(new ZipEntry("small.txt"));
                out.write("OK".getBytes(StandardCharsets.UTF_8));
                out.closeEntry();
            }
            try (ZipInputStream in = new ZipInputStream(Files.newInputStream(zip))) {
                ZipEntry big = in.getNextEntry();
                boolean denied = false;
                try {
                    limitedRead(in, 128);
                } catch (IOException expected) {
                    denied = true;
                }
                System.out.println("largeRejected=" + denied);
                in.closeEntry();
                ZipEntry small = in.getNextEntry();
                System.out.println("smallName=" + small.getName());
                System.out.println("smallContent=" +
                        new String(limitedRead(in, 128), StandardCharsets.UTF_8));
                in.closeEntry();
            }
        } finally {
            Files.deleteIfExists(zip);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 ZipStreamBudgetDemo.java
java ZipStreamBudgetDemo
```

Verified stdout:

```text
largeRejected=true
smallName=small.txt
smallContent=OK
```

**Important note:** this tests a `4096 bytes` fixture created by the program itself. It intentionally calls `closeEntry` after hitting the limit to observe the subsequent entry in a small known ZIP. **Do not continue like this on malicious ZIPs in production**: when a limit is exceeded, abort the stream immediately. For real large files, stream directly to a bounded output rather than buffering in `ByteArrayOutputStream` in RAM as in this small demo.

## 15. Using ZIP `FileSystem` When Needed Without Skipping Containment

In modern JDKs, the `jdk.zipfs` module lets you mount an archive as a ZIP `FileSystem`:

```java
URI uri = URI.create("jar:" + archive.toUri());
try (FileSystem zipFs =
        FileSystems.newFileSystem(uri, Map.of("create", "true"))) {
    Path entry = zipFs.getPath("/docs/report.txt");
}
```

This is a **snippet** inside a method handling `IOException`, using the `jar`-scheme ZIP provider and Java 9+ `Map.of`. `archive` is the host `Path` of the ZIP file, while `entry` is a `Path` **inside ZIPFS**.

When copying an entry to the host:
1. Determine the relative entry name per policy.
2. Construct a host `Path` from the **host output root**.
3. Verify lexical containment and parents.
4. Enforce no-overwrite and quotas.
5. Copy/stream data, verify I/O, and clean up.

Do not trust ZIPFS to sanitize all malicious inputs automatically. Never call `zipEntry.toFile()` to turn a ZIP entry into a host file; a ZIP `Path` is not a standalone file on the host.

## 16. Program 6: ZIPFS `Path` and Host `Path` Belong to Different Filesystems

Save as `ZipFsCopyContainmentDemo.java`:

```java
import java.io.IOException;
import java.net.URI;
import java.nio.file.*;
import java.util.Map;

public class ZipFsCopyContainmentDemo {
    public static void main(String[] args) throws IOException {
        Path work = Files.createTempDirectory("zipfs-contain-");
        Path archive = work.resolve("sample.zip");
        Path out = Files.createDirectory(work.resolve("output"));
        Path extracted = out.resolve("docs/report.txt");
        try {
            try (FileSystem zip = FileSystems.newFileSystem(
                    URI.create("jar:" + archive.toUri()), Map.of("create", "true"))) {
                Path entry = zip.getPath("/docs/report.txt");
                Files.createDirectories(entry.getParent());
                Files.writeString(entry, "FROM ZIP");

                Path relative = zip.getPath("/").relativize(entry);
                String relativeName = relative.toString().replace('\\', '/');
                Path target = out.resolve(relativeName).normalize();
                if (!target.startsWith(out) || target.equals(out)) {
                    throw new SecurityException("outside root");
                }
                Files.createDirectories(target.getParent());
                Files.copy(entry, target);
                System.out.println("entryUsesZip=" + (entry.getFileSystem() == zip));
                System.out.println("targetUsesDefault=" +
                        (target.getFileSystem() == FileSystems.getDefault()));
                System.out.println("insideOutput=" + target.startsWith(out));
                System.out.println("copied=" + Files.readString(target));
            }
        } finally {
            Files.deleteIfExists(extracted);
            Files.deleteIfExists(out.resolve("docs"));
            Files.deleteIfExists(out);
            Files.deleteIfExists(archive);
            Files.deleteIfExists(work);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 ZipFsCopyContainmentDemo.java
java ZipFsCopyContainmentDemo
```

Stdout verified on JDK 17 with `jdk.zipfs`:

```text
entryUsesZip=true
targetUsesDefault=true
insideOutput=true
copied=FROM ZIP
```

**Limitation of this example:** the archive, entry, and root are all created by the demo itself with no malicious input. `Files.createDirectories` and `Files.copy` here **only illustrate transferring between two `FileSystem` namespaces**, not a secure extractor for arbitrary ZIPs. When processing user-submitted ZIPs, apply the strict validator, parent `NOFOLLOW_LINKS`, `CREATE_NEW`, quotas, and staging. Never use this snippet alone as a complete Zip Slip defense.

## 17. Path Collisions and Other Metadata Cases

A ZIP may contain:
- duplicate entry names;
- `Readme.txt` and `readme.txt`, which a case-insensitive host treats as the same file;
- two different Unicode sequences that the host treats as equivalent;
- a file `docs` and an entry `docs/report.txt` creating a conflict;
- Windows device names or special extensions;
- repeated directory entries;
- Unix symbolic-link metadata even though simple ZIP readers expose only names and bytes.

Never infer from `String.equals` that two entries definitely produce two distinct host files. Actual behavior depends on the host provider and filesystem.

### 17.1. Conservative Collision Strategy

- Open output files with `CREATE_NEW`.
- If the name already exists: **fail** or apply an explicit business policy; never overwrite automatically.
- For an existing directory: read `NOFOLLOW` attributes and reject if not a real directory.
- You can maintain a set of seen names to reject duplicates early, yet still keep filesystem-level checks.
- Do not auto-append suffixes if doing so would break archive/manifest structure needed by business logic.

### 17.2. Caution on Symlink Entries Inside a ZIP

Some ZIP tools store metadata marking symbolic links. Not every Java ZIP API interprets it identically by default. If your app does not need symlinks, enforce a policy extracting only verified regular files/directories and **never create symbolic links** from archive contents. For apps that require links, design dedicated target validation, cycle detection, and root containment.

### 17.3. Entry-Name Encoding

`ZipInputStream` defaults to UTF-8 for ZIP names when applicable, and offers a constructor taking a `Charset`. A legacy archive with another encoding can yield unexpected names. Never normalize/accept mis-decoded names; determine the input format/charset and run validation **after decoding properly**, then validate the target on the destination filesystem.

## 18. Common Errors During Extraction

| Situation | Outcome or Exception | Handling |
| --- | --- | --- |
| `../escape.txt` | Validator rejects | Abort archive |
| Absolute or drive name | Validator rejects | Do not resolve directly |
| Disallowed backslash/colon | Validator rejects per portable policy | Never silently "sanitize" |
| Duplicate filename | `FileAlreadyExistsException` | Do not overwrite |
| Parent symlink | `NOFOLLOW` metadata reports `isSymbolicLink` | Abort, check root permissions |
| Parent is not a directory | `NotDirectoryException`/`IOException` | Abort |
| Corrupt ZIP | `ZipException`/`IOException` | Do not publish partial output |
| Entry/byte limit exceeded | App-thrown exception | Stop stream, clean up |
| Insufficient permissions | `AccessDeniedException`/`IOException` | Report permission error; do not treat as missing |
| Provider lacks option support | `UnsupportedOperationException` | Never silently downgrade protection |
| ZIPFS absent in runtime | `ProviderNotFoundException` | Check modules |
| ZIPFS already closed | `ClosedFileSystemException` | Keep resource open in scope |
| Invalid host `Path` | `InvalidPathException` | Reject name |
| Root swapped mid-write | Race/TOCTOU | Requires protected root or directory handles |

### 18.1. Do Not Rely Solely on `Files.exists`

`Files.exists` can return `false` because no file exists **or because state cannot be determined**, and its result can immediately become stale. Checking `exists` before `newOutputStream` does not replace `CREATE_NEW`. For untrusted input, treat errors and uncertainty as reasons not to publish staging.

### 18.2. Cleanup Must Preserve the Original Error

If writing an entry fails and deleting the temp file also fails, the service must log both the root cause and the cleanup error. Never turn a partial failure into success. If a file already existed before `CREATE_NEW` was called, **never delete it just because opening failed**.

## 19. Code Review Checklist

1. Are entry names treated as untrusted data?
2. Is the root created per job with protected permissions?
3. Are all entry names validated before opening outputs?
4. Are absolute/drive/UNC names, `..`, and separator ambiguities forbidden?
5. Are rules enforced for `.`, empty segments, trailing slashes, and directory entries?
6. Are Windows reserved names and colon-containing names forbidden?
7. Is `Path.startsWith(Path)` used instead of string prefix checks?
8. Do you check that the target is not equal to `root` itself?
9. Is the output `Path` constructed in the **host filesystem**?
10. Are root and parent attributes read with `NOFOLLOW`?
11. Are symlink parents rejected?
12. Does an attacker have permission to modify staging/root concurrently?
13. If race resistance is needed, does the provider support `SecureDirectoryStream`?
14. Is `CREATE_NEW` used to block overwrites?
15. When `CREATE_NEW` fails, do you avoid deleting unowned pre-existing files?
16. When writing a new file fails midway, is only that partial file deleted?
17. Are entry count, bytes/file, bytes/job, and depth capped?
18. Does the stream abort when quotas are exceeded on untrusted ZIPs?
19. Are memory/CPU/time controlled?
20. Are duplicate, case-insensitive, and Unicode collisions checked?
21. Are special entries rejected or handled per policy?
22. Are `ZipException` and I/O handled at every step?
23. Is staging purged if an entry near the end of the ZIP is rejected?
24. Are results published only after all entries and business checks pass?
25. Has the code been tested across Windows/Linux and real providers?
26. Are symlink test branches marked `SKIPPED` when privileges are lacking?
27. Are current APIs used without relying on legacy `File`/`Path` tricks?
28. Do client-facing error messages avoid leaking sensitive full paths?

## 20. Review Questions and Answers

**Q1.** When does Zip Slip occur? — When an extractor lets an entry name direct output outside the permitted target region.

**Q2.** Why is `String.startsWith(root)` insufficient? — It compares character prefixes rather than directory boundaries; `extract-other` shares a prefix with `extract`.

**Q3.** Does `Path.normalize()` verify symlinks? — No; it handles names only lexically.

**Q4.** Why must absolute paths be blocked before `resolve`? — `resolve` can return an absolute argument verbatim, bypassing the base.

**Q5.** Why forbid `..` even if the target after `normalize` remains under `root`? — To reduce ambiguity/risk and maintain a simpler, auditable strict policy.

**Q6.** Why forbid `\` in entry names? — It has separator semantics on Windows and filename-character semantics on Unix.

**Q7.** How does `.hidden.txt` differ from `.`? — A dotfile is a normal name; `.` represents the current directory.

**Q8.** What risk does `CREATE_NEW` address? — Prevents creating/overwriting an already-existing file via a create-only operation.

**Q9.** Does `NOFOLLOW_LINKS` on the final file block every parent symlink? — No.

**Q10.** Does `Files.createDirectories(parent)` prove `parent` is not a symlink? — No; non-following metadata checks and proper permissions are needed.

**Q11.** Does `toRealPath()` eliminate TOCTOU? — No, because paths can change after the check.

**Q12.** Is `SecureDirectoryStream` available on every provider? — No.

**Q13.** Why is staging needed? — To isolate partial extraction and publish only after success.

**Q14.** What should you do when the byte limit is exceeded? — Abort the ZIP input and purge staging rather than continuing past the large entry.

**Q15.** What can `ZipEntry.getSize()` return when size is unknown? — `-1`.

**Q16.** Is a ZIPFS `Path` a host `Path`? — No, it lives in the ZIP `FileSystem` namespace.

**Q17.** Should two identical entries in a ZIP overwrite each other automatically? — No, an explicit collision policy is required.

**Q18.** If compiling passes and the symbolic-link test prints `SKIPPED`, does that prove the real symlink branch? — No.

**Q19.** What happens if an archive has one malicious entry after 50 valid entries? — Reject the archive and do not publish the incomplete staging.

**Q20.** Why cap total bytes in addition to per-entry bytes? — Many small entries together can still consume huge resources.

## 21. Practice Exercises

### Exercise A — Malicious Path Table

Add `../../outside`, `C:/temp/x`, `//server/share`, `a/../b`, and `AUX.txt` to `ZipEntryPathPolicyDemo`; predict and verify the results.

### Exercise B — Sibling Prefix Check

Suppose `root` is `/tmp/extract` and `candidate` is `/tmp/extract-backup/item`. Compare `String.startsWith` with `Path.startsWith(Path)`.

### Exercise C — Two Entries with Colliding Targets

Create a ZIP containing two entries with the same name using an appropriate tool and run an extractor with `CREATE_NEW`. Verify the existing file is not overwritten.

### Exercise D — Parent Symlink

Run `SymlinkParentGuardDemo` in an environment permitting symlink creation; compare `lexicalInside` and `realParentInside`. If `SKIPPED`, note explicitly that the real branch was not tested.

### Exercise E — Exceeding Data Budget

Increase the fixture in `ZipStreamBudgetDemo`, test the byte limit, and explain why production code must abort rather than continuing `closeEntry`.

### Exercise F — Archive with a Malicious Entry at the End

Run `ZipSlipSafeExtractionDemo`. Replace `../escape.txt` with `good/../../outside.txt`, ensuring the archive is rejected and `bad-stage` is never published.

### Exercise G — ZIPFS to Host

Run `ZipFsCopyContainmentDemo` and print the schemes of both `Path`s. Explain why the output path must be built from the host root after validation.

### Exercise H — Concurrency Model

Suppose an attacker can swap a parent directory after the extractor checks it. Write a threat model and propose ACL/ownership or `SecureDirectoryStream` rather than relying on `normalize` alone.

### Exercise I — Case-Insensitive Collisions

On an appropriate filesystem, test entries `readme.txt` and `README.txt`. Use `CREATE_NEW` and log the result without overwriting.

### Exercise J — Stateful Result Design

Create an `enum ExtractionStatus` with `COMPLETE`, `INVALID_PATH`, `IO_FAILED`, `LIMIT_EXCEEDED`, `COLLISION`. Emit download links or publish only when `COMPLETE`.

## 22. Official Java Documentation

- [Java SE 17 — Path](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html): `resolve`, `normalize`, `startsWith`, `toRealPath`.
- [Java SE 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): `newOutputStream`, `readAttributes`, `createDirectory`, `createTempDirectory`, `copy`, `walk`.
- [Java SE 17 — StandardOpenOption](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/StandardOpenOption.html): `CREATE_NEW` and `WRITE`.
- [Java SE 17 — LinkOption](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/LinkOption.html): `NOFOLLOW_LINKS`.
- [Java SE 17 — SecureDirectoryStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/SecureDirectoryStream.html): operations relative to an open directory, reducing races when supported by the provider.
- [Java SE 17 — BasicFileAttributes](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/BasicFileAttributes.html): `isDirectory` and `isSymbolicLink`.
- [Java SE 17 — ZipEntry](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/zip/ZipEntry.html): entry name, directory metadata, possibly unknown size.
- [Java SE 17 — ZipInputStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/zip/ZipInputStream.html): `getNextEntry`, `read`, `closeEntry`.
- [Java SE 17 — ZipFile](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/zip/ZipFile.html): reading ZIP entries from an archive file.
- [JDK 17 — jdk.zipfs](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.zipfs/module-summary.html): ZIP `FileSystem` provider.

**Conclusion:** Never trust `ZipEntry.getName()` directly. Enforce a clear relative-name policy rejecting absolute/`..`/non-portable names, construct target `Path`s within the destination area and verify with `Path.startsWith`, guard parent directories/symlinks and root ownership, use `CREATE_NEW` to prevent overwrites, enforce streaming limits, and isolate work in staging. When an adversary can modify directories concurrently, lexical checks are insufficient; use filesystem permissions/handle-based operations or reject when capabilities are unavailable. Publish results only after the archive is extracted completely and verified successfully.
