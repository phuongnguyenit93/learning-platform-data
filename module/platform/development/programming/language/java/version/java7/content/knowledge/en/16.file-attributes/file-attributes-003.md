# Java 7 — File Attributes: Reading and Writing Attributes by Name or Typed Interface

## Lesson Objectives

When working with files and directories, **content** is not the only information stored for an entry on a file system. Every file also has **attributes (file attributes / metadata)**: size, entry type, last modified time, access time, permissions, owner, hidden flag, etc. Java NIO.2 provides APIs to read and—for writable attributes—update this metadata.

This lesson focuses on **two complementary ways to access attributes**, both introduced in Java 7 and still valid in modern JDKs:

1. **By name (dynamic/named access):** Strings such as `"basic:size"` or `"basic:lastModifiedTime"` passed to `Files.getAttribute`, `Files.setAttribute`, or `Files.readAttributes(Path, String, ...)`. Results are typically `Object` or `Map<String,Object>`.
2. **By typed interface (typed access):** Interfaces such as `BasicFileAttributes`, `BasicFileAttributeView`, `PosixFileAttributeView`, `DosFileAttributeView`, etc. Methods, return types, and writability are expressed directly in the Java API.

These two approaches do not represent two different kinds of metadata. They are **two ways to access a single system of attribute views**, differing in type safety, dynamic attribute selection, view-support checking, and update mechanisms.

After this lesson, you will be able to:

- Explain `attribute`, `attribute view`, and file-system provider.
- Read basic metadata via `Files.readAttributes(path, BasicFileAttributes.class)` and understand why the return type is typed.
- Read by name via `Files.readAttributes(path, "basic:...")` and `Files.getAttribute(path, "...")`; understand `view:attribute` syntax, comma-separated name lists, and the `*` wildcard.
- Obtain `BasicFileAttributeView` with `Files.getFileAttributeView`, then read and write timestamps.
- Update writable attributes via `Files.setAttribute(path, "basic:lastModifiedTime", FileTime)`.
- Recognize that **read-only** attributes like `size` cannot simply be written via `setAttribute`.
- Distinguish basic, POSIX, DOS, owner, ACL, and user-defined views, checking support rather than assuming it.
- Understand `LinkOption.NOFOLLOW_LINKS` when symbolic links are present.
- Handle timestamp precision, I/O errors, race conditions, permissions, and security boundaries.
- Write programs with verifiable output that do not depend on temp file names or special privileges.

**Version note:** `Files`, `BasicFileAttributes`, `BasicFileAttributeView`, `FileTime`, and the attribute views were introduced in Java 7. Examples using `Files.writeString` rely on a utility added in Java 11, used here because verification runs on Java 17+. If a project requires a Java 7 runtime, replace `writeString` with `Files.write` or `newBufferedWriter`; the NIO.2 attribute principles remain unchanged.

## 1. What Are File Attributes?

Given the file:

```text
data/
  report.txt
```

A file system may store:

| Attribute | Illustrative Example | Meaning |
| --- | --- | --- |
| Entry type | Regular file | `report.txt` is an ordinary file |
| Size | 3 bytes | Byte count according to the size attribute |
| Last modified | A `FileTime` | Instant when content/metadata was considered modified by the file system |
| Last access | A `FileTime` | Access time recorded by the file system if supported and enabled |
| Creation time | A `FileTime` | File creation info if provided by the file system |
| File key | `Object` or null | Provider-specific identifying key |
| POSIX permissions | `rw-r-----` | Owner/group/others permissions on supporting systems |
| DOS flags | hidden, read-only... | Metadata flags on supporting systems |
| ACL | Access entry list | Access control list mechanism |

**Do not equate metadata with file content:** `Files.readAttributes` does not read all bytes of the file's contents. Conversely, `Files.readAllBytes` reads the data inside the file rather than a full metadata record.

A `Path` only describes a path. It **does not verify that the entry exists** until you invoke a file-system access API. Calling `Files.getAttribute` or `Files.readAttributes` can perform I/O and throw `IOException`.

### 1.1. The Provider Determines Support

Java does not require every file system to have every kind of metadata. A file on NTFS/Windows, ext4/Linux, a network share, a zip file system, or a custom provider may support different sets of attribute views.

Under the NIO.2 specification, **basic file attributes** are required to be supported by file-system implementations. Views such as POSIX, DOS, ACL, and user-defined are **optional capabilities**. When unsupported, an API may return `null` for a view or throw `UnsupportedOperationException` for operations requiring an unavailable view.

**Do not write code assuming `PosixFileAttributes.class` works on Windows or `DosFileAttributeView` works on Linux.** Check capabilities and design fallbacks.

## 2. Attribute Views: Grouping Metadata

NIO.2 groups metadata into **attribute views**. Key interfaces:

| View | Typed Interface | Attributes / Operations |
| --- | --- | --- |
| `basic` | `BasicFileAttributeView` / `BasicFileAttributes` | Times, size, entry type, `fileKey`; updating times if supported |
| `posix` | `PosixFileAttributeView` / `PosixFileAttributes` | Basic + owner, group, permissions |
| `dos` | `DosFileAttributeView` / `DosFileAttributes` | Basic + read-only, hidden, system, archive flags |
| `owner` | `FileOwnerAttributeView` | Owner as a `UserPrincipal` |
| `acl` | `AclFileAttributeView` | ACLs and some owner-related operations |
| `user` | `UserDefinedFileAttributeView` | Custom application-defined metadata per file-system capability |

Not every interface has a corresponding `...FileAttributes` type returned from `Files.readAttributes(path, Class<A>)`. For example, `FileOwnerAttributeView` and `AclFileAttributeView` are accessed through **view methods** rather than passing a nonexistent attribute class into the API.

### 2.1. Difference Between Attributes and Attribute Views

- `BasicFileAttributes` is a **read result** holding values such as `size()`, `lastModifiedTime()`, and `isDirectory()`. It does not provide `setSize` or `setLastModifiedTime`.
- `BasicFileAttributeView` is an **interface for working with a path's metadata**, providing `readAttributes()` and `setTimes(...)`.
- `Files.readAttributes(path, BasicFileAttributes.class)` is a shortcut to obtain a typed metadata snapshot.
- `Files.getFileAttributeView(path, BasicFileAttributeView.class)` obtains a view that can both read and update the fields the view allows.

Do not confuse `BasicFileAttributes` (read data) with `BasicFileAttributeView` (operations interface).

### 2.2. `view:attribute` Name Syntax

For named access, common forms are:

```text
basic:size
basic:lastModifiedTime
basic:isRegularFile
posix:permissions
dos:hidden
owner:owner
```

`"basic:size"` is an **attribute name**, not a file path. The `basic:` prefix selects the view, and the rest selects the attribute name within that view. If the prefix is omitted in `Files.getAttribute`/`setAttribute` or `readAttributes(Path, String, ...)`, the default view is **basic** per the API.

Thus in a demo file:

```java
Object a = Files.getAttribute(file, "basic:size");
Object b = Files.getAttribute(file, "size");
```

both can return the same size value. Even though the shorthand works, **writing the explicit prefix is recommended** in code supporting multiple views so readers know where metadata originates.

## 3. Reading Typed Attributes: `BasicFileAttributes`

Basic typed usage:

```java
BasicFileAttributes attrs = Files.readAttributes(
        path,
        BasicFileAttributes.class);
```

This is an **illustrative snippet** inside a method, requiring imports for `java.nio.file.Files`, `java.nio.file.Path`, and `java.nio.file.attribute.BasicFileAttributes`, along with `IOException` handling.

Benefits:

- The compiler knows `attrs.size()` returns `long`, `attrs.isRegularFile()` returns `boolean`, and `attrs.lastModifiedTime()` returns `FileTime`.
- IDEs suggest exact method names and return types.
- Avoids manual casts from `Object`.
- Makes clear that you want the **basic attribute group**, independent of user-supplied view name strings.

This is a **bulk read**: multiple attributes are fetched in a single logical call. However, per the specification, the provider determines whether reading all those attributes is **atomic with respect to other file-system activity**. “Bulk” **does not mean a guaranteed transactional snapshot**.

### 3.1. Program A — `TypedAttributesDemo.java`

This program uses a temporary file with 3 ASCII bytes so stdout is stable, and prints only basic attributes without random timestamps.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

