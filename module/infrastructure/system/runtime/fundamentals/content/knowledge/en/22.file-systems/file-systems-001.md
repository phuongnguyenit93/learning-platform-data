# Absolute Paths, Relative Paths, and Working Directory

## 1. Why do programs need to understand path resolution?

Programs frequently need to open configuration files, read data, write logs, load resources, or create temporary directories. To locate the right object in the file system, a program uses a **path**. However, the same path string can point to different locations depending on the operating system, namespace, and current working directory.

The two fundamental path types are:

- **Absolute path:** specifies a location starting from the root of a hierarchy or a designated namespace.
- **Relative path:** specifies a location based on a base directory, typically the process's current working directory.

The **current working directory (CWD)** is the directory a process uses as the starting point when resolving relative paths under default rules. The CWD affects opening files, creating directories, loading configurations, and many other file system operations.

This lesson belongs to the **File Systems** chapter of the **RUNTIME_FUNDAMENTALS — Understanding Language-Independent Runtimes** module. Runtime in this module refers to the runtime of programs and software in general, not specific to a single programming language. The principles apply to applications, services, OS processes, runtimes, containers, firmware, and command-line tools; specific path syntax depends on the platform.

After this lesson, learners will be able to:

- Distinguish between absolute paths, relative paths, and working directories.
- Explain how the system resolves a path into a file system object.
- Understand the effect of the CWD on child processes and threads within the same process.
- Identify path differences between POSIX and Windows.
- Distinguish lexical normalization from actual path resolution.
- Understand the role of dot, dot-dot, symbolic links, and mount points.
- Avoid security vulnerabilities caused by path traversal and unsafe path checks.
- Design applications that do not depend on an accidental CWD.

## 2. How does a path describe a location?

File systems typically organize file and directory names into a tree or a similar hierarchical structure. A path describes the sequence of components to traverse to reach a target.

Example on a POSIX-like system:

~~~text
/srv/app/config/runtime.yml
~~~

The path consists of the following components:

- The leading slash denotes the root.
- srv is a subdirectory of the root.
- app is a subdirectory of srv.
- config is a subdirectory of app.
- runtime.yml is the final target.

Example on Windows:

~~~text
C:\Apps\Example\config\runtime.yml
~~~

A path may include a drive designator, separators, and directory components. A path is merely an identifier for the system to resolve; it is not the file itself, nor does it guarantee the file always exists.

### 2.1. Path names and file objects

A path is a name used to locate an object at resolution time. Multiple paths can lead to the same object, for example via symbolic links or hard links. Conversely, the same path can lead to different objects at different times if the file is replaced, renamed, or the mount namespace changes.

When a program opens a file successfully, the operating system typically returns a handle or file descriptor representing the open object. That handle can continue referencing the object even if the path name is renamed or deleted, depending on system semantics.

## 3. Absolute paths

An absolute path starts from the root of the hierarchy or from a root identifier defined by the platform. It does not need to know the process's CWD to determine its starting point.

Examples:

| Platform | Example | Starting Point |
| --- | --- | --- |
| POSIX/Linux/macOS | /var/log/service/app.log | The root / of the current namespace. |
| Windows | C:\Program Files\App\settings.ini | The root of drive C:. |
| Windows UNC | \\server\share\folder\file.txt | Network share identified by server and share. |

Absolute paths are useful when:

- Accessing a known system configuration location is required.
- A service needs to use a fixed data directory.
- Writing logs or storing data in an explicitly configured area is needed.
- Avoiding dependence on a CWD that varies by launch method is desired.

However, an absolute path does not mean the path works across every machine. Absolute paths still depend on the operating system, drives, mounts, namespaces, access permissions, and installation layout.

### 3.1. Absolute paths across different namespaces

Two processes can use the same string /data/input.csv yet see two different objects if they run in different containers, chroot environments, mount namespaces, or sandboxes. Therefore, absolute only means starting from the root of the namespace currently used by the process.

Inside a container, /app/config.yml may be a valid absolute path within the container but does not correspond to the same location on the host. Do not confuse an absolute path inside a container with an absolute path on the host.

## 4. Relative paths

A relative path does not specify a full root. The system needs a base directory to resolve it. For ordinary file operations of a process, the default base directory is usually the CWD.

