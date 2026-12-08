# Files, Directories, Absolute Paths, and Relative Paths

Computers store programs, documents, images, configurations, and many other kinds of data on storage devices. For users and programs to find data again, the operating system needs a unified way to organize it: data is placed in **files**, files are arranged through **directories**, and each object can be identified by a **path**.

A **file system** provides the way to name, organize, access, and manage data on storage devices. These concepts appear in every computing environment: personal computers, servers, virtual machines, containers, and distributed systems. Mastering files, directories, and paths helps learners understand how the operating system locates data, how programs open files, and the common causes of path-not-found or insufficient-permission errors.

## 1. What is a file system?

A **file system** is the mechanism an operating system uses to organize data into named objects, store descriptive information about them, and provide access operations. A file system typically manages:

- **Naming and lookup:** identifying an object through its name and its position in the directory structure.
- **Data organization:** storing file contents and mapping that data onto storage regions.
- **Metadata:** recording size, timestamps, access permissions, owner, and other attributes.
- **Space management:** tracking free storage space and allocated regions.
- **Access control:** determining which users or processes are permitted to read, write, execute, or list a directory.
- **Consistency and recovery:** applying mechanisms such as journaling or copy-on-write on supported systems to reduce the risk of data structure corruption when failures occur.

Storage devices, partitions, and file systems are related but distinct concepts. An SSD or HDD is the physical device; a partition or volume is a storage region recognized by the operating system; a file system defines how data is organized inside that region. One device can contain multiple partitions, and a file system can also be built on top of different types of devices or storage layers.

When a file system is connected into the active directory tree, this operation is commonly called **mounting** (*mount*). On Linux and many Unix systems, a file system can be mounted at a directory such as `/mnt/data`. On Windows, a volume is typically accessed through a drive letter such as `D:` or through a mount point in the directory tree.

## 2. What is a file?

A **file** is a data object provided by the operating system for storing and accessing information. To users, a file typically appears as a name such as `bao-cao.pdf` or `anh-dai-dien.png`. To the operating system, a file also has contents, metadata, and references to storage regions.

A regular file typically has the following components or attributes:

| Component | Meaning | Example |
|---|---|---|
| Name | The name component used for identification within a directory | bao-cao |
| Extension | A common convention used to hint at the format | .pdf, .txt, .png |
| Contents | The data stored by the file | Text, image bytes, program code |
| Size | The number of content bytes or the size reported by the system | 18,432 bytes |
| Timestamps | Milestones such as creation, modification, or last access, depending on the system | Modification time |
| Permissions and owner | Information controlling who can access the file | Owner, group, read/write permissions |
| Internal identifier | Information the file system uses to reference the object | inode on many Unix systems |

An extension is usually only a naming convention. Renaming a file from `report.txt` to `report.pdf` does not automatically convert text content into PDF format. Applications that read files usually rely on the contents, data structures, or format rules; the extension helps users and the operating system choose the appropriate application.

Not every object in a file system is a regular data file. Many systems also represent directories, symbolic links, devices, or other special objects within the same namespace. The specific representation depends on the operating system and the file system.

## 3. Directories and tree structure

A **directory** (or **folder**) is an object used to organize the entries inside it. An entry in a directory can point to a file, a subdirectory, or another type of file system object. Because directories can contain subdirectories, data is usually organized into a tree structure.

For example, a project directory can be organized as follows:

    /home/mai/
    ├── Documents/
    │   ├── report.pdf
    │   └── notes.txt
    ├── Pictures/
    │   └── avatar.png
    └── projects/
        └── learning-app/
            ├── src/
            ├── tests/
            └── README.md

In this example:

- `/` is the root directory of the directory tree.
- `/home` is a subdirectory of the root directory.
- `/home/mai` is the home directory of user `mai`.
- `Documents` and `Pictures` are subdirectories of `/home/mai`.
- `report.pdf` is a file located inside `Documents`.
- `src` and `tests` are subdirectories of the `learning-app` project.

