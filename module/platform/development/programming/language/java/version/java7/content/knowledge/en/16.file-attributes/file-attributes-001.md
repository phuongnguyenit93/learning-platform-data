# Reading File Metadata with `BasicFileAttributes` in Java

## 1. Why Read File Attributes?

In a Java program, we do not always need to read the **contents** of a file. Many tasks only need to know:

- Does a path point to a **regular file**, a **directory**, a **symbolic link**, or another kind of entry?
- What is the reported data size in **bytes**?
- When was the file last modified? Can the file system provide last access and creation timestamps?
- Is there a file identifier provided by the file-system provider?
- When traversing thousands of entries, can multiple basic pieces of information be retrieved with **a single attribute request** instead of calling multiple separate helpers?

Java NIO.2 provides the **`java.nio.file.attribute.BasicFileAttributes`** interface and the **`Files.readAttributes`** method to query the metadata of a file-system object:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

Path path = Path.of("data", "report.bin");
BasicFileAttributes attrs =
        Files.readAttributes(path, BasicFileAttributes.class);
```

This is an **illustrative snippet inside a method that handles `IOException`**. `Path.of` has existed since Java 11; if syntax compatibility with Java 7 is needed, use `Paths.get("data", "report.bin")`. The `BasicFileAttributes` and `Files.readAttributes(Path, Class, LinkOption...)` APIs have existed since **Java 7** and remain current in modern Java.

**Key point:** `Path` is a value representing a location; `BasicFileAttributes` contains information observed from the **file system at query time**, not the file contents and not a guarantee that the object will remain unchanged afterward.

This lesson focuses specifically on **reading metadata with `BasicFileAttributes`**: how to retrieve the data, the meaning of each field, the impact of symbolic links, portability, and common pitfalls; Java 17+ examples are runnable and verified.

## 2. Four Components to Distinguish

| Component | Role | Example |
| --- | --- | --- |
| `Path` | A path value belonging to a `FileSystem` | `Path.of("data", "a.bin")` |
| `Files` | Methods for accessing, creating, reading, writing, deleting, and querying attributes | `Files.readAttributes(...)` |
| `BasicFileAttributes` | A **read-only** interface representing basic file attributes | `attrs.size()`, `attrs.lastModifiedTime()` |
| `FileSystem` / provider | File-system rules: paths, symbolic links, timestamp precision, metadata availability | Default file system or another provider |

The call:

```java
BasicFileAttributes attrs =
        Files.readAttributes(path, BasicFileAttributes.class);
```

**performs metadata I/O**; the file may not exist or access may be denied, so the method can throw `IOException`. Conversely, `Path.of("data", "a.bin")` only creates a path value; it does not create a file or read metadata on its own.

`BasicFileAttributes` has no methods for writing contents or updating all attributes. You cannot call `attrs.setSize(...)` or mutate `attrs.lastModifiedTime()` to modify a file. If you need to set the modification time, separate APIs such as `Files.setLastModifiedTime` and appropriate file-attribute views exist, subject to provider support.

### 2.1. Metadata Is Not Content

An image file may have:

```text
name: avatar.png
type: regular file
size: 12345 bytes
lastModifiedTime: 2026-...
content: [binary bytes of the image]
```

`BasicFileAttributes` provides the file type, length, and timestamps, **not the image's byte array**. If bounded small content is needed, `Files.readAllBytes` can be used; for large content, use streams. The two groups of operations have different semantics and costs.

### 2.2. Metadata Is Determined by the File System

The same `BasicFileAttributes` interface can retrieve information from a local file system, external drive, network share, or another provider. Do not assume every system supports a **true creation time**, the same timestamp precision, or the same file key format.

## 3. Typed `Files.readAttributes` Call

The most common way to read:

```java
BasicFileAttributes attrs =
        Files.readAttributes(path, BasicFileAttributes.class);
```

Required arguments:

- `path`: the `Path` object we want to observe.
- `BasicFileAttributes.class`: selects the basic attribute interface type.
- Optional `LinkOption...` parameter: specifies whether to follow symbolic links; by default **follows symbolic links** when applicable.

Full method declaration:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static BasicFileAttributes readBasic(Path path) throws IOException {
    return Files.readAttributes(path, BasicFileAttributes.class);
}
```

This is a **complete Java method to place inside a class**. It does not catch and swallow `IOException`, so the caller decides whether to retry, report an error, skip an optional entry, or stop the task.

### 3.1. Why Choose `BasicFileAttributes.class`?

The return type is an object implementing the `BasicFileAttributes` interface. You can access standard methods with **compile-time type checking**:

```java
long bytes = attrs.size();
boolean isFile = attrs.isRegularFile();
boolean isDir = attrs.isDirectory();
```

That is the **typed** API. In addition, `Files.readAttributes(path, "basic:size,lastModifiedTime")` has an overload taking a string of attribute names and returning `Map<String,Object>`. The string overload is useful when fields must be chosen dynamically, but requires handling keys/types at runtime. For tasks needing the **basic attribute group**, the `BasicFileAttributes.class` overload is usually clearer and less prone to casting errors.

### 3.2. Reading Multiple Fields Does Not Guarantee an Atomic Snapshot

`Files.readAttributes` can reduce calling separate individual APIs, but **there is no absolute guarantee that all fields are read atomically at the exact same instant** across every provider. Another process may be modifying the file, and the read may use multiple underlying operations depending on the system.

