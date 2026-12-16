# Joining and Resolving Paths with Path

In a Java application that persists data in files, paths specify the locations of data, configuration, exports, logs, and temporary directories. If paths are constructed via string concatenation, the program easily becomes tied to one operating system's separator, produces malformed paths, or inadvertently lets input escape permitted directories. Java provides **Path** to represent and manipulate paths according to the rules of the file system in use.

Path is an object that describes a path. It does not create files or verify that a file exists. Actual operations such as creating directories, reading contents, writing files, inspecting attributes, and deleting are performed via **Files**. Understanding how to join and resolve Path objects helps organize storage directories consistently, write code that runs across operating systems, and better control user-supplied paths.

## 1. What Does Path Represent?

Path belongs to the java.nio.file package. A Path can represent:

- An absolute path, starting from the root of the file system, such as a path starting from a drive on Windows or from the root slash on Unix.
- A relative path, interpreted relative to the process's current working directory or relative to another Path that the application uses as a root directory.
- A path to a file or directory, even though Path itself does not indicate whether that object exists.

Example:

~~~java
import java.nio.file.Path;
import java.nio.file.Paths;

Path relative = Paths.get("data", "inventory.json");
Path absolute = Paths.get(
        System.getProperty("user.home"),
        ".inventory-app",
        "data",
        "inventory.json");
~~~

The Paths.get method accepts path components and creates a Path using the default provider. From Java 11 onward, Path.of can be used with the same calling style:

~~~java
Path file = Path.of("data", "inventory.json");
~~~

Path is immutable: methods such as resolve, normalize, and relativize return a new Path without modifying the original object. Therefore, a single root Path can be reused to construct multiple child paths:

~~~java
Path appData = Path.of(
        System.getProperty("user.home"), ".inventory-app", "data");

Path inventoryFile = appData.resolve("inventory.json");
Path ordersFile = appData.resolve("orders.jsonl");
Path backupDir = appData.resolve("backup");
~~~

In a persistent storage application, define one or more root directories by role—such as data directory, configuration directory, and export directory. These locations should come from deployment configuration or an explicit application rule. Avoid letting individual classes construct relative paths against an arbitrary working directory.

## 2. Joining Paths with resolve

The **resolve** method appends another Path onto the end of the current Path. This is the standard way to navigate from a root directory to a child file or subdirectory.

~~~java
Path storageRoot = Path.of("var", "inventory-app");
Path dataDir = storageRoot.resolve("data");
Path inventoryFile = dataDir.resolve("inventory.json");

System.out.println(inventoryFile);
~~~

The result is formatted according to the active file system provider's rules. On Windows, the displayed separator may be a backslash; on Linux or macOS, it is typically a forward slash. Do not rely on the printed string to manually split paths or append extra components.

An important detail: if the argument to resolve is an absolute path, the result will be that absolute path itself rather than being appended to the root Path. For example:

~~~java
Path root = Path.of("app", "data");
Path child = root.resolve("orders.jsonl");
Path absoluteInput = Path.of("/tmp/external.txt");
Path result = root.resolve(absoluteInput);

System.out.println(child);         // app/data/orders.jsonl
System.out.println(result);        // /tmp/external.txt on a Unix provider
~~~

This is why you should not call resolve and assume the result always remains inside the root directory. When a path component comes from outside, check whether it is an absolute path and verify that the final path still falls within the allowed scope.

### resolveSibling

When you need to create another path next to the current file, **resolveSibling** can be used:

~~~java
Path current = Path.of("data", "inventory.json");
Path temporary = current.resolveSibling("inventory.json.pending");
Path checksum = current.resolveSibling("inventory.json.sha256");
~~~

For example, a temporary file is placed in the same directory as the main file so a replacement write workflow can request a rename within the same file system. However, two paths sharing the same parent directory does not automatically guarantee an atomic rename operation; that still depends on the provider and the actual file system.

## 3. Components of a Path

Path provides methods to inspect paths without manual string manipulation:

| Method | Meaning |
|---|---|
| getRoot() | Gets the root component if the path has a root |
| getFileName() | Gets the final component |
| getParent() | Gets the parent path |
| getNameCount() | Counts the number of name components |
| getName(index) | Gets a component by position |
| subpath(begin, end) | Gets a range of name components |
| isAbsolute() | Indicates whether the path is absolute |
| toString() | Converts the Path to its string representation |

Example:

~~~java
Path path = Path.of("data", "backup", "inventory.json");

System.out.println(path.getFileName()); // inventory.json
System.out.println(path.getParent());   // data/backup
System.out.println(path.getNameCount()); // 3
System.out.println(path.getName(0));    // data
System.out.println(path.getName(1));    // backup
System.out.println(path.isAbsolute());  // false
~~~

getRoot can return null for relative paths. getParent can also return null if the Path has no parent component, such as a path consisting only of a single file name. Therefore, check for null before calling further operations:

~~~java
Path parent = path.getParent();
if (parent != null) {
    Files.createDirectories(parent);
}
~~~

Indices in getName and subpath are based on name components, excluding the root. For subpath, beginIndex must be less than endIndex and indices must be within valid bounds; otherwise, the method throws an index exception.

## 4. Normalizing Paths with normalize

A path can contain dot and double-dot components:

~~~java
Path input = Path.of("data", "backup", "..", "inventory.json");
Path normalized = input.normalize();

System.out.println(normalized); // data/inventory.json
~~~

**normalize** removes redundant components according to the lexical rules of Path. Single-dot components are dropped; a name component preceding a double-dot component can be eliminated along with that double-dot. This does not require accessing the file system.

Remember that normalize only processes path structure—it does not confirm that the path exists, check permissions, or follow symbolic links. Nor can it always determine the real meaning of double-dots if a symbolic link appears in the middle of the path.

Example:

~~~java
Path root = Path.of("app", "data");
Path path = root.resolve("orders", "..", "inventory.json");
Path clean = path.normalize();

System.out.println(path);  // app/data/orders/../inventory.json
System.out.println(clean); // app/data/inventory.json
~~~

Normalize is useful for standardizing representations and performing lexical boundary checks. For safe file system operations, it remains necessary to understand the difference between a lexical path and the real location after resolving symbolic links.

## 5. Converting Relative Paths to Absolute

**toAbsolutePath** converts a relative Path to an absolute path based on the process's current working directory. If the Path is already absolute, the method returns the corresponding absolute path.

~~~java
Path relative = Path.of("data", "inventory.json");
Path absolute = relative.toAbsolutePath();

System.out.println(absolute);
~~~

The working directory can differ when running from an IDE, terminal, system service, scheduled task, or container. Hence, the same relative path can point to different locations depending on how the application is launched. For data that must be stored long term, use an explicitly configured root directory instead of relying on the current working directory.

You can combine toAbsolutePath and normalize to obtain a lexically normalized absolute path:

~~~java
Path absoluteNormalized = relative.toAbsolutePath().normalize();
~~~

This result is still not a real path with symbolic links resolved.

## 6. Computing Relative Paths with relativize

**relativize** constructs a relative path from one Path to another. Both Paths must belong to the same provider and have compatible roots. If one path is absolute and the other is relative, or two absolute paths reside on different roots, the operation can throw IllegalArgumentException.

~~~java
Path base = Path.of("/srv/inventory");
Path target = Path.of("/srv/inventory/data/orders.jsonl");

Path relative = base.relativize(target);
System.out.println(relative); // data/orders.jsonl
~~~

If the target lies outside the base directory, the result can contain double-dot components:

~~~java
Path base = Path.of("/srv/inventory/data");
Path target = Path.of("/srv/shared/archive.bin");

Path relative = base.relativize(target);
System.out.println(relative); // ../../shared/archive.bin
~~~

This is useful when generating relative paths to store in a manifest or displaying relationships between directories. However, never assume the result of relativize is always a safe child path. If you need to ensure the target lies under base, check separately with startsWith on normalized Paths.