public final class TypedAttributesDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("attributes-typed-");
        Path file = root.resolve("sample.txt");
        try {
            Files.writeString(file, "abc", StandardCharsets.UTF_8);
            BasicFileAttributes a = Files.readAttributes(
                    file, BasicFileAttributes.class);
            BasicFileAttributes b = Files.readAttributes(
                    file, BasicFileAttributes.class,
                    LinkOption.NOFOLLOW_LINKS);

            System.out.println("regular=" + a.isRegularFile());
            System.out.println("directory=" + a.isDirectory());
            System.out.println("symbolicLink=" + a.isSymbolicLink());
            System.out.println("size=" + a.size());
            System.out.println("sameBasicSize=" + (a.size() == b.size()));
            System.out.println("timeAvailable=" +
                    (a.lastModifiedTime() != null));
            System.out.println("fileKeyMayBeNull=" +
                    (a.fileKey() == null || a.fileKey() != null));
            System.out.println("directoryType=" + Files.readAttributes(
                    root, BasicFileAttributes.class).isDirectory());
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(root);
        }
    }
}
```

Run commands:

```bash
javac --release 17 -encoding UTF-8 TypedAttributesDemo.java
java TypedAttributesDemo
```

**Verified stdout on JDK/Windows:**

```text
regular=true
directory=false
symbolicLink=false
size=3
sameBasicSize=true
timeAvailable=true
fileKeyMayBeNull=true
directoryType=true
```

### 3.2. Explaining the Results

1. `Files.writeString(file, "abc", UTF_8)` creates a real file with three ASCII bytes.
2. `a.isRegularFile()` is true; `a.isDirectory()` and `a.isSymbolicLink()` are false.
3. `a.size() == 3` because the file contains three bytes, not three code points or “the size of a `String` object in the JVM”.
4. `NOFOLLOW_LINKS` makes no difference on the **non-symlink regular file** in the example, so `sameBasicSize=true`.
5. `lastModifiedTime()` yields a `FileTime` value.
6. `fileKeyMayBeNull=true` illustrates that `fileKey` can be null or non-null: this condition intentionally does not require a specific fileKey. **Do not use that output to claim `fileKey()` was actually non-null**.
7. The temporary root is a directory, so its `isDirectory()` is true.

**Limitation:** The result is a file-system observation at runtime. On a file being written by another process, sizes and timestamps can change between reads.

## 4. Fields of `BasicFileAttributes`

Methods of `BasicFileAttributes` to know:

| Method | Return Type | Meaning and Notes |
| --- | --- | --- |
| `lastModifiedTime()` | `FileTime` | Last modification time per provider metadata |
| `lastAccessTime()` | `FileTime` | Access time; resolution/behavior can vary |
| `creationTime()` | `FileTime` | Creation time per file-system capability; some systems lack independent support |
| `size()` | `long` | File size per metadata; not always meaningful in the same way for directories |
| `isRegularFile()` | `boolean` | Regular file according to view |
| `isDirectory()` | `boolean` | Directory according to view |
| `isSymbolicLink()` | `boolean` | Symbolic link when reading the link entry itself |
| `isOther()` | `boolean` | Other entry types |
| `fileKey()` | `Object` or `null` | Provider-specific file key; not a portable ID |

### 4.1. `fileKey()` Is Not a Stable Cross-System UUID

`fileKey()` has type `Object` and **may be null**. Format, comparability, and stability depend on the provider. Do not persist `fileKey.toString()` as an identifier across file systems or restarts without an explicit contract.

If you need to determine whether two paths point to the same file via a supported operation, consider `Files.isSameFile` and handle `IOException`. Even then, the result is an observation at check time and does not prevent directory entries from changing afterward.

### 4.2. File Size Differs from Directory Size

For a regular file, `size()` generally reflects the number of bytes written to file content. For a directory, size can have a provider-specific meaning; do not use `attrs.size()` on a directory to infer the total size of **the entire subtree**.

To compute total file bytes in a tree, traverse it (for example, `Files.walkFileTree`) and sum the sizes of **regular files** under clear policies for symbolic links, permissions, errors, and concurrency.

### 4.3. Timestamps Are Metadata, Not a Complete Audit Mechanism

`lastModifiedTime`, `lastAccessTime`, and `creationTime` differ in meaning; do not treat them as a complete history of all actions on a file. A file system may:

- Not update access time on every read.
- Record timestamps with low resolution or rounding.
- Lack a separate creation time in the way you expect.
- Be affected by copy, restore, or manual metadata edits.

If a problem requires reliable business auditing, use an independently controlled logging/metadata system instead of assuming file-system timestamps are a complete source of truth.

## 5. Reading Attributes by Name: `Files.readAttributes(Path, String, ...)`

Named bulk read:

```java
Map<String, Object> values = Files.readAttributes(
        path,
        "basic:size,isRegularFile,lastModifiedTime");
```

This is an **illustrative fragment** requiring imports for `Map` and `Files`. The syntax uses **one** view prefix before the colon, followed by a comma-separated **attribute list**. You do not repeat the `basic:` prefix for each name in the same call.

The returned `Map` uses **attribute names as keys**, e.g. `"size"`, `"lastModifiedTime"`. The map **is not required to preserve key order from the request string**. If a fixed display order is needed, sort keys when printing.

### 5.1. Three Ways to Read by Name

```java
Object size1 = Files.getAttribute(path, "basic:size");
Object size2 = Files.getAttribute(path, "size");

Map<String, Object> selected = Files.readAttributes(
        path, "basic:size,isRegularFile");

Map<String, Object> allBasic = Files.readAttributes(
        path, "basic:*");
```

These snippets are **illustrative fragments**, requiring `path` and imports for `Map` and `Files`. Here:

- `getAttribute` returns a **single** `Object` value.
- `readAttributes(..., "basic:size,isRegularFile")` returns a map of only the selected attributes.
- `"basic:*"` requests the attributes supported by the view via wildcard. The actual set depends on the view/provider; do not treat the `Map` as a fixed schema to serialize directly across arbitrary systems.
- Omitting the prefix in `"size"` defaults to the `basic` view per contract.
- The view prefix must match a name supported by the provider/view; wrong names do not fall back automatically to another view.

### 5.2. Program B — `NamedAttributesDemo.java`

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.FileTime;
import java.util.Map;

public final class NamedAttributesDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("attributes-named-");
        Path file = root.resolve("sample.txt");
        try {
            Files.writeString(file, "abc", StandardCharsets.UTF_8);

            Map<String, Object> a = Files.readAttributes(file,
                    "basic:size,isRegularFile,isDirectory,lastModifiedTime");

            System.out.println("keyCount=" + a.size());
            System.out.println("namedSize=" + a.get("size"));
            System.out.println("namedRegular=" + a.get("isRegularFile"));
            System.out.println("namedDirectory=" + a.get("isDirectory"));
            System.out.println("sizeType=" +
                    a.get("size").getClass().getSimpleName());
            System.out.println("timeType=" +
                    (a.get("lastModifiedTime") instanceof FileTime));
            System.out.println("singlePrefixed=" +
                    Files.getAttribute(file, "basic:size"));
            System.out.println("singleImplicit=" +
                    Files.getAttribute(file, "size"));

            Map<String, Object> all =
                    Files.readAttributes(file, "basic:*");
            System.out.println("allHasSize=" +
                    all.containsKey("size"));
            System.out.println("allHasCreation=" +
                    all.containsKey("creationTime"));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 NamedAttributesDemo.java
java NamedAttributesDemo
```

**Verified stdout:**

```text
keyCount=4
namedSize=3
namedRegular=true
namedDirectory=false
sizeType=Long
timeType=true
singlePrefixed=3
singleImplicit=3
allHasSize=true
allHasCreation=true
```

### 5.3. Explaining Subtle Details

- The map has 4 keys matching the requested list.
- `size` receives a wrapper `Long` because `Map` stores `Object`, whereas typed `BasicFileAttributes.size()` returns primitive `long`.
- `isRegularFile` and `isDirectory` in the map are `Boolean`.
- `lastModifiedTime` has type `FileTime`.
- `Files.getAttribute(path, "size")` means the same as `"basic:size"` on the default provider in this example.
- Wildcard `"basic:*"` returns basic attributes; the illustration shows `size` and `creationTime` are present.
- Printing `all.keySet()` unsorted may yield different orders across implementations; the lesson does not rely on that order.

**Main difference from typed access:** With a `Map`, the compiler does not know `a.get("size")` must be a `Long`. Code must know the attribute contract when casting/reading values. Thus the named API suits programs that need to **select attribute names at runtime**, while handling types and invalid names carefully.

