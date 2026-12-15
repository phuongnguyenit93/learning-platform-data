# DOS Attributes on Supporting File Systems in Java

## 1. Problem and Objectives

In a file-handling tool, basic attributes such as `size`, `lastModifiedTime`, or `isRegularFile` are sometimes insufficient. For instance, an application running on a Windows volume may need to know whether a file is marked **hidden**, **read-only**, **system**, or **archive** according to the file-system provider's metadata; or it may need to mark a temporary file as hidden and then restore its initial state.

Java NIO.2 provides two current interfaces, introduced in **Java 7**:

- **`java.nio.file.attribute.DosFileAttributes`**: interface for **reading** basic attributes plus the four DOS flags.
- **`java.nio.file.attribute.DosFileAttributeView`**: interface for inspecting and **updating** DOS flags when supported by the file system/provider and permitted.

The name “DOS attributes” comes from traditional file-system attribute flags. **Do not consider these Java APIs obsolete because of their historical name**: `DosFileAttributes`/`DosFileAttributeView` remain in modern Java and remain appropriate when working with **providers supporting the DOS attribute view**. However, **they are not universal metadata APIs across all file systems**. Cross-platform applications must check support and have sensible alternatives.

This lesson answers accurately:

1. What do the four flags **`readOnly`, `hidden`, `system`, `archive`** mean and what do they **not** mean?
2. How do you detect whether a volume/provider has the **DOS attribute view**?
3. How do you read the flags with `Files.readAttributes` or `DosFileAttributeView.readAttributes`?
4. How do you change flags using `setReadOnly`, `setHidden`, `setSystem`, and `setArchive`, and why should old values be restored?
5. How do these flags differ from **security permissions/ACLs**, `Files.isHidden`, and basic file attributes?
6. How do you handle symbolic links, I/O errors, concurrency, unsupported environments, and real-world testing?

**Guiding rule:** Only apply DOS features on **supporting file systems**. Do not write code assuming running Java on Windows means every volume/provider supports it, or running on Unix means a DOS view can never exist. Capability is determined by the **file system and provider attached to the specific `Path`**.

## 2. Where Does It Fit in Java NIO.2?

The related objects and APIs play different roles:

| Component | Role | Example |
| --- | --- | --- |
| `Path` | Value representing a path within a `FileSystem` | `Path.of("reports", "result.bin")` |
| `Files` | I/O operations, reading/writing metadata, obtaining file stores and attribute views | `Files.readAttributes(path, DosFileAttributes.class)` |
| `BasicFileAttributes` | Basic attributes: file type, size, timestamps, file key | `attrs.size()` |
| `DosFileAttributes` | Extends `BasicFileAttributes` with four DOS flags | `attrs.isHidden()` |
| `BasicFileAttributeView` | Mechanism to access/update basic attribute group | `readAttributes()` |
| `DosFileAttributeView` | Extends basic view with methods to set DOS flags | `view.setHidden(true)` |
| `FileStore` | Represents a file store and supports querying views provided by the store | `store.supportsFileAttributeView(...)` |

DOS attributes belong to metadata of the **file-system object**, not fields stored inside the `Path` object itself. Creating a `Path` does not create a file or read DOS flags; querying attributes must go through the provider via `Files` or an attribute view.

### 2.1. Inheritance Hierarchy

```text
BasicFileAttributes
    └── DosFileAttributes
          + isReadOnly()
          + isHidden()
          + isSystem()
          + isArchive()

BasicFileAttributeView
    └── DosFileAttributeView
          + setReadOnly(boolean)
          + setHidden(boolean)
          + setSystem(boolean)
          + setArchive(boolean)
```

This is an **interface diagram**, not Java code. Because `DosFileAttributes` extends `BasicFileAttributes`, the same DOS attribute object also has `isRegularFile()`, `isDirectory()`, `size()`, `lastModifiedTime()`, `creationTime()`, `lastAccessTime()`, and `fileKey()`.

**Learning takeaway:** You do not necessarily need two separate metadata calls just to obtain file type and DOS flags; when the view is supported, `DosFileAttributes` already includes the basic attributes. However, do not assume every provider returns metadata as an atomic snapshot.

### 2.2. Java Version Scope

`DosFileAttributes`, `DosFileAttributeView`, `Files.readAttributes`, and `FileStore.supportsFileAttributeView` are Java NIO.2 components since **Java 7** and remain valid into modern Java. Complete code snippets in this lesson use **Java 17+**, particularly `Path.of` from Java 11. If source compatibility with Java 7/8 is needed, construct paths with `Paths.get` and adjust utilities added in later versions; do not call Java 11 APIs and label them “runs on Java 7”.

## 3. The Four DOS Flags: Understanding Them Accurately

| Flag | `DosFileAttributes` Getter | `DosFileAttributeView` Setter | Common Meaning |
| --- | --- | --- | --- |
| Read-only | `isReadOnly()` | `setReadOnly(boolean)` | Metadata marking an entry as read-only under DOS rules |
| Hidden | `isHidden()` | `setHidden(boolean)` | Metadata marking an entry as hidden as interpreted by supporting systems |
| System | `isSystem()` | `setSystem(boolean)` | Metadata marking an object as system-type per provider semantics |
| Archive | `isArchive()` | `setArchive(boolean)` | “Archive bit” metadata, often tied to workflows marking objects as modified/for backup |

Each flag is represented as a `boolean`. They are **metadata**, not a file-type enum; a regular file can be hidden and archive at the same time, or combine multiple flags simultaneously.

### 3.1. `readOnly` Does Not Equal Full Security Permissions

`attrs.isReadOnly()` reports the DOS readonly flag. It **is not** a complete answer to “who can read/write/delete this file?”. File systems also enforce ACLs, ownership, mount policies, process limits, or other rules.

For instance, do not infer:

- `isReadOnly() == false` means the current user definitely has write permission.
- `isReadOnly() == true` is equivalent to `Files.isWritable(path) == false` across all file systems.
- Setting `setReadOnly(true)` replaces authorization or securely locks a file against untrusted users.
- Clearing read-only with `setReadOnly(false)` means the application is now allowed to modify contents everywhere.

The readonly flag can affect file operations depending on the file system, yet **does not replace ACLs/security models**. When permissions must be enforced, use the environment's proper authorization mechanisms and let real I/O operations report errors when disallowed.

### 3.2. `hidden` Differs from the “Name Starts with a Dot” Rule

`attrs.isHidden()` describes the **DOS hidden** flag when the DOS view is supported. It differs from the `.config` or `.gitignore` naming convention common on Unix.

Do not claim that:

```java
path.getFileName().toString().startsWith(".")
```

is always equivalent to `attrs.isHidden()`. That snippet only checks the **first character of the name**, without querying DOS metadata.

Java also provides `Files.isHidden(path)`, which queries **hidden status as defined by the provider/OS**, and is not necessarily a universal substitute for `DosFileAttributes.isHidden()` across all platforms. If the business requirement is the **DOS flag**, use `DosFileAttributes`; if the goal is “does the system treat this entry as hidden?”, examine the provider's `Files.isHidden` semantics.

### 3.3. `system` Is a System Flag, Not Administrative Privilege

`isSystem()` reads a metadata flag in the DOS attribute model. It **does not prove** the file is owned by the OS, strictly protected, or that the application has/lacks admin privileges.

Changing `setSystem` can affect how software/OS interprets the entry; never use learning exercises to flip the system flag on real files, OS config files, or user data. In this lesson's test program, we **only read** the system flag and **never change** it.

### 3.4. `archive` Does Not Prove a File Was Backed Up

The `archive` flag historically relates to marking files for backup workflows; some software sets or clears this bit per its own policy. However:

- `isArchive() == true` **does not prove** a file has or has not been backed up in a specific backup system.
- `isArchive() == false` **does not prove** a backup is up to date.
- Copying, writing, or moving can alter the flag depending on file system/application.
- Modern backup services often use snapshots, change journals, hashes, or separate business metadata instead of relying on the archive bit as the sole source of truth.

Use the archive bit only when you know the exact **contract with the file system and operations workflow**; never derive backup correctness from a single boolean.

## 4. Before Reading: Check Whether the File Store/Provider Supports It

**This is the most important step for writing cross-platform code.** A machine can have multiple file stores: system drive, external drives, network volumes, virtual file systems, or installed providers. DOS view support cannot be deduced from OS name alone.

### 4.1. `FileStore.supportsFileAttributeView`

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.DosFileAttributeView;

Path path = Path.of("data", "sample.bin");
boolean supported = Files.getFileStore(path)
        .supportsFileAttributeView(DosFileAttributeView.class);
```

This is **illustrative code inside a method handling `IOException`**; in practice `getFileStore(path)` requires an existing/accessible path per provider contract. `supported` indicates whether the file store advertises support for this attribute view type.

Do not use:

```java
boolean supported = System.getProperty("os.name").contains("Windows");
```

as a substitute for checking support. That is **intentionally non-recommended code**: it depends on an OS string and ignores differences across volumes and providers.

### 4.2. `Files.getFileAttributeView`

Another direct approach:

```java
import java.nio.file.LinkOption;
import java.nio.file.attribute.DosFileAttributeView;

DosFileAttributeView view = Files.getFileAttributeView(
        path, DosFileAttributeView.class,
        LinkOption.NOFOLLOW_LINKS);

if (view == null) {
    // File system/provider does not offer this view for the path.
} else {
    // Can read/update per view capabilities and current permissions.
}
```

This is an example inside a method with `Path path`. When the view is unsupported, the result can be `null`; **check it before calling `view.readAttributes()`**.

### 4.3. Checking Support Does Not Guarantee Operations Succeed

Separate three levels:

1. **Provider/file-store capability:** whether the DOS view is declared supported.
2. **Entry metadata readability:** whether the file exists, the provider is reachable, and the caller has sufficient permission.
3. **Attribute updatability:** whether setters are permitted under current privileges, file system, environment, or object state.

Even when `supportsFileAttributeView` returns `true` or `view != null`, `readAttributes()` and setters **can still throw `IOException`**. Never treat a capability check as a guarantee of permissions or stability.

**Reasonable fallback:** if a task only needs file type, size, or modified time, read `BasicFileAttributes` on providers lacking DOS support. If business logic **requires** a DOS flag, clearly report unsupported functionality rather than fabricating `false` for unreadable attributes.

## 5. Typed Reading via `Files.readAttributes`

Once you know the DOS attribute view is supported, read all attributes in one call:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.DosFileAttributes;

static DosFileAttributes readDos(Path path) throws IOException {
    return Files.readAttributes(path, DosFileAttributes.class);
}
```

This is a **method to place inside a Java class**. It returns an object implementing `DosFileAttributes`, letting you read:

```java
boolean readOnly = attrs.isReadOnly();
boolean hidden = attrs.isHidden();
boolean system = attrs.isSystem();
boolean archive = attrs.isArchive();

boolean regular = attrs.isRegularFile();
long bytes = attrs.size();
```

This snippet requires `DosFileAttributes attrs`. Do not mistake getters for opening file contents; they return values populated into the attributes object by the provider.

**On a provider lacking DOS view**, this typed call can throw `UnsupportedOperationException`. That is why checking support beforehand or handling missing views transparently is essential.

### 5.1. Reading via an Obtained View

```java
DosFileAttributeView view = Files.getFileAttributeView(
        path, DosFileAttributeView.class);

if (view != null) {
    DosFileAttributes attrs = view.readAttributes();
    System.out.println(attrs.isHidden());
}
```

