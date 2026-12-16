# Access Permissions, Ownership, and Read-Only Attributes

A file may exist and contain valid data, yet an application still cannot read or update it because the running account lacks the appropriate permissions. Conversely, the fact that a program can read a file does not mean every user on the machine can read that file. The file system manages access permissions, ownership, and attributes such as read-only to control who may view, modify, execute, or manage data.

In Java, the APIs in package **java.nio.file** allow inspecting and modifying many of these attributes through **Path**, **Files**, and attribute views. However, how permissions are represented differs across POSIX (Linux, macOS, and Unix systems), ACLs on Windows, and other file systems. Programs need to check the file system's capabilities and handle cases where an attribute is unsupported.

## 1. What Do Access Permissions Protect?

Access permissions determine which operations an account or process is allowed to perform on a file system object. Common operations include:

- Reading file contents.
- Writing or appending contents.
- Executing a file as a program.
- Listing entries in a directory.
- Creating, renaming, or deleting entries in a directory.
- Reading or modifying the object's metadata and permissions.

Permissions are evaluated according to the identity of the process performing the operation. A Java application running under service account **app-service** is subject to that account's permissions, even if the user logged into the machine has administrative privileges. A developer's permissions when running an IDE may also differ from the permissions of the account running the application in production.

For example, an application stores secret configuration in **data/credentials.json**. If the file permits all users to read, another process on the same machine can obtain its contents. If only the owner is allowed to read and write, the access scope is narrower. Parent directory permissions also matter: users need traversal permissions through directories along the path to access the file.

Access permissions are an operating-system protection layer. The application still must authenticate users, enforce business controls, and protect data in memory or in transit when necessary.

## 2. POSIX Permissions: Owner, Group, and Others

On POSIX-supporting systems, each file or directory typically has:

- **Owner:** the account that owns the object.
- **Group:** the group assigned to the object.
- **Others:** accounts belonging to neither of the above two groups.

Each group has three basic permissions:

| Symbol | Permission | For files | For directories |
|---|---|---|---|
| **r** | Read | Read contents | List entry names |
| **w** | Write | Modify contents | Create, delete, or rename entries in the directory |
| **x** | Execute / Search | Run the file if it is an executable program | Traverse the directory and access entries inside when the name is known |

A permission string such as **rwxr-x---** is divided into three groups:

~~~text
rwx   r-x   ---
|     |     |
owner group others
~~~

The owner has full read, write, and execute permissions; the group has read and traversal permissions; others have no permissions. The corresponding octal form is **750**: **rwx** is 7, **r-x** is 5, and **---** is 0.

Directory permissions differ from file permissions. For instance, to delete a file, a process usually needs write and traversal permissions on the parent directory; write permission on the file itself is not the sole determining factor. Therefore, looking only at the file's permissions is insufficient to explain every access error.

## 3. Checking Attribute Support

Java NIO provides attribute views to work with groups of file system attributes. Some common views:

| Attribute view | Primary information | Common environment |
|---|---|---|
| **BasicFileAttributeView** | Object type, size, timestamps, and file key | Broadly supported |
| **FileOwnerAttributeView** | Owner | Many file systems |
| **PosixFileAttributeView** | Owner, group, and POSIX permissions | POSIX |
| **AclFileAttributeView** | Access Control List entries | Windows and ACL-supporting file systems |
| **DosFileAttributeView** | Read-only, hidden, system, archive | DOS/Windows and compatible providers |

Do not assume every file system supports all views. You can check the storage location's capabilities:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

// The path must exist; replace with the application's actual data directory.
Path directory = Path.of(".");

try {
    FileStore store = Files.getFileStore(directory);

    System.out.println("POSIX: " + store.supportsFileAttributeView("posix"));
    System.out.println("ACL: " + store.supportsFileAttributeView("acl"));
    System.out.println("DOS: " + store.supportsFileAttributeView("dos"));
} catch (IOException e) {
    throw new IllegalStateException("Cannot inspect file system", e);
}
~~~

Another approach is retrieving the view directly for the path. If the provider does not support that view, the result may be **null**:

