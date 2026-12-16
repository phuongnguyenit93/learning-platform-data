# Reading and Updating File Attributes

When working with files in Java, content is not the only information an application needs to care about. Persistent storage applications also need to know whether a path points to a regular file, directory, or symbolic link; how large the file is; when it was last modified; who owns it; and which access permissions are applied.

Such descriptive information about a file is called **file attributes**. Java NIO provides APIs to read and update them via **Files**, **BasicFileAttributes**, and attribute views. Understanding attributes properly helps applications validate input, manage storage space, detect changes, protect data, and implement appropriate backup or recovery workflows.

## 1. What Are File Attributes?

File attributes are metadata provided by a filesystem or provider to describe an entry. Common attributes include:

- Entry type: regular file, directory, symbolic link, or other entry type.
- Size: number of bytes reported for the entry.
- Timestamps: creation time, last access time, and last modified time.
- Identifier: file key provided by the provider, if available.
- Permissions and owner: read/write/execute permissions, owner, and access control lists.
- System flags: hidden, read-only, archive, or platform-specific flags.

Not every filesystem supports every attribute. Timestamp precision, the meaning of directory size, permission handling, and file key availability depend on the provider, operating system, and filesystem type. Applications should treat metadata as potentially absent or limited, rather than assuming every platform returns the exact same set of attributes.

## 2. Reading Basic Attributes with BasicFileAttributes

The `java.nio.file.attribute` package defines **BasicFileAttributes** for the basic group of attributes typically supported by the default provider. You can read them with **Files.readAttributes**:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static void inspect(Path path) throws IOException {
    BasicFileAttributes attrs =
            Files.readAttributes(path, BasicFileAttributes.class);

    System.out.println("Regular file: " + attrs.isRegularFile());
    System.out.println("Directory: " + attrs.isDirectory());
    System.out.println("Symbolic link: " + attrs.isSymbolicLink());
    System.out.println("Other: " + attrs.isOther());
    System.out.println("Size: " + attrs.size());
    System.out.println("Created: " + attrs.creationTime());
    System.out.println("Last accessed: " + attrs.lastAccessTime());
    System.out.println("Last modified: " + attrs.lastModifiedTime());
    System.out.println("File key: " + attrs.fileKey());
}
~~~

Key methods:

| Method | Meaning |
|---|---|
| isRegularFile() | Entry is a regular file |
| isDirectory() | Entry is a directory |
| isSymbolicLink() | Entry is a symbolic link |
| isOther() | Entry is another type |
| size() | Size in bytes reported by the provider |
| creationTime() | Creation time, if supported |
| lastAccessTime() | Last access time |
| lastModifiedTime() | Last modified time |
| fileKey() | Opaque identifier of the file if supplied by the provider |

**BasicFileAttributes** is a snapshot of attributes read at a point in time. It does not lock the file and does not prevent another process from changing content or metadata immediately afterward. If an operation must rely on the attributes just read, the application must coordinate with locking or re-verify within an appropriate access workflow.

### Size and Entry Type

The size of a regular file is the number of bytes in its content. For directories, the meaning of size depends on the provider and is not the total size of all child files. To calculate the size of a directory tree, traverse its entries and sum the sizes of the relevant files.

Do not inspect only the extension such as .json or .csv to decide the entry type. A path ending in .json could still be a directory or a symbolic link. Check the file type attributes:

~~~java
BasicFileAttributes attrs =
        Files.readAttributes(path, BasicFileAttributes.class);

if (!attrs.isRegularFile()) {
    throw new IOException("Path does not point to a regular file");
}
~~~

By default, attribute-reading APIs usually follow symbolic links. If the application needs to inspect the link itself instead of the target object, use **LinkOption.NOFOLLOW_LINKS**:

~~~java
import java.nio.file.LinkOption;

BasicFileAttributes linkAttrs = Files.readAttributes(
        path,
        BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS);

if (linkAttrs.isSymbolicLink()) {
    System.out.println("Path is a symbolic link");
}
~~~

This difference matters when protecting a storage directory. A symbolic link may lead outside the root directory the application expects to use. Inspecting without following links helps identify it, though it does not by itself resolve all concurrent path modification scenarios.

