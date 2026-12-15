# Java 7 — File Attributes: Checking Support Before Using an Attribute View

## 1. The Problem: Not Every File System Has the Same Metadata

Java NIO.2 provides APIs to read and update **file attributes**: file type, size, modification times, owner, group, POSIX permissions, DOS flags, ACLs, or extended attributes. These attributes do not exist and do not behave identically across every operating system, drive, network share, ZIP file system, or custom provider.

For example, applications running on Linux often use POSIX permissions; some Windows file systems support DOS flags and ACLs; a ZIP file system may support only a smaller metadata subset. Calling `Files.readAttributes(path, PosixFileAttributes.class)` directly without checking provider/file-store capabilities can throw `UnsupportedOperationException`. Obtaining `PosixFileAttributeView` and ignoring the `null` case can cause `NullPointerException`. Even when a view is supported, **access permissions and I/O errors can still cause operations to fail**.

To write portable code on **Java 17+**, understand three levels of checking:

1. **`FileSystem.supportedFileAttributeViews()`** — the view *names* a `FileSystem` advertises as supported.
2. **`FileStore.supportsFileAttributeView(...)`** — support on the *specific storage volume/store* containing the file.
3. **`Files.getFileAttributeView(path, ViewType.class, options...)`** — obtains the *typed view for a specific `Path`*, which may return `null` if that view type is unavailable.

After checking, you must still **perform reads/writes inside proper exception-handling logic**. This is the most important takeaway of the lesson.

`FileAttributeView`, `FileSystem`, `FileStore`, and related APIs have existed since Java 7 and **remain applicable today**. The examples below use Java 17+ and do not require outdated Java versions.

## 2. How Do an Attribute and an Attribute View Differ?

An **attribute** is a single metadata value, for example:

- `size`: byte count of the file.
- `lastModifiedTime`: last modification time.
- `isDirectory`, `isRegularFile`, `isSymbolicLink`: classification information.
- `owner`, `group`, `permissions`: owner, group, and permissions under a provider-supported model.
- `hidden`, `readonly`: metadata flags provided by the DOS attribute view.
- ACL entries or user-defined attributes, **if** supported by the provider.

A **`FileAttributeView`** is a typed interface for **a group of attributes**. For example, `BasicFileAttributeView` has `readAttributes()` and `setTimes(...)`; `PosixFileAttributeView` can read POSIX permissions and provides permission-setting operations; `AclFileAttributeView` reads/updates ACLs.

Conceptual relationship:

```text
Path ──getFileSystem()────► FileSystem
 │                           └── supportedFileAttributeViews()
 │                               (set of view names at file-system level)
 │
 ├── Files.getFileStore(path)► FileStore
 │                           └── supportsFileAttributeView(...)
 │                               (capabilities of the specific storage store)
 │
 └── Files.getFileAttributeView(path, ViewType.class)
                             └── ViewType or null
                                 └── readAttributes()/set...()
                                     (real I/O, can still fail)
```

A `Path` is a location object, not metadata proof that a file exists; creating `Path.of("missing.txt")` does not create a file on disk. `Files.getFileStore(path)` and attribute-reading calls may access the file system and therefore can throw `IOException`.

## 3. Views You May Encounter in Java SE 17

| Attribute View | Standard View Name | Commonly Accessed Values | Support Status |
| --- | --- | --- | --- |
| `BasicFileAttributeView` | `basic` | Size, file type, timestamps, `fileKey` | **Required support** on every NIO `FileSystem` |
| `PosixFileAttributeView` | `posix` | Owner/group/others permissions, group, owner, and basic attributes | **Depends on file system/file store** |
| `DosFileAttributeView` | `dos` | `readonly`, `hidden`, `system`, `archive` flags plus basic attributes | **Depends on file system/file store** |
| `AclFileAttributeView` | `acl` | List of Access Control Entries (ACL), owner | **Depends on file system/file store** |
| `FileOwnerAttributeView` | `owner` | File owner | **Depends on file system/file store** |
| `UserDefinedFileAttributeView` | `user` | Extended attributes as name/byte-value pairs | **Depends on file system/file store** |

Some providers may advertise additional view names beyond this table, such as provider-specific views. Do not hardcode an assumption that only these exact six names exist in every environment.

**Important:** `BasicFileAttributeView` is the mandatory common baseline; POSIX, DOS, ACL, owner, and user-defined must all be checked. The name `dos` is a Java SE API name still supported wherever a provider offers it; that **does not mean** DOS flags are a general authorization mechanism to prefer for new applications. When writing permission-handling code, choose the **file system's real permission model** and verify capabilities.

### 3.1. Why Is `basic` a Special Exception?

The Javadoc for `FileSystem.supportedFileAttributeViews()` requires the set of names to always contain `"basic"`. `FileStore.supportsFileAttributeView(BasicFileAttributeView.class)` always returns `true`; `Files.getFileAttributeView(path, BasicFileAttributeView.class)` also always returns a basic-type view per the API contract.

Even so, `basic` **being supported does not mean reads always succeed**. If the file is deleted between check and read, lacks permissions, or encounters a provider error, `basic.readAttributes()` can still throw `IOException`. Some basic attributes are optional or synthesized by the provider when the file lacks corresponding data; for example, timestamp precision and `fileKey` availability vary across file systems.

## 4. Level 1 Check: `FileSystem.supportedFileAttributeViews()`

`Path.getFileSystem()` identifies the file system owning the `Path`. From it, call:

```java
Path path = Path.of("data", "sample.txt");
Set<String> viewNames = path.getFileSystem()
        .supportedFileAttributeViews();

boolean supportsBasic = viewNames.contains("basic");
boolean advertisesPosix = viewNames.contains("posix");
boolean advertisesDos = viewNames.contains("dos");
```