~~~java
import java.nio.file.LinkOption;
import java.nio.file.attribute.PosixFileAttributeView;

PosixFileAttributeView view = Files.getFileAttributeView(
    directory,
    PosixFileAttributeView.class,
    LinkOption.NOFOLLOW_LINKS
);

if (view == null) {
    System.out.println("File system does not support POSIX attributes");
}
~~~

Support can vary across drives or mount points on the same machine. Check the exact path the application will use, not just an arbitrary directory.

## 4. Reading and Changing POSIX Permissions in Java

Java represents POSIX permissions with the **PosixFilePermission** enum. You can read the current permission set and convert it to a human-readable string:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFilePermission;
import java.nio.file.attribute.PosixFilePermissions;
import java.util.Set;

Path file = Path.of("data", "credentials.json");

try {
    Set<PosixFilePermission> permissions =
        Files.getPosixFilePermissions(file);

    System.out.println(PosixFilePermissions.toString(permissions));
} catch (UnsupportedOperationException e) {
    System.out.println("File system does not support POSIX permissions");
} catch (IOException e) {
    throw new IllegalStateException("Cannot read file permissions", e);
}
~~~

To restrict a file so only the owner can read and write, set permissions to **rw-------**:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFilePermission;
import java.nio.file.attribute.PosixFilePermissions;
import java.util.Set;

Path file = Path.of("data", "credentials.json");
Set<PosixFilePermission> ownerOnly =
    PosixFilePermissions.fromString("rw-------");

try {
    Files.setPosixFilePermissions(file, ownerOnly);
} catch (UnsupportedOperationException e) {
    throw new IllegalStateException(
        "File system does not support setting POSIX permissions", e);
} catch (IOException e) {
    throw new IllegalStateException("Cannot change file permissions", e);
}
~~~

**setPosixFilePermissions** replaces the current POSIX permission set with the set passed in. If you need to keep some existing permissions, read the current set, create a copy, and add or remove individual permissions before writing it back. Avoid accidentally removing permissions required by the application.

For example, a private directory's permissions are typically **rwx------**. The owner can list and create entries inside; other accounts cannot traverse the directory. A private data file inside can use **rw-------**.

### Setting Permissions Upon File Creation

If you create a file first and narrow permissions afterward, there is a brief window during which the file carries the default permissions of the directory or process. On a POSIX file system, attributes can be passed when creating the file:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFilePermission;
import java.nio.file.attribute.PosixFilePermissions;
import java.util.Set;

Path privateFile = Path.of("data", "private", "token.txt");
Set<PosixFilePermission> ownerOnly =
    PosixFilePermissions.fromString("rw-------");

try {
    Files.createDirectories(privateFile.getParent());
    Files.createFile(
        privateFile,
        PosixFilePermissions.asFileAttribute(ownerOnly)
    );
} catch (UnsupportedOperationException e) {
    throw new IllegalStateException(
        "Provider does not support POSIX attributes when creating files", e);
} catch (IOException e) {
    throw new IllegalStateException("Cannot create private file", e);
}
~~~

This snippet is intended for POSIX-supporting file systems. If the application needs to run across multiple operating systems, design permission-configuration branches appropriate for each provider. Do not assume a POSIX permission string can be translated intact into a Windows ACL.

## 5. File Owner and Group

The owner is the identity attached to a file or directory by the file system. On POSIX, owner and group are the basis for the system to determine which permission group applies. On ACL systems, the owner can also play a special role in managing permissions.

You can read the owner using **Files.getOwner**:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.UserPrincipal;

Path file = Path.of("data", "credentials.json");

try {
    UserPrincipal owner = Files.getOwner(file);
    System.out.println("Owner: " + owner.getName());
} catch (UnsupportedOperationException e) {
    System.out.println("Provider does not support reading owner");
} catch (IOException e) {
    throw new IllegalStateException("Cannot read owner", e);
}
~~~

**UserPrincipal** represents a user or identity recognized by the file system. Do not assume the returned name always looks the same across Windows, Linux, local machines, and network directories.

