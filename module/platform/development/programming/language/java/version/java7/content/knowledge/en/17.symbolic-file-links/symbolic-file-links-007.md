# Testing Permissions and OS Support When Working with File Links

**Topic:** Java 7 — File Links  
**Lesson:** Testing permissions and OS support  
**Platform:** Java 17+ and NIO.2 (`java.nio.file`). The APIs `Files.createSymbolicLink`, `Files.createLink`, `Files.readSymbolicLink`, `Files.isSymbolicLink`, `Files.isSameFile`, `FileStore`, and `LinkOption.NOFOLLOW_LINKS` remain applicable in modern Java.

## 1. Problem: Having a Java API Does Not Mean the OS Permits the Operation

An application can be written with valid Java syntax and compile cleanly yet still fail when creating a symbolic link or hard link. The cause can stem from the **filesystem**, **file provider**, **account privileges**, **OS policy**, **container/mount**, **in-use file** status, or the input data itself.

At least three questions must be separated:

1. **Is the feature supported by the provider/filesystem?** For example, a filesystem inside a ZIP provider may not support symbolic links, even though `Path` and `Files` exist.
2. **Is the current process permitted to perform the operation?** On some Windows configurations, creating symbolic links may be denied due to privileges/policy; that does not prove no Windows machine supports symlinks.
3. **Does the specific operation succeed right now?** Even when permissions and features match, the source may have disappeared, the destination entry name may already exist, paths may reside on different file stores, or an I/O error may occur.

**Testing principle:** create a temporary environment **on the target filesystem itself**, run the real operation, observe the **exception class/cause**, verify the created state, and clean up with proper ownership. Never infer support solely from OS name, and never alter system-wide permissions just to force a test green.

### 1.1. Map of Questions and APIs

| What to verify | Useful API | What NOT to infer |
| --- | --- | --- |
| Can a symbolic link be created in this directory? | `Files.createSymbolicLink(link,target)` in an isolated test | Cannot conclude solely from `os.name` |
| Can a hard link be created to this file? | `Files.createLink(alias,existing)` | Not identical to symlink creation permissions |
| Is the entry a symlink? | `Files.isSymbolicLink(path)`; `readAttributes(..., NOFOLLOW_LINKS)` | Does not prove the final target exists |
| What is the stored target? | `Files.readSymbolicLink(link)` | Does not return real path or prove target is safe |
| Do two paths point to the same file? | `Files.isSameFile(a,b)` | Does not always perform I/O if both `Path`s are already equal |
| Does the file appear readable/writable/executable? | `Files.isReadable`, `isWritable`, `isExecutable` | Does not guarantee the subsequent operation succeeds |
| Does the provider support POSIX/ACL metadata? | `Files.getFileAttributeView`, `FileStore.supportsFileAttributeView` | Does not prove symlink/hard-link creation works |
| Can the real file be read/written right now? | `Files.newInputStream`, `readString`, `writeString` | Does not lock permission state forever |
| Has the link's target broken? | `Files.exists(link)` and `exists(link,NOFOLLOW_LINKS)` | `false` is not always proof "entry does not exist" |

A good test program reports **PASS**, **SKIPPED / NOT AVAILABLE IN THIS ENVIRONMENT**, or **FAIL** according to an explicit contract. Do not turn every `IOException` into "unsupported."

## 2. Distinguish Symbolic Links and Hard Links Before Testing

A **symbolic link** stores a target pathname; the target can be relative or absolute and may not exist at creation time. When opened through the link, the filesystem interprets the target per provider rules.

```java
Path link = dir.resolve("alias.txt");
Path targetStored = Path.of("real.txt");
Files.createSymbolicLink(link, targetStored);
```

This is a **snippet**, requiring `Path`/`Files` imports and `IOException` handling. Relative target `real.txt` is interpreted from **the link's parent**, not from the JVM working directory.

A **hard link** is another directory entry referencing the **same file** on a supporting filesystem; it does not store a target string like a symlink.

```java
Path existing = dir.resolve("real.txt");
Path alias = dir.resolve("hard-alias.txt");
Files.createLink(alias, existing);
```

This is also a snippet. `existing` must be a suitable existing file; file store/provider restrictions apply. Hard links generally require the same filesystem, and creating hard links to directories is typically restricted or unsupported.

**Do not mix the two test groups**: a runtime may support hard links while disallowing the current account from creating symbolic links, or vice versa depending on provider/policy. If the symlink test is denied, that does not determine the hard-link test result.

### 2.1. Comparison Table When Writing Integration Tests

| Situation | Symlink | Hard link |
| --- | --- | --- |
| Target name at creation | Can be relative/absolute pathname | `Path existing` of a real file |
| Can target be absent yet? | Possible on supporting providers | Not the hard-link model |
| Two aliases point to same file object? | When target resolves and still exists | Yes, while referencing the same file |
| Target deleted from original directory | Link can become dangling | Other alias can still access data |
| Changing alias's parent | Can change relative symlink meaning | Does not alter target by relative pathname |
| Creation permissions | May have special OS requirements/rules | Subject to quota/ACL/volume/same-file-store policy |
| `Files.readSymbolicLink` | Used to read target string | Not used for hard links |
| `Files.isSameFile` | When link still leads to an existing file | Can verify same file |
| Deleting alias | Deletes link entry; does not delete target file | Deletes a directory entry; data can remain via other entry |

Do not use `Files.copy` as an equivalent substitute for `Files.createLink`: copying data creates **two separate files**, without shared-file-object semantics.

## 3. Designing a Test Matrix by OS and Provider

An outcome matrix should have at least:

- **PASS:** link creation succeeded, and assertions on link behavior all passed.
- **SKIPPED_CREATE_UNAVAILABLE:** attempted link creation in a self-contained test yet failed due to recorded environment limits; assertions requiring a real link **must not run**.
- **FAIL:** link creation succeeded yet data/identity was wrong, or an error occurred during verification, cleanup, or outside permitted skip branches.
- **CONFLICT:** destination pathname already existed — a setup error or concurrency issue, **not** proof that "the filesystem does not support links."
- **ENVIRONMENT_ERROR:** insufficient permissions, unavailable mount, invalid path, or temporary-file setup failure; classify specifically by logs/cause.