Suppose the CWD is:

~~~text
/srv/app
~~~

The relative path:

~~~text
config/runtime.yml
~~~

will be resolved to the equivalent location:

~~~text
/srv/app/config/runtime.yml
~~~

Relative paths are useful when:

- Files reside inside a project directory.
- A dataset is arranged in a relative directory structure.
- A command-line tool operates on the directory the user currently selected.
- A configuration specifies paths relative to the location of the configuration file itself.

The key point is knowing **relative to what** — what the path is relative to. Not every library or configuration format uses the CWD as the base; some use the directory containing the configuration file, the executable directory, or a base directory passed in by the application.

## 5. CWD: Current Working Directory

The CWD is a process-level state used as the default base for relative paths in many file system APIs.

~~~mermaid
flowchart TD
    A["Process starts"]
    B["CWD is set"]
    C["Application opens config.yml"]
    D["Resolve relative path from CWD"]
    E["File object is located"]
    A --> B --> C --> D --> E
~~~

For example, for the same operation opening data/input.csv:

- If the CWD is /srv/app, the system looks for /srv/app/data/input.csv.
- If the CWD is /srv/worker, the system looks for /srv/worker/data/input.csv.

The path string does not change, yet the target can differ. This is a common reason a program works when launched from a terminal in the project directory but fails when launched by a service manager, scheduler, or IDE.

### 5.1. The CWD is not necessarily the executable directory

A program installed at /opt/tool/bin/tool may be launched when the CWD is /home/user. If the program opens config/default.yml using a relative path, it usually looks relative to /home/user rather than automatically looking next to the executable.

Similarly, the script directory, the application installation directory, and the CWD are three distinct concepts. Applications must choose an explicit base directory for each resource type.

## 6. How are relative paths resolved?

Conceptually, when an API receives a relative path, the system combines it with the base directory and traverses each component to find the target.

~~~mermaid
flowchart TD
    A["Receive path"]
    B{"Absolute or relative?"}
    C["Start from root/volume"]
    D["Start from base directory or CWD"]
    E["Traverse each path component"]
    F["Handle . and .., links, mounts, permissions"]
    G{"Valid target?"}
    H["Return handle / file descriptor"]
    I["Return error"]
    A --> B
    B -->|"Absolute"| C
    B -->|"Relative"| D
    C --> E
    D --> E
    E --> F --> G
    G -->|"Yes"| H
    G -->|"No"| I
~~~

Exact details depend on the API and operating system. The system may check permissions at each component, follow symbolic links, apply mounts, handle special names, or return an error if a component does not exist.

### 6.1. The base directory can be passed explicitly

Some APIs allow resolving relative paths from a directory handle instead of the CWD. For example, an open-at-style operation can accept a directory descriptor and a child path. This lets code explicitly specify the base directory and avoid depending on process-wide CWD state.

This is a useful technique for libraries and services that need to operate within a specific directory tree, and it can also support better access control.

## 7. The . and .. components

In many file systems, two path components have special meanings:

- . represents the current directory during path traversal.
- .. represents the parent directory.

For example, if the CWD is /srv/app/logs:

| Path | Equivalent Location Under Normal Resolution |
| --- | --- |
| ./app.log | /srv/app/logs/app.log |
| ../config/app.yml | /srv/app/config/app.yml |
| ../../shared/data.csv | /srv/shared/data.csv |

Some systems have special rules at the root or with symlinks. Do not assume that any string containing dot-dot can be safely normalized using string manipulation alone.

### 7.1. Dot-dot and symbolic links

Suppose /srv/app/link is a symbolic link to /mnt/storage/project. The path /srv/app/link/../config may be resolved according to the operating system's component and symbolic link rules; the actual result may not match simply stripping link/.. textually.

Therefore, lexical normalization and filesystem resolution are two different operations. If the exact physical location or security boundary matters, use file system APIs instead of merely stripping ./ and ../ segments via string processing.

## 8. Path differences between POSIX and Windows

The two platform families have different syntax rules and root identifiers.