Therefore:

- “I read `attrs`” **does not mean** “the file is locked”.
- `attrs.size()` is the value observed during that read, not the size forever after.
- Metadata inside the `attrs` object does not automatically update when the file changes.
- If fresh state is needed, call `Files.readAttributes` again or use an appropriate synchronization/snapshot mechanism.

## 4. Methods of `BasicFileAttributes`

The interface provides the following standard group of methods:

| Method | Return Type | Meaning |
| --- | --- | --- |
| `isRegularFile()` | `boolean` | Object is identified as a **regular file** |
| `isDirectory()` | `boolean` | Object is identified as a **directory** |
| `isSymbolicLink()` | `boolean` | Object is identified as a **symbolic link** |
| `isOther()` | `boolean` | Object is of another kind, not one of the three common types above |
| `size()` | `long` | Size reported by the file system, **in bytes** |
| `lastModifiedTime()` | `FileTime` | Last modification time according to the provider |
| `lastAccessTime()` | `FileTime` | Last access time according to the provider |
| `creationTime()` | `FileTime` | Creation time according to the provider, or a fallback value when unsupported |
| `fileKey()` | `Object` | Provider-supplied file identifier, which may be `null` |

This is **basic** metadata. Attributes such as owner, POSIX permissions, ACLs, or OS-level read/write permissions **are not methods of `BasicFileAttributes`**; retrieving them requires using appropriate views/APIs when supported by the provider.

### 4.1. Reading File Type

```java
if (attrs.isRegularFile()) {
    System.out.println("regular file");
} else if (attrs.isDirectory()) {
    System.out.println("directory");
} else if (attrs.isSymbolicLink()) {
    System.out.println("symbolic link");
} else if (attrs.isOther()) {
    System.out.println("other filesystem entry");
}
```

This is an illustrative snippet when the `attrs` variable has already been read. Do not infer that merely having a `.txt` or `.jpg` extension means an entry is a regular file; the file name does not determine the entry type.

**Important:** Under the **default symbolic-link-following** mode, `attrs.isRegularFile()` can be `true` when `path` points to a symlink whose target is a regular file. To query the **link entry itself**, use `NOFOLLOW_LINKS` (Section 7).

### 4.2. Size in Bytes

```java
long bytes = attrs.size();
```

`size()` returns the number of bytes reported by the file system for the entry, not the character count of a Java string and not the memory footprint of the `Path` object.

For a **regular file**, the result is typically the file size in bytes. For a **directory**, a **symbolic link when not followed**, or special file types, the value may not mean “number of sequentially readable content bytes”, and exactness depends on the file system/provider. Do not treat `attrs.size()` of every entry type as a reliable payload length.

### 4.3. Time Metadata

```java
java.nio.file.attribute.FileTime modified =
        attrs.lastModifiedTime();
java.nio.file.attribute.FileTime accessed =
        attrs.lastAccessTime();
java.nio.file.attribute.FileTime created =
        attrs.creationTime();
```

These three methods return `FileTime` objects, **not** `java.util.Date`. Do not use legacy `Date` unnecessarily; in modern Java, `FileTime.toInstant()` helps work with `java.time.Instant`.

Keep in mind: a file system may **not support** access/creation times or may only support limited resolution. When unsupported, a provider may return a **default or fallback value**; `creationTime()` is not infallible proof of when a user “created a file” on every device.

### 4.4. Provider File Identifier

```java
Object key = attrs.fileKey();
if (key != null) {
    System.out.println("provider supplied a file key");
}
```

`fileKey()` returns a provider-specific `Object`, **which may be `null`**. Do not unconditionally cast it to `Long`/`String` or store `key.toString()` as a cross-platform ID.

A file key can be helpful for distinguishing objects or detecting cycles in certain file-system traversals. However, it is not a global UUID, is not guaranteed to exist, is not a business document ID, and may change or be reused when an object is deleted or replaced.

## 5. Practical Case: Bytes, UTF-16, and Unicode Code Points Differ

An example can expose the mistake of using `String.length()` as file size.

Suppose the content is `A😀B`, written in UTF-8. It has:

- **3 Unicode code points:** `A`, smiling face emoji, `B`.
- **4 UTF-16 units** in Java's `String.length()` (the emoji uses a surrogate pair).
- **6 UTF-8 bytes** on disk: `A` = 1 byte, emoji = 4 bytes, `B` = 1 byte.

```java
import java.nio.charset.StandardCharsets;

String content = "A\uD83D\uDE00B";
int units = content.length();                        // 4
int points = content.codePointCount(0, units);       // 3
int utf8Bytes = content.getBytes(StandardCharsets.UTF_8).length; // 6
```

This is an illustrative snippet that can be placed inside a method. When that content is written **exactly** in UTF-8 with no extra header or other bytes, `BasicFileAttributes.size()` on the newly created file will report **6 bytes** on standard providers.

### Why Use `long`?

Files can be larger than the `int` limit. `size()` returns `long`, allowing large sizes to be represented without `int` overflow. However, that **does not mean** every large file can be read into a single `byte[]`; Java arrays still have size and memory limits.

For large content, use streaming or an appropriate file channel; do not call `Files.readAllBytes` on a multi-gigabyte file just because `size()` holds a large value.

### Logical Size vs. Occupied Disk Space