If the application has sufficient privileges, a new owner can be assigned:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.FileSystem;
import java.nio.file.attribute.UserPrincipal;
import java.nio.file.attribute.UserPrincipalLookupService;

Path file = Path.of("data", "report.txt");
String accountName = System.getProperty("app.targetOwner");

try {
    if (accountName == null || accountName.isBlank()) {
        throw new IllegalStateException("app.targetOwner is not configured");
    }
    FileSystem fileSystem = file.getFileSystem();
    UserPrincipalLookupService lookup = fileSystem.getUserPrincipalLookupService();
    UserPrincipal newOwner = lookup.lookupPrincipalByName(accountName);
    Files.setOwner(file, newOwner);
} catch (UnsupportedOperationException e) {
    throw new IllegalStateException("Provider does not support changing owner", e);
} catch (IOException e) {
    throw new IllegalStateException("Cannot change owner", e);
}
~~~

The example gets the target account name from configuration, looks up the file system principal, and requests assigning the new owner. A successful lookup does not mean the process is allowed to assign that identity; the operation can still be denied according to operating system policy.

On Unix, changing the owner usually requires administrative privileges; changing the group also depends on group membership and system policy. On Windows, changing the owner is governed by ACL management rights and account privileges. Handle permission-denied errors instead of treating this operation as always succeeding.

With POSIX, **PosixFileAttributeView** also provides the file's group alongside owner and permissions. Changing the group must follow operating system rules. Do not hardcode group names if the application needs to deploy across multiple environments.

## 6. ACL: Fine-Grained Permissions by Identity

Traditional POSIX groups permissions into owner, group, and others. An ACL (Access Control List) allows attaching specific permission entries to individual users or groups. For example, a directory can allow a service account to read and write, an operations group to only read, and other accounts no access.

Java provides **AclFileAttributeView** to read and modify ACLs when supported by the file system:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.LinkOption;
import java.nio.file.attribute.AclEntry;
import java.nio.file.attribute.AclFileAttributeView;
import java.util.List;

Path file = Path.of("data", "shared", "report.txt");

AclFileAttributeView aclView = Files.getFileAttributeView(
    file,
    AclFileAttributeView.class,
    LinkOption.NOFOLLOW_LINKS
);

if (aclView == null) {
    System.out.println("File system does not support ACL view");
} else {
    try {
        List<AclEntry> entries = aclView.getAcl();
        for (AclEntry entry : entries) {
            System.out.println(
                entry.type() + " " +
                entry.principal().getName() + " " +
                entry.permissions()
            );
        }
    } catch (IOException e) {
        throw new IllegalStateException("Cannot read ACL", e);
    }
}
~~~

Each **AclEntry** typically specifies:

- User or group identity (**principal**).
- Entry type such as **ALLOW** or **DENY**.
- Permission set such as reading data, writing data, deleting, or reading attributes.
- Flags applying to child directories or child files, depending on the provider.

You can build an entry using **AclEntry.newBuilder()**, look up a principal via **UserPrincipalLookupService**, and use **AclFileAttributeView.setAcl** to save the list. However, **setAcl** replaces the current ACL list. When updating, read the old list, modify only the necessary entries, and preserve other valid entries. Deleting the entire ACL and adding a single simple entry can accidentally strip administrative permissions or required inherited permissions.

The order and evaluation rules for **ALLOW**, **DENY**, inheritance, and special permissions depend on the file system's ACL model. Do not assume ACLs are always processed in the same order across all platforms. Consult the operating system documentation and test with the exact account running the application.

## 7. Read-Only Attributes and DOS Attributes

"Read-only" can be represented in several ways:

- On POSIX, the file lacks write permission for the identity being evaluated.
- On Windows, the file may carry the DOS **read-only** attribute.
- An ACL may not grant write permission to the account.
- The file system or device may be mounted in read-only mode.

These mechanisms are not synonymous. A file with the DOS read-only attribute can still have a complex ACL; a file without POSIX write bits can still have its permissions changed by a privileged process; a read-only mount blocks writes even when mode bits allow them.