In this self-runnable lesson, examples use `symlink=UNAVAILABLE_CREATE` or `hardlink=UNAVAILABLE_CREATE` merely to report **the success path was not tested in the current runtime**. Do not assume the sole cause is missing feature support; an `IOException` can be another environment error. In production CI, distinguish exceptions and enforce stricter policy constraints.

### 3.1. Minimal CI Matrix

| System to support | Test | Reasonable expectation |
| --- | --- | --- |
| Linux/POSIX on link-supporting filesystem | Create/read/delete symlink + relative target | PASS; failure is a signal to investigate |
| Windows configured to allow symlinks | Create/read/delete symlink | PASS; test file/directory target types |
| Windows lacking symlink privileges/policy | Create symlink | If feature optional: SKIP with reason; if mandatory: FAIL setup |
| Filesystem supporting hard links | `Files.createLink`, `Files.isSameFile` | PASS; do not rely on symlink test |
| Provider not supporting links | Create symlink/hard link | Optional test skips, mandatory feature fails |
| Special volume/cloud/network mount | Test actual operations on that mount | Do not infer from system-drive test results |
| Untrusted data area | Symlink traversal and path boundary | Add security, TOCTOU, and root policy tests |

**A skipped test is not proof the feature was verified.** CI dashboards must show skipped test counts and reasons; if symlinks are a mandatory feature yet the entire pipeline runs only skip branches, never publish "symlinks fully tested."

## 4. Where Should Temporary Directories Be Created?

`Files.createTempDirectory("link-test-")` creates an independent directory in the default filesystem's temp area. Suitable for lessons and basic unit/integration tests because it avoids touching real application directories.

However, **support can differ across volumes and mounts**. If a product must operate inside an application-managed directory, create the temp directory **under an approved parent** on that exact filesystem, after verifying the root is trusted.

```java
Path root = Path.of("approved", "workspace");
Path sandbox = Files.createTempDirectory(root, "link-test-");
```

This is a snippet; `root` must exist and directory creation permissions must be valid. It does not automatically create `approved/workspace`. Test data must be cleaned up only inside the private sandbox, avoiding races/side effects if `root` is modified by others.

### 4.1. During Cleanup, Delete Only What the Test Created

For symbolic links: `Files.deleteIfExists(link)` deletes the **link entry**, not the target file through the link. For hard links, deleting an alias also deletes only that directory entry; if the original entry remains, data stays accessible.

**Recommended cleanup order:**

1. Close streams/file handles opened by the test.
2. Delete symlink/hard-link aliases in the test.
3. Delete test source/target files owned by the test.
4. Delete subdirectories and then the sandbox directory.
5. Do not run recursive delete operations on a client-supplied `Path` or untrusted symlink traversal.

Never let a `catch` block around link-creation testing **swallow cleanup errors** and report PASS. In the examples, only catch around `Files.createSymbolicLink` or `Files.createLink` when deciding to skip; any error occurring **after link creation** is still treated as a test failure.

## 5. Checking Attribute Views and File Stores: Limits of Feature Detection

`FileStore` lets you query whether a file store supports an **attribute view** such as basic, POSIX, or ACL. `Files.getFileAttributeView` retrieves a view bound to a `Path`.

Example:

```java
FileStore store = Files.getFileStore(path);
boolean posixView = store.supportsFileAttributeView("posix");
boolean aclView = store.supportsFileAttributeView("acl");

PosixFileAttributeView posix =
        Files.getFileAttributeView(
            path, PosixFileAttributeView.class);
```

This is a snippet assuming imports and an existing `path`. It determines **metadata management capabilities**, not link-creation capability.

**Major mistake:** `posixView == true` does not imply `Files.createSymbolicLink` is guaranteed to succeed; `aclView == true` does not imply hard links are supported. Even on the same filesystem, entry creation permission depends on the directory, current identity, and OS policy.

Common views:

| View | Scope |
| --- | --- |
| `BasicFileAttributeView` | File type, size, timestamps, and basic attributes; available per NIO.2 contract |
| `PosixFileAttributeView` | Owner/group and nine POSIX permission bits |
| `AclFileAttributeView` | Entries in an access control list, useful on ACL providers |
| `DosFileAttributeView` | DOS attributes such as readonly/hidden, provider-dependent |
| `FileOwnerAttributeView` | Owner per provider mechanism |

Do not map a Windows ACL into a flat `rwxrwxrwx` string and use it to decide actual permissions: the ACL model has named principals, inheritance, and access rules far richer than nine bits.

### 5.1. Runnable Example: Probing Views Without Guessing Symlink Support

Create `LinkEnvironmentProbeDemo.java`:

```java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.AclFileAttributeView;
import java.nio.file.attribute.BasicFileAttributeView;
import java.nio.file.attribute.PosixFileAttributeView;

public class LinkEnvironmentProbeDemo {
    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("link-env-");
        Path file = dir.resolve("data.txt");

        try {
            Files.writeString(file, "data");

            FileStore store = Files.getFileStore(file);
            BasicFileAttributeView basic =
                    Files.getFileAttributeView(
                        file, BasicFileAttributeView.class);
            PosixFileAttributeView posix =
                    Files.getFileAttributeView(
                        file, PosixFileAttributeView.class);
            AclFileAttributeView acl =
                    Files.getFileAttributeView(
                        file, AclFileAttributeView.class);

            // Probe metadata capabilities only; do not guess link creation ability.
            boolean probeComplete = store != null
                    && basic != null
                    && (posix == null
                        || posix.name().equals("posix"))
                    && (acl == null
                        || acl.name().equals("acl"));

            System.out.println(
                    "attribute-probe-complete=" + probeComplete);
            System.out.println(
                    "temporary-file-exists="
                    + Files.isRegularFile(file));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all LinkEnvironmentProbeDemo.java
java LinkEnvironmentProbeDemo
```

```text
attribute-probe-complete=true
temporary-file-exists=true
```

The program runs even when `posix` or `acl` is absent on the current provider: the output **does not print a hardcoded OS-dependent support value**. Having `BasicFileAttributeView` available does not mean the filesystem supports symbolic links, yet confirms standard metadata querying.