| Property | Typical POSIX | Typical Windows |
| --- | --- | --- |
| Separator | / | \, though many APIs also accept / in some contexts |
| Root | / | May be a drive root or a UNC share |
| Drives | Typically not part of path syntax | Has drive letters such as C: |
| UNC | Not standard POSIX syntax | \\server\share\... |
| Case sensitivity | Usually case-sensitive on common file systems | Usually case-insensitive on common default file systems, with exceptions |
| Device names | File-system dependent | Has special device/reserved names |

Do not assume every POSIX file system is case-sensitive or every Windows volume is case-insensitive. Certain file systems and configurations can change this behavior.

### 8.1. Windows drive-relative paths

Windows has a form that easily causes confusion:

~~~text
C:folder\file.txt
~~~

This is not necessarily an absolute path from C:\. It is a relative path based on the current directory remembered for drive C: in a compatible process/system environment.

Meanwhile:

~~~text
C:\folder\file.txt
~~~

is a path starting from the root of drive C:.

The two forms differ even though only a single backslash after the colon is missing. When an absolute path is needed, ensure the volume root is included.

### 8.2. Windows root-relative paths

A path starting with a backslash without a drive designator, such as \folder\file.txt, can mean starting from the root of the current drive. It is not equivalent to a full absolute path because the volume still depends on context.

### 8.3. UNC and network paths

A UNC path has the form:

~~~text
\\server\share\folder\file.txt
~~~

It identifies a shared network resource. Accessibility also depends on the network, authentication, share permissions, and server status. A syntactically valid path does not guarantee the server is reachable or the user has access rights.

## 9. Distinguishing paths from URIs/URLs

File system paths and URIs/URLs may both contain slashes, but they are different kinds of identifiers:

- A filesystem path is resolved by the operating system or file system API within a file namespace.
- A URI/URL identifies a resource according to a scheme and URI syntax, such as https or file.
- Network URLs may require DNS, protocols, authentication, and servers; they cannot simply be passed to a file-opening API like an ordinary path.

For example, https://example.test/data.csv is a URL, not a local file path. The string file:///var/data/input.csv is a URI with the file scheme; converting a URI to a path depends on the platform and API.

Do not manually concatenate URL strings and file system paths as if both formats share the same escaping, separator, or encoding rules.

## 10. Lexical normalization and canonicalization

**Lexical normalization** standardizes a path representation without necessarily accessing the file system. Common operations include:

- Removing redundant . components.
- Collapsing repeated separators if platform rules allow.
- Simplifying name/directory pairs according to syntax rules within safe bounds.
- Converting separators to the application's internal standard form.

For example, a path can be represented more concisely from:

~~~text
/srv/app/./config//runtime.yml
~~~

to:

~~~text
/srv/app/config/runtime.yml
~~~

However, collapsing .. may not be equivalent when traversing symbolic links, mounts, or special components. Do not write your own security canonicalization using a few string replacements.

### 10.1. Actual canonical paths

File-system canonicalization can resolve symbolic links, determine real names, or remove redundant components according to system semantics. APIs such as realpath or equivalents typically require the target to exist and can fail if a component is inaccessible.

A canonical path also depends on the namespace and file system state at the time of the call. It is not a permanent identifier of the object: the path can change when a file is renamed or a symlink is replaced.

### 10.2. Normalization does not replace access control

A path that appears to sit under a root directory after string normalization can still escape outside via a symbolic link. If a path comes from a user or untrusted source, control how the object is opened based on directory boundaries and actual access permissions.

## 11. Symbolic links and hard links

A **symbolic link (symlink)** is a file system entry containing a path reference to another target. During resolution, the system may follow the symlink to continue locating the target.

A **hard link** is an additional name pointing to the same file object in file system models that support it. Deleting one hard link name does not necessarily delete the data if other names or open handles still exist.

| Property | Symbolic Link | Hard Link |
| --- | --- | --- |
| Link content | Stores a path to the target. | Another name for the same file system object. |
| Can point across file systems | Usually yes if the target path is accessible. | Usually restricted to the same file system/volume. |
| Target removed | Symlink can become dangling. | Remaining hard link names still reference the object. |
| During resolution | System follows the target path according to rules. | No separate target-path traversal step required. |

Symlinks complicate containment checks: a path may appear textually within an allowed directory yet lead to an external location when the link is followed.

## 12. CWD and process lifecycle

When a process is created, it usually inherits its CWD from the parent process or launch configuration. A process can change its CWD using a system API.