`attrs.size()` is not the canonical way to ask for the exact **physical blocks occupied on disk**; a file system may compress, use sparse files, deduplicate, or use other allocation mechanisms. Separate:

- **Logical size in bytes:** observed via `BasicFileAttributes.size()`.
- **Actual storage consumption:** depends on the file system, not directly inferred from `size()`.
- **Text/string length:** depends on encoding and character counting rules.

## 6. `FileTime`: Reading Modification, Access, and Creation Times

### 6.1. `lastModifiedTime()`

`lastModifiedTime()` describes the last modification timestamp according to metadata returned by the provider. Use it when an application needs to display “last modified”, perform preliminary indexing, or decide whether to re-check a file.

```java
import java.time.Instant;
import java.nio.file.attribute.BasicFileAttributes;

static Instant modifiedInstant(BasicFileAttributes attrs) {
    return attrs.lastModifiedTime().toInstant();
}
```

This is a **complete method to place in a class**. `Instant` represents a point on the timeline, independent of display time zone. When local time display is needed, use `ZoneId` and a formatter at the UI layer; do not assume printed timestamp strings will match if files are created at different instants.

### 6.2. `lastAccessTime()`

`lastAccessTime()` is the last access timestamp **if the system supports and updates it**. Some file systems or performance-oriented configurations delay or restrict access-time updates. Therefore, you cannot conclude “the file was never accessed” merely because the value did not change during a short test.

### 6.3. `creationTime()`

`creationTime()` represents the creation time **when supported by the provider**. Not every file system records a creation timestamp with the same meaning; Java may receive a fallback value under the API contract. Copying or restoring a file from backup can also change timestamps in ways users might not expect.

**Do not design critical legal or business rules relying solely on the file system's `creationTime()`.** If an application needs the creation timestamp of a business record, it should generally store a separate `createdAt` field in a trusted database under a controlled recording workflow.

### 6.4. Resolution and Comparison

Two files written close together do not necessarily have distinct timestamps: a provider may round or record only to a certain granularity. When updating a file, a new `lastModifiedTime()` is also not a 100% reliable mechanism for detecting every content change.

To check contents more accurately, consider byte comparison, hashes/digests, and a consistent reading workflow; **size + timestamp** is usually only a heuristic to skip unnecessary work in caches or indexers, not a content-verification signature.

### 6.5. Do Not Try to Modify Metadata Only Through the Read Object

`BasicFileAttributes` is a **read** interface. The returned `FileTime` is an informational value; computing `modified.toInstant()` or keeping references in your program **does not update the file**.

When you actually need to change the last modification time:

```java
Files.setLastModifiedTime(path,
        java.nio.file.attribute.FileTime.fromMillis(0L));
```

This is an illustration inside a method declaring `throws IOException`; use it only on **files the application is authorized to modify**. File systems can have different timestamp resolutions and ranges, and setting the time may also be rejected. Do not modify metadata of user files merely to “test the API”.

## 7. Symbolic Links: Follow Links by Default or Read the Link Itself?

The question “is this a file or a symlink?” cannot be answered accurately without considering **`LinkOption`**.

### 7.1. Default: Follow Symbolic Links When Applicable

```java
BasicFileAttributes followed =
        Files.readAttributes(path, BasicFileAttributes.class);
```

When `path` is a valid symbolic link pointing to a regular file, by default `followed` can provide attributes of the **target object**, and `followed.isRegularFile()` is `true`. Do not assume `followed.isSymbolicLink()` will also be `true` merely because the initial **path** traverses a symlink.

### 7.2. Do Not Follow Symbolic Links: `NOFOLLOW_LINKS`

```java
import java.nio.file.LinkOption;

BasicFileAttributes linkItself =
        Files.readAttributes(path, BasicFileAttributes.class,
                LinkOption.NOFOLLOW_LINKS);
```

Here the provider is asked to read attributes of **the symbolic link entry itself** when the path represents a link. If it is a regular symbolic link, `linkItself.isSymbolicLink()` can be `true`.

| Scenario | Default Read | Read with `NOFOLLOW_LINKS` |
| --- | --- | --- |
| `path` is a regular file | File attributes | File attributes |
| `path` is a normal directory | Directory attributes | Directory attributes |
| `path` is a symlink to a file | Usually target file attributes | Usually link attributes |
| `path` is a symlink to a directory | Usually target directory attributes | Usually link attributes |
| `path` is a broken symlink (missing target) | May fail due to missing target | May read the link itself if provider supports it |

**Do not assume every OS grants permission to create symbolic links or every file-system provider supports the same behavior.** In some environments, creating symlinks requires specific privileges; therefore the standalone program in Section 12 does not force symlink creation to keep tests stable.

### 7.3. Symlink Size Is Not Target File Size

When using `NOFOLLOW_LINKS`, the `size()` of a symbolic link (if reported by the provider) may be the representation size of the link, **not the content size of the file the link points to**. Do not use that size as a quota check for the target content when opening through the link later.

### 7.4. Security: `NOFOLLOW_LINKS` on Metadata Reads Is Not a Complete Sandbox

A call:

```java
BasicFileAttributes checked =
        Files.readAttributes(candidate, BasicFileAttributes.class,
                LinkOption.NOFOLLOW_LINKS);
```