This is an illustrative snippet inside a method declaring `throws IOException`. Typed `Files.readAttributes` and `view.readAttributes()` serve a similar goal, though the view is helpful when you want to **read and then call setters** through the same API object.

### 5.2. Result Is Metadata at Query Time, Not an Auto-Updating Object

`DosFileAttributes attrs` is a data snapshot **read** at one instant. After:

```java
DosFileAttributes before = view.readAttributes();
view.setHidden(true);
```

`before` does not become a “live view” that automatically changes `before.isHidden()`. To see the new state, call:

```java
DosFileAttributes after = view.readAttributes();
```

Distinguishing the names is critical: **`DosFileAttributeView`** is the attribute-access mechanism, while **`DosFileAttributes`** holds the read result.

### 5.3. Reading Before and After Is Not an Atomic Transaction

If another process modifies flags between reads, `before` and `after` can differ unexpectedly. Reading multiple attributes in one call is also not guaranteed to be an atomic snapshot across all fields on every provider.

Do not use `attrs.isReadOnly() == false` from seconds ago as a guarantee that a subsequent write cannot be denied.

## 6. Writing via `DosFileAttributeView`

The view supports these methods:

```java
view.setReadOnly(true);
view.setHidden(true);
view.setSystem(false);
view.setArchive(true);
```

This is **illustrative API code**, not instructions to run wholesale on arbitrary files: each call **mutates real metadata** on the object when permitted. In production code, change flags only with a clear reason and proper authorization.

All signatures can throw `IOException`. If the provider does not support the view, fetching the view can return `null`; if supported yet the user lacks privileges or the file changes, setters can still fail.

### 6.1. Toggling `hidden` on an Application-Owned File

```java
DosFileAttributeView view = Files.getFileAttributeView(
        ownedFile, DosFileAttributeView.class);

if (view == null) {
    System.out.println("DOS attribute view unavailable");
} else {
    DosFileAttributes original = view.readAttributes();
    boolean oldHidden = original.isHidden();
    try {
        view.setHidden(!oldHidden);
        boolean changed = view.readAttributes().isHidden() != oldHidden;
        System.out.println("changed = " + changed);
    } finally {
        view.setHidden(oldHidden);
    }
}
```

This is an **illustrative snippet inside a method declaring `throws IOException`**, where `ownedFile` is a `Path` to a test file whose metadata the application is allowed to change. The `finally` block attempts to restore the original value; restoration can also throw `IOException`, so have a policy for handling restoration failures.

**Do not assume the initial hidden flag is `false`.** Newly created files can receive different metadata depending on file system and copy/move operations. Save the original value and restore that exact value rather than forcing `false`.

### 6.2. Read-Only and Risks During Experimentation

`setReadOnly(true)` can cause subsequent file writes or deletions to fail depending on the file system. When learning the API, do not enable read-only on directories with real data or files that must be deleted immediately in tests. When business logic needs to set this flag, plan restoration, error handling, and testing on a truly supported volume.

The example in this lesson **only reads `isReadOnly()`**; it does not modify the read-only flag, avoiding temp files that are hard to delete or side effects outside the experiment.

### 6.3. Do Not Arbitrarily Flip the `system` Flag

`setSystem(boolean)` is a valid view operation when supported, but **changes metadata semantics** in the application/OS ecosystem. Setting the system flag does not turn an ordinary file into an “operating system file” in a security sense, nor does it grant or revoke ACLs.

Only use it with explicit business requirements and ownership. The standalone test program later in this lesson **does not call `setSystem`**.

### 6.4. Archive Bit Must Follow a Contract with the Backup System

`setArchive(true/false)` can be useful when integrating with a workflow specifically designed around the archive flag. However, if a modern backup application uses another mechanism, flipping the archive bit yourself can confuse backup flows or yield false conclusions about whether data was backed up.

The hands-on example only toggles the archive flag of **a temp file created by the program itself**, verifies state, and restores it. Never run these commands on production data just to experiment with the API.

## 7. `NOFOLLOW_LINKS` and Symbolic Links

Reading attributes of **the target a link points to** differs from reading attributes of **the link entry itself**.

### 7.1. Default May Follow Symbolic Links

```java
DosFileAttributes attrs =
        Files.readAttributes(path, DosFileAttributes.class);
```

When `path` is a symbolic link with a valid target, calling without `LinkOption` typically follows the link to retrieve attributes of **the target object**, per provider contract. If the path resolves to a regular file via a link, `attrs.isRegularFile()` can be `true`, and DOS flags reflect whichever object the provider actually queried.

### 7.2. Requesting Not to Follow Symbolic Links

```java
import java.nio.file.LinkOption;

DosFileAttributes attrs =
        Files.readAttributes(path, DosFileAttributes.class,
                LinkOption.NOFOLLOW_LINKS);
```

This is an example inside a method handling `IOException`. `NOFOLLOW_LINKS` requests operating on the appropriate entry **without following symbolic links**. Specific attribute views and behaviors on the symbolic link itself still depend on the provider/file system.

Similarly, when obtaining the view:

```java
DosFileAttributeView view = Files.getFileAttributeView(
        path,
        DosFileAttributeView.class,
        LinkOption.NOFOLLOW_LINKS);
```

Call `view.readAttributes()` or setters only after verifying `view != null`.

### 7.3. A Link May Lack Its Own DOS View

Do not assume a provider can read/write the four flags on **the symbolic link itself** simply because the target file supports DOS. Providers may handle symlinks differently or disallow certain combinations of attributes and link options. When symlink behavior must be guaranteed, write integration tests for the exact target OS and volume type.

### 7.4. Do Not Turn a Capability Check into a Security Check

Between checking a path, reading metadata, and opening a file, another process can replace the entry or symbolic link (**TOCTOU — time-of-check/time-of-use**). `NOFOLLOW_LINKS` in a single metadata read **does not lock the object** and does not create a complete security sandbox.