~~~mermaid
flowchart TD
    A["Shell / service manager"]
    B["Launch process"]
    C["Initial CWD inherited or configured"]
    D["Application uses relative path"]
    E["Application may change CWD"]
    F["Subsequent relative paths use the new CWD"]
    A --> B --> C --> D
    D --> E --> F
~~~

For example, a shell is at /home/user/project and launches a program. Unless configured otherwise, the program usually starts with the CWD inherited from the shell. If a service manager sets a dedicated WorkingDirectory, the program can start at a different location.

### 12.1. The CWD is not a per-file property

The CWD belongs to the process context. Default relative operations of the process rely on the same CWD state. Opening a file does not automatically change the CWD.

### 12.2. Changing the CWD in multithreaded applications

On common systems, the CWD is shared state at the process level. If one thread changes the CWD while another thread is opening a relative path, the outcome can depend on timing. This is a hard-to-detect source of race conditions.

For multithreaded applications, set the CWD once at startup if needed and avoid changing it afterward. Better yet, libraries should accept an explicit base directory or use directory handles to avoid depending on process-wide CWD.

## 13. CWD of child processes

A child process usually inherits the parent process's CWD at creation time, unless the process-creation API allows specifying a different working directory.

This affects child commands:

~~~text
parent CWD = /srv/app
spawn child:
    command = "worker"
    working_directory = /srv/app/jobs
~~~

In the example, the child process starts at /srv/app/jobs if the API and launch configuration apply that directory. A relative path data/input.csv in the child is resolved against the child's CWD.

When launching external tools, specify the working directory explicitly if the child program relies on relative paths. Do not rely on the accidental CWD of a shell or IDE.

## 14. CWD, executable directory, and configuration directory

Applications typically have multiple base directories serving different purposes:

| Base Directory | Used For | Characteristics |
| --- | --- | --- |
| Current working directory | Files chosen by the operator or session-relative operations. | Can change depending on launch method. |
| Executable/application directory | Resources bundled with the installation. | May differ from CWD; write permissions may be restricted. |
| Configuration directory | Per-user or system-wide configuration. | Location depends on OS and installation policy. |
| Data directory | Data requiring persistent storage. | Requires write permissions and appropriate backup. |
| Temporary directory | Temporary data. | May be cleaned automatically; do not use for persistent storage. |
| User home directory | User-specific data or configuration. | Location and lookup method depend on OS/account. |

Do not lump everything into a single "application directory" concept. Configuration files, user data, logs, and temporary files have different lifecycles, access permissions, and backup policies.

### 14.1. The ~ sign and environment variables

In a shell, the ~ symbol is usually expanded by the shell to the home directory; environment variables like $HOME or %USERPROFILE% may also be handled in a specific way by the shell or application. This is not a general rule of file system path APIs.

If an application passes a string containing ~ to a file-opening API, the API may treat it as an actual directory name with the ~ character. Similarly, environment variables are only expanded if the shell or application actively performs expansion.

## 15. Access permissions and path resolution errors

A syntactically valid path can still fail to open. Common causes include:

- A directory or file component does not exist.
- The process lacks permission to traverse a directory or read/write the target.
- A component along the path is not a directory when descending further is required.
- The path points to a broken symbolic link.
- The device or file system is not mounted.
- Network resources are unavailable.
- The name or path length exceeds platform/API limits.
- The file is locked or shared in an incompatible mode.

Errors must be distinguished for proper handling. For instance, do not recreate a directory when the actual error is permission denied; nor retry indefinitely when the target does not exist due to misconfiguration.

## 16. Path traversal and untrusted paths

**Path traversal** is a security vulnerability where path data supplied by a user or untrusted source causes a program to access locations outside the permitted directory.

For example, an application allows downloading files in /srv/app/uploads but directly concatenates a user-supplied name:

~~~text
base = /srv/app/uploads
user_name = ../../private/secret.txt
target = base + "/" + user_name
~~~

Without controls, target can climb parent directories and access locations outside uploads.

### 16.1. Do not only block ../ strings

Simply searching for and removing ../ strings is insufficient:

- Separators can vary across platforms.
- Encodings or equivalent name forms may exist according to the API.
- Symbolic links can point outside.
- Path components can be altered between check time and open time.
- String prefix checks can mistake /safe-root-evil for a child of /safe-root.

### 16.2. Directory handle-based control

A safer design is to open the permitted root directory first, then resolve child components relatively from that directory handle using system APIs that constrain traversal. On some platforms, open-at-style APIs can be used with flags/semantics that prevent following symlinks or escaping the root; other platforms provide equivalent APIs.

When containment checks are needed, evaluate the actual file system object after resolving links and mounts according to policy, not just string comparison. Races between the check step and open step must also be addressed.

## 17. TOCTOU: Path changes between check and use

**Time-of-check to time-of-use (TOCTOU)** occurs when a program checks a path and opens it later, while the file system state changes between the two moments.

Example:

1. The application checks that /srv/app/uploads/report.txt is a regular file.
2. An attacker or another process replaces report.txt with a symbolic link.
3. The application opens the path after the replacement.
4. The operation may reach a different target than the one checked.

Do not treat check-then-open as two separate operations as a security guarantee. Whenever possible, use an API that opens the object directly with the required constraints, then inspect metadata on the opened handle.

## 18. Paths and file descriptors/handles

After opening a file, a program typically works through a file descriptor or handle. This is a reference to the opened object and can exist independently of the original path name.

This has several consequences:

- Renaming a file does not necessarily invalidate an already open handle.
- Deleting a file name does not necessarily reclaim its contents immediately if a handle remains open or hard links remain.
- Reopening the same path string later may yield a different object.
- Handles typically allow subsequent operations to avoid re-resolving names from the CWD.

For sensitive operations, opening once and using the verified handle can be safer than checking a path and reopening it multiple times.

## 19. Paths in containers, sandboxes, and deployment environments

Absolute paths depend on the process's file system namespace. A container may mount a host directory at a different location inside; a sandbox may expose only part of the directory tree; a service manager may set its own CWD.

Example:

~~~text
Host:      /var/lib/my-service/data
Container: /app/data
~~~

An application inside the container only needs to know /app/data if that is the configured mount point. Do not hardcode host paths into an application inside a container unless there is a specific deployment contract.

### 19.1. Configuring paths by environment

A well-deployed application typically obtains base directories from configuration, environment variables, or platform APIs:

- Config directory.
- Persistent data directory.
- Log directory.
- Temporary directory.
- Job working directory.

Values should be validated at startup and fail clearly if they do not exist or lack proper permissions. Do not silently fall back to the CWD if doing so could write data to the wrong location.

## 20. Designing applications less dependent on CWD

Practical guidelines:

1. Choose an explicit base directory for each resource group.
2. Pass base directories into modules/libraries rather than letting libraries guess from the CWD.
3. Use configured absolute paths when a stable location is required in a deployment environment.
4. Use relative paths when the base directory is well-defined and part of the operation's contract.
5. Avoid changing the CWD once a multithreaded application starts running.
6. When spawning child processes, specify the working directory if the child needs one.
7. Do not assume the CWD is the executable directory or source directory.
8. Distinguish file system paths from URIs/URLs.
9. Use the platform's path API instead of manually concatenating separators via strings.
10. For untrusted inputs, use resolution APIs with root confinement and symlink/TOCTOU protection.

### 20.1. Example accepting an explicit base directory

~~~text
function load_settings(config_directory):
    settings_path = join(config_directory, "runtime.yml")
    return open_and_parse(settings_path)

application_start:
    config_directory = read_config_directory_from_platform()
    settings = load_settings(config_directory)
~~~

The load_settings module does not need to know the process's CWD. The caller decides the base directory and can test the module with a dedicated temporary directory.

## 21. Diagnosing path errors

When a program opens the wrong file or reports file not found, check in order:

| Question | What to Verify |
| --- | --- |
| Is the path absolute or relative? | Determine the actual starting point. |
| What is the base directory? | CWD, config directory, executable directory, or directory handle? |
| What is the CWD at call time? | Do not infer from source or executable directories. |
| Which namespace is the process running in? | Host, container, chroot, or sandbox. |
| Do the components exist? | Check each directory and the target. |
| Are there symlinks or mount points? | Determine the actual resolution path. |
| Are traverse/read/write permissions present? | Check user, group, ACL, and policy. |
| Are there platform name differences? | Separators, case, reserved names, and encoding. |
| Was the path modified between check and open? | Consider TOCTOU. |
| Does the API use the right identifier type? | Distinguish path, URI, URL, and handle. |