only observes the object's metadata at the time of the call. It **does not lock** the object. If another process has permission to alter directories or links between checking and opening the file, the system still faces a *time-of-check to time-of-use* (TOCTOU) risk. When paths come from untrusted input, design root containment, permissions, symlink handling, file-opening mechanisms, and threat models; do not treat a single metadata check as comprehensive protection.

## 8. `fileKey()`: Useful, but Not a Business ID

`BasicFileAttributes.fileKey()` returns an object used by the **file-system provider** to describe a file identifier, or returns `null` when no suitable key is available.

```java
Object key = attrs.fileKey();
if (key == null) {
    System.out.println("No provider file key");
} else {
    System.out.println("Provider key present");
}
```

This snippet is illustrative inside a method that has `attrs`.

Some systems may use components such as device/inode or an internal file ID; however, application code **must not cast the value to a provider-specific type** to build general cross-OS logic.

### Things You Must Not Infer from a File Key

- Do not assume it is **always non-`null`**.
- Do not assume every file in every provider has a **permanently unique** key.
- Do not assume the key stays unchanged after a file is deleted and recreated with the same name.
- Do not use `key.toString()` as an immutable ID across machines, backups, or storage migrations.
- Do not use `fileKey` as a substitute for authorization or reliable file identification in all situations.

If the requirement is “do two paths currently point to the same file?” and file-system access is permitted, `Files.isSameFile(a,b)` is more appropriate than comparing file keys yourself without knowing provider rules. `Files.isSameFile` can perform I/O and throw `IOException`; its result is likewise tied only to the state at check time.

### Why Is `fileKey` Still Useful?

In a directory-tree traversal tool with symbolic links, a file key can help recognize whether a directory has already been visited during a scan; some traversal implementations use equivalent information to detect cycles. However, when keys are absent, a different mechanism or strategy is needed. Do not assume `fileKey` always solves the entire link-cycle problem or scan consistency problem.

## 9. Comparing `readAttributes` with `Files.size`, `isRegularFile`, and `getLastModifiedTime`

Java provides helpers to quickly read **a single** attribute:

```java
long size = Files.size(path);
boolean regular = Files.isRegularFile(path);
java.nio.file.attribute.FileTime modified =
        Files.getLastModifiedTime(path);
```

These statements are illustrative code with `path` of type `Path` and `IOException` handling as needed.

| Need | Convenient API | Caveat |
| --- | --- | --- |
| Need only a file's size | `Files.size(path)` | Can fail with I/O error; value is a current observation |
| Only asking “is it a regular file?” | `Files.isRegularFile(path)` | `false` does not prove the file definitely does not exist; access errors can yield `false` |
| Need only last modification time | `Files.getLastModifiedTime(path)` | Resolution depends on the provider |
| Need **multiple fields together** | `Files.readAttributes(path, BasicFileAttributes.class)` | Does not guarantee an atomic snapshot or reduced I/O on every provider |
| Need metadata of the symlink itself | `readAttributes(..., NOFOLLOW_LINKS)` | Understand link policy and races |
| Need POSIX owner/permissions/ACL | Other supported attribute views | Not present in `BasicFileAttributes` |

**No single API is always better in every situation.** If only the size is needed, `Files.size` is concise. If size, file type, and multiple timestamps are needed in the same code block, `BasicFileAttributes` is clearer because values are grouped and strongly typed.

### Conditional Performance Benefit

Querying multiple attributes in one call can reduce round trips and makes sense with file systems and network providers. However, do not claim that it **always** issues only a single system call. A provider owns implementation details and may read attributes using multiple operations.

Performance optimization should be measured on the real target system: many files on a network share have a very different profile from many files on a local SSD.

## 10. Handling Exceptions When Querying Metadata

A metadata-reading call can fail:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static BasicFileAttributes requiredAttributes(Path path)
        throws IOException {
    return Files.readAttributes(path, BasicFileAttributes.class);
}
```

In Java NIO.2, common exceptions include:

| Type | Example Scenario | Handling Hint |
| --- | --- | --- |
| `NoSuchFileException` | Path or link target no longer exists | If required data, report failure; if an optional entry vanished, may skip per contract |
| `AccessDeniedException` | File system denies reading metadata | Record operation, check permission policy, do not escalate privileges |
| `FileSystemException` | Other provider/file-system error | Inspect path/reason info (may be `null`) in controlled logs |
| `IOException` | General I/O error | Preserve cause, handle per policy, and do not assume a specific subclass |
| `InvalidPathException` | Invalid name string when creating `Path` | Unchecked error at path-parsing step, not an `IOException` from `readAttributes` |

Specific subclasses **are not guaranteed to appear identically across every provider**. Do not write logic that parses `exception.getMessage()`, as messages vary by OS/locale or may contain private paths.

### Example Handling an Optional File

```java
import java.nio.file.NoSuchFileException;

try {
    BasicFileAttributes attrs =
            Files.readAttributes(path, BasicFileAttributes.class);
    System.out.println(attrs.size());
} catch (NoSuchFileException ex) {
    System.out.println("Optional file disappeared");
}
```

This is an **illustrative snippet inside a method that may throw other `IOException`s**. You should not catch all `IOException` and treat every failure as “file disappeared”, because lacking permission to read metadata or device failure is not equivalent to a missing file.

### Avoid “Check-Then-Act”

```java
if (Files.exists(path)) {
    BasicFileAttributes attrs =
            Files.readAttributes(path, BasicFileAttributes.class);
}
```

The code above can still fail between the two lines if the file is deleted or permissions change. If the goal is to read metadata, call `readAttributes` and handle errors **at the real operation itself**. `Files.exists` is merely an extra observation, not a lock or guarantee for the subsequent call.

## 11. Applying to Tree Traversal with `FileVisitor`

`Files.walkFileTree` from Java 7 pairs well with `BasicFileAttributes`. When traversal visits a file, the `visitFile` callback already receives the metadata:

```java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;