For untrusted inputs, path security also requires trusted roots, access permissions, safe file opening, link handling, resource limits, and ownership policies. DOS flags **were not designed to replace** those measures.

## 8. Comparing DOS Attributes, Basic Attributes, POSIX Permissions, and ACLs

| Need | More Suitable API | Do Not Confuse |
| --- | --- | --- |
| File type, byte size, timestamps, file key | `BasicFileAttributes` | Has no DOS `isHidden` getter |
| Four flags: readonly/hidden/system/archive on supporting file systems | `DosFileAttributes` | Not full security permissions |
| Changing DOS flags | `DosFileAttributeView` | Should not replace ACLs |
| POSIX permissions like owner/group/permissions when supported | `PosixFileAttributes`, `PosixFileAttributeView` | Not assumed present on every Windows provider |
| ACL permissions on supporting providers/systems | `AclFileAttributeView`, `AclEntry` | Not inferred from `isReadOnly()` |
| Simply asking whether OS/provider considers a file hidden | `Files.isHidden(path)` | Not a universal DOS `isHidden()` getter |
| Knowing if a write command will succeed | Attempt I/O with error handling | `isReadOnly()==false` does not guarantee write access |

Views may be **supported simultaneously** or only partially depending on the provider. Do not assume that a volume with a DOS view cannot have ACLs, or that having a POSIX view forbids a DOS view.

### 8.1. `Files.isWritable` Differs from DOS `isReadOnly`

`Files.isWritable(path)` is a provider-level writability probe with the inherent limitations of checks. It can return `false` when permissions cannot be determined, and the result can still change before the actual write.

`attrs.isReadOnly()` reports only the **DOS attribute bit**. The two APIs answer **different questions**; they can influence each other, yet there is no guarantee they are exact logical negations of one another.

### 8.2. Do Not Substitute Filenames for the Hidden Flag

A file whose name starts with `.` without a DOS hidden bit (or without a DOS view) can be considered hidden under one platform convention. A normally named file can carry the DOS hidden bit on a supporting provider. When building a cross-platform file manager, pin down the business question:

- **“Does it have the DOS hidden flag?”** -> query `DosFileAttributes.isHidden` with capability checking.
- **“Is it considered hidden by the OS/provider?”** -> check `Files.isHidden` per system semantics.
- **“Does its name start with a dot?”** -> inspect `getFileName` as a dedicated naming rule.

These three options are not unconditionally interchangeable.

## 9. Attribute-Name-Based APIs: `"dos:*"`

Alongside typed interfaces, Java NIO.2 provides overloads accepting string attribute names. On a provider with a DOS view:

```java
import java.nio.file.Files;
import java.nio.file.Path;

Object value = Files.getAttribute(path, "dos:hidden");
boolean hidden = (Boolean) value;
```

This is an **illustrative snippet** inside a method with an appropriate `path` supporting DOS and `IOException` handling. This call returns `Object`, so you must know the attribute name and data type before casting.

Updating is possible:

```java
Files.setAttribute(path, "dos:hidden", Boolean.TRUE);
```

However, this statement actually **modifies metadata**, so use it only on files you own or are authorized to modify. Do not think of it as an API to “tag hidden in Java” without changing anything on the file system.

Reading a group of attributes:

```java
java.util.Map<String, Object> values =
        Files.readAttributes(path,
                "dos:readonly,hidden,system,archive");
```

This is an illustrative snippet when the `dos` view is supported. String attribute names follow the provider/API contract and differ from Java getter names: for instance, **`readonly`** in the attribute string versus **`isReadOnly()`** as the typed getter.

**Which API should you choose?**

- **Typed `DosFileAttributes`**: usually clearer, compiler checks getter names/types, suitable when the app needs the full set of DOS attributes.
- **Typed `DosFileAttributeView`**: suitable when reading and then changing flags via clearly named setters.
- **String-based `getAttribute/setAttribute/readAttributes`**: useful when code must pick attributes dynamically or integrate a config protocol, while requiring care with names, casts, and provider support.

Do not call `Files.readAttributes(path,"dos:*")` on arbitrary file systems without checking support. On providers lacking the DOS view, it can throw `UnsupportedOperationException`.

## 10. Complete Java 17+ Example with Fallback When DOS Is Unsupported

This example:

1. Creates a temp directory and a 3-byte binary file `sample.bin`, touching no external data.
2. Asks the file store whether `DosFileAttributeView` is supported.
3. Obtains the view with `NOFOLLOW_LINKS`; if unsupported, **skips DOS operations** rather than fabricating values.
4. If supported, reads via `DosFileAttributes`, confirming file type, byte size, timestamps, and the four getters.
5. Flips **hidden** and **archive** on **its own temp file**, verifying with a fresh read.
6. In `finally`, restores both flags to their **original values**, then deletes the temp file and temp directory.
7. Does not change `readOnly` or `system`, minimizing unnecessary side effects.

**Note:** Seeing the view available **does not guarantee** the account is permitted to update flags. If setters are denied or the file system fails, the program can still throw `IOException`; that is the right behavior when update/restoration cannot be assured.

Create **`DosAttributeDemo.java`**:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.nio.file.attribute.DosFileAttributeView;
import java.nio.file.attribute.DosFileAttributes;

public final class DosAttributeDemo {
    private static void check(boolean condition, String description) {
        if (!condition) throw new AssertionError(description);
    }