## 6. `Files.getAttribute` and Type Safety

`Files.getAttribute(path, name, options...)` returns `Object`. To use it as a `long`, cast or check the type.

Correct example:

```java
Object value = Files.getAttribute(path, "basic:size");
if (!(value instanceof Long)) {
    throw new IllegalStateException("Unexpected size type");
}
long size = (Long) value;
```

This is an **illustrative fragment** with an existing `path` and `IOException` handling. Do not arbitrarily cast to `Integer` just because “the size looks like a small integer”: the contract of `basic:size` is `Long`.

A similar mistake:

```java
String wrong = (String) Files.getAttribute(path, "basic:lastModifiedTime");
```

This is an **anti-pattern**, because last modified time is a `FileTime`, not a `String`. Wrong casts can cause `ClassCastException`.

### 6.1. When to Choose Typed Access vs. Named Access?

| Situation | Approach to Consider |
| --- | --- |
| Need size, file type, and basic timestamps known upfront | `Files.readAttributes(path, BasicFileAttributes.class)` |
| Need to update timestamps with a strongly typed API | `BasicFileAttributeView.setTimes` |
| User selects a valid list of attributes at runtime | `Files.readAttributes(path, "...")` |
| Metadata inspection tool supporting multiple views | Named API, checking view support and whitelisting names |
| Program strictly needing POSIX permissions when provider supports | `PosixFileAttributeView` or `Files.getPosixFilePermissions` |
| Integrating a library whose method takes attribute `String`s | Named API, managing validation and data types |

**There is no rule that “named access is always bad”.** It is an official part of the API, very useful for generic tooling. Choose based on schema stability, dynamic selection needs, and type-control capability.

## 7. Obtaining a Typed Attribute View

For basic metadata:

```java
BasicFileAttributeView view = Files.getFileAttributeView(
        path,
        BasicFileAttributeView.class);

BasicFileAttributes attrs = view.readAttributes();
```

This is an illustrative fragment requiring imports for `Files`, `BasicFileAttributeView`, `BasicFileAttributes`, and `IOException` handling. `BasicFileAttributeView` has view name `"basic"` and is supported on file-system implementations conforming to the basic contract.

Steps:

1. `getFileAttributeView` creates a view for the requested path and type.
2. For an **optional** view, the result can be `null` if unsupported by the provider.
3. `view.readAttributes()` is what actually reads metadata at call time; creating the view object does not mean the file exists or data has already been read.
4. `BasicFileAttributeView` also provides `setTimes(lastModified, lastAccess, creation)` to update timestamps supported by the file system.

### 7.1. Why Can a View Be Convenient for Multiple Operations?

With a view object, code works via typed methods:

```java
BasicFileAttributeView view = Files.getFileAttributeView(
        path, BasicFileAttributeView.class);
BasicFileAttributes before = view.readAttributes();
// ... process based on attributes ...
view.setTimes(newTime, null, null);
```

This snippet requires defining `path` and `newTime` of type `FileTime`, as well as handling `IOException`. The statements can still be separate I/O operations; **“the same view object” must not be understood as a metadata-locking transaction**. If the file changes between `readAttributes` and `setTimes`, behavior depends on the file system.

### 7.2. A View Does Not Grant Extra Access Privileges

You cannot obtain `PosixFileAttributeView` and automatically bypass OS ACLs to edit permissions. Checking view support and **holding actual permissions** are two separate issues. A system may support the view while a write operation still fails with `AccessDeniedException` or another `IOException`.

## 8. Writing Modification Times with `BasicFileAttributeView.setTimes`

Signature:

```java
void setTimes(FileTime lastModifiedTime,
              FileTime lastAccessTime,
              FileTime createTime) throws IOException;
```

Meaning of the three parameters in order:

1. `lastModifiedTime`: last modification time.
2. `lastAccessTime`: last access time.
3. `createTime`: creation time.

**Passing `null`** for any parameter means no change is requested for the corresponding timestamp. When all three are `null`, nothing changes. That is the rule of `setTimes`, **not that `null` is a timestamp value to store**.

`FileTime` can be obtained via `FileTime.fromMillis(...)` or appropriate time objects. Use standard UTC milliseconds since the epoch in tests to avoid depending on time zones/local formatters when comparing results.

### 8.1. Program C — `TypedViewWriteDemo.java`

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributeView;
import java.nio.file.attribute.BasicFileAttributes;
import java.nio.file.attribute.FileTime;

public final class TypedViewWriteDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("attributes-view-");
        Path file = root.resolve("sample.txt");
        try {
            Files.createFile(file);
            BasicFileAttributeView view = Files.getFileAttributeView(
                    file, BasicFileAttributeView.class);

            FileTime value = FileTime.fromMillis(1704067200000L);
            view.setTimes(value, null, null);
            BasicFileAttributes a = view.readAttributes();

            System.out.println("viewName=" + view.name());
            System.out.println("firstTime=" +
                    a.lastModifiedTime().toMillis());
            System.out.println("sameViaFiles=" +
                    (Files.readAttributes(file, BasicFileAttributes.class)
                            .lastModifiedTime().toMillis()
                    == a.lastModifiedTime().toMillis()));
            System.out.println("sizeStillZero=" +
                    (a.size() == 0L));
            System.out.println("getTimeEqual=" +
                    Files.getLastModifiedTime(file)
                            .equals(a.lastModifiedTime()));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(root);
        }
    }
}
```

Compile/run:

```bash
javac --release 17 -encoding UTF-8 TypedViewWriteDemo.java
java TypedViewWriteDemo
```

**Verified stdout on Windows/JDK:**

```text
viewName=basic
firstTime=1704067200000
sameViaFiles=true
sizeStillZero=true
getTimeEqual=true
```

### 8.2. Explanation

- `view.name()` returns `"basic"` per the interface.
- `FileTime.fromMillis(1704067200000L)` corresponds to a fixed instant, independent of local time printing.
- `view.setTimes(value, null, null)` requests modifying only `lastModifiedTime`.
- Re-reading via `view.readAttributes()` yields the timestamp set in the test file system.
- An independent read via `Files.readAttributes(file, BasicFileAttributes.class)` returns the same millisecond value because the file was not externally modified between reads in the test.
- The file remains empty: **updating time metadata does not create content**.

### 8.3. Precision Is Not Guaranteed Across All File Systems

The Java API states clearly that timestamps are converted to the **precision/range supported by the file system**, which may lose precision if written with coarser granularity. A file system may round or not support modifying a particular timestamp as expected.

Therefore:

- **Do not** write portable tests requiring `actual.equals(requested)` with an arbitrary fractional-nanosecond value.
- For timestamps within the supported range, choose whole-second values to improve example stability.
- If the application requires exact comparison, verify the target file system/format capabilities.
- `setTimes` may not be atomic with other operations: implementations may need to read and rewrite some timestamps when updating only one field.
- Do not treat updating last modified time as a way to protect data from modification or replacement.

### 8.4. The Three `FileTime` Parameters Have a Fixed Order

It is very easy to mistake `setTimes(lastModifiedTime, lastAccessTime, createTime)` for `setTimes(creationTime, lastModifiedTime, lastAccessTime)`. The compiler cannot catch the mistake because all three have type `FileTime`, so verify parameter order carefully during code review.

When updating a single field, writing `view.setTimes(newModifiedTime, null, null)` is both clearer and avoids unnecessarily touching other timestamps.

## 9. Writing by Name with `Files.setAttribute`

Dynamic approach:

```java
Files.setAttribute(
        path,
        "basic:lastModifiedTime",
        FileTime.fromMillis(1704153600000L));