static long totalRegularBytes(Path root) throws IOException {
    final long[] sum = {0L};

    Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
        @Override
        public FileVisitResult visitFile(Path file,
                                         BasicFileAttributes attrs) {
            if (attrs.isRegularFile()) {
                sum[0] = Math.addExact(sum[0], attrs.size());
            }
            return FileVisitResult.CONTINUE;
        }

        @Override
        public FileVisitResult postVisitDirectory(Path dir,
                                                   IOException exc)
                throws IOException {
            if (exc != null) throw exc;
            return FileVisitResult.CONTINUE;
        }
    });
    return sum[0];
}
```

This is a **complete method to place in a class**; there is no need to call `Files.readAttributes` a second time for each file in `visitFile`, because the callback already receives `BasicFileAttributes`. It sums the logical sizes of entries recognized as regular files during the traversal.

Important limitations:

- The sum `sum[0]` is **not** “occupied disk space”. Hard links, sparse files, or deduplication can make the sum differ from physical space used.
- Files can change during the scan; the sum is not a strictly consistent snapshot.
- If an entry fails during traversal, `SimpleFileVisitor` reports the error by default; a best-effort program can handle `visitFileFailed` separately, but must mark the result as incomplete.
- `Math.addExact` surfaces `long` addition overflow as an exception instead of silently wrapping around.
- Symlinks are not followed by default when using `walkFileTree(root, visitor)`. If `FOLLOW_LINKS` is enabled, link-cycle risks and counting implications must be accounted for.

In a high-integrity file-scanning system, you may also need to manage permissions, symbolic-link policies, quotas, retries, and partial status.

## 12. Complete Java 17+ Program: Reading File Type, Byte Size, Timestamps, and Missing-File Error

The following program creates a temporary directory and a `sample.txt` file containing **`A😀B`**. It:

1. Writes a new file in UTF-8, without touching any existing user files.
2. Reads `BasicFileAttributes` of the regular file and the directory.
3. Reads the file's metadata again with `LinkOption.NOFOLLOW_LINKS` (for a **regular file**, the file type does not change).
4. Compares `size()` with UTF-8 byte count, `Files.size`, `String` length, and Unicode code-point count.
5. Verifies that the `FileTime` getters return timestamp objects, **without depending** on specific clock values.
6. Attempts to read metadata of a nonexistent file and catches `NoSuchFileException`.
7. Deletes temporary resources in `finally`.

Create **`BasicFileAttributesDemo.java`**:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.nio.file.attribute.BasicFileAttributes;
import java.nio.file.attribute.FileTime;

public final class BasicFileAttributesDemo {
    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("basic-attrs-");
        Path file = root.resolve("sample.txt");
        String content = "A\uD83D\uDE00B";

        try {
            Files.writeString(file, content, StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);
            BasicFileAttributes attributes =
                    Files.readAttributes(file, BasicFileAttributes.class);
            BasicFileAttributes noFollow =
                    Files.readAttributes(file, BasicFileAttributes.class,
                            LinkOption.NOFOLLOW_LINKS);
            BasicFileAttributes directory =
                    Files.readAttributes(root, BasicFileAttributes.class);

            long utf8Length =
                    content.getBytes(StandardCharsets.UTF_8).length;
            FileTime modified = attributes.lastModifiedTime();

            check(attributes.isRegularFile(), "expected regular file");
            check(!attributes.isDirectory(), "file not directory");
            check(!attributes.isSymbolicLink(), "file not symlink");
            check(!attributes.isOther(), "file not other");
            check(directory.isDirectory(), "expected directory");
            check(attributes.size() == utf8Length, "byte size");
            check(attributes.size() == Files.size(file), "size comparison");
            check(noFollow.isRegularFile(),
                    "regular file without following");
            check(utf8Length == 6, "UTF-8 byte count");
            check(content.length() == 4, "UTF-16 units");
            check(content.codePointCount(0, content.length()) == 3,
                    "Unicode code points");
            check(modified != null && attributes.creationTime() != null
                    && attributes.lastAccessTime() != null,
                    "timestamp objects");

            System.out.println("file regular = "
                    + attributes.isRegularFile());
            System.out.println("file directory = "
                    + attributes.isDirectory());
            System.out.println("file symbolic link = "
                    + attributes.isSymbolicLink());
            System.out.println("file other = "
                    + attributes.isOther());
            System.out.println("directory directory = "
                    + directory.isDirectory());
            System.out.println("size bytes = " + attributes.size());
            System.out.println("UTF-16 units = " + content.length());
            System.out.println("Unicode code points = "
                    + content.codePointCount(0, content.length()));
            System.out.println("size matches Files.size = "
                    + (attributes.size() == Files.size(file)));
            System.out.println("NOFOLLOW regular = "
                    + noFollow.isRegularFile());
            System.out.println("time objects non-null = "
                    + (modified != null
                    && attributes.creationTime() != null
                    && attributes.lastAccessTime() != null));

            Path missing = root.resolve("missing.txt");
            try {
                Files.readAttributes(missing, BasicFileAttributes.class);
                throw new AssertionError("expected missing file exception");
            } catch (NoSuchFileException expected) {
                System.out.println("missing metadata = "
                        + expected.getClass().getSimpleName());
            }
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(root);
        }
        System.out.println("cleanup = done");
    }
}
```

