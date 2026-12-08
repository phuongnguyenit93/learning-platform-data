# Checking File Locks, File Deletion, and Filesystem Differences in Apache Ant

A `build.xml` file may run cleanly on Linux yet fail on Windows when deleting the `build/` directory, or bundle all resources on a developer workstation yet miss files in CI. In many of these cases, both the XML syntax and task names are valid: the underlying issue is **an open file in use**, **filesystem permissions**, or **runtime environment differences**.

This lesson explains how to read errors and troubleshoot file operations in **Apache Ant** across Windows, Linux, and macOS. The goal is to pinpoint the true cause before altering build scripts, design safe deletion targets, and verify behavior across all supported target platforms.

## 1. How Does Ant Interact with Files?

Tasks such as `<mkdir>`, `<delete>`, `<copy>`, `<move>`, `<javac>`, `<jar>`, and `<zip>` all read from or write to the filesystem. Ant supplies a unified XML syntax, yet actual file opening, closing, renaming, and deletion run through Java and the underlying filesystem. Consequently, the same task can encounter very different runtime conditions across machines.

Example build flow:

~~~mermaid
flowchart LR
    A[clean: delete old outputs] --> B[prepare: create directories]
    B --> C[compile: write class files]
    C --> D[package: build archive]
    D --> E[test or deploy: consume artifact]
~~~

A `clean` run can fail if an application or another program still holds an artifact open from the previous build. Conversely, `clean` reporting success **does not automatically mean** every process has stopped using the old data.

To diagnose failures accurately, distinguish four concepts:

| Concept | Meaning | Example |
|---|---|---|
| **Path** | Name and location of the file operated on by the task | `build/classes/Main.class` |
| **Handle / file descriptor** | Resource held by a process while keeping a file open | A JVM reading a JAR or writing a log |
| **Access permissions** | Operations permitted for the current OS account | CI service account lacks permission to delete a directory |
| **Filesystem state** | Storage capabilities, mounts, links, name comparison, and timestamps | Network drive, symlinks, case-sensitive volume |

The message `Unable to delete file` only tells you **a deletion failed**. It is not sufficient evidence by itself to conclude a file lock is responsible.

## 2. Differences When Deleting Open Files

### Windows: Sharing Modes and Open Handles

On Windows, when an application opens a file, the handle's sharing mode can determine whether another process may delete or rename that file. If a process holds a handle **that disallows deletion**, Ant can fail to delete the file or its parent directory.

Common causes include:

- A JVM running from a JAR or reading resources inside an archive.
- Tests creating log files, reports, or data connections without closing streams.
- An IDE, ZIP/JAR viewer, or antivirus scanner inspecting the artifact.
- A child process spawned by Ant still running after a target finished.
- Another CI job sharing the same output directory.

**Not every open file on Windows blocks deletion:** behavior depends on the sharing flags used when opening the handle. Check the actual handles rather than simply counting running processes.

### Linux and macOS: Removing a Filename vs. Closing a File

On many Unix-like filesystems, file deletion uses `unlink`: removing a directory entry for the filename. A process holding an open file descriptor can continue reading from or writing to that underlying file object even after the path disappears from the directory tree.

This leads to two consequences:

1. On Linux/macOS, `<delete>` can report success while a process keeps using previously opened data.
2. For large log files that were unlinked before being closed, disk space may not be reclaimed until the process closes the descriptor.

On Windows, the equivalent deletion fails earlier if a handle prevents deletion. Either way, you must manage **process lifetimes** rather than simply retrying `clean`.

### Summary of Common Differences

| Aspect | Windows | Linux | macOS |
|---|---|---|---|
| Deleting open files | Can be blocked depending on handle sharing mode | Typically allowed via unlink | Typically similar to Unix |
| Case sensitivity | Common volumes are case-insensitive; exceptions exist | Common filesystems are case-sensitive | Depends on volume format; APFS is often case-insensitive |
| Path representation | Often `C:\work\project` | `/home/user/project` | `/Users/user/project` |
| Deletion permissions | ACLs, folder permissions, attributes, system policies | Parent directory permissions, ACLs, sticky bit, mount options | Unix permissions, ACLs, and system protections |
| Links | Symlinks, junctions, reparse points | Symlinks | Symlinks |
| Network filesystems | SMB, synced folders | NFS, SMB, other mounts | NFS, SMB, other mounts |