In production, you can log `store.type()`, `store.name()`, and `store.supportsFileAttributeView(...)` during troubleshooting, treating them as **diagnostic supporting information**, not the sole basis to authorize operations.

## 6. Integration Test: Attempting Real Symbolic Link Creation

`Files.createSymbolicLink(link, storedTarget)` is the direct test. A test that only checks `Files.isSymbolicLink` on an uncreated pathname **does not verify that the current process can create links**.

Create source and link inside a fresh sandbox, using a **relative stored target** to avoid depending on absolute temp paths. After creation succeeds, verify:

1. `Files.isSymbolicLink(link)` returns `true`.
2. `Files.readSymbolicLink(link)` returns the stored target.
3. `Files.isSameFile(link,source)` is `true` while the target exists.
4. `Files.readString(link)` reads the real file's content.
5. Deleting the link does not make the source disappear.

### 6.1. Runnable Example: Create, Verify, and Clean Up a Symlink

Create `SymbolicLinkCapabilityDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class SymbolicLinkCapabilityDemo {
    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("symlink-test-");
        Path source = dir.resolve("real.txt");
        Path link = dir.resolve("shortcut.txt");

        try {
            Files.writeString(
                    source, "ONE", StandardCharsets.UTF_8);

            try {
                Files.createSymbolicLink(
                        link, Path.of("real.txt"));
            } catch (IOException
                    | UnsupportedOperationException
                    | SecurityException ex) {
                // Only the link creation branch is optional in the example.
                System.out.println(
                        "symlink=UNAVAILABLE_CREATE");
                return;
            }

            System.out.println("symlink=SUPPORTED");
            System.out.println(
                    "stored="
                    + Files.readSymbolicLink(link));
            System.out.println(
                    "is-link="
                    + Files.isSymbolicLink(link));
            System.out.println(
                    "same-file="
                    + Files.isSameFile(link, source));
            System.out.println(
                    "read-through="
                    + Files.readString(
                        link, StandardCharsets.UTF_8));
        } finally {
            Files.deleteIfExists(link);
            Files.deleteIfExists(source);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all SymbolicLinkCapabilityDemo.java
java SymbolicLinkCapabilityDemo
```

**stdout if symlink creation succeeds:**

```text
symlink=SUPPORTED
stored=real.txt
is-link=true
same-file=true
read-through=ONE
```

**stdout when link creation is denied/unavailable:**

```text
symlink=UNAVAILABLE_CREATE
```

**Important:** `UNAVAILABLE_CREATE` does not mean Java determined the exact cause is "provider unsupported." The exception could indicate permissions/policy, filename conflict, or another I/O error. The example includes a skip branch only so learners can run it on machines without symlink privileges; CI testing a **mandatory** feature must classify exceptions per Section 11 and FAIL rather than skip.

These test commands **do not require** enabling Windows Administrator mode, running `mklink`, or modifying system-wide ACLs. To test the success branch, run on a filesystem/environment where your organization permits symlink creation.

## 7. Integration Test: Hard Links Are a Separate Feature

`Files.createLink(alias,existing)` creates a hard link to an existing file when provider/FS/permissions permit. Never assume the result of `createSymbolicLink` determines the result of `createLink`.

A good hard-link test verifies **identity** via `Files.isSameFile` rather than merely comparing byte contents. Two independently copied files also have identical content yet are **not** hard links.

After creating a hard link, writing content through one alias and reading through the other demonstrates that both entries share the same file data in the test case. Deleting one alias does not delete the file if the other entry remains.

### 7.1. Runnable Example: Identity and Shared Content

Create `HardLinkCapabilityDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class HardLinkCapabilityDemo {
    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("hardlink-test-");
        Path existing = dir.resolve("real.txt");
        Path alias = dir.resolve("hard-alias.txt");

        try {
            Files.writeString(
                    existing, "A", StandardCharsets.UTF_8);

            try {
                Files.createLink(alias, existing);
            } catch (IOException
                    | UnsupportedOperationException
                    | SecurityException ex) {
                System.out.println(
                        "hardlink=UNAVAILABLE_CREATE");
                return;
            }

            System.out.println("hardlink=SUPPORTED");
            System.out.println(
                    "same-file="
                    + Files.isSameFile(existing, alias));

            Files.writeString(
                    alias, "B", StandardCharsets.UTF_8);
            System.out.println(
                    "shared-content="
                    + Files.readString(
                        existing, StandardCharsets.UTF_8)
                        .equals("B"));

            Files.delete(alias);
            System.out.println(
                    "source-survived="
                    + Files.readString(
                        existing, StandardCharsets.UTF_8)
                        .equals("B"));
        } finally {
            Files.deleteIfExists(alias);
            Files.deleteIfExists(existing);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all HardLinkCapabilityDemo.java
java HardLinkCapabilityDemo
```

**stdout when hard link creation succeeds:**

```text
hardlink=SUPPORTED
same-file=true
shared-content=true
source-survived=true
```

**stdout when creation fails in this environment:**

```text
hardlink=UNAVAILABLE_CREATE
```

**Difference from `Files.copy`:** if you only call `Files.copy(existing,alias)` and then write to `alias`, `existing` does not automatically update alongside it. Using `Files.isSameFile` is a clearer way to verify identity.

Note that `Files.isSameFile(a,a)` can return `true` immediately when two `Path`s are equal **without accessing the filesystem**. Therefore use **two genuinely different pathnames** in tests to avoid a vacuous verification.

### 7.2. Things to Watch When Testing Hard Links

- Hard links usually cannot span two file stores; test on a real volume.
- Some providers forbid hard links to directories or special file types.
- The file must exist before creating a hard-link alias.
- Source/alias may share metadata per filesystem semantics, yet do not hardcode identical timestamp/`fileKey` behavior across every provider.
- Deleting one alias does not mean every other alias is deleted.
- On synced/backup storage, copy-on-write rules or provider-specific behavior may exist; verify on the real deployment environment.
- An exception when creating a hard link is not enough to identify whether it was missing permissions, different file stores, or lack of support; preserve diagnostics.