## 3. Reading Attributes as a Map

When you want to retrieve specific attributes by name rather than creating a typed attribute object, you can use **Files.readAttributes** with a view string returning a Map:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;

static void printBasicMap(Path path) throws IOException {
    Map<String, Object> attrs = Files.readAttributes(
            path,
            "basic:isRegularFile,isDirectory,size,lastModifiedTime");

    System.out.println("Regular: " + attrs.get("isRegularFile"));
    System.out.println("Directory: " + attrs.get("isDirectory"));
    System.out.println("Size: " + attrs.get("size"));
    System.out.println("Modified: " + attrs.get("lastModifiedTime"));
}
~~~

The basic view name is **basic**. Attribute names and value types depend on the requested view. This reading style is useful when an application only needs a small subset of attributes or when handling metadata across multiple provider types.

You can read a single attribute individually using **Files.getAttribute**:

~~~java
Object size = Files.getAttribute(path, "basic:size");
Object modified = Files.getAttribute(path, "basic:lastModifiedTime");
~~~

The returned value is an Object, so you must know the type of the corresponding attribute before casting. For code that requires type safety and accesses several basic attributes, BasicFileAttributes is usually clearer.

## 4. Attribute Views and Attribute Groups

Java organizes metadata operations into **attribute views**. Each view represents a related group of attributes. You can check and obtain a view using **Files.getFileAttributeView**.

| View | Attribute Group | Examples |
|---|---|---|
| BasicFileAttributeView | Basic attributes | file type, size, timestamps, fileKey |
| PosixFileAttributeView | POSIX-style permissions and owner | owner, group, rwx permissions |
| DosFileAttributeView | DOS/Windows-style flags | read-only, hidden, archive, system |
| FileOwnerAttributeView | Owner | read or change owner |
| AclFileAttributeView | Access control list | ACL entries |
| UserDefinedFileAttributeView | Application-defined attributes | custom byte-valued metadata |

A provider may support some views and not others. Before using an optional view, check the returned value or query FileStore support. Do not assume POSIX permissions exist on every Windows drive, or that DOS attributes exist on every Unix filesystem.

Example checking support:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFileAttributeView;

static boolean supportsPosix(Path path) throws IOException {
    FileStore store = Files.getFileStore(path);
    return store.supportsFileAttributeView(
            PosixFileAttributeView.class);
}
~~~

If the entry does not exist yet, check view support at the FileStore level of an existing parent directory, or handle UnsupportedOperationException when creating the file with optional attributes.

## 5. Updating File Timestamps

Basic attributes typically include three timestamps:

- **creationTime**: time the entry was created according to the provider.
- **lastAccessTime**: most recent access time, if tracked by the system.
- **lastModifiedTime**: time content or related metadata was modified per filesystem rules.

You can update the last modified time using **Files.setLastModifiedTime**:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.FileTime;
import java.time.Instant;

static void markModifiedNow(Path path) throws IOException {
    FileTime now = FileTime.from(Instant.now());
    Files.setLastModifiedTime(path, now);
}
~~~

FileTime is NIO's time representation. It can convert to and from Instant for convenient work with Java Time. Actual precision may be lower than Instant's precision; some systems only store timestamps to the second or at coarser granularity.

If you want to update multiple timestamps through a view, use **BasicFileAttributeView.setTimes**:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributeView;
import java.nio.file.attribute.FileTime;

static void updateAccessTime(Path path, FileTime accessTime)
        throws IOException {
    BasicFileAttributeView view = Files.getFileAttributeView(
            path, BasicFileAttributeView.class);
    if (view == null) {
        throw new UnsupportedOperationException(
                "Basic file attribute view is not supported");
    }

    view.setTimes(null, accessTime, null);
}
~~~

The parameters are lastModifiedTime, lastAccessTime, and createTime, in that order. Passing null means no change is requested for that timestamp. The provider may not support updating one or more timestamps; in that case the operation may throw IOException or UnsupportedOperationException.

Do not use lastModifiedTime as absolute proof that content has changed. Timestamps can be rounded, updated manually, preserved during copying, or affected by filesystem policies. If you need to detect content changes, use a checksum, version, or application-managed metadata.