**BasicFileAttributes** does not have an **isReadOnly()** method. DOS attributes are read via **DosFileAttributeView** and **DosFileAttributes**:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.DosFileAttributeView;
import java.nio.file.attribute.DosFileAttributes;

Path file = Path.of("data", "report.txt");

DosFileAttributeView dosView = Files.getFileAttributeView(
    file,
    DosFileAttributeView.class,
    LinkOption.NOFOLLOW_LINKS
);

if (dosView == null) {
    System.out.println("File system does not support DOS attributes");
} else {
    try {
        DosFileAttributes attributes = dosView.readAttributes();
        System.out.println("Read-only: " + attributes.isReadOnly());
        System.out.println("Hidden: " + attributes.isHidden());
    } catch (IOException e) {
        throw new IllegalStateException("Cannot read DOS attributes", e);
    }
}
~~~

If the view is supported, the read-only attribute can be toggled on or off:

~~~java
if (dosView != null) {
    try {
        dosView.setReadOnly(true);
        // When policy permits updating again:
        // dosView.setReadOnly(false);
    } catch (IOException e) {
        throw new IllegalStateException(
            "Cannot change read-only attribute", e);
    }
}
~~~

This snippet changes a DOS attribute; it is not a portable API for setting POSIX permissions. On file systems that do not support the DOS view, the application must choose another mechanism and clearly report that the operation is unavailable.

On Windows, the read-only attribute is respected by some applications and system operations, but should not be treated as the sole security boundary. ACL permissions and account privileges remain the primary controls. On POSIX, to prevent a group of users from writing, set appropriate permissions or ACLs.

## 8. Checking Readability, Writability, and Executability

**Files** provides quick check methods:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("data", "report.txt");

System.out.println("Readable: " + Files.isReadable(file));
System.out.println("Writable: " + Files.isWritable(file));
System.out.println("Executable: " + Files.isExecutable(file));
~~~

These methods return booleans based on the access capabilities observed by the system at check time. They are useful for displaying status or providing early messages, but they are not a promise that the subsequent operation will succeed.

Between the check and opening the file, permissions may change, the file may be deleted, the path may be replaced, or the file system may switch to read-only. This is a form of TOCTOU (time-of-check to time-of-use) bug. Therefore, avoid writing code like:

~~~java
if (Files.isWritable(file)) {
    Files.writeString(file, content);
}
~~~

A safer approach is to perform the required operation and handle errors that arise:

~~~java
import java.io.IOException;
import java.nio.file.AccessDeniedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path file = Path.of("data", "report.txt");

try {
    Files.writeString(
        file,
        "Report content",
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE
    );
} catch (AccessDeniedException e) {
    System.err.println("Application account lacks write permission: " + file);
} catch (IOException e) {
    throw new IllegalStateException("Cannot save report", e);
}
~~~

**AccessDeniedException** helps identify permission-denied errors in many cases. However, not all permission errors are represented identically across all providers; sometimes the application only receives a general **IOException**. Log the path and operation sufficiently, but never log secret file contents.

## 9. Permissions of the File, Parent Directory, and Symbolic Links

An operation on a file often depends on multiple components of the path:

- Traversal permission (**x** on POSIX) of each parent directory.
- Read or write permission on the file itself.
- Create, rename, or delete permission on the directory containing the file.
- Inherited ACLs and file system policies.
- Mount, device, or network directory state.

For example, a file may have write permission, yet if the parent directory does not permit creating or renaming entries, replacing the file can fail. Similarly, an application may be able to read a file but unable to list the directory if it lacks listing permission.

Symbolic links complicate path checking. Many APIs follow links to the target object by default. If the application needs to read attributes of the link itself, **LinkOption.NOFOLLOW_LINKS** can be used when the API supports that option. Not every file system manages symbolic link permissions in the same way; on some systems, actual access permissions are determined by the link's target.

For user-supplied paths, validate that the path lies within the permitted data area. Calling **normalize()** alone is not enough to prevent a symbolic link from leading outside the root directory. For critical data, control write permissions on directories, prevent untrusted users from swapping path components, and consider safe relative-operation APIs such as **SecureDirectoryStream** when supported by the provider.