    public static void main(String[] args) throws IOException {
        Path directory = Files.createTempDirectory("dos-attrs-demo-");
        Path file = directory.resolve("sample.bin");
        try {
            Files.write(file, new byte[] {1, 2, 3},
                    StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);

            boolean supported = Files.getFileStore(file)
                    .supportsFileAttributeView(DosFileAttributeView.class);
            DosFileAttributeView view = Files.getFileAttributeView(
                    file, DosFileAttributeView.class, LinkOption.NOFOLLOW_LINKS);

            System.out.println("DOS store supported = " + supported);
            if (!supported || view == null) {
                System.out.println("DOS attributes = unavailable");
            } else {
                DosFileAttributes attrs =
                        Files.readAttributes(file, DosFileAttributes.class,
                                LinkOption.NOFOLLOW_LINKS);
                System.out.println("DOS view = available");
                System.out.println("regular file = " + attrs.isRegularFile());
                System.out.println("file size = " + attrs.size());
                System.out.println("timestamps available = "
                        + (attrs.lastModifiedTime() != null));
                System.out.println("four flags readable = "
                        + (attrs.isReadOnly() == view.readAttributes().isReadOnly()
                        && attrs.isHidden() == view.readAttributes().isHidden()
                        && attrs.isSystem() == view.readAttributes().isSystem()
                        && attrs.isArchive() == view.readAttributes().isArchive()));

                boolean initialHidden = attrs.isHidden();
                boolean initialArchive = attrs.isArchive();
                try {
                    view.setHidden(!initialHidden);
                    System.out.println("hidden changed = "
                            + (view.readAttributes().isHidden() != initialHidden));
                    view.setArchive(!initialArchive);
                    System.out.println("archive changed = "
                            + (view.readAttributes().isArchive() != initialArchive));
                } finally {
                    view.setHidden(initialHidden);
                    view.setArchive(initialArchive);
                }
                DosFileAttributes restored = view.readAttributes();
                check(restored.isHidden() == initialHidden, "hidden restored");
                check(restored.isArchive() == initialArchive, "archive restored");
                System.out.println("flags restored = true");
            }
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(directory);
        }
        System.out.println("cleanup = done");
    }
}
```

Compile and run on JDK 17+:

```bash
javac --release 17 -Xlint:all -Werror -encoding UTF-8 DosAttributeDemo.java
java DosAttributeDemo
```

**Exact stdout verified on a Windows environment with DOS attribute view:**

```text
DOS store supported = true
DOS view = available
regular file = true
file size = 3
timestamps available = true
four flags readable = true
hidden changed = true
archive changed = true
flags restored = true
cleanup = done
```

On a file system **without DOS view support**, the expected branch prints:

```text
DOS store supported = false
DOS attributes = unavailable
cleanup = done
```

That output block **describes the conditional branch**, not an empirical run on an unsupported provider. The concrete result of `supportsFileAttributeView` and obtaining the view depends on the environment; never assume every non-Windows file system must print those exact three lines.

### 10.1. Why Not Print the Four Initial Flag Values?

A new file can receive an archive bit from the provider according to policy, and other flags can also vary by environment. Rather than hardcoding all four flags as `false`, the program checks that the getters work, then saves the exact state **before updating**.

`four flags readable = true` in the test shows that two reads on the same temp file without external interference agree; it **does not** assert a fixed bit pattern for the four flags across every machine.

### 10.2. Why Toggle Only `hidden` and `archive`?

Those two flags suit demonstrating setters on a temp file and restoring them. `setReadOnly(true)` can alter file-cleanup behavior across platforms; `setSystem(true)` carries special semantics unnecessary for the test's goal.

Although hidden/archive can usually be updated on Windows file stores, the code still lets I/O exceptions propagate if setters are denied. Never write `catch(IOException)` and report “changed = true” when metadata writes failed.

### 10.3. Why Use `LinkOption.NOFOLLOW_LINKS`?

The fixture file is a regular file, yet passing the option reminds readers that **link-following is part of metadata-access policy**. In applications handling untrusted inputs, add directory and permission controls rather than treating `NOFOLLOW_LINKS` alone as a sandbox.

### 10.4. Why Have Two Nested `finally` Blocks?

The inner `finally` attempts to restore hidden/archive to their original state once modifications have started. The outer `finally` attempts to delete **only the file and directory created by the program**.

If flag restoration fails, `IOException` can still be thrown; file cleanup may succeed or fail depending on the environment. Programs managing critical resources should record both primary and cleanup errors instead of swallowing them.

### 10.5. What Happens If the Volume Lacks Support?

When capability checks or the view are unavailable, the example **does not call `DosFileAttributes.class` or any setters**. This is an intentional fallback. Another application might display “this feature works only when the file store supports DOS attributes” or fall back to `BasicFileAttributes` if only size, type, and timestamps are needed.

**Do not write code constructing a fake `DosFileAttributes` with all flags `false`** on unsupported environments, as that loses the “unsupported” signal and leads to bad business decisions.

## 11. Getter Methods Inherited from `BasicFileAttributes`

Because `DosFileAttributes extends BasicFileAttributes`, you also have:

| Method | Meaning | Key Point |
| --- | --- | --- |
| `isRegularFile()` | Object is identified as a regular file | Do not infer from file extension |
| `isDirectory()` | Object is identified as a directory | May differ when following symlinks |
| `isSymbolicLink()` | Object is a symbolic link at the queried level | Understand `NOFOLLOW_LINKS` |
| `isOther()` | Entry type other than the basic categories | Does not imply access permissions |
| `size()` | Logical size in bytes reported by the provider | Not character count or physical block allocation |
| `lastModifiedTime()` | Last modified `FileTime` | Resolution and update policy depend on provider |
| `lastAccessTime()` | Last access `FileTime` | May not be supported or updated frequently |
| `creationTime()` | Creation `FileTime`, possibly fallback | Not an immutable business timestamp |
| `fileKey()` | Provider-defined identity, may be `null` | Not a global ID |

You can combine `attrs.isDirectory()` and `attrs.isHidden()` in the same expression, yet do not assume the hidden flag prevents a directory from being traversed or seen by programs; directory listing and reading remain governed by separate OS permissions and policies.

### 11.1. Reading Multiple Attributes Does Not Guarantee Whole-File Consistency

A previously read `attrs` object **does not update itself** when another writer modifies the file. The four DOS flags, size, and timestamps can change at different times. If you need to verify state after an update, **read again**. If an atomic multi-flag update is needed, individual setters **do not guarantee a transaction across all four flags**.

### 11.2. `fileKey` Does Not Replace DOS Flags

`fileKey` is provider-supplied identity info and may be `null`; DOS flags are state attributes. Never use the presence of a file key as proof that the DOS view is supported, and never think `setArchive` alters file identity.

## 12. Exceptions and Failure Modes

Cases to distinguish:

| Incident | Possible Symptom | Handling |
| --- | --- | --- |
| DOS view unsupported by provider | `view == null` or `supportsFileAttributeView == false`; typed/string APIs may throw `UnsupportedOperationException` | Explicit unsupported branch or halt mandatory feature |
| File deleted or path missing | `NoSuchFileException` / other `IOException` per provider | Verify operational context; do not treat as unsupported |
| Access denied | `AccessDeniedException`, `FileSystemException`, or `IOException` | Do not escalate privileges; record error |
| File system/device failure | `IOException` | Handle failure; do not report update success |
| Invalid path string before I/O | `InvalidPathException` (unchecked) | Handle at path-input boundary |
| Setter denied despite view being available | Usually `IOException`, per provider | Do not equate read support with write permission |
| Path changed between check and use | May observe different metadata or I/O error | Handle races/TOCTOU |
| Error restoring flags or deleting fixture | `IOException` during cleanup | Record fully; avoid losing the primary error |

**Classify accurately:** “no attribute view” differs from “insufficient permission to read metadata”. Those two cases should never collapse into a single boolean `false`.

### 12.1. Do Not Identify Exceptions by Message Strings

Do not write:

```java
if (ex.getMessage().contains("not supported")) {
    // ...
}
```

as a strategy to detect provider support: error messages vary by OS, locale, and implementation. This is **intentionally non-recommended code**. Prefer capability checks, `null` view checks, exception types, and structured info.

### 12.2. Catch Order When Policies Differ

To handle metadata read errors by specific type:

```java
try {
    DosFileAttributes attrs =
            Files.readAttributes(path, DosFileAttributes.class);
    System.out.println(attrs.isHidden());
} catch (java.nio.file.NoSuchFileException ex) {
    System.err.println("Required entry is missing");
    throw ex;
} catch (java.nio.file.AccessDeniedException ex) {
    System.err.println("Metadata access denied");
    throw ex;
} catch (java.io.IOException ex) {
    System.err.println("Filesystem I/O failure");
    throw ex;
}
```

This is **illustrative code inside a method declaring `throws IOException`**, after knowing the view is supported. Catch clauses order from specific subtypes to `IOException`. If you also want to distinguish `UnsupportedOperationException` (unchecked), handle it at an appropriate boundary rather than conflating it with `NoSuchFileException`.

### 12.3. Capability Checks Can Also Change

`FileStore` and file objects can change across mounts, virtual providers, or network systems. A capability check is not an eternal contract. In production code, still handle errors at the **actual read/write calls**, even when support checks succeeded.

## 13. DOS Metadata, Backups, and State Reliability

Modern backup systems typically care about:

- File contents and consistent reading.
- Size and modified time as heuristics.
- File identity or system records.
- Deduplication, snapshots, hashes, change lists, or journals.
- Permission and retention rules.

The DOS archive bit can serve as a **metadata signal**, yet does not carry all of that on its own. An application should not claim “file backed up” merely because `isArchive() == false`, or clear archive to “confirm backup success” without real commit and copy verification mechanisms.

Similarly, the DOS hidden flag does not mean a file cannot be listed; a privileged program can still read it. The system flag does not guarantee a file cannot be deleted. The readonly flag does not act as a comprehensive security boundary against high-privilege processes or differing file-system rules.

**When business logic requires exact state**, design business data with its own authoritative source; use DOS attributes in their proper place as file-system characteristics, not as the source of truth for all security policies.

## 14. Testing and Cross-Platform Concerns

### 14.1. Separating Unit Tests from Integration Tests

Getters and conditional branches can be tested with fakes or prepared fixtures. However, whether **a real file system supports the DOS view, updates flags, and permits symbolic link operations** must be verified on the deployment environment.

Different environments may have:

- Windows default file system supporting the DOS view.
- Mounted drives, network shares, or virtual providers with different rules.
- Some Unix environments or providers supporting a DOS attribute model even though the OS is not Windows.
- Systems without the DOS attribute view, where fallback branches must work.

**Do not write tests asserting `supported == true` or `supported == false` across all CI runners.** Document preconditions when testing a specific provider; for cross-platform tests, allow supported or unsupported branches based on runtime capability.

### 14.2. Do Not Assume Initial Flag Values

A test like:

```java
if (!attrs.isArchive()) {
    throw new AssertionError("new files must be archive");
}
```

is invalid as a cross-platform invariant, because the initial archive flag depends on provider, creation operation, and file-system policy. A better test:

1. Reads `original.isArchive()`.
2. If updates are permitted, calls `setArchive(!original.isArchive())`.
3. Reads back and verifies it changed.
4. Restores the old value in `finally`.
5. Never touches real files outside the fixture.

### 14.3. Why Not Force File Permissions to Simulate Errors?

Modifying ACLs or system permissions on shared files makes tests dangerous or flaky on CI. To test errors, use isolated temporary fixtures created by the program itself and run permission test cases in a controlled environment.

### 14.4. Caution When Testing Symbolic Links

Some environments require special privileges to create links or have providers lacking full `NOFOLLOW_LINKS` support. Basic demos should not require symlink creation to run. Run separate integration tests on machines and volumes that permit it, with explicit preconditions.

### 14.5. Example Helper Returning “Unsupported” Transparently

When only reading DOS attrs if available:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.DosFileAttributeView;
import java.nio.file.attribute.DosFileAttributes;
import java.util.Optional;

static Optional<DosFileAttributes> readDosIfSupported(Path path)
        throws IOException {
    DosFileAttributeView view = Files.getFileAttributeView(
            path, DosFileAttributeView.class);
    if (view == null) {
        return Optional.empty();
    }
    return Optional.of(view.readAttributes());
}
```