## 8. Dangling Symlinks: Checking "Link Exists" Differs from "Target Exists"

A symbolic link can store a pathname to a target **that does not yet exist** (if allowed by the provider). This is called a *dangling* or *broken symbolic link*.

Different observations:

- `Files.exists(link)` **follows the link** by default; if the target does not exist, it usually returns `false`.
- `Files.exists(link, LinkOption.NOFOLLOW_LINKS)` inspects the **link entry** and can return `true`.
- `Files.isSymbolicLink(link)` determines whether the entry is a link.
- `Files.readSymbolicLink(link)` still reads the stored target pathname without requiring the target to exist.
- `Files.readString(link)` when the target is missing typically throws `NoSuchFileException` or a suitable `IOException`.

**Do not use `if (!Files.exists(link)) { Files.createSymbolicLink(...); }` as proof the name is free.** A dangling symlink can still occupy the entry, and state can change between check and create (TOCTOU).

### 8.1. Runnable Example: Testing the Entry with `NOFOLLOW_LINKS`

Create `DanglingLinkAccessDemo.java`:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

public class DanglingLinkAccessDemo {
    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("dangling-test-");
        Path link = dir.resolve("alias.txt");

        try {
            try {
                Files.createSymbolicLink(
                        link, Path.of("missing.txt"));
            } catch (IOException
                    | UnsupportedOperationException
                    | SecurityException ex) {
                System.out.println(
                        "dangling=UNAVAILABLE_CREATE");
                return;
            }

            System.out.println("dangling=SUPPORTED");
            System.out.println(
                    "is-link=" + Files.isSymbolicLink(link));
            System.out.println(
                    "link-entry-exists="
                    + Files.exists(
                        link, LinkOption.NOFOLLOW_LINKS));
            System.out.println(
                    "target-exists=" + Files.exists(link));
            System.out.println(
                    "stored=" + Files.readSymbolicLink(link));
        } finally {
            Files.deleteIfExists(link);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all DanglingLinkAccessDemo.java
java DanglingLinkAccessDemo
```

**stdout if a dangling symlink can be created:**

```text
dangling=SUPPORTED
is-link=true
link-entry-exists=true
target-exists=false
stored=missing.txt
```

**stdout when link creation fails:**

```text
dangling=UNAVAILABLE_CREATE
```

The example has a fresh temp directory and **does not create `missing.txt`**, so on a symlink-supporting provider the target does not exist in setup. Cases where I/O cannot determine status can make `Files.exists` return `false` for other reasons; for inventories needing clear state distinction, use `Files.readAttributes` with `NOFOLLOW_LINKS` and handle `IOException` instead of relying only on booleans.

## 9. File Access Checks: Observation Differs from Enforcement

Java offers convenience methods:

```java
boolean canRead = Files.isReadable(path);
boolean canWrite = Files.isWritable(path);
boolean canExecute = Files.isExecutable(path);
```

**Meaning:** they check accessibility per permissions observed by the JVM/provider at call time. A `false` value can mean lack of permission, non-existent file, or inability to determine.

They are **not an atomic security gate**. After `isWritable(path)` returns `true`:

- The file can be deleted or swapped for a symlink.
- ACL/mode permissions can be changed by another actor.
- The mount can turn read-only, quota can run out, or the disk can fill up.
- The path can point to a different object right before writing.

**For critical operations, perform the intended I/O itself and handle `IOException`**. Pre-checks are sometimes useful for UX/diagnostics, never replacing authorization, filesystem permissions, and error handling.

### 9.1. Execute Permission Means Something Different for Directories

On Unix-like systems, `Files.isExecutable(directory)` relates to **traversing/searching the directory**; for regular files it relates to OS execution permission. Yet neither proves a program can run successfully (format, interpreter, and mount policies also matter).

Do not use `Files.isExecutable(file)` to conclude a file is safe or authorized to execute in an application. Subprocess execution should follow its own allowlist, least privilege, and input policy.

### 9.2. Runnable Example: Observing Pre-Checks, Verifying with Real I/O

Create `FileAccessProbeDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;

public class FileAccessProbeDemo {
    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("access-probe-");
        Path file = dir.resolve("payload.txt");

        try {
            Files.writeString(
                    file, "ONE", StandardCharsets.UTF_8);

            Map<String, Boolean> observations = Map.of(
                    "read", Files.isReadable(file),
                    "write", Files.isWritable(file),
                    "execute", Files.isExecutable(file));

            System.out.println(
                    "access-checks=" + observations.size());

            String read = Files.readString(
                    file, StandardCharsets.UTF_8);
            Files.writeString(
                    file, read + "-TWO",
                    StandardCharsets.UTF_8);

            System.out.println(
                    "actual-io-ok="
                    + Files.readString(
                        file, StandardCharsets.UTF_8)
                        .equals("ONE-TWO"));
            System.out.println(
                    "source-is-file="
                    + Files.isRegularFile(file));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all FileAccessProbeDemo.java
java FileAccessProbeDemo
```

```text
access-checks=3
actual-io-ok=true
source-is-file=true
```

The output does not print `Files.isReadable`/`isWritable`/`isExecutable` as fixed `true`/`false` values because they depend on the provider and permissions. However, the program **collects all three observations** and then performs actual read/write I/O inside the directory it created.

If you run in a filesystem mounted read-only or where the temp directory is not writable, the program may fail **before** reaching the log section. That is an environment error to report, not proof every Java runtime fails I/O.

## 10. Testing `NOFOLLOW_LINKS`: Distinguishing the Link Entry from the Target

When checking the entry type of a path:

- `Files.isSymbolicLink(link)` asks whether the link entry is a symlink.
- `Files.readAttributes(link, BasicFileAttributes.class)` **follows the symlink** by default, thus usually returning target attributes.
- `Files.readAttributes(link, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS)` requests attributes of **the link entry itself**.
- `Files.isRegularFile(link)` follows the link by default.
- `Files.isRegularFile(link, NOFOLLOW_LINKS)` will not treat a symlink entry as a regular target file.

**Do not use `NOFOLLOW_LINKS` as a comprehensive sandbox mechanism**: depending on the API, this option mainly controls the final entry, without proving **parent directories** contain no symlinks or junctions; and another actor can swap the path between check and operation.

### 10.1. Runnable Example: Observed File Type Differs When Following

Create `NoFollowLinkBehaviorDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

public class NoFollowLinkBehaviorDemo {
    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("nofollow-test-");
        Path source = dir.resolve("real.txt");
        Path link = dir.resolve("link.txt");

        try {
            Files.writeString(
                    source, "x", StandardCharsets.UTF_8);

            try {
                Files.createSymbolicLink(
                        link, Path.of("real.txt"));
            } catch (IOException
                    | UnsupportedOperationException
                    | SecurityException ex) {
                System.out.println(
                        "nofollow=UNAVAILABLE_CREATE");
                return;
            }

            BasicFileAttributes linkAttrs =
                    Files.readAttributes(
                        link, BasicFileAttributes.class,
                        LinkOption.NOFOLLOW_LINKS);
            BasicFileAttributes targetAttrs =
                    Files.readAttributes(
                        link, BasicFileAttributes.class);

            System.out.println("nofollow=SUPPORTED");
            System.out.println(
                    "link-attributes-is-link="
                    + linkAttrs.isSymbolicLink());
            System.out.println(
                    "target-attributes-regular="
                    + targetAttrs.isRegularFile());
            System.out.println(
                    "nofollow-regular="
                    + Files.isRegularFile(
                        link, LinkOption.NOFOLLOW_LINKS));
        } finally {
            Files.deleteIfExists(link);
            Files.deleteIfExists(source);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all NoFollowLinkBehaviorDemo.java
java NoFollowLinkBehaviorDemo
```

**stdout if symbolic links work:**

```text
nofollow=SUPPORTED
link-attributes-is-link=true
target-attributes-regular=true
nofollow-regular=false
```

**stdout if symlink creation is unavailable:**

```text
nofollow=UNAVAILABLE_CREATE
```

The test does not attempt to read private metadata or change permissions of any real file. It only observes paths inside the sandbox. If reading attributes fails after creating the link, the program throws `IOException` so the test **FAILS**; never mark SKIP when verification fails.

## 11. Classifying Failures Instead of Lumping Everything as Unsupported

Several important exceptions at the link-creation boundary:

| Exception | Meaning to investigate |
| --- | --- |
| `UnsupportedOperationException` | Implementation/provider does not support the operation (per contract) |
| `FileAlreadyExistsException` | Entry name `link` already exists; usually a setup error or concurrent writer |
| `AccessDeniedException` | OS/provider denied access permission; does not by itself prove missing feature |
| `SecurityException` | A security policy/permission-check layer rejected the operation |
| `FileSystemException` | Filesystem error with provider/OS reason; inspect `getReason()` |
| `NoSuchFileException` | A required path is missing; for hard links, target file may not exist |
| Other `IOException` | Could be quota, readonly, lock, mount, I/O; do not lump into unsupported |

`FileSystemException` can contain `getFile()`, `getOtherFile()`, and `getReason()`. This information is useful for diagnostics yet may hold sensitive paths; restrict logging per policy.

**Do not classify purely from free-form message strings** like `"privilege not held"` as a portable rule: messages can change by OS locale, provider, JVM, and system configuration.

### 11.1. Runnable Example: Simulated Exception Classification

Create `LinkFailureClassificationDemo.java`:

```java
import java.io.IOException;
import java.nio.file.AccessDeniedException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.FileSystemException;
import java.nio.file.NoSuchFileException;

public class LinkFailureClassificationDemo {
    static String category(Throwable error) {
        if (error instanceof UnsupportedOperationException) {
            return "NOT_SUPPORTED";
        }
        if (error instanceof FileAlreadyExistsException) {
            return "NAME_CONFLICT";
        }
        if (error instanceof AccessDeniedException
                || error instanceof SecurityException) {
            return "ACCESS_DENIED";
        }
        if (error instanceof NoSuchFileException) {
            return "PATH_MISSING";
        }
        if (error instanceof FileSystemException) {
            return "FILESYSTEM_ERROR";
        }
        if (error instanceof IOException) {
            return "OTHER_IO";
        }
        return "OTHER_ERROR";
    }

    public static void main(String[] args) {
        System.out.println(
                "unsupported="
                + category(new UnsupportedOperationException()));
        System.out.println(
                "exists="
                + category(new FileAlreadyExistsException("link")));
        System.out.println(
                "denied="
                + category(new AccessDeniedException("link")));
        System.out.println(
                "missing="
                + category(new NoSuchFileException("target")));
        System.out.println(
                "filesystem="
                + category(new FileSystemException("link")));
        System.out.println(
                "io=" + category(new IOException("storage error")));
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all LinkFailureClassificationDemo.java
java LinkFailureClassificationDemo
```

```text
unsupported=NOT_SUPPORTED
exists=NAME_CONFLICT
denied=ACCESS_DENIED
missing=PATH_MISSING
filesystem=FILESYSTEM_ERROR
io=OTHER_IO
```

This is a **unit test simulating exception types**, not a real test that the OS created a link. Proper classification prevents CI/services from marking `FileAlreadyExistsException` as "symlink unsupported" or swallowing I/O errors.

A specific `FileSystemException` may express an unsupported policy **or** insufficient permissions depending on the provider; inspect error codes and deployment environments. Do not automatically infer `NOT_SUPPORTED` just because it is an `IOException` subclass.

### 11.2. Production Policy Should Differ from Demo Lessons

An **optional** test can use `SKIP` when it is known the CI environment is managed and that operation type cannot execute. A **mandatory** feature must fail with a message and context sufficient to fix configuration. When any exception occurs during **post-creation verification**, report FAIL by default, not skip.

One way to design a report:

```text
TEST_NAME           ENVIRONMENT        RESULT                   REASON
symbolic-link       Windows + temp FS  SKIPPED_CREATE           AccessDenied / provider detail
hard-link           Windows + temp FS  PASS                     Same-file verified
relative-target     Java Path only     PASS                     Lexical semantics
nofollow-attributes POSIX temp FS      PASS                     Link attributes verified
```

This is only an **illustrative sample table**, not an assertion for every Windows machine or CI setup. Actual values must be populated from the specific environment's output.

## 12. Moving a Link Between Two Directories: Testing Relative Target Portability

A symlink with a **relative** stored target such as `data.txt` is interpreted from the link's current parent. When moving the symlink entry to another directory, the resolved target can change even though `Files.readSymbolicLink` still returns `data.txt`.

This test is useful when packaging artifacts, staging releases, or restoring backups: you must clarify whether the tool is **moving the link entry** or copying **target content**.

### 12.1. Runnable Example: Moving a Link Changes the Final File

Create `LinkMoveSemanticsDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class LinkMoveSemanticsDemo {
    public static void main(String[] args)
            throws IOException {
        Path root = Files.createTempDirectory("link-move-");
        Path from = root.resolve("from");
        Path to = root.resolve("to");
        Path first = from.resolve("data.txt");
        Path second = to.resolve("data.txt");
        Path original = from.resolve("alias.txt");
        Path moved = to.resolve("alias.txt");

        try {
            Files.createDirectory(from);
            Files.createDirectory(to);
            Files.writeString(
                    first, "FROM", StandardCharsets.UTF_8);
            Files.writeString(
                    second, "TO", StandardCharsets.UTF_8);

            try {
                Files.createSymbolicLink(
                        original, Path.of("data.txt"));
            } catch (IOException
                    | UnsupportedOperationException
                    | SecurityException ex) {
                System.out.println(
                        "move-link=UNAVAILABLE_CREATE");
                return;
            }

            Path storedBefore = Files.readSymbolicLink(original);
            String before = Files.readString(
                    original, StandardCharsets.UTF_8);

            Files.move(original, moved);

            Path storedAfter = Files.readSymbolicLink(moved);
            String after = Files.readString(
                    moved, StandardCharsets.UTF_8);

            System.out.println("move-link=SUPPORTED");
            System.out.println("before=" + before);
            System.out.println("after=" + after);
            System.out.println(
                    "stored-same="
                    + storedBefore.equals(storedAfter));
        } finally {
            Files.deleteIfExists(moved);
            Files.deleteIfExists(original);
            Files.deleteIfExists(first);
            Files.deleteIfExists(second);
            Files.deleteIfExists(from);
            Files.deleteIfExists(to);
            Files.deleteIfExists(root);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all LinkMoveSemanticsDemo.java
java LinkMoveSemanticsDemo
```

**stdout when symlink is created and moved successfully:**

```text
move-link=SUPPORTED
before=FROM
after=TO
stored-same=true
```

**stdout when link cannot be created:**

```text
move-link=UNAVAILABLE_CREATE
```

**This is not an "update relative target" feature of `Files.move`.** The stored target stays `data.txt`. The link's containing location changed from `from` to `to`, so the target is interpreted relative to the new parent. If an application needs the link to always point to the same final file, it must compute and recreate an appropriate link or adjust the layout rather than expecting `move` to fix targets automatically.

## 13. Path Policy: Lexical Tests Do Not Replace Permissions

If users are allowed to specify link/target names, root boundaries must be protected. Distinguish:

- **Syntactic (lexical) check:** non-absolute path, normalize, and `startsWith(root)` by components.
- **Real filesystem check:** path components may be symlinks/mounts; access outcome depends on permissions/ACLs and races.
- **Application authorization check:** which resources a caller/tenant is permitted to link to.

A simple lexical check can reject targets like `../../secrets.txt` escaping root, yet it **does not** guard against parent symlinks, TOCTOU, mount aliases, or ACLs.

### 13.1. Runnable Example: Lexical Boundary Guard

Create `LinkPathBoundaryDemo.java`:

```java
import java.nio.file.Path;

public class LinkPathBoundaryDemo {
    static boolean lexicallyWithin(
            Path trustedRoot,
            Path link,
            Path storedTarget) {
        Path root = trustedRoot
                .toAbsolutePath().normalize();
        Path location = link
                .toAbsolutePath().normalize();

        if (storedTarget.isAbsolute()
                || !location.startsWith(root)) {
            return false;
        }

        Path candidate = location.getParent()
                .resolve(storedTarget).normalize();
        return candidate.startsWith(root);
    }

    public static void main(String[] args) {
        Path root = Path.of("sandbox")
                .toAbsolutePath().normalize();
        Path link = root.resolve("links")
                .resolve("alias.txt");

        Path permitted = Path.of(
                "..", "data", "report.txt");
        Path escaped = Path.of(
                "..", "..", "private.txt");
        Path absolute = root.resolve("secrets.txt");

        System.out.println(
                "inside="
                + lexicallyWithin(root, link, permitted));
        System.out.println(
                "escape="
                + lexicallyWithin(root, link, escaped));
        System.out.println(
                "absolute="
                + lexicallyWithin(root, link, absolute));
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all LinkPathBoundaryDemo.java
java LinkPathBoundaryDemo
```

```text
inside=true
escape=false
absolute=false
```

**Mandatory caveat:** the code above only verifies **lexical** relationships. `inside=true` does not prove the real target sits inside root if parent directories contain symbolic links, or another actor swaps an entry between check and open. When real security guarantees are required, use a server-managed root, least privilege, and appropriate filesystem/provider primitives (see `SecureDirectoryStream` when supported).

## 14. Do Not Alter System Permissions to Manufacture "Permission Denied" Tests

An unstable testing technique is changing permissions on a directory (e.g. `chmod 000`) and guessing every symlink/hard-link creation will fail.

Reasons:

- Windows normally has an ACL model and symlink creation privileges different from POSIX.
- On Linux, processes running as `root` or holding certain capabilities can bypass some permission checks.
- NFS/SMB, container volumes, and other file stores can have their own semantics.
- A `FileStore` supporting the POSIX view does not prove `chmod` yields the exact same outcome for every user.
- CI may run under a different account than the developer account.
- Modifying permissions on shared repo directories can break other people's workflows or cleanup.

**Clean testing solutions:**

1. For **unit tests**, use simulated exceptions to test classification logic and error mapping (like `LinkFailureClassificationDemo`).
2. For **integration tests**, create a private sandbox, perform real `Files.createSymbolicLink`/`createLink`, and verify outcomes.
3. For **mandatory permission tests**, run inside a pre-configured sandbox/container/OS account simulating privileges rather than changing production directory permissions.
4. For **cross-platform CI**, build an environment matrix clearly marking which tests must PASS and which may SKIP when capability is absent.
5. For real I/O/permission errors, preserve the exception cause without over-logging sensitive paths/filenames.

### 14.1. POSIX Permissions Are Not Windows ACLs

On POSIX filesystems, you can read `PosixFileAttributes`/`PosixFilePermissions` to inspect owner/group/others. Windows/NTFS typically uses ACLs as its primary permission model, and applications needing to edit permissions must choose the matching provider API.

**Do not create a new file containing secrets with broad permissions and rely on `isWritable` as protection**. Enforce safe file/dir creation policies from the start, restrict root, control ownership, and handle cases where the provider does not support setting attributes.

### 14.2. Environment Isolation and Test Containers

A container may run on a Linux kernel yet mount storage from the host or a volume with a different policy. A test inside the container on an internal directory can PASS while creating links on a shared volume gets denied.

Test directly where the product uses storage:

- Choose a **permitted test directory** on the real file store.
- Verify the root contains no other user's data.
- Create small files, run link tests, read back, and clean up.
- No need to modify hostnames, `PATH`, ACLs, or host security settings.
- Record OS/container/volume metadata for analysis, yet **do not use those names to draw conclusions in place of real operations**.

## 15. JUnit 5: Conditional Skip Mechanism in a Test Framework

If a project already uses **JUnit Jupiter**, optional tests can be expressed as:

```java
@org.junit.jupiter.api.Test
void symbolicLinkWhenAvailable(
        @org.junit.jupiter.api.io.TempDir Path dir)
        throws IOException {
    Path source = dir.resolve("file.txt");
    Path link = dir.resolve("alias.txt");
    Files.writeString(source, "ok");

    try {
        Files.createSymbolicLink(link, Path.of("file.txt"));
    } catch (UnsupportedOperationException ex) {
        org.junit.jupiter.api.Assumptions
                .abort("Provider does not support symlink");
    }

    org.junit.jupiter.api.Assertions.assertTrue(
            Files.isSymbolicLink(link));
    org.junit.jupiter.api.Assertions.assertTrue(
            Files.isSameFile(link, source));
}
```

**This is a snippet inside a test class** requiring imports for `java.nio.file.Files`, `Path`, `java.io.IOException`, and the **JUnit 5** dependency; it is not a standalone Java program runnable with `java ClassName` and is not listed among the pure-JDK `javac` demos.

The example aborts only when `UnsupportedOperationException` is thrown directly. For `AccessDeniedException` or `FileSystemException`, CI policy must explicitly specify whether skipping is allowed in known environments; **do not catch every `IOException` and always abort**, as that can mask regressions.

**Design point:** use `@TempDir` to create the sandbox and let the framework manage cleanup. Also define test tiers: if symlinks are a mandatory product requirement, an unconditional `Assumption` skip is insufficient to validate the pipeline.

## 16. Common Anti-Patterns

| Error | Why it is wrong | Correct approach |
| --- | --- | --- |
| `if (osName.contains("Windows")) return;` | Windows has many permission/file-store configs | Try real operation in sandbox, record outcome |
| `FileStore.supportsFileAttributeView("posix")` as a symlink feature check | POSIX metadata differs from link-creation support | Do not infer directly; use `createSymbolicLink` |
| Symlink fails so hard link must fail too | Two separate operations and permission requirements | Test `createLink` independently |
| Hard-link content matches source, so concluding same file | A copy can also match bytes | `Files.isSameFile` on two distinct paths |
| Treating `Files.isReadable(path)` as permanent authorization | Check can be stale/undetermined | Perform I/O and handle exceptions |
| `Files.exists(link)==false` means pathname is absent | Dangling symlink still has an entry | `NOFOLLOW_LINKS` and handle create conflicts |
| Catching all `IOException`s and labeling `NOT_SUPPORTED` | Could be permissions, name conflict, quota, disk I/O | Classify by exception and context |
| Catching verification errors and treating as `SKIPPED` | Masks bugs when the feature actually succeeded | Skip only on permitted creation branches; verification failure = FAIL |
| Operating directly in production directories | Risk of overwriting/deleting real data | Private temp sandbox on target store |
| Deleting source before alias in test thinking alias disappears | Hard link retains data while alias exists | Clean up with proper ownership and verify semantics |
| Creating symlink and forgetting `Files.deleteIfExists(link)` | Entry leak; subsequent test conflicts | `finally`/framework temp cleanup |
| Testing by modifying machine-wide ACLs | Unsafe, hard to revert | Use dedicated account/container/volume |
| Enabling `777` or Administrator just to "make tests pass" | Unnecessary privilege escalation | Use a properly managed CI environment |
| Using `Path.toRealPath` as an immutable check | Target can be modified after check | Control TOCTOU and permissions |
| Relying on `normalize().startsWith(root)` as a sufficient sandbox | Parent symlinks/junctions can escape root | Defense-in-depth, root/handle-relative where suitable |
| Thinking JUnit `@TempDir` guarantees the production file store | Temp may be on a different volume than deploy | Place temp under target root when permitted |
| Catching `SecurityException` and logging all paths | Can leak filename data | Log per security policy |
| Link creation skipped yet reporting "FULL PASS" | Functional branch was never tested | Report `SKIPPED` and explicit coverage |
| One hard-link test on default FS representing every provider | Different file stores have different policies | Re-run on each target store |

## 17. Pre-PR-Merge Checklist

1. Have you identified whether the requirement is **symbolic link**, **hard link**, or both?
2. Are there real tests on the target filesystem instead of checking `os.name`?
3. Which tests **must PASS**, and which **may SKIP** when permissions are absent?
4. Do tests use an isolated temp sandbox without touching production or others' data?
5. Is a real source created when testing hard links?
6. Are `createSymbolicLink` and `createLink` separated into two independent tests?
7. For symlinks, are `readSymbolicLink`, `isSymbolicLink`, `isSameFile`/content verified?
8. For hard links, is **identity** verified rather than only checksums?
9. Are broken symlinks checked via `exists(...,NOFOLLOW_LINKS)` when needed?
10. Are `UnsupportedOperationException`, `AccessDeniedException`, `FileAlreadyExistsException`, and `FileSystemException` distinguished?
11. Do you avoid skipping on every `IOException` in mandatory CI?
12. Are POSIX/ACL permissions handled per provider rather than treating nine bits as a universal model?
13. Is it understood that `Files.isReadable/isWritable` are pre-checks, not the final I/O action?
14. Are parent directory permissions and entry creation permissions tested, not just source file permissions?
15. Are source and alias verified to be on the same file store in hard-link tests?
16. Are symlinks to files and directories both tested if the product requires both?
17. Are relative symlinks tested when moving their parent, checking the stored target?
18. Are policies defined for symlink loops, traversal, dangling targets, races, and TOCTOU?
19. Are security roots established to prevent client-controlled paths from escaping?
20. Is cleanup executed on both success and creation-failure branches, closing streams first?
21. Are false positives avoided when two `isSameFile` inputs are equal?
22. Is behavior tested when files are deleted/renamed between check and use?
23. Are test reports recorded by OS/provider/file store without leaking sensitive data?
24. Is behavior verified when running inside containers or mounted network filesystems?
25. Are API/exception docs linked and current Java 17+ used?

## 18. Practice Exercises

**Exercise 1 — Capability probe.** Run `LinkEnvironmentProbeDemo`. Add safe logging for the `FileStore` name and supported attribute views; explain why POSIX/ACL results do not determine symbolic link creation capability.

**Exercise 2 — Symbolic link.** Run `SymbolicLinkCapabilityDemo`. If it outputs `UNAVAILABLE_CREATE`, log the exception type in a separate test version. If symlink support is mandatory, adjust the test to FAIL instead of SKIP.

**Exercise 3 — Hard link.** Run `HardLinkCapabilityDemo`. Compare `Files.createLink` with `Files.copy`: create two paths, edit the alias content, and use `Files.isSameFile` to verify identity.

**Exercise 4 — Dangling link.** Run `DanglingLinkAccessDemo`. Why can `Files.exists(link)` and `Files.exists(link,NOFOLLOW_LINKS)` differ? Create target `missing.txt` and re-run the checks.

**Exercise 5 — Access observations.** Run `FileAccessProbeDemo` and log `isReadable/isWritable/isExecutable` separately (do not hardcode stdout). Explain three reasons a pre-check can return `true` while the subsequent operation fails.

**Exercise 6 — `NOFOLLOW_LINKS`.** Run `NoFollowLinkBehaviorDemo`. Use `Files.readAttributes` with and without `NOFOLLOW_LINKS` to compare entry types; explain the limitation regarding symlinks in parents.

**Exercise 7 — Failure taxonomy.** Run `LinkFailureClassificationDemo`. Add `SecurityException` and a `FileSystemException` with `reason`; classify purely by type and context instead of inferring cause by substring.

**Exercise 8 — Move semantics.** Run `LinkMoveSemanticsDemo`. If moving the alias to another parent, what content can the same stored target point to? Try moving the entire directory tree and analyze the difference.

**Exercise 9 — Path boundary.** Run `LinkPathBoundaryDemo` with `../../secrets.txt` and an absolute path; list risks not solved by the lexical check.

**Exercise 10 — CI policy.** Build a matrix for Windows (with and without symlink privileges), Linux, and a mounted volume. Separate mandatory/optional tests and report PASS/SKIPPED/FAIL.

**Exercise 11 — Security review.** A service allows users to pass a relative target to create symlinks. Define the privilege model, parent permissions, root boundary, symlink traversal, and TOCTOU before implementing.

**Exercise 12 — Restore/backup.** Design backup tests preserving hard-link identity and symbolic-link stored targets; explain why copying bytes does not guarantee restoring topology.

**Exercise 13 — Test isolation.** Run the programs inside a project-specific sandbox instead of default temp, only if that directory is authorized. Verify results on the exact file store production uses.

## 19. Summary

- **Feature support, permissions, and I/O outcome are three separate concepts.** Do not infer symlink/hard-link support solely from API existence or OS name.
- **`Files.createSymbolicLink` and `Files.createLink` must be tested separately**. Symlinks may be blocked by OS policy while hard links remain usable.
- **Attribute views** like POSIX/ACL help work with metadata; they do not replace real link-creation tests.
- **`Files.isReadable/isWritable/isExecutable` are point-in-time observations**; the actual operation decides success/failure, and even a passing check does not eliminate races.
- **`Files.isSameFile`** is useful for verifying identity, yet requires two distinct pathnames to avoid the equals shortcut.
- **`NOFOLLOW_LINKS`** is needed to distinguish symlink entries from targets, especially when targets are dangling, yet is not a full sandbox.
- **Classify exceptions properly:** unsupported, access denied, name conflict, missing path, and filesystem I/O are distinct states.
- **Tests with environment limitations must report SKIP clearly**; if a mandatory feature cannot be tested, do not treat it as a full pass.
- **Safe cleanup and security boundaries** matter as much as assertions: touch only test-owned files, avoid altering system permissions, and guard against symlink traversal/TOCTOU.
- These techniques use **current Java NIO.2 and Java 17+**, without needing to rely on legacy APIs.

## Official Documentation

- [Files — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html): `createSymbolicLink`, `createLink`, `readSymbolicLink`, `isSameFile`, `isReadable`, `isWritable`, `isExecutable`, `exists`, `readAttributes`.
- [Path — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Path.html): `resolve`, `relativize`, `normalize`, `toRealPath`, and filesystem providers.
- [LinkOption — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/LinkOption.html): `NOFOLLOW_LINKS`.
- [FileStore — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/FileStore.html): `supportsFileAttributeView` and file store capability metadata.
- [BasicFileAttributes — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/attribute/BasicFileAttributes.html): file type and `isSymbolicLink()`.
- [PosixFileAttributeView — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/attribute/PosixFileAttributeView.html): owner/group/permissions when supported by the provider.
- [AclFileAttributeView — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/attribute/AclFileAttributeView.html): access control lists per filesystem provider.