## 10. Principles for Designing Secure Permissions

A sound permission design should follow these principles:

1. **Least privilege:** grant only the permissions the process actually needs. A process that only reads configuration should not have permission to modify configuration.
2. **Separate data by sensitivity:** public, internal, and secret data should have separate locations and permissions.
3. **Dedicated service account:** run the application under a restricted account rather than an administrative account.
4. **Set permissions on creation:** use file-creation attributes or appropriate ACLs to minimize the window during which a file has broad default permissions.
5. **Verify parent directories too:** protect traversal, creation, renaming, and deletion permissions throughout the directory tree.
6. **Do not rely on read-only flags as the sole measure:** combine system permissions, ACLs, application policies, and access control.
7. **Handle errors clearly:** distinguish missing objects, denied access, read-only file systems, and I/O errors when sufficient information is available.
8. **Verify in the real environment:** default permissions, inherited ACLs, and account identities can differ from the development machine.

Never set every file to **777** or grant broad write permissions as a "quick fix" for access errors. That widens the blast radius if a process or account is compromised. Identify which account needs which operation, then adjust the exact permissions on the relevant files and directories.

## 11. Testing Permissions and Attributes

Testing permissions must account for differences in operating systems and the account running tests. With JUnit, **@TempDir** creates an isolated temporary area for testing without touching real data:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class FilePermissionTest {
    @TempDir
    Path temporaryDirectory;

    @Test
    void createsFileInsideTemporaryDirectory() throws IOException {
        Path file = temporaryDirectory.resolve("sample.txt");

        Files.writeString(file, "sample");

        assertTrue(Files.exists(file));
        assertTrue(Files.isReadable(file));
    }
}
~~~

This is a basic test for creating a file and reading it under the current account. To test specific permissions, determine which views the file system supports before running:

- If POSIX is supported, read permissions with **getPosixFilePermissions**, apply a test permission set, and verify the result.
- If ACLs are supported, inspect the relevant entries and verify access using an appropriate account.
- If DOS is supported, check **isReadOnly** before and after calling **setReadOnly**.
- Testing owner changes usually requires elevated privileges; keep it as a separate integration test instead of assuming every CI machine allows it.
- To verify that an operation is genuinely denied, run the test under an unprivileged account. Running tests under an administrator or root account can yield different results from a normal user environment.

When testing attributes on temporary files, restore permissions or delete files in an appropriate cleanup block. A test should never alter permissions of the project directory or user data.

## 12. Key Points to Remember

- Access permissions are evaluated according to the identity of the running process, not the developer's identity.
- POSIX divides permissions by owner, group, and others; ACLs allow fine-grained rules by principal.
- Java NIO uses attribute views such as **PosixFileAttributeView**, **AclFileAttributeView**, **FileOwnerAttributeView**, and **DosFileAttributeView**.
- Ownership can be read via **Files.getOwner**; changing ownership requires appropriate system privileges.
- The DOS read-only attribute and POSIX/ACL write permissions are distinct mechanisms.
- **Files.isReadable**, **isWritable**, and **isExecutable** are only point-in-time checks; actual operations must still handle errors.
- Parent directory permissions, symbolic links, and mount state also affect access.
- Grant least privilege, test with the actual deployment account, and never use broad permissions to mask configuration errors.

## Self-Check Exercises

1. Which account groups can read and write a file with the POSIX permission string **rw-r-----**?
2. Why can the parent directory's write permission determine whether a file can be deleted, even if the file itself has no write permission?
3. What are the roles of **Files.getOwner** and **Files.setOwner**? Why might changing ownership be denied?
4. How do ACLs differ from the owner/group/others model?
5. Is the DOS read-only attribute equivalent to removing POSIX write permission? Explain.
6. Why can checking **Files.isWritable(path)** before writing still result in an error?
7. When an application runs fine on a development machine but encounters **AccessDeniedException** in production, which identities and permissions should be checked?

When analyzing an access error, identify the executing account, target object, parent directories, attribute views supported by the file system, and the failing operation. Those details help pinpoint the true cause instead of granting broad permissions to the entire directory.