```

This is an **illustrative fragment**, requiring imports for `Files` and `FileTime` and `IOException` handling. `Files.setAttribute` accepts `Object`, so you must pass **the exact value type** required by the attribute contract, not an arbitrary time string.

Wrong example:

```java
Files.setAttribute(path, "basic:lastModifiedTime", "2024-01-02");
```

This is an **anti-pattern**, because `basic:lastModifiedTime` expects a `FileTime`, not a `String`. The provider may throw `ClassCastException` or an appropriate error; do not guess types.

### 9.1. `Files.setLastModifiedTime` Is a Typed Shortcut

When only changing last modified time, `Files.setLastModifiedTime(file, time)` expresses intent more directly than using a metadata name string. This API has also existed since Java 7 and remains usable.

Guidelines:

- Need only `lastModifiedTime`: `Files.setLastModifiedTime(path, time)`.
- Need to change one or more times in the same view: `BasicFileAttributeView.setTimes`.
- Attribute name chosen dynamically by a configuration/schema mechanism: `Files.setAttribute(path, "basic:lastModifiedTime", time)` with whitelisting and type checking.

### 9.2. Program D — `NamedAttributeWriteDemo.java`

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributeView;
import java.nio.file.attribute.FileTime;

public final class NamedAttributeWriteDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("attributes-setname-");
        Path file = root.resolve("sample.txt");
        try {
            Files.createFile(file);

            FileTime one = FileTime.fromMillis(1704153600000L);
            Files.setAttribute(file, "basic:lastModifiedTime", one);
            System.out.println("namedTime=" +
                    ((FileTime) Files.getAttribute(
                            file, "basic:lastModifiedTime")).toMillis());

            FileTime two = FileTime.fromMillis(1704240000000L);
            Files.setLastModifiedTime(file, two);
            System.out.println("typedTime=" +
                    Files.getFileAttributeView(
                            file, BasicFileAttributeView.class)
                            .readAttributes()
                            .lastModifiedTime().toMillis());

            System.out.println("filePresent=" +
                    Files.isRegularFile(file));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 NamedAttributeWriteDemo.java
java NamedAttributeWriteDemo
```

**Verified stdout:**

```text
namedTime=1704153600000
typedTime=1704240000000
filePresent=true
```

### 9.3. Analysis

1. `Files.setAttribute(..., "basic:lastModifiedTime", one)` updates the time by name.
2. `Files.getAttribute(..., "basic:lastModifiedTime")` returns `Object`, whose contract type is `FileTime`; cast it and call `toMillis()`.
3. `Files.setLastModifiedTime(file, two)` updates the time using the typed shortcut.
4. `BasicFileAttributeView.readAttributes()` reads back the result after the update.
5. `filePresent=true` shows that updating metadata does not delete the file.

These numbers are observed outputs on Windows/JDK; if a file system has coarser resolution, apply the rounding rules in Section 8.3 when writing portable tests.

## 10. Read-Only vs. Writable: Not Every Attribute Can Be Set

A very common misconception: since `Files.getAttribute(path, "basic:size")` returns `Long`, one can call:

```java
Files.setAttribute(path, "basic:size", Long.valueOf(2));
```

**Contract violation.** `basic:size` is a **read-only attribute in `BasicFileAttributeView`**. File length changes through content I/O or appropriate APIs like `SeekableByteChannel.truncate`, not via `setAttribute(...,"basic:size",...)`.

For the `basic` view:

| Attribute | Readable by Name? | Can Be Requested to Set via Basic View? |
| --- | --- | --- |
| `lastModifiedTime` | Yes | Yes, via `setTimes` / `setAttribute` |
| `lastAccessTime` | Yes | Requestable; actual updatability depends on provider |
| `creationTime` | Yes | Requestable; support/semantics depend on file system |
| `size` | Yes | **No** via basic `setAttribute` |
| `isRegularFile` | Yes | **No** |
| `isDirectory` | Yes | **No** |
| `isSymbolicLink` | Yes | **No** |
| `isOther` | Yes | **No** |
| `fileKey` | Yes | **No** |

Distinguish two cases:

- “The view has an operation to update timestamps” **does not mean** every timestamp can be edited accurately on every file system.
- “Readable attribute” **does not mean** “writable attribute”.