This is a **complete method to place in a class**, without mutating metadata and without catching and hiding `IOException`. `Optional.empty()` means **the view is unavailable**, not “all four flags are false”.

Note that if the task needs symbolic-link control, add `LinkOption.NOFOLLOW_LINKS` per policy. Some providers may supply the view yet fail to read due to permissions or errors: in that case `readAttributes()` throws `IOException` and the caller must know.

## 15. Common Misconceptions

| Misconception | Why It Is Wrong | Right Understanding |
| --- | --- | --- |
| “DOS attributes are a deprecated API in Java.” | NIO.2 interfaces remain supported and used when the file system provides the view | Use by capability, not by historical name |
| “Running on Windows means the DOS view is always present.” | Volumes/providers/mounts can vary | Check `FileStore` and attribute view |
| “Running on Unix means the DOS view definitely cannot exist.” | Support depends on provider, not just OS name | Probe at runtime |
| “Lack of DOS support means all flags are `false`.” | Unreadable; state is unknown | Separate unavailable from false |
| “`DosFileAttributes` is used to set flag values.” | It holds read results | Setters live on `DosFileAttributeView` |
| “Changing a flag through the view updates old `attrs` objects.” | `attrs` is a point-in-time read result | Call `readAttributes()` again |
| “The readonly flag is absolute security permission.” | ACLs, ownership, and providers govern permissions | Separate security from metadata |
| “The system flag grants admin privileges.” | Only DOS metadata | Never use as an authorization mechanism |
| “The hidden flag always equals filenames starting with `.`.” | Naming convention differs from attribute bit | Pin down the exact requirement |
| “`Files.isHidden` always equals `attrs.isHidden`.” | `Files.isHidden` is platform/provider-dependent | Do not swap unconditionally |
| “The archive bit proves a file was backed up.” | Carries no backup copy, timestamp, or validation info | Use a real backup system and business metadata |
| “`view != null` guarantees setters always succeed.” | Permissions, I/O errors, and file state still matter | Handle `IOException` |
| “`NOFOLLOW_LINKS` eliminates all races.” | File/link can change after query | Design safe access |
| “DOS view proves the file is definitely a regular file.” | View describes attributes; entry may be another type | Use `isRegularFile/isDirectory` |
| “`attrs.size()` is physical disk usage.” | Compression/sparse/metadata differ from logical byte size | Do not equate with disk allocation |
| “Changing all flags is a single transaction.” | Individual setters may complete partially | Design rollback and failure state |
| “Restoring always sets hidden/archive to false.” | Can erase the original state | Save and restore initial values |
| “Permission error equals unsupported.” | Two different failure classes | Do not swallow errors; branch cleanly |
| “Converting a path to `String` and fixing slashes solves providers.” | Loses file-system semantics | Keep `Path` and use NIO.2 APIs |
| “Tests should print fixed `fileKey` and timestamps.” | Depend on provider and clock | Test suitable invariants, avoid hardcoding |
| “A link's DOS flags always equal the target's flags.” | Depends on link following and provider support | Choose `LinkOption` explicitly |