These are common defaults; **never assume every volume on an operating system behaves identically**. Case sensitivity, for instance, is determined by filesystem configuration, not merely whether the OS is Windows, Linux, or macOS.

## 3. Example `build.xml` Creating and Deleting Outputs

Consider a simple project:

~~~text
portable-ant/
├── build.xml
├── resources/
│   └── config.properties
├── build/                # generated outputs
└── dist/                 # generated artifacts
~~~

`build.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="portable-ant" default="package" basedir=".">
    <property name="build.dir" location="build"/>
    <property name="dist.dir" location="dist"/>
    <property name="resource.dir" location="resources"/>

    <target name="clean">
        <echo message="Cleaning ${build.dir} and ${dist.dir}"/>
        <delete dir="${build.dir}" failonerror="true"/>
        <delete dir="${dist.dir}" failonerror="true"/>
    </target>

    <target name="prepare">
        <mkdir dir="${build.dir}"/>
        <mkdir dir="${dist.dir}"/>
    </target>

    <target name="stage" depends="prepare">
        <copy todir="${build.dir}">
            <fileset dir="${resource.dir}" includes="**/*"/>
        </copy>
        <echo file="${build.dir}/build-marker.txt"
              message="Created by Ant"/>
    </target>

    <target name="package" depends="stage">
        <zip destfile="${dist.dir}/portable-ant.zip"
             basedir="${build.dir}"/>
    </target>
</project>
~~~

Run:

~~~bash
ant -f build.xml clean package
~~~

In this build file:

- `location="build"` computes the output directory relative to the project's `basedir`, making it portable instead of hardcoding a machine-specific path.
- `<delete dir="...">` deletes the output directory and its contents.
- `failonerror="true"` ensures the build stops if a mandatory deletion fails, avoiding silent reuse of stale files.
- `stage` copies resources, writes a marker file, and `package` archives the result.

Because `clean` exists to purge prior outputs, **silently ignoring leftover files must never pass as a clean build**. If an old archive lingers on disk, subsequent packaging can produce irreproducible results.

## 4. Reading File-Deletion Errors: Task, Path, and Affected File

Illustrative error message:

~~~text
clean:
     [echo] Cleaning C:\work\demo\build and C:\work\demo\dist
   [delete] Deleting directory C:\work\demo\dist

BUILD FAILED
C:\work\demo\build.xml:9: Unable to delete file
C:\work\demo\dist\app.jar
~~~

Exact wording varies by Ant version and OS error. How to read it:

1. `clean:` is the active **target**.
2. `[delete]` is the **task** performing the operation.
3. `build.xml:9` is the location in the build file tied to the deletion.
4. `C:\work\demo\dist\app.jar` is the first file to inspect.
5. Only after verifying the file, processes, and permissions can you establish the cause.

| Symptom | Possible Causes | What to Check |
|---|---|---|
| `Unable to delete file` | Open handle, permissions, read-only attribute, antivirus, network share | Target file, processes, ACLs, filesystem |
| `Access is denied` | ACLs, system policy, blocked file | Account running Ant, directory permissions |
| `The process cannot access the file because it is being used by another process` | A Windows handle blocks deletion | Find the process holding that exact file |
| `File not found` | Wrong path, moved file, or casing mismatch | `basedir`, actual filename on disk |
| `Unable to create directory` | Permissions, missing parent, read-only mount | Parent directory and write permissions |
| Fails intermittently | Race condition, background child process, or antivirus | Timing, PIDs, concurrent jobs |

A deletion failure may stem from **one exact cause** or several overlapping conditions. Reading the full message and recording state on the first failure is far more informative than blindly rerunning without logs.

## 5. Checking File Locks on Windows

Suppose Ant fails to delete `C:\work\demo\dist\app.jar`.

### Step 1: Confirm the File Exists

PowerShell:

~~~powershell
$target = 'C:\work\demo\dist\app.jar'
Test-Path -LiteralPath $target
Get-Item -LiteralPath $target |
    Select-Object FullName, Length, Attributes, LastWriteTime
~~~

If the file is already gone, check whether another process deleted or moved it right after Ant failed. If it exists, identify what holds it open.

### Step 2: Find the Process/Handle Involved

You can list running Java processes:

~~~powershell
Get-Process java, javaw -ErrorAction SilentlyContinue |
    Select-Object Id, ProcessName, Path
~~~

However, a list of Java processes **does not prove** which one holds the lock. The handle might belong to an IDE, another application, or security software.

To locate the actual handle:

- Open **Resource Monitor** → **CPU** tab → **Associated Handles** search box, and type part of the filename or path.
- Use **Process Explorer** (Microsoft Sysinternals) and its Find Handle/DLL feature to search for the filename.
- If the Sysinternals **Handle** CLI is installed, search for the file path and match the reported process and PID.

When search results match only a partial filename, inspect the full path so you do not confuse files in another workspace.

### Step 3: Release the Handle Safely

Close the specific application holding the JAR, stop lingering tests or scripts, or wait for child processes to finish. Intervene only on processes you confirmed belong to your build or test session. Then rerun:

~~~powershell
ant -f build.xml clean package
~~~

**Do not kill all Java processes indiscriminately**, because IDEs, databases, and other services may also run on JVMs. If deletion still fails, check permissions and file-protection tools; claiming "it's a file lock" is not justified without evidence.

### Commonly Overlooked File Holders

- A Java application still running from the JAR built earlier.
- Tests opening `FileInputStream`/`FileOutputStream` without closing them.
- An archive viewer or IDE still browsing inside the archive.
- An external program launched via `<exec>` still running in the background.
- Antivirus, search indexers, or file-sync clients scanning outputs right during `clean`.

For intermittent failures, log the **path, timestamp, PID/handle (if identified), and target** when the error occurs.

## 6. Checking Open Files on Linux and macOS

If `lsof` is available, inspect which process has a specific file open:

~~~bash
lsof /home/dev/demo/dist/app.jar
~~~

On Linux, `fuser` (if installed) can also help:

~~~bash
fuser /home/dev/demo/dist/app.jar
~~~

If a file has already been unlinked from the directory tree while a process still holds its descriptor, on Linux you can check:

~~~bash
lsof +L1
~~~

Visibility into other processes depends on user privileges, installed tools, and OS policies. `lsof +L1` is particularly helpful when deleted logs are still consuming disk space.

### A Misleading Scenario

~~~text
Process A: opens /var/log/app.log and keeps writing
Ant:       deletes /var/log/app.log successfully
Process A: keeps writing to the previously opened file object
~~~

Success from `ant clean` does not prove Process A stopped using that file. To reclaim resources cleanly, manage process and stream lifetimes properly. If a new build creates a file at the same path, Process A may continue writing to the old unlinked inode while the new path points to a different file object.

## 7. Designing Safe and Well-Scoped `<delete>` Targets

### Deleting One Specific File

~~~xml
<target name="remove-old-archive">
    <delete file="${dist.dir}/app-old.jar" failonerror="true"/>
</target>
~~~

### Deleting Only Output Directories Owned by the Build

~~~xml
<target name="clean">
    <delete dir="${build.dir}" failonerror="true"/>
    <delete dir="${dist.dir}" failonerror="true"/>
</target>
~~~

Only delete directories created by the build process. If properties can be overridden on the command line via `-Dbuild.dir=...`, validate their values in the build design, because a misconfigured path could cause deletion outside intended boundaries. Never designate a directory containing source files or user data as a `clean` target.

### Deleting Only Specific Temporary Files

~~~xml
<target name="remove-temp" depends="prepare">
    <delete failonerror="true">
        <fileset dir="${build.dir}"
                 includes="**/*.tmp"
                 followsymlinks="false"/>
    </delete>
</target>
~~~

`<fileset>` scopes deletion to `.tmp` files under `build.dir`. `followsymlinks="false"` prevents traversing symbolic links during file scanning. Depending on `prepare` ensures the directory exists before scanning.

With `<fileset>`, always verify `includes` and `excludes`. Overly broad patterns can delete unintended files; overly narrow patterns leave stale artifacts behind.

### When Not to Set `failonerror="false"`

Example:

~~~xml
<delete dir="${build.dir}" failonerror="false"/>
~~~

Whenever a clean state is required for build correctness, ignoring deletion errors can let Ant reuse stale files and still report `BUILD SUCCESSFUL`. Ignore errors only for **truly optional** cleanup where leftover files cannot affect correctness. Never use `failonerror="false"` as a blanket workaround for locked files.

## 8. Existence Checks Are Not Lock Checks

`<available>` checks whether a file exists:

~~~xml
<condition property="archive.exists">
    <available file="${dist.dir}/app.jar" type="file"/>
</condition>
<echo message="archive.exists = ${archive.exists}"/>
~~~

However:

- **File existence** does not imply no handle blocks deletion.
- **File non-existence** does not imply a Unix process closed its old descriptor.
- Whether an open file blocks deletion depends on OS APIs, sharing modes, and the filesystem.

Therefore, do not use `<available>` as an exclusive-lock detector or safety check before `<delete>`. If a brief lock occurs because a process is shutting down, bounded retries may be considered **only after confirming the root cause**; blind infinite waiting merely masks permission errors, wrong paths, or hung processes.

## 9. Cross-Platform Paths: `basedir`, `/`, and Spaces

Prefer `location` properties and project-relative paths:

~~~xml
<project name="portable-paths" default="prepare" basedir=".">
    <property name="src.dir" location="src/main/java"/>
    <property name="classes.dir" location="build/classes"/>

    <target name="prepare">
        <mkdir dir="${classes.dir}"/>
        <echo message="Source = ${src.dir}"/>
        <echo message="Classes = ${classes.dir}"/>
    </target>
</project>
~~~

In Ant task path attributes, writing `src/main/java` with `/` is generally portable across Windows, Linux, and macOS. Ant/Java translates paths for the host OS. However, **external tools invoked via `<exec>` may expect their own path syntax**, so verify each tool's requirements.

### Passing Paths with Spaces

PowerShell:

~~~powershell
ant -f "C:\work\Build Tool Ant\build.xml" clean
~~~

Linux/macOS:

~~~bash
ant -f "/home/dev/Build Tool Ant/build.xml" clean
~~~

When paths contain spaces, the shell needs proper quoting. Inside `build.xml`, attribute values are already delimited by XML quotes; do not manually insert shell quotes into property values unless the specific task or child program requires them.

### Explicitly Setting the Working Directory for External Tools

~~~xml
<exec executable="git"
      dir="${basedir}"
      failonerror="true">
    <arg value="status"/>
    <arg value="--short"/>
</exec>
```
~~~