This is a **snippet inside a method** with imports for `java.nio.file.Path` and `java.util.Set`. `Set<String>` contains **view names**, not view instances. The returned set **is unmodifiable**; do not call `viewNames.add("posix")` or think adding an element adds attribute support to the file system.

**When to use?**

- Listing broad capabilities of a `FileSystem` at application startup.
- Selecting UI features or conditional processing paths per provider.
- Quickly ruling out definitely unsupported operations: if `"posix"` is absent, do not invoke code requiring POSIX metadata on that file system.

**Limitation:** A `FileSystem` can comprise **multiple `FileStore`s** with different capabilities. A view name advertised at the file-system level **does not guarantee** every volume/mount/file inside it shares the same views. For a specific `Path`, check the corresponding file store or typed view before operating.

### 4.1. Do Not Confuse `FileSystem` with `FileStore`

`FileSystem` is the object managing access to a provider's file hierarchy; `FileStore` represents a storage pool, volume, partition, or other storage mechanism. A single default `FileSystem` on a system can include multiple drives or mounts. Therefore:

- `fs.supportedFileAttributeViews().contains("posix")` is only file-system-level information.
- `store.supportsFileAttributeView("posix")` speaks to the file store you are about to use.
- `Files.getFileAttributeView(path, PosixFileAttributeView.class)` indicates whether the typed view is available for a specific `Path`.

The three checks **complement one another**; they do not completely replace one another.

## 5. Level 2 Check: `FileStore.supportsFileAttributeView()`

Once you have a `Path` to an **existing** file, obtain its `FileStore`:

```java
Path file = Path.of("data", "sample.txt");
FileStore store = Files.getFileStore(file);

boolean basic = store.supportsFileAttributeView(BasicFileAttributeView.class);
boolean posix = store.supportsFileAttributeView(PosixFileAttributeView.class);
boolean dosByName = store.supportsFileAttributeView("dos");
```

This is a snippet placed in a method with imports for `FileStore`, `Files`, `Path`, `BasicFileAttributeView`, `PosixFileAttributeView`, and `IOException` handling. If the file does not exist yet, `Files.getFileStore(file)` can throw `NoSuchFileException` or another `IOException`; **do not call it before an existing path is available and assume it reliably describes where a future file will be created**.

Two overloads:

```java
boolean supportsFileAttributeView(Class<? extends FileAttributeView> type);
boolean supportsFileAttributeView(String name);
```

These are **abbreviated signatures for study**, not methods to declare in your code. The `Class` overload is advantageous when you know the specific view type, while the name overload is convenient for capability lists or view-name configurations.

### 5.1. Do Not Hardcode an OS Name to a Set of Views

Even on the same OS, two `FileStore`s can differ: local file system, network mount, ZIP provider, virtual file system, or specially configured volume. Do not write:

```java
boolean posix = System.getProperty("os.name").contains("Linux");
```

and treat that as sufficient to invoke POSIX views. That is a **fragment illustrating a wrong assumption**: OS name does not reliably reflect capabilities of the **actual file store** holding the `Path`.

Instead, probe at the file-system/storage level, then obtain the view for the specific `Path` and handle exceptions.

### 5.2. Limitations When Querying a `FileStore` on Nonlocal Devices

The Javadoc for `FileStore.supportsFileAttributeView(...)` notes that for the **default provider and file stores that are not local devices**, the method may not guarantee exact results. Network drives, mounted file systems, or specialized providers must be tested in the target environment.

Consequently, pre-checking is only a **capability probe**. The success of `view.readAttributes()` must still be verified at execution time. Even when a probe returns true, you can still receive `IOException` due to missing permissions, the file vanishing, or I/O errors.

## 6. Level 3 Check: `Files.getFileAttributeView(...)` Returns a View or `null`

When you want to work in a type-safe manner with a specific attribute view, use:

```java
PosixFileAttributeView view = Files.getFileAttributeView(
        path, PosixFileAttributeView.class);

if (view != null) {
    PosixFileAttributes attrs = view.readAttributes();
    System.out.println(attrs.permissions());
} else {
    System.out.println("POSIX metadata is unavailable on this path");
}
```

This is a **snippet inside a method** with `Path path`, imports for `Files`, `PosixFileAttributeView`, and `PosixFileAttributes`, and `IOException` handling.

**Key contract:** `Files.getFileAttributeView(path, type, options...)` returns a **view instance if the view type is supported**, or **`null` if that view type is unavailable**. For `BasicFileAttributeView.class`, the Javadoc guarantees returning an instance. Do not call `view.readAttributes()` on an optional view before checking `view != null`.

A view object can be created without the actual attributes having been read successfully yet. Do not treat `view != null` as a guarantee that “the file exists, reading is permitted, and the operation will succeed”.

### 6.1. For Optional Attributes, Should All Three Levels Always Be Checked?

In an application that needs clear tiered capability reporting, this sequence is useful:

```java
boolean declared = path.getFileSystem()
        .supportedFileAttributeViews().contains("posix");

boolean onStore = declared
        && Files.getFileStore(path)
                .supportsFileAttributeView(PosixFileAttributeView.class);

if (onStore) {
    PosixFileAttributeView view = Files.getFileAttributeView(
            path, PosixFileAttributeView.class);
    if (view != null) {
        PosixFileAttributes attrs = view.readAttributes();
        // Process attrs here; still need to catch IOException outside.
    }
}
```

This is a snippet inside a method and requires `IOException` handling. It is a **three-level probing** pattern, especially fitting when an application wants to decide how to present features or pick a processing branch.

However, **every read does not have to invoke all three levels**. If you only need POSIX attributes on a single `Path`, you can call `Files.getFileAttributeView(...)`, check for null, and handle `IOException` immediately. Avoid executing three consecutive probes inside a loop processing millions of files when performance matters; optimize based on requirements, sensible caching, and actual measurements.