## 7. Checking Whether a Path Lies Inside a Root Directory

In a file storage application, a feature might accept a file name from a user—for instance, a user requesting to open a backup by name. If the input is concatenated directly with the data directory, input containing double-dots can cause the path to escape the intended directory.

Do not check using string comparisons such as startsWith on path strings. For example, `/srv/app/data-old` shares a character prefix with `/srv/app/data` yet is not a subdirectory of it. Use Path's methods instead:

~~~java
import java.nio.file.Path;

static Path resolveUnderRoot(Path root, String userInput) {
    Path base = root.toAbsolutePath().normalize();
    Path supplied = Path.of(userInput);

    if (supplied.isAbsolute()) {
        throw new IllegalArgumentException(
                "Only relative paths are accepted");
    }

    Path candidate = base.resolve(supplied).normalize();
    if (!candidate.startsWith(base)) {
        throw new IllegalArgumentException(
                "Path lies outside the permitted directory");
    }
    return candidate;
}
~~~

The startsWith(Path) method compares by the provider's path components, not by string character prefixes. The example above blocks relative paths like **../../secrets.txt** and rejects absolute inputs. It is a lexical containment check.

### Symbolic Links and Real Paths

A lexical check is not enough if an allowed subdirectory contains a symbolic link pointing outside. For example, **data/exports** could be a symbolic link to a directory outside the data tree. In that case, candidate appears to be under base after normalize, yet the actual operation can follow the link to another location.

**toRealPath** returns the real path by resolving the path's components on the file system. By default, the method requires the path to exist and handles symbolic links per default rules. LinkOption.NOFOLLOW_LINKS can be used when needing not to follow the final symbolic link, though that does not mean the entire parent path is protected from links.

Example checking an existing file:

~~~java
import java.io.IOException;
import java.nio.file.Path;

static Path verifyExistingFile(Path root, Path candidate)
        throws IOException {
    Path realRoot = root.toRealPath();
    Path realCandidate = candidate.toRealPath();

    if (!realCandidate.startsWith(realRoot)) {
        throw new SecurityException(
                "Real file lies outside the storage directory");
    }
    return realCandidate;
}
~~~

If the target file does not exist yet, toRealPath cannot be called directly on it. You can resolve the existing parent directory with toRealPath, verify that the parent directory lies inside the real root, and then append the final file name. This approach still requires considering symbolic links and concurrent changes to the directory tree.

For sensitive operations facing an adversary who can modify symbolic links concurrently, checking and then opening a file can suffer from TOCTOU (time-of-check to time-of-use) vulnerabilities: the path changes after the check but before opening. When high protection is needed, restrict permissions to modify the directory tree, prevent untrusted users from creating symbolic links in the storage area, and consider SecureDirectoryStream if supported by the provider. No single normalize call solves this entire problem.

## 8. Organizing Storage Directories with Path

A file-based storage application can organize directories by role:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void createStorageLayout(Path configuredRoot)
        throws IOException {
    Path root = configuredRoot.toAbsolutePath().normalize();

    Files.createDirectories(root.resolve("data"));
    Files.createDirectories(root.resolve("config"));
    Files.createDirectories(root.resolve("exports"));
    Files.createDirectories(root.resolve("logs"));
    Files.createDirectories(root.resolve("temp"));
    Files.createDirectories(root.resolve("backup"));
}
~~~

Files.createDirectories creates missing parent directories and does not fail merely because a directory already exists. However, if a component along the path already exists as a regular file instead of a directory, the operation will fail. The application should report a clear error so operators know where the conflict occurred.

You can extract a class responsible for creating and providing configured Paths:

~~~java
import java.nio.file.Path;

final class StoragePaths {
    private final Path root;

    StoragePaths(Path configuredRoot) {
        this.root = configuredRoot.toAbsolutePath().normalize();
    }

    Path dataDirectory() {
        return root.resolve("data");
    }

    Path inventoryFile() {
        return dataDirectory().resolve("inventory.json");
    }