### 21.1. Useful logging

When reporting errors, log:

- Input path (sanitized of sensitive information if needed).
- Path joined with the base directory or normalized form.
- CWD at call time if the operation relies on CWD.
- Operation type: open/read/write/create/rename.
- System error code and namespace context.

Do not log secrets in paths, tokens, or sensitive usernames. Also avoid logging only "file not found" if the actual error is permission denied or mount unavailable.

## 22. Common misconceptions

**"Relative paths are always relative to the source directory."** No. They are usually relative to the CWD or a base directory specified by the API.

**"Absolute paths are always identical across all machines."** No. They depend on volumes, mounts, namespaces, containers, and deployment configurations.

**"The CWD is the directory containing the executable."** No. The CWD is inherited or configured at launch and can differ from the executable directory.

**"Opening a file with a relative path changes the CWD."** No. Opening a file does not automatically change the working directory.

**"C:folder on Windows is C:\folder."** No. The drive-relative form can depend on the current directory remembered for drive C:.

**"Removing all ../ is enough to prevent path traversal."** No. Symlinks, separators, encodings, mounts, and TOCTOU still remain.

**"String normalization guarantees knowing the real object."** No. Lexical normalization does not necessarily follow symbolic links or reflect file system state.

**"Two identical paths always refer to the same file."** No. Namespaces, links, file replacement, and resolution timing can produce different results.

**"Timeouts or file-opening errors can be fixed by changing CWD arbitrarily."** No. Determine the right base directory and fix the configuration or access permissions.

## 23. Self-check scenarios

**Scenario A — Relative path.** The CWD is /srv/app, and the application opens data/input.csv. Which location does the system look up under default rules? **/srv/app/data/input.csv.**

**Scenario B — CWD differs from executable.** The executable is in /opt/tool/bin, but the process starts with CWD /home/user. Where is the relative path config/app.yml usually looked up? **/home/user/config/app.yml**, unless the API uses another base directory.

**Scenario C — Child process.** The parent has CWD /srv/app and spawns a child without specifying a working directory. Where does the child usually start? **It inherits the parent's CWD at creation time**, according to platform semantics.

**Scenario D — Windows path.** Are C:\data\a.txt and C:data\a.txt the same? **No.** The first starts from the root of drive C:, while the second is drive-relative.

**Scenario E — Symlink.** A path is textually under /safe, but a subdirectory is a symlink to /private. Is a string prefix check secure enough? **No.** Actual file system resolution must be controlled.

**Scenario F — CWD race.** Thread A opens a relative file while thread B changes the CWD. Can the wrong file be opened? **Yes**, because CWD is usually shared state at the process level.

**Scenario G — Container.** The application sees /app/data while the host stores data at /var/lib/service. Is there a contradiction? **No.** Mount namespaces can map those two locations to each other.

**Scenario H — File descriptor.** A file is renamed after being opened. Does the open handle necessarily become invalid? **No.** Handles typically continue referencing the open object according to system semantics.

**Scenario I — Path traversal.** A user submits ../../secret.txt. Why shouldn't you just strip ../ strings? **Because other separator forms, symlinks, encodings, and races between check and open still exist.**

**Scenario J — Timeout/mount.** An absolute path cannot be opened inside a container even though the file exists on the host. What should be checked? **Container mounts and file system namespaces, along with access permissions inside the namespace.**

## 24. Key takeaways

Absolute paths start from the root/volume of the active namespace; relative paths require a base directory. For standard file system APIs, the default base is usually the **process's CWD**, not the source or executable directory. The CWD is typically inherited when creating child processes and is shared state across threads in a process.

Define base directories explicitly, distinguish the CWD from configuration/data/executable directories, and use platform-appropriate path APIs. Lexical normalization is not equivalent to actual file system resolution; symbolic links, mounts, and namespaces can alter the outcome. For untrusted paths, prevent path traversal and TOCTOU using safe resolution APIs rather than string checks alone. These principles apply to program and software runtimes in general, independent of programming language.