Compile and run with **JDK 17 or higher**:

```bash
javac --release 17 -Xlint:all -Werror -encoding UTF-8 BasicFileAttributesDemo.java
java BasicFileAttributesDemo
```

**Exact stdout verified on the default Windows file system:**

```text
file regular = true
file directory = false
file symbolic link = false
file other = false
directory directory = true
size bytes = 6
UTF-16 units = 4
Unicode code points = 3
size matches Files.size = true
NOFOLLOW regular = true
time objects non-null = true
missing metadata = NoSuchFileException
cleanup = done
```

### 12.1. Why Does Output Not Print Actual Timestamps?

File creation/modification times depend on runtime, clock precision, and the provider. Printing `lastModifiedTime()` and using a fixed ISO string as expected output would make unit tests flaky. The program only verifies that **timestamp objects are present**, while precision and semantics are separate concerns evaluated per provider.

### 12.2. Why Not Print `fileKey()`?

File key values differ across Windows, Linux, and network file systems, and may be `null`. Printing them directly would make output unstable. Section 8 explains **nullability checks and usage policy** instead of asserting a hypothetical result.

### 12.3. Why Is `size bytes = 6` While `UTF-16 units = 4`?

The content is `A😀B`, encoded in UTF-8. `BasicFileAttributes` returns the number of **bytes in the file**, while Java `String.length()` returns the number of **UTF-16 code units**; the emoji corresponds to two code units but four UTF-8 bytes. This is not a bug in file-system metadata.

### 12.4. Why Use `NOFOLLOW_LINKS` on a Regular File?

The example can run **without requiring symlink-creation privileges**. `NOFOLLOW_LINKS` on a regular file still returns regular-file attributes. To verify the difference on a real symbolic link, use a separate integration test in an environment that permits creating links.

### 12.5. Why Is `NoSuchFileException` Checked?

Reading attributes is an I/O operation: `missing.txt` does not exist, so the default provider in the test throws `NoSuchFileException`. This test avoids confusing `Files.readAttributes` with a method that only parses a `Path` name. On other providers, the `IOException` subtype may differ, so production code still needs a fallback.

### 12.6. Limitations and Cleanup

The code creates and deletes **only the temporary directory it created**, never arbitrary user files. If temporary directory access is denied, the disk is full, or an external actor interferes, the program can raise `IOException`—which is a normal I/O environment condition. `finally` attempts to clean up created resources within scope, but cannot recover from every file-system deletion failure.

## 13. Practical Metadata Use Cases

### 13.1. Checking Entry Type Before Processing

An application that accepts only regular files:

```java
BasicFileAttributes attrs =
        Files.readAttributes(input, BasicFileAttributes.class,
                LinkOption.NOFOLLOW_LINKS);
if (!attrs.isRegularFile()) {
    throw new IOException("Expected a regular file entry");
}
```

This is an illustrative snippet inside a method with `Path input` and appropriate imports. It **classifies the entry** according to metadata at check time; if the input is untrusted, the check does not replace opening the file safely because the file can change between the two instants.

### 13.2. Small-File Filter Before Reading Content

```java
long threshold = 1024 * 1024;
BasicFileAttributes attrs =
        Files.readAttributes(input, BasicFileAttributes.class);

if (attrs.isRegularFile() && attrs.size() <= threshold) {
    // Only a branch-selection policy; still must handle file changes.
}
```

The **1 MiB** limit is only an application-chosen example, not a mandatory JDK optimization rule. If safe memory bounds are required against adversarial input, control the **actual bytes read** rather than relying solely on previously observed `size()`.

### 13.3. Metadata-Based Cache or Indexer

You can store `path`, `attrs.size()`, and `attrs.lastModifiedTime()` to judge whether a file **may** have changed. However, due to timestamp resolution, backup restoration, same-size content edits, or file replacement, **unchanged size and modified time** do not guarantee identical contents.

If business logic requires accuracy, use content/digests and a consistent reading workflow. Do not use `creationTime` or `fileKey` as permanent proof of an application record's identity.

### 13.4. Directory Statistics

When using `walkFileTree` and `visitFile(Path, BasicFileAttributes)`, you can count regular files, sum logical bytes, and classify file types without calling `Files.readAttributes` separately for every entry. If traversal skips branches due to quota or errors, the report must carry a **partial** status rather than claiming a complete inventory.

### 13.5. Watching for Changes

`BasicFileAttributes` is a **single read**, not a subscription or file watcher. If you need notifications when files change, consider `WatchService` or an equivalent watching mechanism, while still designing metadata re-reads, coalesced/dropped events, and concurrency handling. Do not expect an old `attrs` object to update its fields automatically when a file is edited.

## 14. Safety and File-System State Races

### 14.1. Metadata Is Only an Observation at One Moment