## 16. Practice Exercises with Answers

### Exercise 1 — Detecting Support

Question: Which is more reliable to decide whether to read DOS flags for a `Path`: inspecting `os.name` or checking the view at runtime?

**Answer:** Check `FileStore.supportsFileAttributeView(DosFileAttributeView.class)` or obtain `Files.getFileAttributeView(path, DosFileAttributeView.class)` and check non-null. OS name does not reflect all volumes/providers.

### Exercise 2 — Fetching All Four Flags

Given `path` on a DOS-supporting file system, retrieve read-only, hidden, system, and archive.

**Answer:**

```java
DosFileAttributes attrs =
        Files.readAttributes(path, DosFileAttributes.class);
boolean readonly = attrs.isReadOnly();
boolean hidden = attrs.isHidden();
boolean system = attrs.isSystem();
boolean archive = attrs.isArchive();
```

These are statements inside a method handling `IOException`, after verifying DOS view support.

### Exercise 3 — Why Not Coerce Unsupported to False?

If `Files.getFileAttributeView(...)` returns `null`, is it reasonable to construct an object reporting `isHidden()==false` to continue?

**Answer:** No. `null` here means the view is unavailable. “Unknown because unsupported” differs from “read and observed hidden flag off”. Use `Optional.empty()` or a result type explicitly recording unavailability.

### Exercise 4 — Changing Hidden and Restoring

To test the setter on an isolated temp file, which sequence lowers the risk of losing initial metadata?

**Answer:** Read `oldHidden = view.readAttributes().isHidden()`, try `view.setHidden(!oldHidden)`, read back to verify, then `view.setHidden(oldHidden)` in `finally`. If restoration fails, record and handle `IOException`, never reporting false success.

### Exercise 5 — Permissions and Read-Only

If `attrs.isReadOnly() == false`, is `Files.write` guaranteed to succeed?

**Answer:** No. The DOS readonly flag does not cover all ACLs, access permissions, quotas, file locks, mount policies, or I/O errors. Actual writing must be attempted per contract and failures handled.

### Exercise 6 — Hidden and Leading Dot Names

A `.env` file on Unix may be considered hidden. Does that guarantee `DosFileAttributes.isHidden()==true`?

**Answer:** No. Leading-dot filename conventions and the DOS hidden flag are two different concepts. Moreover, that provider may not even supply a DOS view.

### Exercise 7 — What Does Archive Mean?

A program sees `attrs.isArchive() == false` and marks “backup succeeded”. Is that conclusion valid?