Wait — let me double-check line 368 of `cross-platform-007.md`! In VI lines 361-368:
```
361: ~~~xml
362: <exec executable="git"
363:       dir="${basedir}"
364:       failonerror="true">
365:     <arg value="status"/>
366:     <arg value="--short"/>
367: </exec>
368: ~~~
```
Aha! Good thing I caught that before calling `write_file`—I almost put ` ``` ` before `~~~`! Make sure it's ONLY `~~~`! Let's continue checking carefully.

Continuing `cross-platform-007.md`:
`<exec>`'s `dir` sets the working directory; `<arg>` passes each argument separately. This example assumes Git is on `PATH` and merely illustrates external command configuration. When running platform-specific tools, explicitly select the executable for each environment rather than relying on an implicit shell.

## 10. Case Sensitivity and Naming Rules

Suppose a project contains:

~~~text
resources/
└── Config.properties
~~~

while the build file references:

~~~xml
<copy file="resources/config.properties"
      tofile="${build.dir}/config.properties"/>
~~~

On a case-insensitive volume, this may work by accident. On a case-sensitive filesystem, `Config.properties` and `config.properties` are distinct names and Ant fails to locate the file.

To prevent errors:

1. Match exact filename casing in `build.xml` and source code.
2. Never create two files differing only in case if builds run on case-insensitive volumes.
3. When `File not found` occurs on only one platform, compare the actual on-disk filename with the path printed in the log.
4. Never use OS-conditional branches to paper over filename casing bugs in the repository.

In addition, Windows enforces rules against invalid characters (`<`, `>`, `:`, `"`, `|`, `?`, `*`) and reserved filenames; Linux/macOS enforce other constraints. Projects generating files from input data must choose names valid on every supported platform.

