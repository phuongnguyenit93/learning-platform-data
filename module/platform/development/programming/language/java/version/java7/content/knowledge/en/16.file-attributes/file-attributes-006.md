# POSIX Permissions by Owner, Group, and Others in Java

**Topic:** Java 7 — File Attributes  
**Lesson:** POSIX Permissions by Owner, Group, and Others  
**Practice Environment:** Java 17+; uses `java.nio.file.attribute.PosixFilePermission`, `PosixFilePermissions`, `PosixFileAttributes`, `PosixFileAttributeView`, and `java.nio.file.Files`. These NIO.2 APIs were introduced in Java 7 and **remain applicable in current Java**.

## 1. Why Understand POSIX Permissions?

When an application creates a report file, secret key, uploaded image, or shared directory, it needs to distinguish **who can read, write, and execute/traverse**. On file systems supporting the POSIX model, nine common permission bits are divided into three classes:

- **Owner:** the account that owns the entry.
- **Group:** the group associated with the entry; permissions apply to subjects belonging to the group when permission-checking conditions match.
- **Others:** subjects not belonging to the two classes above under standard POSIX permission checks.

Each class has three permissions: `r` (*read*), `w` (*write*), and `x` (*execute/search*). Reading this structure accurately prevents accidentally making secret files readable by other users, or leaving shared directories without required access permissions.

**Key rule:** the nine `rwx` bits are the **basic POSIX permission model**, not a complete authorization decision for every OS, file system, or workflow. Actual permissions are also affected by process identity, supplementary groups, ACLs, parent directory permissions, mount policies, symlinks, and system state.

Common example:

```text
rwxr-x---
│││││││││
││││││└┴┴── others: --- (no permissions)
│││└┴┴───── group:  r-x (read, execute/search)
└┴┴──────── owner:  rwx (read, write, execute/search)
```

This representation has **9 characters**. An `ls -l` output line on Unix also has a leading character indicating entry type (`-` for regular file, `d` for directory, etc.) and may indicate ACL/special bits. **`PosixFilePermissions.toString(...)` returns only the 9-character string** within the basic permission scope, not a full replica of `ls -l` output.

## 2. The Three Permission Classes: Owner, Group, Others

### 2.1. Owner Does Not Mean the User Running the Application

A file has an **owner**, which is a `UserPrincipal` of the file system. A Java process can run under a different identity from the owner, even when the source code is the same program.

If a process runs as the owner, the owner bits are the class evaluated under basic POSIX permission logic; do **not** combine owner and group with OR just because the owner is also a member of the group. For an identity that is not the owner yet belongs to the owning group, the group class applies; if in neither class, the others class is evaluated.

File ACLs and additional permission mechanisms can extend or adjust this simple rule; do not try to simulate actual access outcomes using just an expression like `contains(OWNER_READ) || contains(GROUP_READ)`.

### 2.2. Group Is the *File-Owning Group*, Not an Arbitrary Application Group

In `PosixFileAttributes`:

- `owner()` returns a `UserPrincipal` representing the owner.
- `group()` returns a `GroupPrincipal` representing the owning group.
- `permissions()` returns a `Set<PosixFilePermission>` representing the nine permissions.

A process can have a **primary group** and **supplementary groups**; group matching belongs to the OS identity/permission mechanism. Toggling a `GROUP_READ` bit **does not change** the owning group, create a new user, or add a user to a group.

**Group-owner and ACL entries are distinct concepts.** An ACL can grant permissions to multiple users and groups, whereas the simple `owner/group/others` model names only a single owning group.

### 2.3. Others Does Not Mean “The Public Internet”

`OTHERS_READ` is a file-system permission bit for the others class in a POSIX permission-checking environment; it **does not directly expose a file to the Internet**. However, on multi-account systems, containers with shared volumes, or servers storing sensitive data, enabling `OTHERS_READ` can allow other local subjects to read content they should not see.

Conversely, removing all others bits **is not** a strong enough protection mechanism if applications share the same account as other processes, data leaks via APIs, another ACL grants access, or high-privilege processes run on the system.

## 3. The Three Permissions `r`, `w`, `x` Mean Different Things on Files and Directories

This is very easy to misunderstand when moving from thinking about files to thinking about directories.

| Permission | Regular File | Directory |
| --- | --- | --- |
| `r` — read | Allows reading file contents under applicable permission rules | Allows **listing entry names** in the directory per system rules |
| `w` — write | Allows modifying/writing file contents under applicable rules | Relates to **creating, deleting, renaming entries** in the directory; usually requires `x` as well |
| `x` — execute/search | Allows executing the file when format/system allows | Allows **traversing/looking up path components** through the directory; crucial for opening files inside |

**Example:** a directory with `r--` but without `x` may allow listing certain names depending on the system, yet is insufficient to access entry contents by pathname. A directory with `--x` can allow traversal if an entry name is already known, without allowing listing the directory contents.

To **create/delete an entry inside a directory**, `w` **and** `x` on the parent directory are normally needed, along with other constraints (sticky bit, ACLs, security policy). Having `w` on the file itself **does not by itself determine** whether the file name can be unlinked from its directory.

If a file has `rwx------`, the owner is represented as having read/write/execute; that does not guarantee the file can execute if it is not a valid executable format, lacks an interpreter, or resides on a `noexec` mount. If a directory has `rwx------`, `x` means *search/traverse*, not “running the directory”.

### 3.1. Quick-Reading Examples

| Permission String | Octal | Meaning by Class |
| --- | --- | --- |
| `rw-------` | `600` | Owner read/write; group and others have no bits |
| `rwx------` | `700` | Owner full r/w/x; group/others none |
| `rw-r-----` | `640` | Owner read/write; group read-only; others none |
| `rwxr-x---` | `750` | Owner r/w/x; group r/x; others none |
| `rwxr-xr-x` | `755` | Owner r/w/x; group and others r/x |
| `rw-r--r--` | `644` | Owner read/write; group/others read-only |
| `---------` | `000` | No r/w/x bits enabled among the nine basic bits |

**Warning:** `755` often makes sense on certain public/traversable directories, but should not be chosen as the default for **secret files**. `644` is a common mode for non-secret text files on Unix, yet is not a policy to apply indiscriminately to every application file.

## 4. How Does Java Represent the Nine POSIX Permissions Precisely?

`java.nio.file.attribute.PosixFilePermission` is an enum with exactly these nine constants:

```text
OWNER_READ       OWNER_WRITE       OWNER_EXECUTE
GROUP_READ       GROUP_WRITE       GROUP_EXECUTE
OTHERS_READ      OTHERS_WRITE      OTHERS_EXECUTE
```

When writing Java, do not use `FilePermission` from `java.io` as a replacement. `java.io.FilePermission` belongs to Java's security/permission model, **not the nine POSIX permission bits**. Nor should you rely on `File.canRead()` or `File.canWrite()` to infer all nine bits, as they offer only limited checks tied to the runtime environment.

Conversion APIs in `PosixFilePermissions`:

- `fromString("rwxr-x---")`: parses an exact nine-character string into `Set<PosixFilePermission>`.
- `toString(perms)`: returns the standard nine-character string.
- `asFileAttribute(perms)`: converts a permission set into `FileAttribute<Set<PosixFilePermission>>` for passing when creating a file/directory.

### 4.1. Runnable Example: From 9-Bit String to Enum

Create `PosixModeBasicsDemo.java`:

```java
import java.nio.file.attribute.PosixFilePermission;
import java.nio.file.attribute.PosixFilePermissions;
import java.util.Set;

public class PosixModeBasicsDemo {
    public static void main(String[] args) {
        Set<PosixFilePermission> permissions =
                PosixFilePermissions.fromString("rwxr-x---");

        System.out.println(
                "mode="
                + PosixFilePermissions.toString(permissions));
        System.out.println(
                "owner-write="
                + permissions.contains(
                    PosixFilePermission.OWNER_WRITE));
        System.out.println(
                "group-execute="
                + permissions.contains(
                    PosixFilePermission.GROUP_EXECUTE));
        System.out.println(
                "others-read="
                + permissions.contains(
                    PosixFilePermission.OTHERS_READ));
        System.out.println(
                "enabled-bits=" + permissions.size());
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all PosixModeBasicsDemo.java
java PosixModeBasicsDemo
```

**Exact stdout:**

```text
mode=rwxr-x---
owner-write=true
group-execute=true
others-read=false
enabled-bits=5
```

This is an **in-memory enum operation**, so it runs even on Windows without a `PosixFileAttributeView` file system. It **does not alter any file permissions**.

The set contains 5 enum constants: owner has r/w/x (3), group has r/x (2), others have none (0). There are no constants like `OWNER_ALL` or `GROUP_NONE` in this enum.

### 4.2. Permission Strings Must Match Exact Structure

`PosixFilePermissions.fromString` requires exactly **9 characters** with `r`, `w`, `x`, or `-` in their respective positions. For example:

```java
PosixFilePermissions.fromString("rw-r-----"); // Valid.
PosixFilePermissions.fromString("rwxr-x---"); // Valid.
PosixFilePermissions.fromString("rw-r--");    // Wrong length.
```

This is an illustrative snippet. Invalid input throws `IllegalArgumentException`. Never pass strings like `"-rw-r-----"` or `"drwxr-x---"` from `ls -l` directly to `fromString`: they include the **leading file-type character**, while this parser accepts only **9 bits**.

Nor can you pass `"750"` directly to `fromString`. That is **octal notation** and must be converted into 9 bits or handled by a corresponding decoder.

## 5. Octal Mode: Why `r=4`, `w=2`, `x=1`?

In each triad:

- `r` corresponds to bit `4`.
- `w` corresponds to bit `2`.
- `x` corresponds to bit `1`.

Sum the enabled bits in each triad, then concatenate the three digits in **owner / group / others** order.

Example:

```text
rw-r-----  => (4 + 2 + 0) (4 + 0 + 0) (0 + 0 + 0) => 640
rwxr-x---  => (4 + 2 + 1) (4 + 0 + 1) (0 + 0 + 0) => 750
rwx------  => 700
rw-------  => 600
```

In a Unix shell you often see `chmod 640 file.txt` or `chmod 750 some-directory`; in Java, prefer `PosixFilePermissions.fromString(...)` because the bit meanings are immediately clear in source code.

**Do not confuse mode `600` with decimal 600.** In Java, the integer literal `0600` is octal syntax via the `0` prefix; however, `"600"` is still a string and `PosixFilePermissions.fromString("600")` is invalid.

### 5.1. Runnable Example: Converting a Permission Set to Octal Mode

Create `PosixOctalDemo.java`:

```java
import java.nio.file.attribute.PosixFilePermission;
import java.nio.file.attribute.PosixFilePermissions;
import java.util.Set;

public class PosixOctalDemo {
    static int digit(Set<PosixFilePermission> permissions,
            PosixFilePermission read,
            PosixFilePermission write,
            PosixFilePermission execute) {
        return (permissions.contains(read) ? 4 : 0)
             + (permissions.contains(write) ? 2 : 0)
             + (permissions.contains(execute) ? 1 : 0);
    }

    static String toOctal(String pattern) {
        Set<PosixFilePermission> perms =
                PosixFilePermissions.fromString(pattern);

        int owner = digit(perms,
                PosixFilePermission.OWNER_READ,
                PosixFilePermission.OWNER_WRITE,
                PosixFilePermission.OWNER_EXECUTE);
        int group = digit(perms,
                PosixFilePermission.GROUP_READ,
                PosixFilePermission.GROUP_WRITE,
                PosixFilePermission.GROUP_EXECUTE);
        int others = digit(perms,
                PosixFilePermission.OTHERS_READ,
                PosixFilePermission.OTHERS_WRITE,
                PosixFilePermission.OTHERS_EXECUTE);

        return "" + owner + group + others;
    }

    public static void main(String[] args) {
        for (String pattern : new String[] {
            "rw-r-----", "rwxr-x---", "rwx------",
            "rw-------", "---------"
        }) {
            System.out.println(
                    pattern + "=" + toOctal(pattern));
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all PosixOctalDemo.java
java PosixOctalDemo
```

```text
rw-r-----=640
rwxr-x---=750
rwx------=700
rw-------=600
---------=000
```

This program is also **file-system independent**, making it suitable for unit tests on any OS. Try adding `"rw-r--r--"` and predicting `644`; try `"rwxrwxrwx"` and predicting `777`, then explain why `777` is a dangerous configuration in many deployment contexts.

## 6. Class Precedence and How a Permission Class Is Selected

A flawed approach when an application wants to “see who can read” is OR-ing all three classes:

```java
// Wrong if used as an OS-level decision for a specific principal:
boolean anyoneCanRead = permissions.contains(OWNER_READ)
        || permissions.contains(GROUP_READ)
        || permissions.contains(OTHERS_READ);
```