```java
BasicFileAttributes attrs =
        Files.readAttributes(path, BasicFileAttributes.class);

if (attrs.isRegularFile()) {
    byte[] bytes = Files.readAllBytes(path);
}
```

This is illustrative code inside a method declaring `throws IOException`. Between the two calls, another process could **replace the file with a directory/symlink**, delete the file, or alter its contents. Checking `isRegularFile()` does not guarantee `readAllBytes` will read the same object.

With trusted internal data, this pattern can be useful as a reasonable condition. With **untrusted paths or adversarial actors**, design proper permission, root, symlink, file-opening, and ownership controls rather than treating a metadata pre-check as a security barrier.

### 14.2. When an Object Changes Between Metadata Reads

Two calls to `Files.readAttributes` can return different results. For instance, the size at check time may differ from the size at processing time—this is normal on a changing file system, not necessarily a `BasicFileAttributes` bug.

If an application needs a consistent snapshot for backup, it must rely on synchronization, file-system snapshots, or a designed verification strategy. A metadata object does not isolate or lock data on disk.

### 14.3. Metadata and Access Permissions

Do not infer that simply because metadata is readable, the program also has permission to read the file's **contents** or write to that directory. Permissions can differ; OS policies, ACLs, mounts, or providers may deny one operation even though an earlier one succeeded.

When returning errors to the UI, do not expose server absolute paths or stack traces to arbitrary users. Messages should state the failed operation at a safe level; controlled technical logs can include the exception name, operation/correlation ID, and path data masked per policy.

## 15. Common Pitfalls

| Mistake | Problem | Fix |
| --- | --- | --- |
| Confusing `Path.of` with reading metadata | `Path` is only a name value | Call `Files.readAttributes` and handle I/O |
| Using `String.length()` to measure UTF-8 file size | Counts UTF-16 units, not bytes | Use `attrs.size()` or actual encoded byte count |
| Treating `size()` of a directory/link as file content bytes | Does not share regular-file semantics | Check entry type and provider contract |
| Assuming `readAttributes` is always an atomic snapshot | Provider may read fields in multiple steps | Handle mutating files and synchronize when needed |
| Assuming `lastAccessTime()` updates after every read | File system may delay or disable updates | Check environment capabilities |
| Treating `creationTime()` as always the true creation date | Provider may return a fallback | Store a separate business `createdAt` if needed |
| Comparing timestamps using local time strings without timezone | Error-prone across formats/zones/resolution | Use `FileTime`/`Instant`, format at UI |
| Using `fileKey().toString()` as a global ID | May be `null`, reused, provider-dependent | Use a dedicated business ID |
| Forgetting `NOFOLLOW_LINKS` when checking if an entry is a symlink | Default may follow link to target | Call `readAttributes(..., NOFOLLOW_LINKS)` |
| Thinking `NOFOLLOW_LINKS` completely prevents TOCTOU | File may change after check | Design safe file opening and ownership |
| Thinking `Files.isRegularFile(path) == false` means no file exists | Metadata may be indeterminable | Handle `readAttributes`/`IOException` when reason matters |
| Catching `IOException` and reporting “file missing” | Many I/O errors differ from missing files | Distinguish subclasses and keep fallback |
| Calling `Files.exists` first and ignoring read exceptions | Race between the two calls | Handle exceptions at the actual operation |
| Using `size + modifiedTime` as a content-integrity hash | File may change while metadata matches | Compare contents/hash when accuracy matters |
| Calling `readAllBytes` just because current `size` is small | File can grow, heap is bounded | Use streaming and actual read quotas |
| Re-reading attrs per file inside `visitFile` when callback provides them | Redundant I/O or observing two instants | Use the provided `BasicFileAttributes attrs` |
| Testing `creationTime` against a fixed point after file creation | Time depends on OS/clock | Check types/relationships, test provider separately |
| Casting `fileKey` to Windows/Linux internal types | Unportable code | Use `Object` interface and check for `null` |
| Treating metadata access permission as content access permission | Read/write policies differ | Handle permissions at actual I/O |

## 16. Practice Exercises and Answers

### Exercise 1 — Reading Two Metadata Fields

Retrieve the file type and size from `Path path` in a single typed API call.

**Answer:**

```java
BasicFileAttributes attrs =
        Files.readAttributes(path, BasicFileAttributes.class);

boolean regular = attrs.isRegularFile();
long sizeBytes = attrs.size();
```

Place inside a method with `Path path` and `throws IOException`. `sizeBytes` represents bytes, not character count.

### Exercise 2 — Distinguishing Bytes and Characters

A file is written strictly in UTF-8 with content `A😀B`. What are the expected `attrs.size()`, `content.length()`, and Unicode code-point count?

**Answer:** `6` bytes, `4` UTF-16 units, and `3` code points. The emoji takes four UTF-8 bytes and two UTF-16 code units.

### Exercise 3 — Symlink to a Regular File

A `Path` is a symbolic link to a regular file. Why can `Files.readAttributes(path, BasicFileAttributes.class).isRegularFile()` be `true` while `NOFOLLOW_LINKS` gives `isSymbolicLink()`?

**Answer:** The default call can **follow the link to the target object**, whereas `NOFOLLOW_LINKS` requests metadata of **the link entry itself**. The two calls answer two different questions.

### Exercise 4 — Missing File Key

`attrs.fileKey()` returns `null`. Is the Java code buggy?