### 10.1. Program E — `InvalidAttributeDemo.java`

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class InvalidAttributeDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("attributes-invalid-");
        Path file = root.resolve("sample.txt");
        try {
            Files.createFile(file);

            try {
                Files.getAttribute(file, "basic:notARealField");
                System.out.println("unknownAttribute=unexpected");
            } catch (IllegalArgumentException |
                    UnsupportedOperationException ex) {
                System.out.println("unknownAttributeRejected=true");
            }

            try {
                Files.setAttribute(file, "basic:size", Long.valueOf(2));
                System.out.println("readOnlyWrite=unexpected");
            } catch (IllegalArgumentException |
                    UnsupportedOperationException ex) {
                System.out.println("readOnlyWriteRejected=true");
            }

            System.out.println("sizeUnchanged=" +
                    (Files.size(file) == 0L));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 InvalidAttributeDemo.java
java InvalidAttributeDemo
```

**Stdout on the test file system:**

```text
unknownAttributeRejected=true
readOnlyWriteRejected=true
sizeUnchanged=true
```

### 10.2. Why Catch Two Exception Types?

Invalid attribute syntax/names may throw `IllegalArgumentException`; unsupported views/operations may throw `UnsupportedOperationException`. The demo groups both to illustrate “request rejected” in the test environment, **without promising every provider uses the exact same subtype for every case**.

In real applications:

- Do not use a catch-all to ignore important metadata update failures.
- For unsupported attributes, report clearly which platform capability is missing.
- When user input is allowed to select attribute names, use a **name whitelist** rather than passing arbitrary strings directly.
- Only set writable attributes the application is authorized to modify.
- Do not pass wrong types hoping Java will auto-parse strings into `FileTime` or set permissions.

## 11. Checking View Support: Do Not Assume POSIX on Windows

Two useful APIs:

```java
PosixFileAttributeView view = Files.getFileAttributeView(
        path, PosixFileAttributeView.class);
if (view != null) {
    // Provider supports the view at this path; still handle I/O and permissions.
}
```

and:

```java
FileStore store = Files.getFileStore(path);
boolean posix = store.supportsFileAttributeView("posix");
```

These are **illustrative fragments**, requiring imports for `Files`, `Path`, `PosixFileAttributeView`, `FileStore`, and `IOException` handling. `getFileAttributeView` returns `null` if the requested view is unsupported by the provider. `FileStore.supportsFileAttributeView(...)` tells whether a file store supports a view. The two complement each other; store-level support **does not grant write permission** on individual files.

### 11.1. Program F — `OptionalViewsDemo.java`

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributeView;
import java.nio.file.attribute.DosFileAttributeView;
import java.nio.file.attribute.PosixFileAttributeView;
import java.nio.file.attribute.AclFileAttributeView;
import java.nio.file.attribute.UserDefinedFileAttributeView;

public final class OptionalViewsDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("attributes-views-");
        Path file = root.resolve("sample.txt");
        try {
            Files.createFile(file);

            BasicFileAttributeView basic = Files.getFileAttributeView(
                    file, BasicFileAttributeView.class);
            PosixFileAttributeView posix = Files.getFileAttributeView(
                    file, PosixFileAttributeView.class);
            DosFileAttributeView dos = Files.getFileAttributeView(
                    file, DosFileAttributeView.class);
            AclFileAttributeView acl = Files.getFileAttributeView(
                    file, AclFileAttributeView.class);
            UserDefinedFileAttributeView user =
                    Files.getFileAttributeView(
                            file, UserDefinedFileAttributeView.class);

            System.out.println("basicAvailable=" + (basic != null));
            System.out.println("basicName=" + basic.name());
            System.out.println("posixAvailable=" + (posix != null));
            System.out.println("dosAvailable=" + (dos != null));
            System.out.println("aclAvailable=" + (acl != null));
            System.out.println("userAvailable=" + (user != null));
            System.out.println("posixOnStore=" +
                    Files.getFileStore(file)
                            .supportsFileAttributeView("posix"));
            System.out.println("dosOnStore=" +
                    Files.getFileStore(file)
                            .supportsFileAttributeView("dos"));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 OptionalViewsDemo.java
java OptionalViewsDemo
```

**Verified stdout on Windows/default file system:**

```text
basicAvailable=true
basicName=basic
posixAvailable=false
dosAvailable=true
aclAvailable=true
userAvailable=true
posixOnStore=false
dosOnStore=true
```

**Do not hardcode this stdout for all machines.** On Linux/macOS or another file store, POSIX, DOS, ACL, and user-defined support can differ significantly. What should be checked is that **code detects support rather than assuming it**, while the booleans depend on the environment.

### 11.2. View Class vs. View Name

- `BasicFileAttributeView.class` is a **class token** selecting a typed API.
- `"basic"` is a **string view name** for the named API.
- `"basic:size"` is a **full string for one attribute**.
- `Files.getFileAttributeView(...).name()` returns the view name, e.g., `"basic"`.

If you are building a tool letting users choose `"posix"`, you cannot pass that string into `getFileAttributeView(Path, Class<V>)`. You must select a matching type token or use named access with appropriate validation and policies.

## 12. POSIX View: Owner, Group, and Permissions

On file systems supporting POSIX, you can obtain `PosixFileAttributeView`, read `PosixFileAttributes`, and use typed methods such as:

- `attrs.owner()`: returns `UserPrincipal`.
- `attrs.group()`: returns `GroupPrincipal`.
- `attrs.permissions()`: returns `Set<PosixFilePermission>`.
- `view.setPermissions(perms)`: requests setting permissions.
- `view.setOwner(principal)` and `view.setGroup(group)`: requests updating owner/group.

Obtaining the typed view:

```java
PosixFileAttributeView view = Files.getFileAttributeView(
        path, PosixFileAttributeView.class);
if (view != null) {
    PosixFileAttributes attrs = view.readAttributes();
    System.out.println(
            PosixFilePermissions.toString(attrs.permissions()));
}
```

This is an **illustrative fragment that runs only when the view is supported**, requiring imports for `Files`, `Path`, `PosixFileAttributeView`, `PosixFileAttributes`, `PosixFilePermissions`, and `IOException` handling. On the Windows default provider in the QA environment, `view == null`, so the code does not attempt to read POSIX permissions.

### 12.1. Named Access with POSIX

If supported by the provider:

```java
Object perms = Files.getAttribute(path, "posix:permissions");
```

The value has contract type `Set<PosixFilePermission>`, not directly a string like `"rwxr-x---"`. To get a string, format using `PosixFilePermissions.toString(...)` after obtaining the typed permission set.

### 12.2. Modifying Permissions Is a Security Operation

Do not instruct an application to blindly grant `OTHERS_WRITE` or broad permissions just to “make it writable”. In production code:

- Identify the owner/service account and least privilege.
- Check parent directories, ACLs, and umask/policies.
- Restrict operations to files the application is authorized to manage.
- Verify the result after updating when needed.
- Never allow raw clients to submit an arbitrary `"posix:permissions"` string to change permissions on other files.

**Not every file store supporting POSIX allows a user to modify all metadata.** API capability and operational permission are two separate layers.

## 13. DOS, Owner, ACL, and User-Defined Views

### 13.1. DOS Attributes Remain a Current View When Supported by the File System

`DosFileAttributeView` accesses flags such as `hidden`, `readonly`, `system`, and `archive`. The name “DOS” reflects the historical origin of those metadata flags, yet this Java API **remains present and useful** for supporting file stores; there is no reason to force its use across all platforms.

Conditional access:

```java
DosFileAttributeView view = Files.getFileAttributeView(
        path, DosFileAttributeView.class);
if (view != null) {
    DosFileAttributes attrs = view.readAttributes();
    boolean hidden = attrs.isHidden();
    // Change flags only if explicitly authorized by business logic.
}
```

This is an illustrative fragment requiring imports for `Files`, `DosFileAttributeView`, `DosFileAttributes`, and `IOException` handling. With named access on a supporting provider, `Files.getAttribute(path, "dos:hidden")` returns a `Boolean`.

Distinguish `dos:readonly` from general permission policies. Across systems, reading and writing also depend on ACLs, directory permissions, and file state; **a single flag is not sufficient to model all access control**.

### 13.2. Owner View

`FileOwnerAttributeView` provides typed `getOwner()` and `setOwner(...)` APIs when supported by the provider. User names and principal types depend on the system; do not assume a Windows path has owner/group under the same model as Linux.

When you only need to read the owner in an authorized program, consider `Files.getOwner(path)`. Updating the owner requires appropriate OS privileges. **Do not change ownership of arbitrary files just to test the API.**

### 13.3. ACL View

`AclFileAttributeView` provides fine-grained permissions via ACL entries on supporting file systems. An ACL is not just an `"rwx"` string; it has its own entry structure, principals, types, flags, and permissions.

Modifying ACLs can have real security consequences. In a lesson on attribute access, you should know the view exists and how to detect support, but **never apply a sample ACL without understanding the system configuration**.

### 13.4. User-Defined Attributes

`UserDefinedFileAttributeView` lets you access custom name/byte-data metadata if supported by the file system/provider. It provides APIs like `list()`, `size(name)`, `read(name, ByteBuffer)`, and `write(name, ByteBuffer)`.

This **is not a portable solution for storing all kinds of metadata**: if a file is copied to another file store, custom metadata can be lost or fail to write. A clear data model and persistence contract are required.

## 14. Symbolic Links and `NOFOLLOW_LINKS`

Reading attributes of a symbolic link has two meanings:

1. **Follow link (default):** reads attributes of the final target if the link is valid.
2. **Do not follow link:** reads attributes of **the link entry itself**, using `LinkOption.NOFOLLOW_LINKS`.

Example:

```java
BasicFileAttributes targetAttrs = Files.readAttributes(
        link, BasicFileAttributes.class);

BasicFileAttributes linkAttrs = Files.readAttributes(
        link, BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS);
```

This is an **illustrative fragment**; `link` must be a `Path` pointing to a symbolic link on a supporting file system. If the target is a regular file, `targetAttrs.isRegularFile()` may be true; if reading the link itself with `NOFOLLOW`, `linkAttrs.isSymbolicLink()` may be true.

### 14.1. Named Access Also Accepts `LinkOption`

```java
Object sizeOfEntry = Files.getAttribute(
        link, "basic:size", LinkOption.NOFOLLOW_LINKS);
```

For a symbolic link, the size value may describe the **link entry**, not the target's content size, and how the file system reports it depends on the provider. Do not compare the two sizes assuming they always match.

Similarly, `Files.setAttribute(link, "basic:lastModifiedTime", time, LinkOption.NOFOLLOW_LINKS)` requests operating on the link itself. **A provider may not support updating timestamps of a link**, so handle errors and do not treat `NOFOLLOW` as a guarantee that the write will succeed.

### 14.2. Program G — `SymbolicLinkAttributesDemo.java`

Creating symbolic links may require special privileges or configuration on some systems, especially Windows. This example is designed to **try conditionally**; it never deletes targets outside the temp directory.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

public final class SymbolicLinkAttributesDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("attributes-link-");
        Path target = root.resolve("target.txt");
        Path link = root.resolve("shortcut.txt");
        try {
            Files.createFile(target);
            try {
                Files.createSymbolicLink(link, target.getFileName());
                BasicFileAttributes following = Files.readAttributes(
                        link, BasicFileAttributes.class);
                BasicFileAttributes itself = Files.readAttributes(
                        link, BasicFileAttributes.class,
                        LinkOption.NOFOLLOW_LINKS);

                System.out.println("linkCreated=true");
                System.out.println("followsRegular=" +
                        following.isRegularFile());
                System.out.println("noFollowLink=" +
                        itself.isSymbolicLink());
                System.out.println("targetStillExists=" +
                        Files.exists(target));
            } catch (UnsupportedOperationException |
                     SecurityException | IOException ex) {
                System.out.println("linkCreated=false");
            }
        } finally {
            Files.deleteIfExists(link);
            Files.deleteIfExists(target);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 SymbolicLinkAttributesDemo.java
java SymbolicLinkAttributesDemo
```

**Stdout on Windows/JDK in the test environment:**

```text
linkCreated=false
```

In an environment **supporting creating and reading symbolic links**, the success branch is expected to print:

```text
linkCreated=true
followsRegular=true
noFollowLink=true
targetStillExists=true
```

**Interpret accurately:** `linkCreated=false` on the test machine only indicates that creating/reading the link inside the `try` block encountered one of the caught exceptions; do not conclude that no Windows environment supports symlinks. For production diagnostics, distinguish specific errors instead of grouping them like this short example.

### 14.3. Dangling Links Make `Files.exists` Misleading

When a symbolic link's target has disappeared, `Files.exists(link)` by default can return false even though **the link entry itself** still exists. To check the link entry, use `Files.exists(link, LinkOption.NOFOLLOW_LINKS)` or read attributes with `NOFOLLOW` and handle errors.

Reading the link itself **is not** accessing the target's contents. Do not open a target based on metadata without considering symlinks and access permissions.

## 15. `FileTime`: Data Type and Precision

`FileTime` is the timestamp representation suited for file-system metadata. It can be constructed from an epoch value or converted to an appropriate unit:

```java
FileTime target = FileTime.fromMillis(1704067200000L);
long millis = target.toMillis();
```

This is an **illustrative fragment**, requiring import of `java.nio.file.attribute.FileTime`. An epoch value is not a local time-zone string; when displaying, convert to an appropriate time type and time zone.

### 15.1. Reading by Name Returns `FileTime`, Not `String`

`Files.getAttribute(path, "basic:lastModifiedTime")` is contracted to return a `FileTime` boxed as `Object`. You cannot cast it directly to `String`. To print human-readable time, define a dedicated formatter and time zone in the presentation layer.

### 15.2. Do Not Design Tests Requiring Exact Nanosecond Timestamps on Every File System

File systems have different granularities and ranges. Examples use whole-second timestamps to increase stability, yet even that does not turn every provider into a platform with perfect time resolution.

Edge cases to anticipate:

- Timestamp updates can be rounded.
- Creation-time metadata may not be natively supported.
- Access time may not change on every read due to performance policies.
- Metadata can be updated by another process between read and write.
- File copying may have its own attribute-copying policies.
- `FileTime.toMillis()` rounds/truncates precision relative to higher-resolution values.

If a system uses timestamps for sync decisions or cache invalidation, consider clock behavior, resolution, manual mtime edits, and other signals like content digests or version IDs when needed.

## 16. Reading Multiple Attributes Does Not Mean Taking an Atomic Snapshot

Both typed bulk read:

```java
BasicFileAttributes a = Files.readAttributes(
        path, BasicFileAttributes.class);
```

and named bulk read:

```java
Map<String, Object> m = Files.readAttributes(
        path, "basic:size,lastModifiedTime");
```

avoid reading each attribute via a separate API call in code. This offers performance and clarity benefits. However, the Java documentation states that **whether all attributes are obtained atomically with respect to other file-system operations is implementation-specific**.

In particular, the pattern:

```java
long size = (Long) Files.getAttribute(path, "basic:size");
FileTime time = (FileTime) Files.getAttribute(
        path, "basic:lastModifiedTime");
```

readily exposes the file changing between the two I/O calls. Bulk reads are better when you want a point-in-time group of metadata, **but must not be treated as a guaranteed transactional snapshot**.

### 16.1. Read-Then-Write Is Not Compare-and-Set

Suppose you read mtime, decide it is “old”, and call `Files.setAttribute(...,"basic:lastModifiedTime",...)`. Another process could modify the file between the two steps. Java does not provide a default CAS over attributes like `basic:...`.

If an application needs synchronization under concurrency, use locking/versioning/transactions at the appropriate layer and **do not infer from an attribute view object that it locks the file**.

## 17. Errors and Exceptions When Reading/Writing Attributes

| Case | Possible Exception/Symptom | Handling |
| --- | --- | --- |
| Path does not exist | `NoSuchFileException` or `IOException` | Verify path and contract; do not silently create files when only reading is allowed |
| Insufficient permission to read metadata | `AccessDeniedException` / `IOException` | Check account, permissions, ACLs |
| Unsupported view | `UnsupportedOperationException` or view returns `null` | Check support and use portable fallback |
| Invalid attribute name | `IllegalArgumentException` | Whitelist and fix names |
| Wrong value type when setting | `ClassCastException`/appropriate error | Convert value to the actual contract type |
| Setting a read-only attribute | `IllegalArgumentException`/`UnsupportedOperationException` or provider error | Do not use `setAttribute` on read-only attributes |
| Timestamp outside precision/range | May round, have no effect, or fail with I/O error | Check after writing; do not require unconditional exactness |
| Symlink target missing | Read error when following; `NOFOLLOW` may read link entry | Decide whether target or link metadata is needed |
| File modified/deleted between steps | Errors or stale results | Handle races; do not assume a snapshot |
| Disallowed from changing owner/permissions | `AccessDeniedException` / `IOException` / security error | Do not bypass permissions; report insufficient privilege |

### 17.1. Do Not Use Catch-All to Fabricate Data

Anti-pattern:

```java
long size;
try {
    size = (Long) Files.getAttribute(path, "basic:size");
} catch (Exception ignored) {
    size = 0L;
}
```

This is an **illustrative fragment not to use**. A file whose metadata cannot be read **does not mean an empty file**. `0L` can corrupt business logic, reports, synchronization, or security decisions.

Instead, specify clearly:

- Should failing to read metadata fail the operation?
- If the entry can be skipped, does the report clearly mark that it is **incomplete**?
- Should missing files, denied permissions, and unsupported views be distinguished?
- Should the cause be propagated to an exception at the service boundary?

### 17.2. Avoid Treating I/O Errors as Syntax Errors

A wrong named key like `"basic:notARealField"` can throw `IllegalArgumentException`, whereas lacking permission to read a valid named key can throw `IOException`. Do not lump them together as “missing attribute”, because the root causes and fixes differ.

## 18. Attributes Set **at Creation** vs. Updated **After Creation**

This lesson focuses on **reading/writing attributes of existing files**. NIO.2 also has `FileAttribute<T>` to pass attributes when creating a file/directory:

```java
Files.createFile(path, attrs);
Files.createDirectory(directory, attrs);
```

These are illustrative signatures (not a complete program). On POSIX file systems, you can use `PosixFilePermissions.asFileAttribute(perms)` when permissions must be set at creation time, if supported by the provider.

Why distinguish them?

- **Create-time attributes:** Request setting attributes atomically with object creation per provider capability, helping avoid a window where a file is created with default permissions and restricted only afterward.
- **Update attributes:** `Files.setAttribute` or `FileAttributeView` modifies metadata of an existing object; between creation and update there may be a window for other access.

### 18.1. Conditional POSIX Example

```java
Set<PosixFilePermission> perms =
        PosixFilePermissions.fromString("rw-------");
FileAttribute<Set<PosixFilePermission>> attr =
        PosixFilePermissions.asFileAttribute(perms);
Files.createFile(path, attr);
```

This is an **illustrative fragment strictly for providers supporting POSIX**, requiring imports for `Set`, `PosixFilePermission`, `PosixFilePermissions`, `FileAttribute`, and `Files`, and `path` must not already exist. Do not run blindly against the Windows default file system or sensitive directories.

In practice, permissions can still be further restricted by `umask` or file-system policy. **Merely supporting the view does not mean the process has privilege to set all requested attributes.**

## 19. Choosing APIs by Code Structure

Some practical guidelines:

### 19.1. Business Logic Knowing Exact Attributes Needed

Prefer typed access:

```java
BasicFileAttributes attrs = Files.readAttributes(
        file, BasicFileAttributes.class);

if (attrs.isRegularFile() && attrs.size() > 1024L) {
    // Process according to business rules.
}
```

This is an **illustrative fragment**, requiring `file` to be defined, imports added, and `IOException` handled. The compiler helps with `long`/`boolean` and prevents string typos.

### 19.2. Statistics Tool with Configurable Attribute List

Use a named list:

```java
Map<String, Object> values = Files.readAttributes(
        file, "basic:size,isRegularFile,lastModifiedTime");
```

However, do not accept an attribute-name string directly from a client request without policy controls. Name lists should be **whitelisted**, and querying owner/ACL may leak system information the client should not see.

### 19.3. Utility Updating One Timestamp

Choose the shortcut:

```java
Files.setLastModifiedTime(file, newTime);
```

Because it is specific, clearly typed, and easy to review. Use `BasicFileAttributeView.setTimes` if multiple timestamps are needed; use `Files.setAttribute` when dispatching by name is genuinely required.

### 19.4. Tools Working with Multiple File-System Providers

Always include a support-checking branch:

```java
PosixFileAttributeView posix = Files.getFileAttributeView(
        file, PosixFileAttributeView.class);
if (posix != null) {
    // Handle POSIX metadata.
} else {
    // Fallback or report view unsupported.
}
```

This is an **illustrative fragment**; do not choose a fallback that **fabricates metadata** just so output JSON contains all keys.

## 20. Case Study: Inspecting an Export File and Updating Its mtime

An export task may create `report.csv`, write content, and then store mtime according to a business-specified instant.

The workflow should separate steps:

1. Choose a safe, writable directory.
2. Create or open the file under a contract that avoids unintended overwrites.
3. Write contents using an appropriate charset/byte API.
4. Close resources; verify whether I/O succeeded or failed.
5. Call `Files.readAttributes(file, BasicFileAttributes.class)` to verify type and size.
6. If business logic requires it, update `lastModifiedTime` with `Files.setLastModifiedTime`.
7. Read back the attributes, applying the precision policy.
8. Do not use mtime as proof that the file was durably written or has valid contents; if integrity is needed, verify via hash/checksum/protocol.

### 20.1. Why Not Use mtime as a Checksum?

Two files with different contents can share the same mtime; a file's timestamp metadata can also be altered without changing contents. File systems also differ in granularity, timestamp behavior, and lag. When content verification is required, rely on data/file digests under an appropriate contract rather than `lastModifiedTime` alone.

### 20.2. When Should Metadata Be Stored Outside the File System?

If business logic needs custom descriptions, approval history, workflow state, or application-level permissions, metadata in a dedicated database/manifest is often more suitable. Do not rely on `UserDefinedFileAttributeView` as storage guaranteed to exist on every drive/provider or survive every copy operation.

## 21. Metadata and Data Safety

### 21.1. Do Not Accept Arbitrary Raw Path + Attribute Name from Clients

An API such as:

```text
POST /set-attribute
path=/sensitive/file
name=posix:permissions
value=...
```

is a dangerous design if clients can pick paths and attributes freely. It can permit altering permissions, hidden flags, owners, ACLs, or out-of-scope metadata.

Instead:

- Authenticate resource IDs and caller authorization.
- Resolve paths within a service-managed base directory.
- Permit only a strict **whitelist of attribute names** genuinely needed.
- Validate value types strictly.
- Prevent path traversal per the threat model, handling symbolic links/TOCTOU and file identity.
- Run under a least-privilege service account.
- Audit sensitive updates without unnecessarily logging secret data.
- Do not report success before the provider completes the operation and state satisfies the contract.

### 21.2. `NOFOLLOW_LINKS` Is Not an Absolute Security Flag

When reading metadata of a link entry itself, `NOFOLLOW` helps distinguish link and target. However, it does not ensure parent directories cannot be swapped with symlinks between steps, does not create a file-system sandbox, and does not elevate privileges.

For user-supplied paths, design platform-appropriate confinement, permissions, and safe file operations rather than adding `NOFOLLOW_LINKS` and treating it as safe.

### 21.3. Attribute Views Are Not a Separate Authorization Layer

Java interfaces only describe how to query/update metadata when permitted. A file-owner view does not grant permission to change owners; an ACL view does not grant permission to edit ACLs; a POSIX view does not unlock read-only files.

A view may be supported yet throw `AccessDeniedException` on update. Code must distinguish “unsupported” from “supported but not permitted”.

## 22. Test Matrix

| Test Case | API | What to Verify |
| --- | --- | --- |
| Regular file `"abc"` | `Files.readAttributes(..., BasicFileAttributes.class)` | `size=3`, `isRegularFile=true` |
| Temp directory | Typed basic attrs | `isDirectory=true` |
| Basic named list | `Files.readAttributes(file,"basic:size,isRegularFile")` | Map has typed `Long`, `Boolean` keys |
| Single named attr | `Files.getAttribute(file,"basic:size")` | Returns `Object` holding `Long` |
| Implicit prefix | `Files.getAttribute(file,"size")` | Uses `basic` view |
| Wildcard | `Files.readAttributes(file,"basic:*")` | Map of available basic attributes |
| Typed view | `Files.getFileAttributeView(file,BasicFileAttributeView.class)` | View `name()="basic"` |
| Typed time write | `view.setTimes(t,null,null)` | Read back `lastModifiedTime` per precision |
| Named time write | `Files.setAttribute(file,"basic:lastModifiedTime",t)` | Read back `FileTime` |
| Typed shortcut | `Files.setLastModifiedTime(file,t)` | Changes mtime per provider |
| Nonexistent attr name | `getAttribute(...,"basic:notARealField")` | Rejects invalid request |
| Writing `size` via basic | `setAttribute(...,"basic:size",...)` | Rejected because read-only |
| Unsupported POSIX view | `getFileAttributeView(...,PosixFileAttributeView.class)` | `null` or supported per provider |
| DOS view | `getFileAttributeView(...,DosFileAttributeView.class)` | Present/absent per provider |
| Follow symbolic link | Default typed/named read | Reads target when target is valid |
| NOFOLLOW symbolic link | Add `LinkOption.NOFOLLOW_LINKS` | Reads link entry itself if supported |
| Missing path | Read metadata | `IOException`, subtype may vary |
| Insufficient permission | Get/set attributes | Permission/I/O error; never assume success |
| Concurrent modification | Two metadata gets | No guarantee of same snapshot/values |

### 22.1. What Should Portable Test Suites Avoid?

- Printing absolute temp-directory paths with random names and hardcoding expected output.
- Printing timestamps in OS local time zones and comparing against fixed date strings.
- Asserting POSIX/DOS/ACL/user views exist on every machine.
- Creating symbolic links without checking provider privileges.
- Requiring exact nanosecond timestamps across all file stores.
- Treating `readAttributes` as an atomic transactional snapshot.
- Skipping cleanup of temp files.
- Testing owner/ACL/permission updates on real user files.

### 22.2. Why Not Compare `fileKey` Across Two Machines?

`fileKey` is provider-specific; even when non-null, it need not share formatting or meaning across two file systems. Tests for file identity should specify the contract and environment explicitly rather than relying on a global `fileKey.toString()`.

## 23. Self-Practice Exercises

**Exercise 1 — Two Approaches.** Compare `Files.getAttribute(file,"basic:size")` with `Files.readAttributes(file,BasicFileAttributes.class).size()`. How do their return types differ?

**Exercise 2 — Attribute Map.** Read `size`, `lastModifiedTime`, and `isRegularFile` together via named bulk read. Explain the `Long`, `FileTime`, and `Boolean` types and why exact key names must be used.

**Exercise 3 — Wildcard.** Run `Files.readAttributes(file,"basic:*")` on a temp file. Iterate over each Map entry and print the key and Java value type without hardcoding key order.

**Exercise 4 — Typed View.** Obtain `BasicFileAttributeView`, call `name()` and `readAttributes()`. Compare the result with `Files.readAttributes(file,BasicFileAttributes.class)`.

**Exercise 5 — Timestamps.** Create a temp file and set `lastModifiedTime` with `view.setTimes(t,null,null)`. Verify with `Files.getLastModifiedTime`, noting precision.

**Exercise 6 — Writing by Name.** Replace `Files.setLastModifiedTime(file,t)` with `Files.setAttribute(file,"basic:lastModifiedTime",t)`. What type must `t` have?

**Exercise 7 — Read-Only.** Try `Files.setAttribute(file,"basic:size",Long.valueOf(10L))`. Why does the API reject it even though `size` is readable?

**Exercise 8 — Invalid Name.** Call `Files.getAttribute(file,"basic:unknownField")`. Explain the difference between an invalid attribute-name error and a permission-denied error.

**Exercise 9 — POSIX View.** Write a function checking whether `PosixFileAttributeView` is supported; only when present, read `permissions`. What result might occur on the Windows default provider?

**Exercise 10 — DOS View.** Check `DosFileAttributeView`. If supported, read `attrs.isHidden()`; do not conclude that this bit alone represents full access control.

**Exercise 11 — Symlink.** On a file system permitting symlink creation, compare `Files.readAttributes(link,BasicFileAttributes.class)` with the `NOFOLLOW_LINKS` overload.

**Exercise 12 — Missing Target.** When reading attributes of a nonexistent file, how should it be handled? Should you return `size=0` as if it were an empty file?

**Exercise 13 — Creation Time.** Why shouldn't you write a test requiring `creationTime` to be updated accurately across every OS/file system?

**Exercise 14 — Snapshot.** A process reads `size`, then reads `lastModifiedTime` in two separate calls. If another process writes to the file in between, what can happen? Does bulk read guarantee an atomic snapshot?

**Exercise 15 — Security.** An API lets clients submit `"posix:permissions"` and an arbitrary path. Point out the risks and propose controls.

**Exercise 16 — Create vs. Update.** If a file must be created with tight POSIX permissions from the start, why can passing `FileAttribute<?>` at creation time be better than creating first and changing permissions afterward?

**Exercise 17 — Data Integrity.** Why cannot `lastModifiedTime` replace a file checksum?

**Exercise 18 — Cross-Platform.** If a program calls `Files.getPosixFilePermissions` unguarded on Windows, how would you redesign it so it runs or clearly reports lack of support?

### Brief Suggested Answers

- **Exercise 1:** Named returns `Object` containing `Long`; typed returns `long`.
- **Exercise 2:** Map stores dynamic key/value pairs; each attribute has its own type contract.
- **Exercise 3:** `"basic:*"` requests available basic fields; Map order must not be assumed.
- **Exercise 4:** Both APIs access the basic metadata group; the view also provides `setTimes`.
- **Exercise 5:** Use `FileTime` and verify after writing according to provider granularity.
- **Exercise 6:** `t` is a `FileTime`.
- **Exercise 7:** `size` is a read-only basic attribute.
- **Exercise 8:** Wrong name is a request/API error; lack of permission is an authorization/I/O issue.
- **Exercise 9:** If the view is unsupported, it may return `null`; do not call view methods.
- **Exercise 10:** The hidden flag is metadata, not a general security policy.
- **Exercise 11:** Default follows target; `NOFOLLOW` reads the link entry itself.
- **Exercise 12:** Handle errors per contract; do not turn missing files into `size=0`.
- **Exercise 13:** Creation time depends on the file system; `setTimes` may not preserve exact precision/range.
- **Exercise 14:** There is no atomic snapshot guarantee; concurrency must be controlled separately.
- **Exercise 15:** Whitelisting, authorization checks, path confinement, least privilege, and race mitigation.
- **Exercise 16:** Helps reduce the window of broader permissions between creation and metadata update.
- **Exercise 17:** Mtime can collide or be changed while contents differ.
- **Exercise 18:** Detect view support and use clear fallbacks/diagnostics.

## 24. Common Mistakes

### 24.1. Assuming `Files.readAttributes` Always Returns a Map

There are **two overloads**: taking `Class<A>` returns a typed object, while taking `String` returns `Map<String,Object>`. When reviewing code, check which overload is called.

### 24.2. Confusing `BasicFileAttributes` and `BasicFileAttributeView`

One is the typed metadata result, while the other is the interface with read/write methods. `attrs.setTimes(...)` does not exist on `BasicFileAttributes`.

### 24.3. Casting Named Attribute Values to the Wrong Type

`basic:size` is `Long`, and `basic:lastModifiedTime` is `FileTime`. Do not cast to `Integer` or `String` because they seem simpler.

### 24.4. Thinking Anything Can Be Written Because `setAttribute` Accepts `Object`

False. The `Object` parameter only lets the API accept various value types by name; it **does not turn read-only attributes into writable ones**.

### 24.5. Omitting the Prefix and Expecting the API to Pick POSIX Automatically

When the prefix is omitted, the default view is `basic`, not a view inferred automatically from the attribute name. For POSIX permissions, use `posix:permissions` and check support.

### 24.6. Hardcoding `PosixFileAttributes` on Windows

POSIX is an optional view. On providers without support, provide branches/fallbacks rather than assuming every OS supports it.

### 24.7. Thinking `FileStore.supportsFileAttributeView` Means Write Permission

View support is not authorization. A supported view can still fail due to permissions.

### 24.8. Storing `fileKey().toString()` as a Global ID

`fileKey` can be null and is implementation-specific. Do not treat it as a UUID.

### 24.9. Treating `BasicFileAttributes.size()` as Total Bytes of an Entire Directory Tree

A directory's size is not the sum of its child files. To sum file sizes, traverse under an explicit policy.

### 24.10. Treating `readAttributes` as an Atomic Snapshot

Bulk reads are not guaranteed by Java to be atomic with other file-system operations. Data can change.

### 24.11. Comparing Nanosecond-Resolution Timestamps Strictly on All File Stores

Granularity differs; compare within tolerances/rules appropriate to the provider.

### 24.12. Treating `creationTime` as Always Writable

Not every file system supports updating creation time in the same way. Check the provider instead of guessing.

### 24.13. Confusing Link Metadata with Target Metadata

Default follows symbolic links; `NOFOLLOW_LINKS` reads the link entry itself. The two have different meanings.

### 24.14. Thinking `NOFOLLOW_LINKS` Eliminates All Path Traversal and Symlink Races

No. It is an option for a specific link read/write operation, not a security sandbox boundary.

### 24.15. Using `Files.isWritable` as Proof That Updating Attributes Will Succeed

Metadata-update privileges vary by ACL/ownership and provider. Perform the authorized operation and handle exceptions.

### 24.16. Assuming `lastModifiedTime` Is Content Authentication

Mtime does not replace hashes, versions, or audit logs.

### 24.17. Using Named Wildcards as a Stable Schema for Network Serialization

Supported metadata depends on the provider. To build a stable JSON API, define a schema and standardize types, times, optional fields, and privacy policies explicitly.

### 24.18. Ignoring Exceptions When Setting Permissions Because “It's Just Metadata”

Permissions/owner/ACLs are real security controls. Handle failures explicitly and never report false success.

## 25. Project Application Checklist

- [ ] Distinguish metadata from file contents.
- [ ] Know whether `Path` points to a file, directory, or symlink, or may not exist.
- [ ] Choose typed `readAttributes(...,Class)` when the schema is fixed.
- [ ] Choose named `readAttributes(...,String)` when a dynamic attribute list is needed, with validation.
- [ ] Know `getAttribute` returns `Object`, avoiding invalid casts.
- [ ] Understand `view:name` prefixes and the `basic` default.
- [ ] Do not assume Map key ordering.
- [ ] Do not try to `setAttribute` read-only basic attributes like `size`.
- [ ] Update mtime via `setLastModifiedTime`/`setTimes`/`setAttribute` with the proper type.
- [ ] Do not assume absolute timestamp precision or atomic updates.
- [ ] Check POSIX/DOS/ACL/user-defined view support.
- [ ] Do not confuse view support with file permissions.
- [ ] Handle `IOException` separately from name/type/view errors.
- [ ] Understand and test `NOFOLLOW_LINKS` when encountering symbolic links.
- [ ] Do not trust `fileKey` as a portable ID.
- [ ] Do not treat directory size as tree total.
- [ ] Enforce path confinement, whitelisting, and authorization on external input.
- [ ] Only modify owner/ACL/permissions when genuinely authorized.
- [ ] Use temporary directories in tests; never alter metadata of user files.
- [ ] Test read-before/read-after when writing metadata is part of the contract.
- [ ] Know `Files.writeString` is Java 11+, while the core attribute APIs covered here date from Java 7.

## 26. Current Official Documentation

- [Java SE 17 — `java.nio.file.Files`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): `readAttributes` (typed and named), `getAttribute`, `setAttribute`, `getFileAttributeView`, `setLastModifiedTime`, and `getFileStore`.
- [Java SE 17 — `java.nio.file.attribute` package](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/package-summary.html): attribute views and metadata types in NIO.2.
- [Java SE 17 — `BasicFileAttributes`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/BasicFileAttributes.html): size, entry type, timestamps, `fileKey`.
- [Java SE 17 — `BasicFileAttributeView`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/BasicFileAttributeView.html): view name `basic`, named field list, `readAttributes`, and `setTimes`.
- [Java SE 17 — `FileTime`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/FileTime.html): time values for attributes.
- [Java SE 17 — `PosixFileAttributeView`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/PosixFileAttributeView.html): owner, group, permissions, and setting permissions on supporting providers.
- [Java SE 17 — `DosFileAttributeView`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/DosFileAttributeView.html): DOS metadata flags currently supported where applicable.
- [Java SE 17 — `AclFileAttributeView`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/AclFileAttributeView.html): ACL metadata.
- [Java SE 17 — `UserDefinedFileAttributeView`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/UserDefinedFileAttributeView.html): application-defined attributes on supporting providers.
- [Java SE 17 — `LinkOption`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/LinkOption.html): `NOFOLLOW_LINKS`.
- [Java SE 17 — `FileStore`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileStore.html): checking metadata view support.

**Conclusion:** Access **by name** uses `Files.getAttribute`, `Files.setAttribute`, and `Files.readAttributes(path,"view:attr1,attr2")`, offering dynamic flexibility while requiring strict control over names and `Object/Map` types. Access **by typed interface** uses `BasicFileAttributes`, `BasicFileAttributeView`, and specialized views when supported, giving compile-time checks for methods and types. Not every attribute is writable, not every view exists on every file system, and bulk reads **do not guarantee an atomic snapshot**. Choose the API to fit your needs, use `FileTime`/`NOFOLLOW_LINKS` with exact semantics, and only update metadata within authorized bounds.