The **root directory** is the starting point of the directory tree in a namespace. On Linux and Unix systems, the `/` symbol denotes the root directory. Windows usually has directory trees attached to volumes, such as `C:\` or `D:\`; it also supports UNC network paths.

A directory can contain multiple entries at the same level, but within the same directory there cannot be two entries with duplicate names according to the naming rules of that file system. Whether names are case-sensitive depends on the platform and configuration. Many Linux systems distinguish `Report.txt` from `report.txt`; Windows systems commonly treat filenames as case-insensitive in standard configurations, though there are exceptions and other options.

### Special entries in paths

Many operating systems understand two special directory names:

- A single dot (`.`) refers to the current directory.
- Two dots (`..`) refer to the parent directory.

For example, if the current directory is `/home/mai/projects`, then `./learning-app` refers to the `learning-app` directory inside the current directory, while `../Documents` refers to the `Documents` directory located in the parent directory `/home/mai`.

The `~` symbol should not be confused with a universal path component. In many Unix shells, `~` is expanded by the shell into the user's home directory before running a program. Not every file system API itself necessarily understands this symbol directly.

## 4. Paths identify the location of a file or directory

A **path** is a string describing how to traverse the directory structure to identify an object. A path typically consists of name components separated by a directory separator.

On Linux and macOS, the standard separator is the forward slash `/`:

    /home/mai/Documents/report.pdf

On Windows, the backslash `\` is commonly used:

    C:\Users\Mai\Documents\report.pdf

Windows also accepts `/` in many interfaces and tools, but when writing commands or working with specific APIs, you should follow the conventions of the environment in use.

A path can identify a file or a directory. The last component is usually the name of the target object; the preceding components identify the directories that must be traversed to reach that object.

## 5. Absolute paths

An **absolute path** identifies a location starting from the root of a namespace, so its interpretation does not depend on the process's current working directory.

Example on Linux:

    /home/mai/Documents/report.pdf

This path starts at `/`, passes through `home`, `mai`, `Documents`, and reaches `report.pdf`. Whether the program is currently working in `/tmp` or `/var/log`, the meaning of the path still starts from the same root directory in the namespace seen by the program.

Example on Windows:

    C:\Users\Mai\Documents\report.pdf

This path starts from the root of volume `C:`. A UNC network path can also identify an absolute location in a network namespace:

    \\fileserver\team-share\design\spec.docx

A UNC path starts with the server name and share name, followed by directories and objects inside the share.

Absolute paths are useful when it is necessary to specify a location independent of the current working directory, such as in service configurations or administrative operations. However, absolute paths can be environment-dependent: `/home/mai` on one machine might not exist on another; volume `C:` might not hold the same data on another Windows machine.

## 6. Relative paths

A **relative path** describes a location relative to a reference directory, usually the **current working directory (CWD)** of the process.

Suppose the current working directory is:

    /home/mai/projects/learning-app

Then:

| Relative path | Interpreted location |
|---|---|
| README.md | /home/mai/projects/learning-app/README.md |
| src/main.c | /home/mai/projects/learning-app/src/main.c |
| ./tests | /home/mai/projects/learning-app/tests |
| ../shared/data.csv | /home/mai/projects/shared/data.csv |
| ../../Documents/notes.txt | /home/mai/Documents/notes.txt |

You can visualize the interpretation of a relative path as follows:

    Resulting absolute path
        = current working directory
        + relative path
        + step normalizing . and .. components

This is a conceptual way to picture it. Actual resolution must still look up each directory, check permissions, and handle links and mount points according to the operating system's rules.

Relative paths are concise and help make projects portable across machines. For example, a program can open `config/settings.json` relative to the project root instead of hardcoding a developer's personal path. In return, the program must run with the expected working directory.

### How does the current working directory affect it?

Suppose the same program opens a file using the path `data/input.csv`:

- If the CWD is `/home/mai/project`, the program looks for `/home/mai/project/data/input.csv`.
- If the CWD is `/home/mai`, the program looks for `/home/mai/data/input.csv`.

The source code and the file-opening statement may be identical, yet the result differs because the current working directory is different. This is a common reason a program runs successfully inside an IDE but fails when launched from a terminal, or works on a development machine but errors in a deployment environment.

The current working directory belongs to the process. It is not automatically the directory containing the source code files, the directory containing the executable, or the directory the user is currently viewing in a file manager window.

## 7. How the operating system resolves a path

When a program requests to open a path, the operating system must turn that name string into the corresponding file system object. This process is usually called **path resolution**.

For a path like `/home/mai/Documents/report.pdf`, the general steps can be described as follows:

1. Determine the starting point. An absolute path starts from the root directory; a relative path starts from the current working directory or a reference directory specified by the API.
2. Read each name component in order, looking up the corresponding entry in the current directory.
3. Check the permissions required to traverse directories and access the object.
4. Process special components such as `.` and `..`, as well as symbolic links if present.
5. Upon reaching the final component, identify the target object and perform the requested operation, such as opening for reading or writing.

For example, to open `/home/mai/Documents/report.pdf`, the system must be able to look up `home` in the root directory, `mai` in `home`, `Documents` in `mai`, and then `report.pdf` in `Documents`. If any component does not exist or the process lacks permission to traverse a directory, opening the file can fail.

### Symbolic links

A **symbolic link** (or symlink) is an object containing a path that references another object. When path resolution passes through a symlink, the operating system can continue the lookup along the link's target path.

Example on Linux:

    /home/mai/current -> /home/mai/projects/release-2

If `current` is a symlink, the path `/home/mai/current/README.md` can lead to the file `/home/mai/projects/release-2/README.md`. A symlink can contain an absolute or relative path; a relative path inside a symlink is typically interpreted relative to the directory containing the symlink itself.

Symlinks are useful when you need an alias or want to point a stable location to a changing version of data. However, broken links, link loops, or an inaccessible target can all cause resolution to fail.

### Mount points

In a mounted directory tree, a directory can serve as the starting point to access another file system. For example, `/mnt/archive` can be the mount point for a separate disk or partition. Users still access files via paths within the same directory tree, even though the underlying data is provided by another file system.

On Windows, volumes usually have their own drive letters such as `D:\`. Windows also supports mounting a volume into an empty folder, allowing the volume to be accessed via a directory path. In server environments, network folders or network file systems can also be mounted into the directory tree.

## 8. Key differences between paths on Linux and Windows

Both platforms have files, directories, and paths, but their syntax and several rules are not identical.

| Characteristic | Linux and common Unix systems | Common Windows |
|---|---|---|
| Separator | / | \ (many tools also accept /) |
| Root | A single root / for the namespace | Typically per-volume roots such as C:\ or D:\ |
| Absolute example | /var/log/app.log | C:\Logs\app.log |
| Current directory | . | . |
| Parent directory | .. | .. |
| Case sensitivity | Usually yes | Usually no in common configurations, though with exceptions |
| Network path | Usually mounted into the directory tree | Can use UNC such as \\server\share\folder |

Some Windows path forms are easy to confuse:

- `C:\Logs\app.log` is a full path starting from the root of volume `C:`.
- `C:Logs\app.log` is a path relative to the current directory remembered for drive `C:`, not equivalent to `C:\Logs\app.log`.
- `\Logs\app.log` starts from the root of the current drive, but does not itself specify the drive letter.
- `\\server\share\Logs\app.log` is a UNC path to a network share.

Therefore, when a Windows path needs to be independent of the current directory, you must specify both the volume or use an appropriate full UNC path.

## 9. Files, directories, and access permissions

Knowing a path is not enough to guarantee an operation will succeed. The operating system also checks the permissions of the user and process.

On Unix systems, basic permissions are typically represented for three groups: owner, group, and others. Common permissions include:

- **Read (r):** read file contents; for directories, read permission allows listing entry names inside the directory.
- **Write (w):** modify file contents; for directories, write permission combined with appropriate traversal permission allows creating, deleting, or renaming entries.
- **Execute (x):** run an executable file; for directories, this permission usually means searching or traversing the directory to access entries inside it.

For example, a process might know the path `/home/mai/private/secret.txt` and still fail to open the file if it lacks permission to traverse the `private` directory or lacks read permission on the file. On Windows, permissions are typically controlled through ACLs (*Access Control Lists*) and the effective permissions of users or groups.

When diagnosing errors, distinguish among several situations:

| Situation | Possible causes |
|---|---|
| File or directory not found | Wrong name, wrong CWD, wrong letter case, missing component, or target was moved |
| Access denied | Missing permissions on the file, parent directory, or share |
| Cannot write | Read-only file, directory disallows creating entries, volume full, or quota exhausted |
| Invalid path | Syntax error, name contains disallowed characters, or exceeds environment limits |
| Network path unreachable | Issue with server, network, share, or credentials |

Exact error messages and classification can vary across operating systems, libraries, and applications.

## 10. Practice observing paths

The following commands help inspect the working directory, list contents, and check a path. Syntax is grouped by environment.

### On Linux or macOS

    # Print the current working directory
    pwd

    # List entries in the current directory
    ls -la

    # Change into a subdirectory
    cd Documents

    # Move up to the parent directory
    cd ..

    # Show the resolved absolute path
    realpath ../shared/report.txt

    # View metadata of a file
    stat report.txt

### On Windows PowerShell

    # Print the current working directory
    Get-Location

    # List entries in the current directory
    Get-ChildItem

    # Change into a subdirectory
    Set-Location .\Documents

    # Move up to the parent directory
    Set-Location ..

    # Resolve a path to a full path
    Resolve-Path ..\shared\report.txt

    # View information about an item
    Get-Item .\report.txt

The result of `Resolve-Path` usually requires that the target path already exists. If you need to normalize a path that does not yet exist, you must use an API or handling method appropriate for the language and environment.

### Example of a CWD-related error

Suppose a project has the structure:

    learning-app/
    ├── data/
    │   └── input.csv
    └── src/
        └── main.py

The program opens `data/input.csv`. If the process is launched with a CWD of `learning-app`, the path points to the existing file. If the CWD is `learning-app/src`, the program will look for `learning-app/src/data/input.csv` and may report file not found.

One way to handle this is to explicitly define the working directory when launching the program. Another is to construct paths from a well-defined project location inside the application. Which choice fits best depends on the deployment goal; what matters is knowing which directory the API uses to interpret relative paths.

## 11. Paths in virtual machines, containers, and distributed systems

Paths are part of the namespace visible to a process. In a virtual machine, the guest operating system can organize its own file system, with its own volumes and mount points. A path that exists on the host machine does not necessarily exist inside the virtual machine.

Containers typically use operating system mechanisms to provide a separate root directory tree and file namespace for processes inside the container. For example, a program inside a container might see `/app/data/input.csv` even though the actual data is stored in a directory on the host machine and mounted into the container. Therefore, you must distinguish the path seen from inside the container from the path on the host.

In distributed systems, data may be provided through a network file system or a remote storage service. A network path can allow multiple machines to access the same data, but latency, access permissions, connectivity, and consistency rules can differ from local disks. Some distributed systems also provide object-style interfaces or URIs instead of the traditional file-and-directory model.

These differences matter when deploying software: the program needs to know which namespace the data resides in, how mounts are configured, and whether the process has access permissions in the runtime environment.

## 12. Common misconceptions

- **Relative paths are not automatically calculated from the directory containing the source code.** Usually they are calculated from the process's CWD or a reference directory specified by the API.
- **Changing the extension does not convert the content format.** Renaming `file.txt` to `file.pdf` does not create a valid PDF document.
- **Absolute paths are still environment-dependent.** `/home/mai/file.txt` or `C:\Users\Mai\file.txt` might not exist on another machine.
- **The `~` symbol is usually expanded by the shell.** Not every program or API automatically understands `~` as the home directory.
- **Filenames can be case-sensitive.** You should not assume the development machine's rules match the deployment machine's.
- **Having read permission on a file does not guarantee access to the file.** The process also needs permission to traverse parent directories and appropriate permissions on related components.
- **Paths visible inside a container can differ from paths on the host.** You need to determine the process's point of view when diagnosing errors.

## 13. Self-check

1. Besides the bytes of file content, what kinds of information and operations does a file system manage?
2. With a current working directory of `/home/mai/projects/app`, what absolute path does the relative path `../data/input.csv` resolve to?
3. Why is the path `/home/mai/report.txt` absolute yet still potentially unusable on another machine?
4. On Windows, how does `C:Logs\app.log` differ from `C:\Logs\app.log`?
5. Why can a process encounter an access error even when the target file exists and the path is written correctly?
6. A file is mounted into a container at `/app/data/input.csv`. Why cannot you assume that exact same path can be used to find the file from the host machine?

Once you can answer these questions, you can read directory structures, distinguish absolute and relative paths, predict path resolution outcomes, and identify what factors to check when a program cannot access a file.