### 6.2. Using `NOFOLLOW_LINKS` When the Symbolic Link Itself Is the Target of Inspection

```java
BasicFileAttributeView ownEntry = Files.getFileAttributeView(
        path,
        BasicFileAttributeView.class,
        LinkOption.NOFOLLOW_LINKS);

BasicFileAttributes attrs = ownEntry.readAttributes();
System.out.println(attrs.isSymbolicLink());
```

This is a snippet inside a method with `Path path` and imports for `LinkOption`, `BasicFileAttributeView`, `BasicFileAttributes`, `Files`; `IOException` must be handled.

By default, attribute-reading APIs usually **follow symbolic links** to the target; with `NOFOLLOW_LINKS`, the view is asked to read **the link entry** if the provider supports it. If the provider does not support symbolic links, this option may be ignored per contract. Use the option to match the business object you intend to inspect, not as an “absolute security switch”.

## 7. Complete Java 17+ Program and Empirical Results

This example creates a real temporary file, writes three UTF-8 bytes, queries capabilities at all three levels, and reads POSIX/DOS views **only if support is advertised**. The program **does not modify permissions, owners, ACLs, or special metadata**; it only reads. The temp file is deleted in `finally`.

Create **`AttributeViewSupportDemo.java`**:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileStore;
import java.nio.file.FileSystem;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributeView;
import java.nio.file.attribute.DosFileAttributeView;
import java.nio.file.attribute.PosixFileAttributeView;
import java.util.Set;