## 6. Updating POSIX Permissions

On POSIX-supporting systems, permissions are typically represented by read, write, and execute groups for owner, group, and others. Java uses **PosixFilePermission** to represent each permission.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFilePermission;
import java.util.EnumSet;
import java.util.Set;

static void restrictToOwner(Path path) throws IOException {
    Set<PosixFilePermission> permissions =
            EnumSet.of(
                    PosixFilePermission.OWNER_READ,
                    PosixFilePermission.OWNER_WRITE);

    Files.setPosixFilePermissions(path, permissions);
}
~~~

The snippet above grants read and write permissions to the owner and removes other permissions. Use it only when the provider supports POSIX. Otherwise, the operation may throw UnsupportedOperationException.

You can read current permissions:

~~~java
Set<PosixFilePermission> current =
        Files.getPosixFilePermissions(path);
System.out.println(current);
~~~

To display a string like rw-r-----, use **PosixFilePermissions.toString**:

~~~java
import java.nio.file.attribute.PosixFilePermissions;

String mode = PosixFilePermissions.toString(current);
System.out.println(mode);
~~~

When creating a new file, you can supply initial permissions using a FileAttribute:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFilePermissions;

Path privateFile = Path.of("data", "private.bin");
Files.createFile(
        privateFile,
        PosixFilePermissions.asFileAttribute(
                PosixFilePermissions.fromString("rw-------")));
~~~

Creation-time attributes can be applied as the entry is created, reducing the window in which the file exists with broader default permissions. This example requires a POSIX-supporting provider and that the file does not already exist.

## 7. Updating DOS Flags and Owner Attributes

On DOS-supporting providers, you can use **DosFileAttributeView** to read or update flags:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.DosFileAttributeView;
import java.nio.file.attribute.DosFileAttributes;

static void hideAndProtect(Path path) throws IOException {
    DosFileAttributeView view = Files.getFileAttributeView(
            path, DosFileAttributeView.class);
    if (view == null) {
        throw new UnsupportedOperationException(
                "DOS attributes are not supported");
    }

    DosFileAttributes attrs = view.readAttributes();
    view.setHidden(true);
    view.setReadOnly(true);
    System.out.println("Archive: " + attrs.isArchive());
}
~~~

DOS flags typically include read-only, hidden, archive, and system. Their meanings and effects are platform-dependent. For example, setting read-only does not replace operating-system access control or security permissions.

The file owner can be read via **Files.getOwner** and updated via FileOwnerAttributeView or Files.setOwner:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

System.out.println(Files.getOwner(path));
~~~

Changing the owner usually requires administrative privileges or appropriate rights for the current user. On systems with ACLs, effective access rights may be influenced by multiple entries and policies beyond the owner.

## 8. Updating Attributes by Name with Files.setAttribute

**Files.setAttribute** lets you update an attribute by view name:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.FileTime;
import java.time.Instant;

static void setModified(Path path) throws IOException {
    Files.setAttribute(
            path,
            "basic:lastModifiedTime",
            FileTime.from(Instant.now()));
}
~~~

Attribute names take the form view:attribute. For example, basic:lastModifiedTime belongs to the basic view; posix:permissions belongs to the POSIX view; dos:hidden belongs to the DOS view. The attribute name, value type, and writability must match the provider.

You can pass **LinkOption.NOFOLLOW_LINKS** if you want to operate on the symbolic link itself instead of its target when supported by the provider:

~~~java
import java.nio.file.LinkOption;

Files.setAttribute(
        path,
        "basic:lastModifiedTime",
        FileTime.from(Instant.now()),
        LinkOption.NOFOLLOW_LINKS);
~~~

For critical operations, typed views are generally easier to read and offer better error checking than attribute name strings. setAttribute is useful when building generic metadata utilities or when view names are configured dynamically.

## 9. Checking Existence, Access Permissions, and File Type

Utility methods on Files provide quick checks:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.LinkOption;

boolean exists = Files.exists(path);
boolean regular = Files.isRegularFile(path);
boolean directory = Files.isDirectory(path);
boolean readable = Files.isReadable(path);
boolean writable = Files.isWritable(path);
boolean executable = Files.isExecutable(path);