## 11. Permissions and Read-Only Attributes

A failed deletion is not always caused by another process holding the file:

- **Windows:** ACLs, directory permissions, read-only attributes, security policies, and endpoint-protection software can block operations.
- **Linux/macOS:** write and execute permissions on the **parent directory** normally govern unlinking filenames; ACLs, sticky bits, immutable flags, or read-only mounts can also block deletion.
- **Container/CI:** outputs may have been created by a different UID/account or on a volume mounted read-only.

Inspect on Linux/macOS:

~~~bash
ls -ld build
ls -l build
~~~

Inspect on Windows PowerShell:

~~~powershell
Get-Item -LiteralPath '.\build' |
    Select-Object FullName, Attributes
Get-Acl -LiteralPath '.\build' | Format-List
~~~

These commands reveal current state; they do not automatically prescribe the fix. Adjust permissions according to project ownership; never grant overly broad permissions indiscriminately just to make `clean` pass.

## 12. Symbolic Links, Junctions, and Deletion Scope

A path inside `build` can point outside to external data via a symlink or junction:

~~~text
project/
├── build/
│   ├── task.tmp
│   └── shared -> /shared-data     # illustrative link
└── build.xml
~~~

If recursive scanning or deletion follows links, it can touch directories outside the project's outputs. Therefore:

- Keep `build` and `dist` isolated from data that must be preserved.
- Consider `followsymlinks="false"` on `<fileset>` when you do not want to traverse symlinks.
- Test how each task behaves on the real filesystem; do not assume all tasks handle symlinks/junctions identically.
- Avoid configuring `build.dir` to point at shared folders, root directories, or paths modifiable externally without validation.

Windows adds junctions and reparse points; Linux/macOS use symbolic links. These constructs mean the **displayed path** does not always reflect the **underlying storage location** modified by a task.

## 13. Timestamps and Differences Between Clean and Incremental Builds

Some tasks compare file modification timestamps to decide whether outputs need rebuilding. Filesystems, system clocks, timestamp granularity, and sync tools can produce different behaviors.

For example:

- `<javac>` selects which sources to compile based on source and class timestamps.
- `<copy>` can skip destination files considered newer or up to date.
- Files on network shares or copied across machines can carry skewed timestamps.

When only one platform exhibits "changes did not trigger a rebuild," inspect actual timestamps, caches, and input/output state, then test a clean build in a controlled environment. **Do not automatically `touch` timestamps** to mask differences; doing so obscures the real cause.

## 14. Race Conditions: Two Builds Sharing One Directory

What looks like a file lock can actually be a collision between concurrent jobs:

~~~mermaid
sequenceDiagram
    participant A as Ant job A
    participant FS as build/
    participant B as Ant job B
    A->>FS: write build/classes/Main.class
    B->>FS: clean deletes build/
    A->>FS: package reads Main.class
    FS-->>A: missing file or inconsistent artifact
~~~

Even where deleting open files is permitted, two jobs sharing an output directory can cause build failures or corrupted artifacts.

Preventive measures:

1. Give every independent job its own workspace and output directory.
2. Never run `clean` concurrently with `compile` or `package` against the same output.
3. Wait for child processes to close files before entering a cleanup phase.
4. Be careful with `<exec spawn="true">`: the child process may keep running and holding files after Ant moves on.
5. In CI, verify workspace reuse and inter-job cleanup policies.

Adding random delays or endless retries will not fix a concurrency design flaw. Define explicitly who owns each output directory and when deletion is permitted.

## 15. Ant Logs and OS Tools

Increase log verbosity when a file task fails:

~~~bash
ant -f build.xml -verbose clean
~~~

For deeper internal details:

~~~bash
ant -f build.xml -debug clean
~~~

`-verbose` and `-debug` print resolved paths, task actions, and related details. Detailed logs identify **which task** and **which path**, while OS tools show **who holds the file** and **which permissions apply**.

| Goal | How to Inspect |
|---|---|
| Identify the failing task | `BUILD FAILED` line, `build.xml:line`, `[delete]` log |
| Identify the target path | Path in the error message; `<echo>` properties if needed |
| Check existence | `Test-Path` (Windows), `ls` or `stat` (Unix) |
| Find opening process | Resource Monitor / Process Explorer (Windows); `lsof` or `fuser` (Unix if available) |
| Check permissions | `Get-Acl` (Windows); `ls -ld`, ACLs, and mount flags (Unix) |
| Check concurrency | PIDs, log timestamps, concurrent CI jobs, child processes |

### Error-Troubleshooting Decision Flow

~~~mermaid
flowchart TD
    A[Ant reports file operation error] --> B[Read task and path in log]
    B --> C{Filename and location correct?}
    C -->|No| D[Fix basedir, path, or casing]
    C -->|Yes| E{Permissions or mount blocking operation?}
    E -->|Yes| F[Adjust ownership, permissions, or mount]
    E -->|No| G{Another process or parallel job using file?}
    G -->|Yes| H[Close handle or isolate workspace/reorder]
    G -->|Unclear| I[Inspect filesystem, links, antivirus, timestamps]
    D --> J[Rerun original scenario]
    F --> J
    H --> J
    I --> J