**Answer:** No. By contract, `fileKey()` can return `null` when the provider does not supply a key. Do not dereference or cast it without checking.

### Exercise 5 — File Creation Time

An application uses `attrs.creationTime()` to decide whether an account created a document before a legal deadline. Is that reliable enough?

**Answer:** No. File-system timestamps may not be properly supported, may use fallbacks, change during restore/copy, and vary by configuration/provider. A business timestamp recorded in a trusted system is required.

### Exercise 6 — Metadata Does Not Auto-Update

An application reads `attrs`, and then another process appends 100 bytes to the file. Does `attrs.size()` automatically increase?

**Answer:** No. `attrs` is the result of an attribute read at one point in time. To know the new size you must read again, and still handle concurrent state changes.

### Exercise 7 — Should We Check Existence First?

`Files.exists(path)` returns `true` and immediately afterward `Files.readAttributes(path, ...)` throws `NoSuchFileException`. Why?

**Answer:** The file system can change between the two operations. `exists` does not lock the entry or guarantee future state (TOCTOU).

### Exercise 8 — Querying Inside a Visitor

In `Files.walkFileTree`, `visitFile` is passed `BasicFileAttributes attrs`. Is it necessary to call `readAttributes` again to get the size of the same entry?

**Answer:** Usually no. `attrs` already contains `size()` and the basic fields. Re-reading may be redundant I/O and may observe a different state if the file is changing; only re-read when business logic intentionally needs fresh metadata.

### Exercise 9 — Missing File

If `readAttributes` fails with `NoSuchFileException` during a scan, should we silently continue?

**Answer:** Depends on the contract. A **required** file should fail or report an error clearly; an **optional** file may be skipped while recording that the scan is incomplete. Do not catch all `IOException` and treat them as missing files.

### Exercise 10 — Computing Directory Space

If we sum `attrs.size()` of all regular files in a tree, do we know the exact physical space occupied on disk?

**Answer:** Not yet. Total logical bytes can differ from physical space due to file-system allocation, sparse files, hard links, compression, or data changing during the scan.

### Exercise 11 — Timestamp Values in Tests

Why does the complete runnable example not print `attrs.lastModifiedTime()` to standard output?

**Answer:** Modification time depends on execution time, file system, resolution, and system clock. Tests relying on a fixed value will be flaky. When verifying timestamps, check object types and contract properties, and test provider details separately.

### Exercise 12 — APIs by Version

Since which Java version have `BasicFileAttributes` and `Files.readAttributes` existed? Since when have `Path.of` and `Files.writeString` used in the program existed?

**Answer:** The `BasicFileAttributes`/`Files.readAttributes` pair belongs to Java NIO.2 since **Java 7**. `Path.of` and `Files.writeString` exist since **Java 11**, so the demo program compiles and runs with Java 17; on Java 7, paths can be created with `Paths.get` and bytes written with an appropriate API.

## 17. Practical Application Checklist

- [ ] Determine whether the problem needs **metadata** or **content**; do not read a file into RAM if only type/size/time is needed.
- [ ] Use `Files.readAttributes(path, BasicFileAttributes.class)` when multiple basic attributes are needed, and handle `IOException`.
- [ ] Use `isRegularFile`/`isDirectory`/`isSymbolicLink`/`isOther` appropriately; do not guess from filename extensions.
- [ ] Interpret `size()` of a regular file only as logical length in **bytes**, not `String` length or disk allocation.
- [ ] Check support/granularity of `lastAccessTime` and `creationTime` when business logic depends on them.
- [ ] Use `FileTime` and `Instant`; separate point-in-time values from time-zone display formatting.
- [ ] Check `fileKey() == null`, and do not use `fileKey` as a cross-system business identifier.
- [ ] Choose intentionally between following symbolic links by default and using `NOFOLLOW_LINKS`.
- [ ] Do not treat a metadata check as a file lock, atomic snapshot, or path-safety verification.
- [ ] If input is untrusted, enforce permissions, root containment, symlink rules, and actual read quotas.
- [ ] Catch I/O errors per policy, preserve subclasses/causes, and do not rely on provider message text.
- [ ] When `walkFileTree` already supplies `BasicFileAttributes` in the callback, reuse it instead of reading redundantly.
- [ ] Test regular files, directories, missing files, Unicode bytes, symbolic links when supported by the provider, unstable timestamps, and file keys.
- [ ] Document baseline clearly: core metadata APIs since Java 7; complete demo uses `Path.of`/`Files.writeString` from Java 11 and runs cleanly on Java 17+.

## 18. Conclusion

**`BasicFileAttributes`** is the standard, typed, and current way to read **basic file attributes** in Java NIO.2: entry type, byte size, three `FileTime` values, and an optional provider-specific file key. Calling `Files.readAttributes(path, BasicFileAttributes.class, options...)` performs a real metadata query, can throw `IOException`, and yields an **observation at read time** rather than a locked file or immutable content.

When implementing with it, distinguish **following vs. not following symbolic links**, **bytes vs. characters**, **potentially imprecise or unsupported timestamps**, and **provider-dependent file keys**. When traversing many entries, `walkFileTree` already passes `BasicFileAttributes` to the visitor; when content or access-control guarantees are required, additional I/O operations and safeguards must be designed. These principles apply from Java 7 through modern Java and make file scanners, caches, indexers, and input validators more reliable.