**Answer:** Insufficient basis. The archive bit does not verify backup location, timestamp, or integrity. To confirm backups, use state managed within the actual backup workflow and proper verification mechanisms.

### Exercise 8 — Why Re-Read `attrs`?

After `view.setArchive(true)`, does the `attrs` object fetched before the setter update automatically?

**Answer:** No. `DosFileAttributes` is a metadata observation at a point in time. Re-read with `view.readAttributes()` or `Files.readAttributes(...)` when the new state is needed.

### Exercise 9 — Link or Target?

If `path` is a symlink pointing to another file, why decide on `NOFOLLOW_LINKS` before reading flags?

**Answer:** Because you may want metadata of the **target** or of **the link entry itself**—two different questions. Exact behavior also depends on the provider; `NOFOLLOW_LINKS` also does not eliminate all race conditions.

### Exercise 10 — Which Value Can Be `null`?

Is `fileKey()` on DOS attributes guaranteed to always have a value?

**Answer:** No. Because `DosFileAttributes` extends `BasicFileAttributes`, `fileKey()` keeps the provider-defined contract and can be `null`. Do not force it into a numeric type or mandatory business ID.

### Exercise 11 — Typed vs. String-Based API

When retrieving all four flags and file type, should you choose `Files.readAttributes(path, DosFileAttributes.class)` or four separate `Files.getAttribute(path, "dos:...")` calls?

**Answer:** Typed `DosFileAttributes` is usually clearer, compiler-checked for getters, and includes basic attributes in the same object. String-based is useful when attribute names must be chosen dynamically, yet requires casting and string management. Both require DOS view support.

### Exercise 12 — Unsupported Environment

A utility only needs to display size and modified time when the DOS view is unavailable. How can it proceed?

**Answer:** Read `BasicFileAttributes` via `Files.readAttributes(path, BasicFileAttributes.class)` if the provider supports the basic group; display what is genuinely known. Do not fabricate DOS flag values.

### Exercise 13 — Size and Entry Type

A directory on a DOS-supporting provider reports `attrs.size() = 4096`. Can you conclude it holds exactly 4096 bytes of child file content?

**Answer:** No. `size()` is the provider-reported size for the **entry**; for directories, its meaning does not equate to the total size of child files. Computing tree totals requires traversing and summing per a separate contract.

### Exercise 14 — Tests on Windows and Unix

A test contains `assertTrue(store.supportsFileAttributeView(DosFileAttributeView.class))` and runs on every CI environment. Is that sound?

**Answer:** Not without provider preconditions. Cross-platform tests must allow the unsupported branch or run assertions requiring DOS only in controlled environments. Do not infer from OS name.

### Exercise 15 — Capability-Checking Code

Given `Path path`, write a method returning the DOS attributes read result or unavailability.

**Answer:**

```java
static java.util.Optional<DosFileAttributes> readIfAvailable(Path path)
        throws java.io.IOException {
    DosFileAttributeView view = Files.getFileAttributeView(
            path, DosFileAttributeView.class);
    return view == null
            ? java.util.Optional.empty()
            : java.util.Optional.of(view.readAttributes());
}
```

This is a **method to place in a class with appropriate imports**. If the view is available yet I/O fails, the exception propagates; never interpret an access error as “view unavailable”.

## 17. Checklist for Applying in Java Projects

- [ ] Determine whether the task truly needs **DOS flags** or only basic metadata/access permissions.
- [ ] Check view support at runtime on the **exact `Path` and `FileStore`**, never inferring from `os.name`.
- [ ] Distinguish **unsupported**, **flag false**, **I/O failure**, and **permission denied**.
- [ ] Use `DosFileAttributes` to read the four flags and `DosFileAttributeView` to set flags.
- [ ] Know `DosFileAttributes` extends `BasicFileAttributes` and use basic fields when needed.
- [ ] Do not confuse DOS read-only with ACLs or a write-permission guarantee.
- [ ] Do not confuse DOS hidden with leading-dot names or `Files.isHidden` across all providers.
- [ ] Do not treat the system flag as proof of OS ownership or admin privileges.
- [ ] Do not treat the archive bit as the source of truth for a backup system.
- [ ] Do not change flags on files/directories outside the application's management authority.
- [ ] When testing setters, save **old values**, restore in `finally`, and handle restoration errors.
- [ ] Do not assume updating multiple flags is an atomic transaction.
- [ ] When handling symbolic links, decide `NOFOLLOW_LINKS` explicitly and understand provider limits.
- [ ] Handle `IOException`/`UnsupportedOperationException` by proper type, not by message strings.
- [ ] Do not treat metadata snapshots as file locks or TOCTOU defenses.
- [ ] Use scoped temp files when testing hidden/archive changes; do not casually alter system/readonly flags.
- [ ] Test both supported and unsupported branches in environments with preconditions, without hardcoding the four initial flags.
- [ ] Document the Java baseline clearly: DOS attribute APIs date from Java 7; `Path.of` used in demos is from Java 11; examples run on JDK 17+.

## 18. Summary

**`DosFileAttributes`** is the current interface for reading **readonly, hidden, system, and archive** along with basic attribute fields **on supporting file systems/providers**. When flags must be changed, use **`DosFileAttributeView`** and its correspondingly named setters. Check `FileStore.supportsFileAttributeView` or retrieve the view via `Files.getFileAttributeView`, accept unsupported environments gracefully, and handle I/O errors even after capability checks succeed.

Never equate **DOS flags** with **ACLs/security permissions**, **verified backup state**, or **hidden filename conventions**. Reading metadata does not lock files or guarantee atomic snapshots; updating multiple flags is not a transaction. With Java 17+, probing support, reading typed attributes, toggling flags on temp files, and restoring initial state enables writing practical, cross-platform file-management software with minimal side effects. These Java NIO.2 principles from Java 7 remain completely relevant in modern Java systems.