`anyoneCanRead` only describes whether **at least one class** has its read bit enabled; it does **not** answer “can this specific principal read the file?”.

In the basic POSIX model, the system evaluates the **process identity** relative to the owner and owning group. Conceptually:

1. If effective user identity matches the owner: check the **owner** triad.
2. If not the owner, yet in the owning group: check **group** (which may also involve ACL masks/entries).
3. If in neither class: check **others**.
4. In addition, ACLs, file-system/mount options, privileges, directory traversal, and other conditions apply.

**This is not an algorithm Java evaluates for you in source code.** Do not try to check user/group strings inside your application to predict OS access, especially on Windows/ACL or distributed systems.

### 6.1. Runnable Example: Looking Up Bits by Assumed Class

Create `PosixClassPolicyDemo.java`:

```java
import java.nio.file.attribute.PosixFilePermission;
import java.nio.file.attribute.PosixFilePermissions;
import java.util.Set;

public class PosixClassPolicyDemo {
    enum FileClass {
        OWNER, GROUP, OTHERS
    }

    enum Operation {
        READ, WRITE, EXECUTE
    }

    static PosixFilePermission bit(
            FileClass fileClass, Operation operation) {
        return switch (fileClass) {
            case OWNER -> switch (operation) {
                case READ -> PosixFilePermission.OWNER_READ;
                case WRITE -> PosixFilePermission.OWNER_WRITE;
                case EXECUTE -> PosixFilePermission.OWNER_EXECUTE;
            };
            case GROUP -> switch (operation) {
                case READ -> PosixFilePermission.GROUP_READ;
                case WRITE -> PosixFilePermission.GROUP_WRITE;
                case EXECUTE -> PosixFilePermission.GROUP_EXECUTE;
            };
            case OTHERS -> switch (operation) {
                case READ -> PosixFilePermission.OTHERS_READ;
                case WRITE -> PosixFilePermission.OTHERS_WRITE;
                case EXECUTE -> PosixFilePermission.OTHERS_EXECUTE;
            };
        };
    }

    static boolean enabled(
            Set<PosixFilePermission> mode,
            FileClass cls, Operation op) {
        return mode.contains(bit(cls, op));
    }

    public static void main(String[] args) {
        Set<PosixFilePermission> mode =
                PosixFilePermissions.fromString("rw-r-----");

        System.out.println(
                "owner-write="
                + enabled(mode, FileClass.OWNER, Operation.WRITE));
        System.out.println(
                "group-read="
                + enabled(mode, FileClass.GROUP, Operation.READ));
        System.out.println(
                "group-write="
                + enabled(mode, FileClass.GROUP, Operation.WRITE));
        System.out.println(
                "others-read="
                + enabled(mode, FileClass.OTHERS, Operation.READ));
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all PosixClassPolicyDemo.java
java PosixClassPolicyDemo
```

```text
owner-write=true
group-read=true
group-write=false
others-read=false
```

This program **only answers whether a mode bit for the specified class is enabled**. It **does not** inspect the process's effective UID/groups, read ACLs, or verify actual file access. This distinction matters especially when building authorization systems: business authorization checks belong in the domain/security layer, while permission bits are one layer of I/O defense.

## 7. Reading POSIX Attributes via `Files`

Useful APIs on file systems with a POSIX view:

```java
Set<PosixFilePermission> perms =
        Files.getPosixFilePermissions(path);

PosixFileAttributes attrs =
        Files.readAttributes(
            path, PosixFileAttributes.class);

UserPrincipal owner = attrs.owner();
GroupPrincipal group = attrs.group();
Set<PosixFilePermission> bits = attrs.permissions();
```

This is a snippet; `path` and imports already exist. `getPosixFilePermissions` returns the permission set; `readAttributes` fetches multiple POSIX attributes in one API call. Do not assume all attributes are captured as an atomic snapshot on every provider.

**Important portability note:** not every default file system supports `PosixFileAttributeView`. For instance, Windows normally supports its own ACL models and **does not directly support the nine POSIX bits through this view**. `Files.getPosixFilePermissions` can throw `UnsupportedOperationException` when the provider lacks support.

### 7.1. Probing Capability Before Reading

A modern approach:

```java
PosixFileAttributeView view =
        Files.getFileAttributeView(
            path, PosixFileAttributeView.class,
            LinkOption.NOFOLLOW_LINKS);

if (view == null) {
    // Provider does not offer this view for path.
} else {
    PosixFileAttributes attrs = view.readAttributes();
    // attrs.owner(), attrs.group(), attrs.permissions().
}
```

This is a snippet, not a runnable class. You can also check at the file-store level via `Files.getFileStore(path).supportsFileAttributeView("posix")` or its class overload, though never look solely at OS name and assume every mount/provider has identical features.

**Two distinct policies when unsupported by the provider:**

- **Skip with clear notice**: for optional reports or diagnostics, allow running without displaying POSIX permissions.
- **Fail closed**: for mandatory security requirements such as key files needing private mode, reject the operation or use an **equivalent provider-specific access-control mechanism**. Never create an overly permissive file and log “protected” just because you skipped the POSIX step.

### 7.2. Runnable Example: Probing View and Conditionally Reading Attributes

Create `PosixAttributeProbeDemo.java`:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFileAttributeView;
import java.nio.file.attribute.PosixFileAttributes;
import java.nio.file.attribute.PosixFilePermissions;