    Path backupDirectory() {
        return root.resolve("backup");
    }

    Path exportDirectory() {
        return root.resolve("exports");
    }
}
~~~

This class centralizes path layout rules, keeping read/write components from concatenating strings in their own ways. Before using it, the application must still create required directories, check access permissions, and enforce input path protection policies.

## 9. Differences Across Operating Systems and Providers

Do not manually concatenate separators:

~~~java
// Avoid:
String root = "app";
String fileName = root + "\\" + "data" + "\\" + "inventory.json";

// Prefer:
Path rootPath = Path.of("app");
Path file = rootPath.resolve("data").resolve("inventory.json");
~~~

Path uses the file system provider. The default provider reflects the running operating system and file system; Java can also work with other providers, such as a ZIP file system. A Path belonging to one provider cannot necessarily be joined or compared with a Path from another provider.

Key points to note:

- Windows has concepts of drives, roots, and UNC paths; Unix typically uses a single root. Do not assume all absolute paths share the same shape.
- Case sensitivity rules depend on the file system. Do not blindly convert entire paths to lowercase for comparison.
- Valid characters in file names differ across operating systems. If the application accepts file names from users, define compatible naming rules and reject invalid characters.
- Separators displayed by toString should not be used as a long-term storage protocol. If persisting paths in configuration, define an appropriate format and conversion mechanism.
- A Path might not exist or might not be accessible. Checks and file system operations can fail due to permissions, device state, or concurrent changes.

When converting a Path to a URI, use **toUri** instead of building URL strings manually. When receiving a URI to create a Path, use the appropriate provider—such as Path.of(uri) for the default provider or FileSystems.newFileSystem for another file system type.

## 10. Common Mistakes When Joining and Resolving Paths

- **Concatenating strings with fixed separators:** produces Windows- or Unix-dependent code. Use resolve and Path components.
- **Assuming resolve always appends to the end:** if the argument is absolute, it can replace the root path. Check isAbsolute and containment.
- **Treating normalize as a complete security check:** normalize only processes lexical components and does not verify symbolic links or permissions.
- **Using startsWith on strings:** can mistakenly accept a directory that only shares a character prefix. Use startsWith(Path).
- **Assuming relative paths always start from the project directory:** they are usually interpreted against the process's working directory. Configure an explicit root.
- **Ignoring null from getParent or getRoot:** these methods can return no result for certain paths. Check before using.
- **Assuming Path proves a file exists:** Path only describes a path. Use Files to access it and handle IOException.
- **Checking a path and opening it later:** the directory tree can change between the two steps. For sensitive data, restrict directory permissions and consider relative operations using a safe directory handle when supported.

## 11. Recommended Workflow When Receiving an Input Path

When a feature needs to read or write a file based on a user-supplied name, the following workflow can be applied:

1. Obtain the root directory from trusted application configuration.
2. Convert the root to an absolute path and normalize it.
3. Parse the input into a Path; reject absolute paths if the feature only permits relative names.
4. Resolve the input against the root, normalize, and check startsWith(root).
5. For existing files, resolve toRealPath and re-check containment against the real root.
6. Verify object type, access permissions, and business constraints using Files.
7. Perform reads/writes with appropriate APIs; for critical data, coordinate locking, safe writes, and integrity checks.
8. Handle IOException and concurrent modification cases; do not treat passing the path check alone as success.

These steps form the foundation for reading data files, loading configuration, generating exports, and managing backups. Path validation should sit close to file access operations and be applied consistently across all features accepting external input.

## Conclusion

Path enables Java to represent and join paths according to the provider rather than relying on manual string concatenation. Use resolve to construct child paths, resolveSibling to create adjacent files, normalize for lexical normalization, toAbsolutePath to convert to an absolute path, and relativize to compute relative paths. When restricting access within a storage directory, combine isAbsolute, startsWith(Path), toRealPath, and appropriate symbolic link controls. Using Path together with Files properly helps organize persistent data, reduce OS-difference bugs, and prevent out-of-bounds access.