public class AttributeViewSupportDemo {
    public static void main(String[] args) throws IOException {
        Path file = Files.createTempFile("attribute-view-demo-", ".txt");
        try {
            Files.writeString(file, "abc", StandardCharsets.UTF_8);

            FileSystem fs = file.getFileSystem();
            FileStore store = Files.getFileStore(file);
            Set<String> supported = fs.supportedFileAttributeViews();

            System.out.println("filesystem has basic = " +
                    supported.contains("basic"));
            System.out.println("store has basic = " +
                    store.supportsFileAttributeView(BasicFileAttributeView.class));

            BasicFileAttributeView basic = Files.getFileAttributeView(
                    file, BasicFileAttributeView.class, LinkOption.NOFOLLOW_LINKS);
            System.out.println("basic view present = " + (basic != null));
            if (basic == null) {
                throw new IllegalStateException("Basic view must be available");
            }
            System.out.println("basic regular file = " +
                    basic.readAttributes().isRegularFile());
            System.out.println("basic size = " + basic.readAttributes().size());

            boolean posixPossible = supported.contains("posix")
                    && store.supportsFileAttributeView(PosixFileAttributeView.class);
            System.out.println("posix advertised = " + posixPossible);
            if (posixPossible) {
                PosixFileAttributeView posix = Files.getFileAttributeView(
                        file, PosixFileAttributeView.class,
                        LinkOption.NOFOLLOW_LINKS);
                if (posix != null) {
                    posix.readAttributes();
                    System.out.println("posix view = usable");
                } else {
                    System.out.println("posix view = unavailable");
                }
            } else {
                System.out.println("posix view = skipped");
            }

            boolean dosPossible = supported.contains("dos")
                    && store.supportsFileAttributeView(DosFileAttributeView.class);
            System.out.println("dos advertised = " + dosPossible);
            if (dosPossible) {
                DosFileAttributeView dos = Files.getFileAttributeView(
                        file, DosFileAttributeView.class,
                        LinkOption.NOFOLLOW_LINKS);
                if (dos != null) {
                    dos.readAttributes();
                    System.out.println("dos view = usable");
                } else {
                    System.out.println("dos view = unavailable");
                }
            } else {
                System.out.println("dos view = skipped");
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

Compile and run:

```bash
javac --release 17 AttributeViewSupportDemo.java
java AttributeViewSupportDemo
```

**Actual stdout on the Windows test machine with JDK 24 (not fixed output across all OSes):**

```text
filesystem has basic = true
store has basic = true
basic view present = true
basic regular file = true
basic size = 3
posix advertised = false
posix view = skipped
dos advertised = true
dos view = usable
```

**Lines that vary by platform:** `posix advertised`, `posix view`, `dos advertised`, `dos view`. For instance, a file store supporting POSIX can print `posix advertised = true` and then `posix view = usable`; a provider without DOS view prints `dos advertised = false` and `dos view = skipped`. Those differences are **the point of the lesson**, not a program bug.

**Why should certain lines always match when I/O succeeds?**

1. `"basic"` is always in the supported view set per the `FileSystem` contract.
2. `FileStore.supportsFileAttributeView(BasicFileAttributeView.class)` returns true per contract.
3. `Files.getFileAttributeView(..., BasicFileAttributeView.class)` returns a non-null view.
4. The temporary file is a regular file, and UTF-8 `"abc"` is three bytes.
5. The POSIX/DOS branches run only if both capability tiers advertise support, and then still check the typed view for null before reading.

If `Files.createTempFile`, `getFileStore`, `readAttributes`, or cleanup encounters a file-system error, the program can throw `IOException`; that is valid behavior that real applications must handle. The example puts `throws IOException` on `main` for brevity, not as a default service error-handling policy.

### 7.1. Purpose of the Example, Not “Forcing the System to Support Both”

The program does not call `setPermissions`, `setReadOnly`, or `setAcl` just to test whether they are supported; attempting metadata writes can alter permissions, affect real files, or trigger permission errors. Instead, it uses proper capability APIs and a temporary file created by the program itself.

Nor does it use `System.getProperty("os.name")` to guess whether POSIX/DOS will be present. The condition is the actual capability of the `FileSystem`/`FileStore` associated with the `Path`.

## 8. Reading Attributes Without Holding a View Instance

NIO.2 offers several ways to access metadata:

### 8.1. Read Strongly Typed Basic Attributes

```java
BasicFileAttributes attrs =
        Files.readAttributes(path, BasicFileAttributes.class);
System.out.println(attrs.size());
System.out.println(attrs.lastModifiedTime());
```

This is a snippet inside a method with `Path path`, imports for `Files` and `BasicFileAttributes`, and `IOException` handling. Basic attributes are guaranteed to be supported; reading can still fail if `Path` is inaccessible.

### 8.2. Read POSIX Attributes After Checking Capability First

```java
PosixFileAttributeView view = Files.getFileAttributeView(
        path, PosixFileAttributeView.class,
        LinkOption.NOFOLLOW_LINKS);

if (view != null) {
    PosixFileAttributes attrs = view.readAttributes();
    System.out.println(PosixFilePermissions.toString(attrs.permissions()));
} else {
    System.out.println("POSIX attributes are unavailable");
}
```

This is a snippet with imports `PosixFileAttributeView`, `PosixFileAttributes`, `PosixFilePermissions`, `Files`, `Path`, `LinkOption`; `IOException` still must be handled.

**Do not call** `Files.readAttributes(path, PosixFileAttributes.class)` unconditionally in an application meant to run cross-platform. If the provider lacks the POSIX view, the class-based overload can throw `UnsupportedOperationException`. Handle that error or use a typed-view probe.

### 8.3. Dynamic Access Using View Name and Attribute Names

```java
Map<String, Object> attrs =
        Files.readAttributes(path, "basic:size,lastModifiedTime");
System.out.println(attrs.get("size"));
```

This is a snippet inside a method with `Path path` and import `java.util.Map`. The syntax string has the form **`view-name:attribute-list`**, for example `"basic:size,lastModifiedTime"`. It is useful when attribute names are chosen dynamically, at the cost of some compile-time type checking; code must know the returned object types.

If the requested view/attribute string is unsupported, you may receive `UnsupportedOperationException` or `IllegalArgumentException` depending on the case; I/O can still throw `IOException`. Do not use the dynamic string API to bypass support checking.

### 8.4. `Files.getAttribute` / `Files.setAttribute`

APIs such as:

```java
Object size = Files.getAttribute(path, "basic:size");
```

also use view/attribute names. `Files.setAttribute(path, "posix:permissions", value)` should only be executed when the permission model, value type, provider, and process privileges all permit it. **The view's existence does not confirm the caller has permission to modify the attribute.**

In new code with clear attribute types, typed interfaces and `Files.readAttributes(path, AttributeType.class)` are usually easier to read and less prone to type mistakes.

## 9. Optional Views: POSIX, DOS, ACL, Owner, and User-Defined

### 9.1. POSIX Permissions

`PosixFileAttributeView` supports the owner/group/others model with POSIX read, write, and execute permission flags. It suits file systems/providers offering those semantics. Reading:

```java
PosixFileAttributeView posix = Files.getFileAttributeView(
        file, PosixFileAttributeView.class);
if (posix != null) {
    Set<PosixFilePermission> permissions =
            posix.readAttributes().permissions();
    System.out.println(PosixFilePermissions.toString(permissions));
}
```

This is a snippet inside a method with `Path file` and imports from `java.nio.file.attribute`, `Files`, `Set`; `IOException` must be handled.

If an application **strictly requires** setting specific POSIX permissions to protect data, do not silently skip setting permissions when the view is unsupported. When a security requirement cannot be satisfied, **fail closed** or switch to an equivalent protection mechanism designed specifically for that provider.

### 9.2. DOS Metadata Flags

`DosFileAttributeView` provides flags such as read-only, hidden, system, and archive when supported by the provider:

```java
DosFileAttributeView dos = Files.getFileAttributeView(
        file, DosFileAttributeView.class);
if (dos != null) {
    DosFileAttributes attrs = dos.readAttributes();
    System.out.println(attrs.isHidden());
}
```

This is a snippet with imports `DosFileAttributeView` and `DosFileAttributes`, plus `IOException` handling. These flags are DOS-model metadata; **they are not fully equivalent to system permissions/ACLs** and should not replace application authorization mechanisms.

### 9.3. ACL Metadata

`AclFileAttributeView` describes a list of ACL entries and owner when supported by the file store:

```java
AclFileAttributeView acl = Files.getFileAttributeView(
        file, AclFileAttributeView.class);

if (acl != null) {
    int entryCount = acl.getAcl().size();
    System.out.println("ACL entries: " + entryCount);
}
```

Snippet inside a method importing `AclFileAttributeView` and handling `IOException`. Do not log full identity/permission lists to unauthorized places, as ACLs may contain sensitive data. ACL structure and interpretation also depend on the provider; do not assume POSIX permission bits can represent every ACL entry.

### 9.4. Owner Metadata

`FileOwnerAttributeView` grants access to owner information on supporting providers. Checking:

```java
FileOwnerAttributeView owner = Files.getFileAttributeView(
        file, FileOwnerAttributeView.class);

if (owner != null) {
    System.out.println(owner.getOwner().getName());
}
```

This is a snippet with imports and `IOException` handling. Owner names depend on the system and are not portable identifiers across machines. To grant access, use the system's security policies rather than merely comparing owner name strings.

### 9.5. User-Defined Attributes

`UserDefinedFileAttributeView` gives access to provider-supported name/byte-value pairs, often related to **extended attributes**:

```java
UserDefinedFileAttributeView user = Files.getFileAttributeView(
        file, UserDefinedFileAttributeView.class);

if (user != null) {
    List<String> attributeNames = user.list();
    System.out.println("User attribute count: " + attributeNames.size());
}
```

This is a snippet inside a method with imports `UserDefinedFileAttributeView`, `List`, and `IOException` handling. Do not store secrets or critical business state casually in extended attributes: copying, syncing, backup, and cross-filesystem support can vary.

### 9.6. Availability Does Not Mean Modification Permission

`PosixFileAttributeView`, `DosFileAttributeView`, and `AclFileAttributeView` all have **metadata-modifying** methods. Even if `supportsFileAttributeView` returns true and `getFileAttributeView` returns a non-null view, calling `setPermissions` / `setReadOnly` / `setAcl` can still fail due to process privileges, security policy, read-only mounts, or I/O errors.

Write programs around **capabilities, permissions, and business contracts**—do not treat a capability probe as an authorization check.

## 10. Designing Fallbacks: Optional Feature vs. Mandatory Requirement

When a view is unsupported, the application must decide based on the nature of the feature.

| Scenario | Reasonable Handling |
| --- | --- |
| Display only size, file type, modified date | Prefer `BasicFileAttributes`, present on every NIO `FileSystem` |
| Also show POSIX permissions if present | Check optional support; if absent, hide the item or show “unsupported” |
| Strictly require POSIX permissions before saving secrets | If provider lacks support, **reject the operation** or use another designed security mechanism |
| UI showing DOS/ACL flags if available | Check the corresponding view; do not force every OS to have the same flags |
| Save optional extended metadata | Check `UserDefinedFileAttributeView` and handle errors; plan for metadata not surviving copies |
| Read metadata from a network share | Probe capabilities, still anticipate `IOException`, and do not place absolute trust in remote storage probes |
| Read metadata needing accurate symlink state | Choose `NOFOLLOW_LINKS` and check provider; do not guess from filename |

### 10.1. Type-Safe Fallback Pattern Without Silently Dropping Errors

```java
static String describePermissions(Path path) throws IOException {
    PosixFileAttributeView view = Files.getFileAttributeView(
            path, PosixFileAttributeView.class);

    if (view == null) {
        return "POSIX permissions unavailable";
    }
    return PosixFilePermissions.toString(
            view.readAttributes().permissions());
}
```

This is an illustrative method requiring imports for `Path`, `Files`, `IOException`, and POSIX classes. If the view is absent, it returns a clear message. If the view is present but reading fails, **`IOException` propagates** instead of being disguised as “unsupported”.

**Distinguish three states:** *(1) Unsupported; (2) Supported, but read failed; (3) Read succeeded.* For critical applications, do not collapse all three into a single boolean `false`, which hides permission or infrastructure errors.

### 10.2. If Only General Information Is Needed, Don't Complicate Things with Optional Views

To check regular files, size, and `lastModifiedTime`, `Files.readAttributes(path, BasicFileAttributes.class)` is a more sensible and portable choice than trying to call POSIX/DOS just for data `basic` already has. Avoid depending on specialized views when requirements do not demand them.

## 11. `LinkOption.NOFOLLOW_LINKS` and Symbolic Links

If `Path` is a symbolic link, the question “whose metadata?” must be decided:

- **Follow link (default):** read attributes of the **target** the symlink points to.
- **Do not follow link:** use `LinkOption.NOFOLLOW_LINKS` to request reading metadata of **the link entry itself**.

```java
BasicFileAttributes targetAttrs =
        Files.readAttributes(path, BasicFileAttributes.class);

BasicFileAttributes linkAttrs =
        Files.readAttributes(path, BasicFileAttributes.class,
                LinkOption.NOFOLLOW_LINKS);
```

This is a snippet inside a method with `Path path` and imports `Files`, `LinkOption`, `BasicFileAttributes`, with `IOException` handling. If `Path` is not a symlink, both results may match; if it is a symlink, type, size, or timestamps may differ.

**Do not assume `NOFOLLOW_LINKS` is implemented identically by every provider**: some providers do not support symbolic links and ignore this option. Additionally, the file system can change between reading attributes and opening the real file (*time-of-check/time-of-use race*). `NOFOLLOW_LINKS` addresses only the **follow vs. don't-follow link** aspect of that specific operation, not a general security sandbox.

## 12. Choosing Checks Across `FileSystem`, `FileStore`, and Each `Path`

### 12.1. `FileSystem`-Level Capability — When Is It Enough?

If performing one-time feature discovery, such as deciding whether a UI displays a “View POSIX permissions” button, `fs.supportedFileAttributeViews()` gives an initial signal. However, if the application operates across multiple mounts, inspect where the `Path` is actually stored because a file system can span multiple `FileStore`s.

### 12.2. `FileStore`-Level Capability — When Is It Needed?

When starting specific file operations on a volume, `Files.getFileStore(path)` followed by `supportsFileAttributeView` helps choose the processing path more accurately. Still, do not treat `FileStore` status as a permanent cache when mounts, network shares, or execution environments change.

### 12.3. `Path`-Level View — Use Right Before I/O

For real operations, `Files.getFileAttributeView(path, View.class)` obtains the typed view or `null`. Then read/write metadata, handling `IOException` and other errors appropriately. This is the most important step to avoid dereferencing a nonexistent view.

### 12.4. Reference Decision Tree

```text
Is only "basic" metadata needed?
  ├─ Yes → Files.readAttributes(path, BasicFileAttributes.class)
  │        └─ Handle IOException.
  └─ No  → Pick the specialized view actually needed.
             │
             ├─ Check FileSystem.supportedFileAttributeViews()
             ├─ If needed: Files.getFileStore(path)
             │            .supportsFileAttributeView(ViewType.class)
             ├─ Files.getFileAttributeView(path, ViewType.class)
             │    ├─ null → "unsupported" branch
             │    └─ view → readAttributes()/getAcl()/list()...
             │                 ├─ success → process metadata
             │                 └─ IOException → handle I/O error
             └─ If the feature is a mandatory security requirement:
                        unsupported → fail closed.
```

This is a **conceptual decision tree**, not an algorithm that prevents all races. On remote providers, check results can be less reliable; on any provider, files can change or be deleted between check and operation.

## 13. Exceptions and States to Distinguish

| Scenario | Possible Symptom | Right Mindset |
| --- | --- | --- |
| Optional view unavailable | `Files.getFileAttributeView` returns `null` | Unsupported branch; do not invoke methods on `null` |
| Typed `Files.readAttributes` with missing view | `UnsupportedOperationException` | Do not infer a permission error; check capabilities/design fallback |
| Invalid dynamic view/attribute name | `IllegalArgumentException` or `UnsupportedOperationException` depending on API | Fix name/schema or check provider |
| File missing at access time | `NoSuchFileException` or corresponding `IOException` | Possible race; do not lump into unsupported |
| Insufficient permission to read metadata | `AccessDeniedException`/`IOException` or security failure per environment | Separate permission error from unsupported |
| Remote `FileStore` returns inaccurate capability | Probe may not reflect actual operation outcome | Perform I/O with error handling |
| File is a symlink | May follow link or read link itself per `LinkOption` | Choose policy before reading |
| Provider supports view, but read-only | Setters may fail | Capability differs from modification privilege |
| Metadata missing/not truly stored | Synthesized values, low precision, null `fileKey`, etc. | Do not ascribe stronger guarantees than the spec |

### 13.1. Do Not Catch `NullPointerException` to Detect a Missing View

Wrong:

```java
PosixFileAttributeView posix =
        Files.getFileAttributeView(path, PosixFileAttributeView.class);
posix.readAttributes(); // May throw NullPointerException.
```

This snippet illustrates **buggy code**. Replace with `if (posix != null)` and read inside proper `IOException` handling. Catching `NullPointerException` to “get past it” can mask other bugs.

### 13.2. Do Not Swallow All `IOException`s as “Unsupported”

Wrong:

```java
try {
    return Files.readAttributes(path, PosixFileAttributes.class);
} catch (Exception ignored) {
    return null;
}
```

This is an **anti-pattern** illustrated inside a method with `Path path`; not recommended code. It equates an unsupported provider with permission denied, deleted files, disk failures, and logic bugs.

Better: check capabilities/`null` where appropriate; throw or record real `IOException`s, and fall back only when the business contract allows it.

## 14. Do Not Treat Support Checks as Access Permission Checks

`supportsFileAttributeView` describes **attribute storage capability**, not “the caller is allowed to read/write every attribute”. For example:

- POSIX view is supported, yet the process lacks permission to change owner/group.
- ACL view exists, yet the caller lacks permission to modify ACLs.
- File store is not read-only, yet the specific directory/file has an ACL restricting operations.
- A user can read basic attributes, yet lacks permission to read sensitive user-defined attributes.
- Provider advertises the view, yet data resides on a temporarily unreachable network share.

Therefore, do not write:

```java
if (store.supportsFileAttributeView(PosixFileAttributeView.class)) {
    // Does not mean setPermissions is guaranteed to succeed.
}
```

If the task involves **data security**, validate authorization and handle failures right at the operation; if required metadata cannot be set, never fall back to storing data with broader permissions.

### 14.1. `FileStore.isReadOnly()` Also Does Not Replace Attempting the Operation

`store.isReadOnly()` indicates whether the file store is reported as read-only. If true, you cannot expect to modify data; if false, you may still lack permission on a specific file. In security-sensitive workflows, access control must be enforced in the design and errors handled during actual I/O.

## 15. Different Providers: Windows, Linux, macOS, ZIP, and Network

NIO.2 works with many kinds of `FileSystemProvider`. The same Java API does not imply uniform capabilities:

- **Windows default file system:** may advertise `dos` and `acl`; do not demand POSIX permissions if the provider lacks them.
- **Linux/macOS on POSIX-supporting file systems:** typically advertise `posix`, though special volumes/mounts may differ.
- **ZIP file system (`jdk.zipfs`):** views/metadata follow only the ZIP provider's capabilities; do not assume POSIX/ACL permissions like a physical disk file.
- **Network shares/remote file systems:** reading or updating metadata may be restricted; `FileStore` probes do not always match local devices in accuracy.
- **Custom providers:** may define custom view names, extended attribute data, or only a minimal metadata set.

Consequently, **do not use OS names as a boolean substitute for probing**. When an application genuinely runs across providers, test against the **target file systems** with real data and permissions.

### 15.1. Do Not Reconstruct a New `Path` and Assume the Same Provider

A `Path` already carries its own `getFileSystem()`. If an application receives a `Path` from a ZIP or custom provider, use that `Path` directly with `Files.getFileAttributeView` and `Files.getFileStore`; do not convert via `path.toString()` and call `Path.of(...)`, which typically switches back to the **default provider** and loses the original file-system context.

### 15.2. Can Support Results Be Cached?

File-system/store-level results are sometimes cached to avoid repeated probes. However, consider:

- Different `FileStore`s have different capabilities.
- Mounts/connections/providers can change over the application's lifetime.
- Remote file systems may report inaccurate information.
- Permission and I/O errors must still be handled on every operation.

**Caching is an optimization, not a substitute for error handling.** Do not store a cached boolean `posixSupported=true` and drop all null/exception checks for the lifetime of a service.

## 16. Testing Compatibility Across Environments

Do not write unit tests like:

```java
assertTrue(path.getFileSystem()
        .supportedFileAttributeViews().contains("posix"));
```

That is a **snippet illustrating an unportable assumption**. It may pass on a dev machine and fail on Windows or other providers. If a test specifically verifies a POSIX-only feature, use an **assumption/skip** when the capability is absent, alongside real integration tests on a file system requiring support.

Good testing practices:

1. **Baseline tests on all systems:** `"basic"` is available, `BasicFileAttributeView` is non-null, newly created files have the expected size.
2. **Conditional POSIX/DOS tests:** if `FileSystem`, `FileStore`, and typed view support it, read; otherwise verify the application takes its defined fallback branch.
3. **Permission error tests:** run under appropriate user/privileges to confirm code does not turn permission errors into “unsupported”.
4. **`NOFOLLOW_LINKS` tests:** if the provider supports symbolic links, test a link to a file and compare semantics; do not require it on providers without symlinks.
5. **Nonexistent path tests:** if checking `FileStore`/`readAttributes` throws `IOException`, code must report the error clearly.
6. **Other providers:** ZIP `FileSystem` if the product uses it; ensure POSIX/ACL are not assumed.
7. **Isolated metadata mutation tests:** only on temp files with cleanup; never alter owners/permissions of real user files in unit tests.
8. **Test environment-dependent behavior without hardcoding output:** POSIX/DOS info varies; assert handling rules rather than one fixed value across all OSes.

### 16.1. Separating “Unsupported” from “Cannot Read”

A valuable test verifies the application reports distinctly:

- `UNSUPPORTED` when the view is absent (null or capability not advertised).
- `IO_FAILURE` when the view exists but reading fails due to I/O.
- `SUCCESS` when attributes are read properly.

At the domain layer, you can use a three-state result type instead of returning `null` for all failures; this makes operations easier to diagnose.

## 17. Performance and Consistency When Reading Metadata

Every `Files.getFileStore` or `view.readAttributes()` call may reach into the OS/provider and incur I/O. When scanning hundreds of thousands of `Path`s, avoid running all three probe layers and multiple reads on every single entry.

- **Use `basic` only** when requirements are general enough.
- **Read in bulk** where possible, such as `Files.readAttributes(path, BasicFileAttributes.class)` or `view.readAttributes()`.
- During tree traversal, `Files.walkFileTree`/`Files.find` can supply basic attributes in callbacks/matchers, avoiding redundant reads; still account for data timing and symlink policy.
- Use optional views only where truly needed.
- If caching view capabilities, scope by `FileSystem`/`FileStore` and consider environmental changes.
- Do not assume attribute snapshots are atomic with all file-system operations: the Javadoc allows implementation-specific atomicity for attribute reads.

**Important:** Reading metadata and opening a file are **two separate operations**. Users or other processes can replace files, change permissions, or swap symlinks in between; reading metadata does not lock the file.

## 18. Common Pitfalls

**Pitfall 1 — Assuming the POSIX view exists just because the app runs on Linux.** Insufficient. Check provider/file store/path.

**Pitfall 2 — Assuming the DOS view exists just because the app runs on Windows.** Insufficient. The specific file system and provider decide.

**Pitfall 3 — Checking only `FileSystem.supportedFileAttributeViews()` and applying it to every mount.** A `FileSystem` can hold multiple `FileStore`s with differing capabilities.

**Pitfall 4 — Failing to check `Files.getFileAttributeView(...)` for null.** Optional views can be null; dereferencing throws.

**Pitfall 5 — Thinking view support equals permission to read/write metadata.** Capability differs from authorization; I/O can still fail.

**Pitfall 6 — Calling `Files.readAttributes(path, PosixFileAttributes.class)` unconditionally in portable code.** Missing views can throw `UnsupportedOperationException`.

**Pitfall 7 — Catching every `Exception` and ignoring it.** Masks permission errors, vanished files, or logic bugs.

**Pitfall 8 — Thinking `Files.getFileStore(path)` never requires the file to exist.** It can access the file system and throw `IOException`.

**Pitfall 9 — Assuming `FileStore.supportsFileAttributeView` is always accurate on network stores.** The Javadoc notes limitations for the default provider on nonlocal storage.

**Pitfall 10 — Confusing `FileStoreAttributeView` with `FileAttributeView`.** One targets **store** metadata and the other **per-file** metadata; they are not interchangeable.

**Pitfall 11 — Treating `basic` as an optional view.** Java NIO mandates basic support; however, reading `basic` can still fail with I/O errors.

**Pitfall 12 — Assuming timestamps/`fileKey` are always complete and exact.** Providers may synthesize or omit optional fields; follow the contract.

**Pitfall 13 — Using `NOFOLLOW_LINKS` and assuming no symlink race is possible.** Link policy on a single read does not lock the file system.

**Pitfall 14 — Treating the `dos:readonly` flag as security permissions equivalent to ACLs.** They are different metadata models.

**Pitfall 15 — Catching `NullPointerException` to handle unsupported views.** Check `null` explicitly to avoid hiding bugs.

**Pitfall 16 — Hardcoding the list of view names as immutable across providers.** Provider-specific views can exist beyond standard names.

**Pitfall 17 — Converting `Path` to `path.toString()` and rebuilding a default `Path`.** Can switch providers from ZIP/remote to local and probe the wrong store.

**Pitfall 18 — Turning a mandatory permission requirement into a silent fallback.** If a security policy cannot be enforced, never create data in a less secure state just to continue.

**Pitfall 19 — Writing unit tests that modify ACLs on real environment files.** Fragile and unportable; use temp files, clean up, and check support and permissions.

**Pitfall 20 — Caching capabilities once and dropping exception handling.** File systems, mounts, permissions, files, and network state can change.

## 19. Code Review Checklist

- [ ] Is the **metadata actually needed** in the `basic` group, or does it require POSIX/DOS/ACL/owner/user?
- [ ] Have OS/volume name guesses been avoided for capability detection?
- [ ] If doing feature discovery, is `FileSystem.supportedFileAttributeViews()` queried and understood as a set of names?
- [ ] When operating on a specific `Path`, is `FileStore.supportsFileAttributeView(...)` considered where appropriate?
- [ ] Is it recognized that `Files.getFileStore(path)` can throw `IOException` and needs an existing path?
- [ ] For optional typed views, is **null checked** before calling `readAttributes`/setters?
- [ ] Is `IOException` handled at the actual read/write step even if capability probes succeeded?
- [ ] Is “unsupported” distinguished from permission denied / missing file / provider I/O error?
- [ ] If permissions are a mandatory security requirement, does it **fail closed** when unavailable?
- [ ] If only reading size/time/type, is the `basic` view used to reduce platform coupling?
- [ ] Is `NOFOLLOW_LINKS` chosen intentionally and TOCTOU evaluated?
- [ ] Is reading/writing owner, ACL, or extended attributes avoided when unnecessary?
- [ ] Are probe limitations on nonlocal `FileStore`s and other providers recognized?
- [ ] Is dynamic `"view-name:attribute-name"` syntax handled with a clear schema rather than arbitrary input?
- [ ] Is code tested on Windows/Linux/macOS/target file systems instead of hardcoding `posix=true`?
- [ ] When using ZIP/custom providers, are `Path`s kept in their original `FileSystem`?
- [ ] Is stat/`readAttributes` cost measured when scanning many files?
- [ ] Are capability caches avoided as immutable truth, keeping error checks on I/O?
- [ ] Are missing files, swapped symlinks, and denied permissions tested?
- [ ] When logging owner/ACL info, is sensitive data exposure minimized?

## 20. Self-Check Questions

**1.** What type does `FileSystem.supportedFileAttributeViews()` return? — **`Set<String>`** of view names advertised by the file system; always contains `"basic"`.

**2.** What are the main overloads of `FileStore.supportsFileAttributeView(...)`? — Accepts **`Class<? extends FileAttributeView>`** or a **String view name**.

**3.** Why check at the `FileStore` level even if `FileSystem` reports the view? — One file system can contain multiple stores with different capabilities.

**4.** What can `Files.getFileAttributeView(path, PosixFileAttributeView.class)` return when the provider lacks POSIX? — **`null`**.

**5.** Is `Files.getFileAttributeView(path, BasicFileAttributeView.class)` required to be non-null? — **Yes**, per the Java NIO contract.

**6.** Does `basic` always being present mean `readAttributes()` always succeeds? — **No**; I/O, permissions, or a vanished file can cause errors.

**7.** If only size and `lastModifiedTime` are needed, which view is most portable? — **`BasicFileAttributes`/`BasicFileAttributeView`**.

**8.** On Windows, can you assume the ACL view is always present? — **No**, it still depends on the file store/provider.

**9.** To read POSIX permissions, what should you do first? — Check support and non-null typed view, then read with `IOException` handling.

**10.** If a view is supported but read permission is denied, should that be treated as “unsupported”? — **No**; that is a different access/I/O error.

**11.** What does `LinkOption.NOFOLLOW_LINKS` mean? — Requests reading metadata of the symbolic link entry itself instead of following to the target, when supported by the provider.

**12.** Does `NOFOLLOW_LINKS` lock the entry so it cannot be replaced after checking? — **No**, TOCTOU races still exist.

**13.** What can `Files.readAttributes(path, PosixFileAttributes.class)` throw when POSIX is unsupported? — **`UnsupportedOperationException`**.

**14.** Is `FileStore.supportsFileAttributeView` completely accurate for remote file stores? — The Javadoc does not guarantee accurate results for certain nonlocal stores with the default provider.

**15.** Is the DOS read-only flag equivalent to an ACL? — **No**, they are different metadata models.

**16.** What is `FileOwnerAttributeView` used for? — Accessing file **owner** information if supported by the provider.

**17.** What is `UserDefinedFileAttributeView` used for? — Extended metadata as name/byte-value pairs if supported by the file system.

**18.** Should you try setting POSIX permissions and silently skip if unsupported in a mandatory security workflow? — **No**, fail with an error or use an appropriate designed security mechanism.

**19.** Why shouldn't portable tests assert `posix=true` on every machine? — Because support depends on the provider/volume, not a universal JVM property.

**20.** Should you convert a `Path` to a `String` and rebuild it to query a view on a ZIP file system? — **No**, you risk losing the original provider and querying the local file system by mistake.

## Official Documentation (Java SE 17, Still Applicable)

- [Java SE 17 — FileAttributeView](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/FileAttributeView.html): concept of typed file views.
- [Java SE 17 — FileSystem](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystem.html): `supportedFileAttributeViews()` and file system/store relationships.
- [Java SE 17 — FileStore](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileStore.html): `supportsFileAttributeView(Class/String)` and nonlocal storage caveats.
- [Java SE 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): `getFileStore`, `getFileAttributeView`, typed/dynamic `readAttributes`, `getAttribute`, and `setAttribute`.
- [Java SE 17 — BasicFileAttributeView](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/BasicFileAttributeView.html): basic metadata and `readAttributes()`.
- [Java SE 17 — PosixFileAttributeView](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/PosixFileAttributeView.html): owner/group/permissions on POSIX-capable providers.
- [Java SE 17 — DosFileAttributeView](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/DosFileAttributeView.html): DOS flags when supported by the provider.
- [Java SE 17 — AclFileAttributeView](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/AclFileAttributeView.html): reading/updating ACLs when available.
- [Java SE 17 — UserDefinedFileAttributeView](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/UserDefinedFileAttributeView.html): extended attributes as name/byte pairs.
- [Java SE 17 — LinkOption](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/LinkOption.html): policy for not following symbolic links.

**Remember:** Before using an optional attribute view, ask **which views the `FileSystem` advertises**, **whether the `Path`'s `FileStore` supports it**, and **whether the typed view for the `Path` itself is non-null**. For `basic`, Java guarantees support; for `posix`, `dos`, `acl`, `owner`, and `user`, check per provider. Even when probes report support, **permissions, file-system changes, and I/O errors must still be handled at the real operation**. If metadata is a mandatory security requirement, never silently skip it when unsupported.