public class PosixAttributeProbeDemo {
    public static void main(String[] args)
            throws IOException {
        Path file = Files.createTempFile(
                "posix-probe-", ".txt");

        try {
            PosixFileAttributeView view =
                    Files.getFileAttributeView(
                        file, PosixFileAttributeView.class,
                        LinkOption.NOFOLLOW_LINKS);

            boolean verified = true;
            if (view != null) {
                PosixFileAttributes attrs =
                        view.readAttributes();
                verified = attrs.owner() != null
                        && attrs.group() != null
                        && PosixFilePermissions.toString(
                            attrs.permissions()).length() == 9;
            }

            System.out.println(
                    "provider-check-complete=" + verified);
            System.out.println(
                    "file-exists=" + Files.isRegularFile(file));
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all PosixAttributeProbeDemo.java
java PosixAttributeProbeDemo
```

```text
provider-check-complete=true
file-exists=true
```

If the POSIX view is unsupported, the program **intentionally skips reading POSIX attributes** instead of calling `Files.getPosixFilePermissions` and failing. If supported, it verifies attributes have owner, group, and a 9-character printable mode. **It does not conclude the file has a specific security mode.**

Owner/group names are not printed to sample stdout because they vary per machine and may be sensitive. During real debugging, retrieve names via `attrs.owner().getName()`/`attrs.group().getName()` per logging policy.

## 8. Changing Permissions on an Existing File

On a file system supporting POSIX, use:

```java
Set<PosixFilePermission> privateMode =
        PosixFilePermissions.fromString("rw-------");

Files.setPosixFilePermissions(path, privateMode);
```

This is a snippet inside a method handling `IOException`. It expresses the intent to grant owner read/write and no bits to group/others.

**`Files.setPosixFilePermissions` does not grant administrator privileges to the process**. The call can fail due to insufficient permissions, read-only files, mount policies, or unsupported providers. Handle errors per security requirements; never catch and claim the mode was set.

**Changing permissions does not change owner/group.** Setting owner/group uses different APIs and privilege conditions. Never “fix” unreadable files by blindly turning on `OTHERS_READ`.

### 8.1. Runnable Example: Modifying Only on File Systems with POSIX View

Create `PosixSetModeDemo.java`:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFileAttributeView;
import java.nio.file.attribute.PosixFilePermission;
import java.nio.file.attribute.PosixFilePermissions;
import java.util.Set;

public class PosixSetModeDemo {
    public static void main(String[] args)
            throws IOException {
        Path file = Files.createTempFile(
                "posix-update-", ".txt");

        try {
            PosixFileAttributeView view =
                    Files.getFileAttributeView(
                        file, PosixFileAttributeView.class,
                        LinkOption.NOFOLLOW_LINKS);

            if (view != null) {
                Set<PosixFilePermission> original =
                        view.readAttributes().permissions();

                try {
                    Set<PosixFilePermission> desired =
                            PosixFilePermissions.fromString(
                                "rw-------");

                    Files.setPosixFilePermissions(file, desired);

                    Set<PosixFilePermission> actual =
                            Files.getPosixFilePermissions(
                                file, LinkOption.NOFOLLOW_LINKS);
                    if (!desired.equals(actual)) {
                        throw new IOException(
                                "POSIX mode did not match");
                    }
                } finally {
                    Files.setPosixFilePermissions(file, original);
                }
            }

            System.out.println(
                    "permission-operation-complete=true");
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all PosixSetModeDemo.java
java PosixSetModeDemo
```

```text
permission-operation-complete=true
```

**On a POSIX provider:** the example saves the old mode, sets `rw-------`, reads it back to verify, and restores the old mode in `finally` before deleting the temp file. **On a provider without POSIX view:** it conditionally skips the permission operation while still creating and deleting the temp file, so running on Windows normally still succeeds.

This is a **demo**, not an immutable security enforcement implementation. For real secrets, if the POSIX view is absent and no equivalent provider-specific access control is used, **fail closed** instead of skipping like a portability test.

### 8.2. Why Are Get/Set Not an Atomic Transaction?

Reading and setting permissions can be interleaved with changes from another process. After you set a mode, another privileged actor can change it back. No standard Java transaction guarantees a permission snapshot across all file reads and writes.

In addition:

- The path can be swapped between check and modification (TOCTOU).
- Symlinks can redirect operations if code lacks an explicit policy.
- One metadata read can see a different state from the next metadata read.
- Write permissions on the parent directory, ACLs, and privileges can affect behavior.

For sensitive systems, control file/path ownership, use server-managed directories, restrict process accounts, and consider handle/provider-based primitives where available.

## 9. Creating a File with a Private Mode from the Start

A problematic pattern:

```java
Path secret = Files.createFile(path);
Files.setPosixFilePermissions(
        secret,
        PosixFilePermissions.fromString("rw-------"));
```

This is a snippet. If a file is created with broader permissions and narrowed afterward, **a race window can exist between the two steps**. When the file holds sensitive data or concurrent actors exist, this risk is avoided when the provider supports setting **initial permissions at creation time**.

Java NIO.2 provides `PosixFilePermissions.asFileAttribute(perms)`:

```java
Set<PosixFilePermission> privateMode =
        PosixFilePermissions.fromString("rw-------");

FileAttribute<Set<PosixFilePermission>> attributes =
        PosixFilePermissions.asFileAttribute(privateMode);

Path secret = Files.createFile(path, attributes);
```

This is a snippet; imports are required for `Set`, `PosixFilePermission`, `PosixFilePermissions`, `FileAttribute`, `Files`, `Path`, and the method handles `IOException`.

**Crucial point from the Javadoc:** even when a provider supports setting initial POSIX permissions, **actual permissions may be *narrower* than requested**. For example, on Unix, the process `umask` can strip additional bits. The Javadoc requires the result not to be broader than the supplied set when initial-permission setting is supported. Therefore, **never hardcode that the mode will always equal `rw-------` identically on every runtime** without reading it back.

Not every provider supporting `PosixFileAttributeView` supports setting initial permissions in every situation. If this is mandatory, handle `UnsupportedOperationException`/`IOException` so **false success is never reported**.

### 9.1. Runnable Example: Creating a File with Attributes, Respecting `umask`

Create `PosixCreateModeDemo.java`:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.FileAttribute;
import java.nio.file.attribute.PosixFileAttributeView;
import java.nio.file.attribute.PosixFilePermission;
import java.nio.file.attribute.PosixFilePermissions;
import java.util.Set;

public class PosixCreateModeDemo {
    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory(
                "posix-create-");
        Path file = dir.resolve("secret.txt");

        try {
            PosixFileAttributeView view =
                    Files.getFileAttributeView(
                        dir, PosixFileAttributeView.class,
                        LinkOption.NOFOLLOW_LINKS);

            if (view != null) {
                Set<PosixFilePermission> requested =
                        PosixFilePermissions.fromString(
                            "rw-------");
                FileAttribute<Set<PosixFilePermission>> attr =
                        PosixFilePermissions.asFileAttribute(
                            requested);

                Files.createFile(file, attr);
                Set<PosixFilePermission> actual =
                        Files.getPosixFilePermissions(file);

                if (!requested.containsAll(actual)) {
                    throw new IOException(
                            "Actual permissions are too broad");
                }
            } else {
                // Fallback only so the demo runs on non-POSIX systems.
                Files.createFile(file);
            }

            System.out.println(
                    "created=" + Files.isRegularFile(file));
            System.out.println(
                    "directory-exists="
                    + Files.isDirectory(dir));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all PosixCreateModeDemo.java
java PosixCreateModeDemo
```

```text
created=true
directory-exists=true
```

On POSIX, the program requests `rw-------` **at creation time** and verifies no bits outside the requested set are enabled. If `umask` restricts permissions further, the check still holds. On non-POSIX, the example creates an ordinary file to run cleanly, yet **does not claim the file achieved mode 600 security**.

**For real secrets:** define an explicit policy when POSIX view is absent. Use the provider's native ACL/permission mechanism or fail closed. Never turn a test-portability fallback into production security logic.

## 10. `umask` and Mode When Creating Files/Directories

**`umask`** on Unix-like systems typically masks off requested permissions when creating files or directories.

- The requested mode is an **upper bound** on the enabled bits after creation under provider rules.
- `umask` can **strip** bits, never grant extra permissions beyond what was requested.
- The resulting mode also depends on how the API/provider creates entries, default ACLs, and file-system configuration.
- When passing `asFileAttribute` at creation, the actual mode may differ from requested; read back to confirm security requirements.
- Some file systems have complex policies/ACLs; do not emulate everything with `requested & ~umask` in portable Java logic and treat it as sole truth.

Conceptual illustration:

```text
Requested file mode:  rw-rw-rw-  (666)
Example umask:        ----w--w-  (022, just to visualize masked bits)
Common result:        rw-r--r--  (644)
```

The sequence above is a **conceptual model**; concrete file-creation policies and file systems can produce different results. Choosing an initial private mode **`rw-------`** is safer regarding not enabling group/others than creating with broad mode and narrowing afterward.

### 10.1. Directories Have Different Modes from Files

Ordinary data files do not need the `x` bit. Directories that must be traversable need `x`, for example:

- Private file: `rw-------` (mode 600).
- Private directory: `rwx------` (mode 700).
- Shared directory for group read/traverse: `rwxr-x---` (mode 750).
- Group-readable file: `rw-r-----` (mode 640).

**Do not set a directory to `rw-------`** just because mode 600 is “safe” for files: missing `x` makes accessing files inside via pathname fail. Conversely, do not grant `x` to data files just because the directory uses 750.

### 10.2. Runnable Example: Checking File and Directory Modes by Purpose

Create `PosixDirectoryModeDemo.java`:

```java
import java.nio.file.attribute.PosixFilePermission;
import java.nio.file.attribute.PosixFilePermissions;
import java.util.Set;

public class PosixDirectoryModeDemo {
    public static void main(String[] args) {
        Set<PosixFilePermission> file =
                PosixFilePermissions.fromString("rw-------");
        Set<PosixFilePermission> directory =
                PosixFilePermissions.fromString("rwxr-x---");

        System.out.println(
                "private-file-owner-read="
                + file.contains(PosixFilePermission.OWNER_READ));
        System.out.println(
                "private-file-group-read="
                + file.contains(PosixFilePermission.GROUP_READ));
        System.out.println(
                "group-can-traverse-dir="
                + directory.contains(
                    PosixFilePermission.GROUP_EXECUTE));
        System.out.println(
                "group-can-write-dir="
                + directory.contains(
                    PosixFilePermission.GROUP_WRITE));
        System.out.println(
                "others-can-list-dir="
                + directory.contains(
                    PosixFilePermission.OTHERS_READ));
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all PosixDirectoryModeDemo.java
java PosixDirectoryModeDemo
```

```text
private-file-owner-read=true
private-file-group-read=false
group-can-traverse-dir=true
group-can-write-dir=false
others-can-list-dir=false
```

This tests **permission sets** to explain the meaning of r/w/x. It **does not verify** whether a specific Unix account can actually traverse a real directory.

## 11. Owner, Group, and Identity-Update APIs

Reading POSIX attributes:

```java
PosixFileAttributes attrs =
        Files.readAttributes(
            path, PosixFileAttributes.class,
            LinkOption.NOFOLLOW_LINKS);

String ownerName = attrs.owner().getName();
String groupName = attrs.group().getName();
String mode = PosixFilePermissions.toString(
        attrs.permissions());
```

This is a snippet. Owner and group are **file-system** principals; `getName()` can depend on OS, LDAP/AD/identity mapping, and the provider. Never hardcode owner/group names in portable tests.

When file identities need changing, `PosixFileAttributeView` offers APIs such as `setOwner(UserPrincipal)` and `setGroup(GroupPrincipal)`; Java does not allow a process to perform these without sufficient privileges. Changing the group-owner is an operation **completely distinct** from toggling `GROUP_READ`.

**Do not blindly pick “the process's first group” as the file's owning group** in business logic. OSes have owner/group inheritance rules and setgid directories; some providers have ACLs. If an application needs a shared team group, use properly administered deployment/identity configuration rather than guessing from Java strings.

## 12. POSIX View Is Not a Universal ACL Model

Common views in Java:

| Attribute View | Meaning |
| --- | --- |
| `BasicFileAttributeView` | Basic metadata: size, times, file type |
| `FileOwnerAttributeView` | Get/set owner per provider mechanism |
| `PosixFileAttributeView` | Owner, owning group, and nine POSIX permission bits |
| `AclFileAttributeView` | Access Control List model able to contain many principal/permission entries |
| `DosFileAttributeView` | DOS attributes like readonly/hidden/system/archive on supporting providers |

A file system may support **some views and not others**. In particular, on Windows/NTFS, ACLs are typically the primary security model; trying to map NTFS ACEs naively into an `rwxrwxrwx` string loses semantics.

If a file system supports both POSIX mode and ACLs, **POSIX bits do not necessarily express all effective permissions**. POSIX ACLs have named user/group entries and a mask that can restrict effective permissions; Java `PosixFilePermission` represents only the nine standard bits. Root privileges/capabilities/mount policies can also change outcomes.

### 12.1. Runnable Example: Detecting Views Without Misinterpreting Permissions

Create `AttributeViewsDemo.java`:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.AclFileAttributeView;
import java.nio.file.attribute.BasicFileAttributeView;
import java.nio.file.attribute.PosixFileAttributeView;

public class AttributeViewsDemo {
    public static void main(String[] args)
            throws IOException {
        Path file = Files.createTempFile(
                "attribute-views-", ".txt");

        try {
            BasicFileAttributeView basic =
                    Files.getFileAttributeView(
                        file, BasicFileAttributeView.class,
                        LinkOption.NOFOLLOW_LINKS);
            PosixFileAttributeView posix =
                    Files.getFileAttributeView(
                        file, PosixFileAttributeView.class,
                        LinkOption.NOFOLLOW_LINKS);
            AclFileAttributeView acl =
                    Files.getFileAttributeView(
                        file, AclFileAttributeView.class,
                        LinkOption.NOFOLLOW_LINKS);

            // Identify capability only; never auto-convert ACL into POSIX.
            boolean checked = basic != null
                    && (posix == null || posix.name().equals("posix"))
                    && (acl == null || acl.name().equals("acl"));

            System.out.println(
                    "views-checked=" + checked);
            System.out.println(
                    "regular-file=" + Files.isRegularFile(file));
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AttributeViewsDemo.java
java AttributeViewsDemo
```

```text
views-checked=true
regular-file=true
```

The program **does not print whether each view is present**, because support varies across Linux/macOS/Windows and file-system providers. It confirms that lookup does not fail and that found view names match the contract when present.

In production, policy should decide:

- If **POSIX owner/group/other bits are mandatory**: run only on supporting providers and fail if absent.
- If supporting Windows: implement proper ACL management or rely on OS-managed private directory permissions; never pretend 9 POSIX bits exist there.
- If only displaying informational metadata: show “POSIX permissions not available” rather than fabricating a mode guessed from `Files.isReadable`.

## 13. Symlinks, `NOFOLLOW_LINKS`, and Concurrent Modification

**Symbolic links** allow a path to point to another entry. For many attribute-reading APIs, omitting options causes Java to **follow the symlink** and read the target's attributes; passing `LinkOption.NOFOLLOW_LINKS` asks Java to read attributes of **the link itself** if supported by the provider.

Example:

```java
Set<PosixFilePermission> linkedTarget =
        Files.getPosixFilePermissions(path);

Set<PosixFilePermission> linkItself =
        Files.getPosixFilePermissions(
            path, LinkOption.NOFOLLOW_LINKS);
```

This is a snippet on an appropriate provider. It does not mean both reads will differ in every situation: that depends on whether `path` is a link and whether the provider supports link attributes.

**Limitation when modifying mode:** `Files.setPosixFilePermissions(path, perms)` does not accept `LinkOption...`. Do not assume this call has a “do not follow symlinks” policy simply because you passed `NOFOLLOW_LINKS` in an earlier read. With untrusted paths or concurrent actors, the path can be swapped between validate and set.

**TOCTOU (time-of-check to time-of-use):** code like this is not an atomic transaction:

```java
if (Files.isRegularFile(path, LinkOption.NOFOLLOW_LINKS)) {
    Files.setPosixFilePermissions(path, requested);
}
```

This is a snippet. Another actor can replace the entry after the check. For high-security requirements, use trusted roots, minimal OS privileges, avoid accepting arbitrary client paths, and consider handle-relative primitives like `SecureDirectoryStream` when supported by the provider.

Never treat `Path.normalize().startsWith(root)` alone as a complete guarantee when file systems contain symlinks, mount points, junctions, or concurrent changes. That check is purely syntactic.

## 14. POSIX Permissions and Actual Read/Write Capability Are Not Identical

You can call:

```java
boolean readable = Files.isReadable(path);
boolean writable = Files.isWritable(path);
boolean executable = Files.isExecutable(path);
```

This is a snippet. Those methods **do not return the nine POSIX bits**; they are best-effort access probes under the provider/process at call time, and `false` can also mean undetermined. They do not guarantee a subsequent I/O operation will succeed.

Conversely, even if `PosixFilePermissions.toString(perms)` returns `rw-------`, that is insufficient to prove every operation will succeed for the owner:

- The process might not be the owner.
- A parent directory might lack `x` search permission.
- ACLs or read-only/`noexec` mounts may restrict access.
- The file may have been deleted/replaced, a handle locked, or quota exhausted.
- Superuser privileges/capabilities may bypass ordinary checks.
- Storage/network file systems may enforce extra access policies.

**Practical approach:** choose permission modes as one defense layer, perform I/O using proper APIs (e.g., `Files.newInputStream`/`writeString`), and handle `IOException`/specific errors. Never treat `isReadable` as “permanent proof of read access”.

## 15. Real-World Deployment Scenarios

### 15.1. Storing Secrets or Private Keys

A typical configuration on a POSIX file system:

```text
Secret directory:   rwx------  (700)
Secret file:        rw-------  (600)
```

When creating, prefer `Files.createFile(..., PosixFilePermissions.asFileAttribute(...))` or an equivalent creation API with initial secure attributes. **Re-check** mode/owner per policy. If the provider lacks POSIX support, use an equivalent provider protection mechanism or fail closed.

Never log secrets. When writing text data, specify an explicit charset, and consider synchronization/durability if required; permission modes do not replace encryption, secret managers, or auditing.

### 15.2. Shared Group Directory

You might want a directory with owner r/w/x and group r/x (`rwxr-x---`, 750), whereas if **the group also needs to create/rename entries**, consider `rwxrwx---` (770) alongside group ownership, setgid inheritance, ACLs, sticky bit, and per-entry permissions.

**Do not enable group write just to read a directory.** With group write + `x` on a directory, members can manipulate directory entries subject to additional rules and protections; this is a sensitive permission.

### 15.3. Reports Public to Local Users

File mode `rw-r--r--` (644) enables the read bit for others. This is **appropriate only** when the content is genuinely non-sensitive and parent directories also allow access. In multi-tenant environments, this mode may be inappropriate; “public” in a web service is an application authorization concept, not something to map directly onto `OTHERS_READ` on disk.

### 15.4. Deploying Binaries or Scripts

An executable file usually needs `x` for the relevant subject class, yet that bit alone does not turn any text file into a runnable program. For shell scripts, interpreter path, contents, shebang, and mount policies must also allow execution. Granting `OTHERS_EXECUTE` does not mean users need read access to scripts in identical ways across all environments.

### 15.5. Containers and Mounted External Volumes

A container running under a different UID/GID from the host may fail to read a mode-600 file even when the Java code is right. The cause lies in **identity mapping, group membership, ACLs, and volume mounts**. When debugging, inspect effective UID/GID, actual entry owner/group, parent directory search permissions, and runtime mount options, instead of reaching for `chmod 777` as a “quick fix”.

## 16. API Errors and Handling Strategies

When working with POSIX attributes, distinguish these errors:

| Scenario | Exception or Behavior |
| --- | --- |
| Malformed mode string | `IllegalArgumentException` from `PosixFilePermissions.fromString` |
| File system lacks POSIX view | `UnsupportedOperationException` from some methods; `getFileAttributeView` may return `null` |
| File does not exist | `NoSuchFileException` (an `IOException`) when reading/writing attributes |
| Insufficient permission | `AccessDeniedException` or another `FileSystemException`/`IOException`, depending on provider |
| Creating an already-existing file | `FileAlreadyExistsException` in `Files.createFile` |
| No privilege to set owner/group | `IOException`/provider-specific error |
| Invalid `Path` input | `InvalidPathException` (runtime) when constructing `Path` |
| Varying ACLs/providers | Never assume one identical exception across all OSes; check features first |

**Do not unconditionally swallow `UnsupportedOperationException`** when the application strictly requires enforcing secure modes. You can translate it into a deployment configuration error “POSIX attributes required”, while UI displays only report “not supported” per policy.

If `Files.setPosixFilePermissions` fails, never handle it by falling back to `rwxrwxrwx` and continuing. Preserve fail-safe behavior, log appropriate context, and avoid exposing sensitive metadata.

## 17. Cross-Platform Testing

**Split tests into two tiers:**

1. **Pure unit tests:** run everywhere using `PosixFilePermissions.fromString`, `toString`, `Set<PosixFilePermission>`; test strings and bit policies without needing a POSIX file system. Examples: `PosixModeBasicsDemo`, `PosixOctalDemo`, `PosixClassPolicyDemo`, `PosixDirectoryModeDemo`.
2. **Conditional integration tests:** create temp files, check provider support, read/set permissions, and verify results. On unsupported providers, **skip with an explicit label** or require CI to run on Linux if the feature is mandatory. Examples: `PosixAttributeProbeDemo`, `PosixSetModeDemo`, `PosixCreateModeDemo`.

A test that only calls `fromString("rw-------")` does not prove the OS enforces that mode on files. Conversely, a Windows test lacking the POSIX view **does not prove the API is obsolete**: it simply reflects **the capabilities of the file system/provider in use**.

**Cases to test:**

- Modes `600`, `640`, `700`, `750`, and `000` parse properly.
- Wrong length/character mode strings fail clearly.
- Files and directories distinguish the meaning of `x`.
- Reading owner/group/permissions when supported by the provider.
- Creating files with attributes and checking actual permissions are a subset of requested.
- Creating a directory with mode `700` when supported, verifying needed traversability.
- Setting permissions on an existing file, reading back, and restoring or cleaning up after the test.
- Insufficient privilege to set mode: handle failure rather than reporting success.
- Symbolic links and `NOFOLLOW_LINKS` follow policy on the target file system.
- ACLs and group membership are not oversimplified into a nine-bit OR expression.
- Concurrent path changes, parent directory permissions, umask, volume mounts, read-only providers.
- Runtimes with only ACL/DOS views: skip POSIX tests or fail closed if security requires it.
- Never print real owner/group names in fixed stdout or public logs.

### 17.1. In-Memory Validation Example for Invalid Mode

Create `PosixModeValidationDemo.java`:

```java
import java.nio.file.attribute.PosixFilePermissions;

public class PosixModeValidationDemo {
    public static void main(String[] args) {
        String valid = "rw-r-----";
        String invalid = "rw-r--";

        System.out.println(
                "valid="
                + PosixFilePermissions.toString(
                    PosixFilePermissions.fromString(valid)));

        try {
            PosixFilePermissions.fromString(invalid);
            System.out.println("unexpected-valid");
        } catch (IllegalArgumentException ex) {
            System.out.println("invalid-rejected=true");
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all PosixModeValidationDemo.java
java PosixModeValidationDemo
```

```text
valid=rw-r-----
invalid-rejected=true
```

This example demonstrates validating bad input **before touching the file system**. However, successful mode parsing does not mean writing files is authorized.

## 18. Common Mistakes

| Mistake | Why It Is Wrong | Correct Approach |
| --- | --- | --- |
| Confusing `owner/group/others` with three specific users | They are three permission **classes** | Understand owner identity, owning group, and remaining subjects |
| Thinking file owner and current process user always match | Service account may differ | Read owner/group and check runtime identity |
| OR-ing all read bits to conclude a user can read | Permissions evaluate by class and obey ACL/OS rules | Never substitute for OS access checks |
| Reading `rwxr-x---` as mode 755 | Others have no permissions | This mode is **750** |
| Passing `"750"` to `fromString` | Parser requires 9 `r/w/x/-` chars | Pass `"rwxr-x---"` |
| Passing `"-rw-r-----"` to the parser | Has a leading file-type char | Strip the file-type prefix on validated input |
| Treating `644` as safe for every file | Others have the read bit | Choose according to content sensitivity |
| Treating `600` as a sensible directory mode in all cases | Lacks `x` for traversal | Private directories usually need `700` |
| Thinking directory `w` matches file `w` | Directory write affects entry names | Account for `x`, sticky bit, and ACLs |
| Using `File.canRead()` to infer all POSIX bits | Only a limited access check | Use `PosixFileAttributeView` when available |
| Catching `UnsupportedOperationException` and claiming mode 600 was set | Provider may lack support | Fail closed or use provider-specific policy |
| Creating a file then lowering permissions for sensitive data | Leaves a race window | Use `asFileAttribute` at creation and verify |
| Assuming actual mode always equals requested exactly | Umask/default ACLs can narrow it | Read actual back; ensure not broader |
| Thinking `setPosixFilePermissions` changes owner/group | It only modifies the nine permission bits | Manage owner/group separately when needed and permitted |
| Thinking ACLs and POSIX mode are identical | ACLs have named principals, masks/entries | Evaluate the proper attribute view and provider |
| Setting `rwxrwxrwx` to “fix permission denied” | Overly broad access | Debug owner, group, parent dir, ACLs, mount |
| Ignoring symlinks/TOCTOU when operating on paths | May hit unintended files | Trusted roots, link policies, handle-relative APIs if supported |
| Calling `getPosixFilePermissions` on Windows and treating the exception as a Java bug | Windows file systems may lack POSIX view | Feature-detect and use an appropriate fallback |

## 19. Code Review Checklist

1. Is the target a **regular file or directory**? Is the meaning of `x` understood properly?
2. Is the file sensitive? Were `GROUP_READ`/`OTHERS_READ` accidentally enabled?
3. Under which UID/GID/identity does the process run? Who are the entry's real owner and group?
4. Is the owner -> group -> others order understood, avoiding wrong OR combinations across classes?
5. Are supplementary groups, POSIX ACLs, and ACL masks recognized as affecting effective access?
6. Is `PosixFilePermissions.fromString` called with exactly 9 characters?
7. Is `Set<PosixFilePermission>` used instead of confusing it with `java.io.FilePermission`?
8. Is `PosixFileAttributeView` checked per provider/path rather than relying on OS name?
9. If the view is missing, does the system **skip intentionally** or **fail closed** per security requirements?
10. When creating secret files, are initial permissions set right at creation?
11. Is the actual mode read back, keeping in mind `umask` can strip additional bits?
12. Is changing the nine permission bits distinguished from changing owner/group?
13. Is an ACL model needed instead of 9 POSIX bits on Windows/NTFS?
14. When reading attributes, was a decision made on whether to follow symlinks?
15. When **writing** permissions, are path/symlink/TOCTOU risks handled?
16. Do parent directories have sufficient traverse/search permissions?
17. Is `Files.isReadable`/`isWritable` avoided as an absolute I/O guarantee?
18. Are tests run on target file systems and CI pipelines with real POSIX views when mandatory?
19. Are hardcoded owner/group names and assumed mode numbers across all OSes avoided?
20. Are errors logged cleanly without leaking sensitive paths or identities?

## 20. Exercises

**Exercise 1 — Decoding Mode.** Run `PosixModeBasicsDemo` and explain each character in `rwxr-x---`. Change it to `rw-r--r--` and predict the enabled bit count.

**Exercise 2 — Octal.** Run `PosixOctalDemo`, add `"rwxrwx---"` and `"rw-r--r--"`, and calculate octal by hand. Why does `777` differ from `750` in permissions granted to group/others?

**Exercise 3 — Classification.** Run `PosixClassPolicyDemo`. Add a check for “does group have execute permission?” for mode `rw-r-----`. Explain why an enabled bit alone is not enough for the OS to grant access to an arbitrary process.

**Exercise 4 — File and Directory.** Run `PosixDirectoryModeDemo`. Design modes for a private owner directory and a group-readable/traversable directory. Is group write needed, and why or why not?

**Exercise 5 — View.** Run `PosixAttributeProbeDemo` on Windows and Linux (if available). Compare capability detection results; when the POSIX view does not exist, explain why `getPosixFilePermissions` must not be called blindly.

**Exercise 6 — Changing Permissions.** Run `PosixSetModeDemo` on a POSIX file system. Change `desired` to `"rw-r-----"` and verify readback; ensure the old mode is restored and the temp file deleted even if the test fails.

**Exercise 7 — Initial Attributes.** Run `PosixCreateModeDemo`; compare requested and actual modes in a POSIX test. Change requested to `"rwx------"` for a directory and check the result under real `umask` policy.

**Exercise 8 — ACL.** Run `AttributeViewsDemo` on different file systems; investigate why ACLs cannot simply be treated as equivalent to nine POSIX bits. Do not edit ACLs on real resources just to finish the exercise.

**Exercise 9 — Validation.** Run `PosixModeValidationDemo` with `"rwxr-x"`, `"rwxr-x---"`, and `"rwxr-xr-z"`; identify which inputs should raise `IllegalArgumentException`.

**Exercise 10 — API Design.** Write a `createPrivateFile(Path target)` service requiring POSIX mode 600. Specify clearly its behavior on non-POSIX file systems, existing files, root confinement, symlinks, error messages, and permission readback.

**Exercise 11 — Multi-Tenant.** A process stores data for multiple tenants under the same UID. Explain why `rw-------` alone does not isolate tenants if application permission checks are buggy.

**Exercise 12 — Diagnose.** A directory has mode `rw-r-----`, and a file inside has mode `rw-r-----`. Why might the group be unable to read the file by pathname even though `GROUP_READ` is set on the file? Suggest an appropriate directory mode without granting excessive permissions.

## 21. Quick Summary

- **The nine POSIX permissions** are `OWNER_READ/WRITE/EXECUTE`, `GROUP_READ/WRITE/EXECUTE`, and `OTHERS_READ/WRITE/EXECUTE`.
- **`rwxr-x--- = 750`**, **`rw-r----- = 640`**, **`rw------- = 600`**, **`rwx------ = 700`**; `PosixFilePermissions` uses **9-character** strings and does not directly accept octal mode strings.
- On **files**, `x` is execute; on **directories**, `x` is mainly **search/traverse**. Directory writes usually need `w+x` to manipulate entries.
- Permissions evaluate by **owner/group/others**, not by OR-ing all classes; identity, ACLs, umask, parent directories, and mount policies still matter.
- `Files.getPosixFilePermissions` and `Files.setPosixFilePermissions` **apply only on file systems supporting the POSIX view**. Check `PosixFileAttributeView` first.
- `PosixFileAttributes` reports `owner()`, `group()`, and `permissions()`; they do not implicitly state what permissions the current process holds.
- When **creating secret files**, prefer `PosixFilePermissions.asFileAttribute(...)` to set the initial mode. **`umask` can narrow the mode**, so read it back when policy requires.
- Windows/ACLs do not necessarily map to nine POSIX bits; missing views need explicit fallbacks or **fail closed**, never pretending protection exists.
- `NOFOLLOW_LINKS` adjusts reading link attributes; it does not make permission writes immune to symlinks/TOCTOU.
- Java 17+ code should use NIO.2 and proper provider/permission checks rather than `chmod 777` workarounds or assuming all file systems share identical semantics.

## Official Reference Documentation

- [PosixFilePermission — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/attribute/PosixFilePermission.html): the nine permission enum constants.
- [PosixFilePermissions — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/attribute/PosixFilePermissions.html): `fromString`, `toString`, `asFileAttribute`.
- [PosixFileAttributes — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/attribute/PosixFileAttributes.html): owner, group, and permission set.
- [PosixFileAttributeView — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/attribute/PosixFileAttributeView.html): reading/setting POSIX attributes, setting initial mode at creation, and umask.
- [Files — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html): `getPosixFilePermissions`, `setPosixFilePermissions`, `createFile`, and `readAttributes`.
- [FileStore — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/FileStore.html): `supportsFileAttributeView`.
- [AclFileAttributeView — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/attribute/AclFileAttributeView.html): ACL management vs. POSIX modes.