~~~

Working from evidence to hypothesis prevents arbitrary edits to `build.xml` when the true cause is an unclosed handle or insufficient permissions.

## 16. Cross-Platform Test Matrix

Portability cannot be proven by passing on a single machine. Test scenarios matching how your project uses Ant.

| Scenario | Windows | Linux | macOS | Expected Result |
|---|---|---|---|---|
| Clean build | Test | Test | Test | Complete outputs; build succeeds |
| Running `clean` twice | Test | Test | Test | Does not assume outputs exist |
| Workspace with spaces | Test | Test | Test | Paths resolve cleanly |
| Case-sensitive filenames | Test | Test | Test | No mismatched references |
| Output file held open by process | Test in sandbox | Test in sandbox | Test in sandbox | Behavior understood; fails clearly |
| Build account does not own output | Test if applicable | Test if applicable | Test if applicable | Ownership/permissions clearly set |
| Concurrent jobs | Separate outputs | Separate outputs | Separate outputs | No race conditions |

Basic test sequence:

~~~bash
ant -f build.xml clean package
ant -f build.xml clean
ant -f build.xml clean
~~~

In PowerShell, the `ant` commands follow the same structure. Evaluate both the exit code and `BUILD SUCCESSFUL`/`BUILD FAILED`, and verify artifact contents on success. When testing locked files, operate strictly on test data and identified test processes.

## 17. Practice Scenarios

### Scenario A — Cannot Delete JAR on Windows

~~~text
clean:
   [delete] Deleting directory C:\demo\dist

BUILD FAILED
C:\demo\build.xml:7: Unable to delete file C:\demo\dist\app.jar
~~~

**How to handle:** locate the file at the reported path; inspect handles from any JVM, IDE, or archive viewer using Resource Monitor or Process Explorer. If a process holds it, stop that specific process and retry. If no handle is found, check permissions, attributes, and security software. Do not hastily switch `failonerror` to `false`.

### Scenario B — Linux Deletes Log Cleanly, Yet Disk Usage Stays High

~~~text
ant clean: BUILD SUCCESSFUL
Filesystem: disk usage nearly unchanged
~~~

**How to handle:** suspect the file was unlinked while a process kept its file descriptor open. On Linux, `lsof +L1` helps identify this. Stop or rotate/reconfigure the logging process properly; running `clean` again will not fix it.

### Scenario C — Resource Missing Only on Linux

~~~text
Actual file: resources/Config.yaml
Buildfile:   resources/config.yaml
~~~

**How to handle:** check casing. On a case-sensitive filesystem, these are two different filenames; update the XML reference to match the real filename and verify the repository.

### Scenario D — Two Pipelines Sharing `build/`

~~~text
Job A: compile -> writes build/classes
Job B: clean   -> deletes build/classes
Job A: package -> missing .class files
~~~

**How to handle:** isolate workspaces or output directories, or coordinate jobs so they never clean or overwrite each other. Simple retries will not eliminate the race condition.

### Scenario E — Container Output Fails Permission Check on Host Clean

~~~text
BUILD FAILED
/workspace/build.xml:12: Unable to delete directory /workspace/build
~~~

**How to handle:** inspect the UID/GID or account that created `build/`, directory permissions, and mount options. Align ownership/permissions with the account running Ant; do not grant blanket world-writable permissions.

## 18. Bug Report Template for Reproducibility

Record structured details:

~~~text
OS / filesystem: Windows + NTFS, or actual environment
Ant / JDK: versions in use
Command: ant -f build.xml clean package
Buildfile: C:\work\demo\build.xml
Target: clean
Task: delete
Failure location: C:\work\demo\build.xml:7
Failing file: C:\work\demo\dist\app.jar
Original message: verbatim quote from log
File still exists after error: yes/no
Associated process/handle: PID and application if identified
Permissions/ownership: check results if available
Concurrent jobs sharing output: yes/no/unknown
Reproduction steps: build -> run app.jar -> ant clean
Result after fix: closed process -> clean succeeded -> valid artifact
~~~

Recording the **target file, task, permissions, process state, and filesystem traits** speeds up root-cause analysis. Portable path syntax and standard Ant tasks are only part of the answer: reliable cross-platform builds also require managing output ownership, open-file lifetimes, naming consistency, links, and task ordering.