boolean linkExists = Files.exists(
        path, LinkOption.NOFOLLOW_LINKS);
~~~

These boolean results are useful for displaying status or making preliminary decisions. However, they are not guarantees that the subsequent operation will definitely succeed. Permissions can change, the file can be deleted or replaced after the check, and Files.exists can return false when the provider cannot determine existence due to an access error.

Do not write logic like "if the file does not exist then create, if it exists then write" using a single exists call followed by a later operation. Two processes can check simultaneously and act together. Use coordinating open/create options such as CREATE_NEW, or locking mechanisms and handle exceptions directly from the actual operation.

## 10. Metadata in Backup and Restore

When backing up a file, the application must decide which attributes must be preserved. Content can be copied using Files.copy; the **COPY_ATTRIBUTES** option requests copying attributes supported by the provider:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void copyWithAttributes(Path source, Path backup)
        throws IOException {
    Files.copy(
            source,
            backup,
            StandardCopyOption.COPY_ATTRIBUTES);
}
~~~

COPY_ATTRIBUTES is a request to copy attributes, but do not assume every specialized attribute is preserved across all providers. If the restore workflow requires exact permissions, owner, ACLs, or timestamps, inspect and apply each attribute group explicitly after copying.

Beyond filesystem metadata, applications often need to store their own business metadata in a backup manifest, for example:

- Relative path in the data tree.
- Expected size and content checksum.
- Data format version.
- Backup creation timestamp and sequence number or snapshot ID.
- Permission attributes to restore if policy permits.

Do not rely solely on timestamps to identify the latest backup or confirm a file has not changed. Combining application-managed checksums and versions is more reliable.

## 11. Errors and Limitations to Handle

When reading or updating attributes, the application should prepare for the following cases:

- **NoSuchFileException:** the path no longer exists at the time of the operation.
- **AccessDeniedException:** the user or process lacks required permissions.
- **UnsupportedOperationException:** the provider does not support the requested view or operation.
- **IOException:** filesystem, device, network, or metadata operation error.
- **SecurityException:** runtime or environment security policy denies the operation.

Some practical notes:

- File key may be null, has an opaque format, and is not guaranteed to be permanently unique. Do not store fileKey as a long-term business ID.
- creationTime may be unsupported; when absent, the provider may return last modified time as a fallback.
- lastAccessTime may not be updated on every read due to filesystem performance optimization policies.
- Timestamp resolution depends on the system; two closely spaced changes may yield the same timestamp value.
- The size of a symbolic link when read without following links is the size of the link object as reported by the provider, not the size of the target file's content.
- Reading attributes and then operating can encounter TOCTOU if the object changes between steps. For critical operations, enforce concurrency control and verify results within the read/write workflow.

## 12. Safe Workflow for Reading and Updating Attributes

For an important data file, you can apply the following workflow:

1. Determine the root directory and validate the path according to application policy.
2. Read BasicFileAttributes with the appropriate choice of following or not following symbolic links.
3. Confirm entry type, size, and business conditions before processing content.
4. Check whether the provider supports the required view before updating specialized permissions or flags.
5. Perform updates through the appropriate typed API, catching and handling specific exceptions.
6. Re-read critical attributes to verify the result, keeping in mind that the re-read still reflects state only at the time of reading.
7. Record necessary metadata in a manifest or operational log, avoiding treating timestamps or fileKey as business identifiers.
8. During backup/restore, verify content checksums and check actual permissions after restoration.

For example, before loading **data/inventory.json**, the application can confirm the path is a regular file, enforce a maximum size limit, check read permission, and then read content. When writing a backup, the application can write content and checksum, copy supported attributes, and then verify the copy is readable.

## Conclusion

BasicFileAttributes provides fundamental information about file type, size, timestamps, and file key. Attribute views extend capabilities to manipulate POSIX permissions, DOS flags, owner, ACLs, and user-defined metadata. Use Files.readAttributes to read, and Files.setLastModifiedTime or the corresponding view to update, while checking provider support. For persistent data, treat attributes as limited metadata subject to concurrent change; combine them with checksums, versions, locking, and backup/restore workflows to protect application state.
