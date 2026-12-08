# Handling File Locks, Daemons, Long Paths, and Permissions in Gradle

## 1. Lesson in the IDE and Diagnostics Group

A Java project may compile smoothly on one machine yet fail when opened in IntelliJ IDEA, run from another terminal, or built on Windows CI:

- `Timeout waiting to lock ...` or `Cannot lock execution history cache`.
- `Unable to delete directory .../build` when running `clean`.
- `AccessDeniedException` / `The process cannot access the file because it is being used by another process`.
- `Gradle daemon disappeared unexpectedly` or inability to connect to the daemon.
- `The filename or extension is too long` / `File name too long`.
- `Permission denied` when running `./gradlew` on Linux/macOS.
- Errors appearing during IDE sync that do not occur during terminal builds.
- Multiple CI jobs/containers contending over the same cache or output directory.

These issues are often lumped together as "Gradle locked a file", though there are actually **four distinct root-cause categories**:

1. **File locking:** Gradle cache locks or an OS process holding an open file handle.
2. **Daemon/process:** multiple Gradle invocations, IDE sync, JDK mismatch, daemon crash, worker/test JVMs.
3. **Paths:** Windows `MAX_PATH`, deeply nested source/generated paths, overly long filenames/segments, tool-specific path limits.
4. **Permissions:** NTFS ACLs, POSIX UID/GID/mode/ACL, read-only mounts, storage quotas, antivirus/cloud sync.

**Core principle:** Do not delete all of `~/.gradle`, delete active `*.lock` files, kill every Java process, or run Gradle as Administrator/root just because of a filesystem error. First **identify the exact path, operation, PID, and root cause**.

### 1.1. Objectives

After this lesson, you will be able to:
- Read stacktraces accurately to distinguish lock timeouts, permission denied, daemon failures, and long paths.
- Understand Gradle client/daemon/worker processes and why IDE + terminal can maintain separate processes.
- Use `./gradlew --status`/`--stop`, `jps -lv`, daemon logs, `--info`, and `--stacktrace`.
- Know that `--stop` affects only daemons of the **same Gradle version** invoked, and does not alter OS file permissions.
- Understand project `.gradle`, Gradle User Home, Wrapper distributions, dependency caches, and generated outputs.
- Locate open file handles on Windows via Process Explorer/Handle and on POSIX via `lsof`/`fuser` where available.
- Explain the difference between Windows path-length policy and app `longPathAware` manifests.
- Analyze NTFS ACLs, Unix permission bits, Docker UID/GID, and cloud/network filesystems.
- Practice **Gradle Groovy DSL + Java 17** with an output-writing task and a harmless Java file write/lock probe.
- Design collision-free CI caches/workspaces and a preventive checklist.

## 2. Symptoms and Rapid Classification

| Typical Message | Category | Priority Check |
| --- | --- | --- |
| `Timeout waiting to lock ...` | Cache coordination lock | Lock owner PID, Gradle daemons, IDE sync |
| `Could not acquire lock on ...` | Gradle lock contention | Other builds/processes, `GRADLE_USER_HOME` |
| `Could not delete ...` / `Unable to delete directory` | Open handle or permissions | File owner, Windows handles, ACL |
| `AccessDeniedException` | OS deny or sharing violation | ACL/owner, open file, read-only policy |
| `The process cannot access the file ... another process` | Windows sharing violation | Process Explorer/Handle to find PID |
| `./gradlew: Permission denied` | Execute bit / mount | `ls -l gradlew`, `noexec` mount |
| `File name too long` / `ENAMETOOLONG` | Path or segment too long | Full absolute path, nested folder depth |
| `CreateProcess error=206` | Windows process args/command line/path too long | `JavaExec`/native launcher/classpath |
| `InvalidPathException` | Invalid path syntax/encoding | Path construction, reserved names |
| `No space left on device` | Disk/quota/inodes | Storage usage, container volume |
| `Read-only file system` | Read-only mount | Mount options / runner filesystem |
| `Gradle daemon disappeared unexpectedly` | Daemon crash/kill/OOM | Daemon log, OS memory/JVM diagnostics |
| `Could not connect to Gradle daemon` | Daemon socket/process/loopback | Logs, JVM, local network/AV |
| `No matching toolchains found` | JDK/toolchain selection | `javaToolchains`, `JAVA_HOME`, IDE JVM |

**Always read the root cause**, not just the final summary line. For example, `clean` failing because a test JVM still holds a JAR has nothing to do with Gradle dependency locks. Similarly, an HTTP timeout downloading a Maven artifact is a network timeout, not a Gradle file-lock timeout.

## 3. Distinguishing Gradle Directory Types

A project may contain:

~~~text
my-project/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
├── .gradle/                     # project-specific state
│   ├── <gradle-version>/
│   └── configuration-cache/
└── build/                       # generated task outputs
    ├── classes/
    ├── reports/
    └── libs/
~~~

Default Gradle User Home:

~~~text
Linux/macOS: ~/.gradle
Windows:     C:\Users\<USERNAME>\.gradle

$GRADLE_USER_HOME/
├── gradle.properties
├── init.d/
├── caches/
│   ├── modules-2/
│   ├── <gradle-version>/
│   └── ...
├── daemon/
│   └── <gradle-version>/
│       └── daemon-<pid>.out.log
├── wrapper/dists/
└── jdks/
~~~

**Meaning:**
- `build/`: outputs produced by tasks; Gradle `clean` normally targets the build directory.
- Project `.gradle/`: task execution history, input/output snapshots, configuration cache.
- `GRADLE_USER_HOME`: dependency/plugin caches, daemon data, Wrapper distributions, init scripts, and possibly credentials.
- IDE caches: separate directories managed by IntelliJ IDEA/Eclipse/VS Code, not Gradle User Home.

Do not confuse `GRADLE_HOME` (if used, typically the Gradle installation directory) with `GRADLE_USER_HOME` (user-specific state). Changing `GRADLE_USER_HOME` can force Gradle to re-download distributions/dependencies or miss prior global settings.

### 3.1. Identify the Exact Path

When a stacktrace says `.../.gradle/8.x/executionHistory/executionHistory.lock`, that is a project-local history lock. If it says `~/.gradle/caches/modules-2`, that is the shared dependency cache. If it says `build/libs/app.jar`, suspect an output file handle. Each path requires a different investigation.

### 3.2. Do Not Modify Active Caches Manually

Gradle manages locking and cleanup for its caches. Deleting an active `.lock` file breaks coordination; deleting `~/.gradle` can wipe credentials, init scripts, Wrapper distributions, and gigabytes of dependencies. Only touch specific state after confirming all relevant processes have stopped and backing up necessary data.

## 4. File Locks: Gradle Coordination vs. OS Open Handles

### 4.1. Gradle File-Based Cache Locks

Gradle uses file-based locks to coordinate metadata stores, such as the dependency cache. Per Gradle docs, multiple Gradle processes can share a dependency cache **when the processes can communicate to coordinate**. That is usually not true for builds running inside isolated containers even when mounting the same directory.

An example **style** of log:

~~~text
Timeout waiting to lock file hash cache ...
Owner PID: 12345
It is currently in use by another Gradle instance.
~~~

Do not assume that PID or exact wording appears identically across all Gradle versions. Inspect the real log: lock name, PID, current owner operation, waiting process, and cache path.

### 4.2. OS-Level Handles/Locks on Windows

Windows file APIs enforce sharing semantics. A process holding an open handle to a file or JAR can block another process from renaming or deleting it. Running `clean`, you may see:

~~~text
Unable to delete directory '.../build'
Could not delete file '.../build/libs/app.jar'
~~~

The culprit may be the IDE, a test JVM, a still-running application, a file viewer/Explorer preview, antivirus, indexer, OneDrive sync, or another build.

Stopping the Gradle daemon **does not guarantee** all of those processes close their handles. If the file stays locked, locate the exact owner.

### 4.3. Linux/macOS: Open Files Can Usually Still Be Unlinked

On most POSIX filesystems, an open file can still be unlinked while the process retains the open file descriptor/inode. Therefore `Permission denied` on Linux calls for checking ownership/mode/ACL, parent directory permissions, filesystem mount options, immutable flags, or MAC policies—not automatically assuming "a process has the file open".

A file named `something.lock` sitting on disk also does not prove an OS lock is active. Lock ownership is process/kernel state depending on the locking API.

### 4.4. File Locks Are Not Every Case of "Gradle Hanging"

A `BUSY` daemon could be compiling, resolving dependencies, running tests, waiting on the network, running a worker process, or deadlocked in plugin code. Only treat a file lock as the primary cause when logs or stacktraces report a lock failure.

## 5. Daemon: Lifecycle and Version-Accurate Investigation

The Gradle daemon is a background JVM hosting the Gradle execution engine. IDEs typically call Gradle through the Tooling API and thus start Gradle daemons even when no terminal build is running.

### 5.1. Standard Commands

Linux/macOS:

~~~bash
./gradlew --version
./gradlew --status
./gradlew help --stacktrace --info
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat --version
.\gradlew.bat --status
.\gradlew.bat help --stacktrace --info
~~~

- `--version` confirms the reported Gradle distribution and JVM runtime.
- `--status` lists daemons of the **same Gradle version** as the Wrapper invocation, showing PID and `IDLE`/`BUSY`.
- `help --stacktrace --info` gathers extra context on trusted projects; note that this still executes build configuration and plugin code, not a sandbox.

### 5.2. What Does `./gradlew --stop` Do?

~~~bash
./gradlew --stop
~~~

It requests Gradle daemons started by the **same Gradle version** to shut down. It does **not** automatically:
- Stop daemons of other Gradle versions.
- Kill every `java`/`java.exe`.
- Terminate test JVMs, Kotlin daemons, `JavaExec` apps, or the IDE.
- Close antivirus or Explorer handles.
- Fix NTFS ACLs or Unix ownership.
- Fix overly long path errors.
- Repair corrupted metadata caches.

**Run only when no active build needs to stay running.** If the IDE is syncing or another job is building under the same user, wait for or cancel that specific task first to avoid disrupting it.

### 5.3. `--status` Shows No Processes?

Gradle lists only daemons of the invoked version. Use JDK process tools to see across versions:

~~~bash
jps -lv
jcmd -l
~~~

When JDK tools are available, you can spot `GradleDaemon` alongside other Java processes. Do not assume every Java process is Gradle.

Windows PowerShell read-only:

~~~powershell
Get-CimInstance Win32_Process |
    Where-Object { $_.Name -in @('java.exe', 'javaw.exe') } |
    Select-Object ProcessId, Name, CommandLine
~~~

**Never run** `taskkill /F /IM java.exe` or `killall java`, as it can kill servers, IDEs, tests, and unrelated applications.

### 5.4. Daemon Logs

Gradle writes logs to:

~~~text
$GRADLE_USER_HOME/daemon/<gradle-version>/daemon-<pid>.out.log
~~~

Example:

~~~text
~/.gradle/daemon/8.14.3/daemon-12345.out.log
~~~

Match the **PID + Gradle version** reported in the error. For daemon crashes or connection failures, inspect the tail of the log, JVM crash reports, OS memory/OOM events, and localhost/loopback settings. Gradle client-daemon communication uses local sockets; certain firewall/NAT setups can interfere. Do not attribute every daemon crash to a file lock.

### 5.5. Why Does the IDE Spawn Multiple Daemons?

The IDE's Gradle JVM may differ from the terminal's `JAVA_HOME`. Daemon compatibility also depends on Gradle version, JVM/JVM args, and daemon criteria. For instance, an IDE running Gradle on JDK 21 while the terminal uses JDK 17 will spawn distinct daemons.

`java { toolchain { languageVersion = JavaLanguageVersion.of(17) } }` chooses the Java compiler/test JVM for the project, **not necessarily the JVM running the Gradle daemon**. Inspect IDE Gradle JVM, Gradle daemon JVM, and Java toolchain separately.

### 5.6. `--no-daemon` Is a Diagnostic Test, Not a Cure

~~~bash
./gradlew help --no-daemon --stacktrace
~~~

Helps compare issues related to daemon reuse. However, Gradle may still start a **single-use daemon** if required JVM arguments differ from the client. It also does not avoid locks from external processes or alter OS permissions.

## 6. Lowest-Risk Diagnostic Procedure

### Step 1 — Preserve the Root Cause

Record the command, task, Gradle version, OS, Java runtime, full exception class/path, PID if printed, what the IDE was doing, recent changes (JDK, Git branch, Gradle version, workspace path), and whether CI jobs are running concurrently.

### Step 2 — Check Active Tasks

Wait for or cancel the right IDE sync, terminal build, or CI job. Do not stop a daemon executing an important build for another task under the same user.

### Step 3 — Observe Daemons and Processes

~~~bash
./gradlew --status
jps -lv
~~~

If an owner PID appears in the log, match that PID to its command line. If `--status` omits it, the PID may belong to a different Gradle version or may have already exited.

### Step 4 — Gather Stacktraces and Logs

~~~bash
./gradlew help --stacktrace --info
~~~

Run on trusted projects. `help` failing right away points to bootstrap, configuration, or project state; `clean` failing points to output handles; `test` failing points to test workers or test outputs.

### Step 5 — Stop the Daemon Gracefully When No Builds Are Active

~~~bash
./gradlew --stop
~~~

If a handle persists, find the owner with OS tools; never kill all JVMs.

### Step 6 — Check Permissions, Paths, and Filesystem

- Does the file or directory exist?
- Is the failing path a project output/cache or a global cache?
- Is the path too long or containing invalid characters?
- Is the filesystem read-only, quota exhausted, or UID/GID mismatched?
- On Windows, is antivirus, IDE, Explorer, or cloud sync holding an open handle?
- Does NFS/SMB/container volume have different semantics from local disk?

### Step 7 — Test With Reduced Concurrency

~~~bash
./gradlew help --no-parallel --max-workers=1 --info
~~~

This is strictly an **experiment** to see if there is an internal task concurrency issue. It does not fix cache locks between two independent Gradle processes or CI containers sharing a writable home.

### Step 8 — Isolate Gradle User Home When Cache Conflict Is Suspected

Test with a clean home **without secrets** on a trusted project. This may re-download the Gradle distribution and dependencies.

Linux/macOS:

~~~bash
GUH="$(mktemp -d)"
GRADLE_USER_HOME="$GUH" ./gradlew help --stacktrace
printf 'Diagnostic home: %s\n' "$GUH"
~~~

Do not delete the test directory while processes are still using it. Switching homes also omits user-specific `gradle.properties`/init scripts, so if behavior changes, evaluate configuration differences too rather than assuming the old cache was corrupt.

PowerShell:

~~~powershell
$old = $env:GRADLE_USER_HOME
$env:GRADLE_USER_HOME = Join-Path $env:TEMP ('gradle-diag-' + [guid]::NewGuid().ToString('N'))
try {
    .\gradlew.bat help --stacktrace
    Write-Host "Diagnostic home: $env:GRADLE_USER_HOME"
} finally {
    $env:GRADLE_USER_HOME = $old
}
~~~

Keep the diagnostic home for inspection if needed. Clean up only after confirming no processes hold it and the path is inside the created temporary directory.

### Step 9 — Repair Only the Affected Piece of State

Only when evidence shows corruption or a persistent lock after shutdown:
- Back up/rename only the project-local `.gradle` or specific approved cache subtype after processes stop.
- Do not delete the entire global Gradle User Home, credentials, and init scripts.
- Do not delete live `*.lock` files.
- Recognize that clearing local task history makes the next build re-run more tasks.
- For the dependency cache, Gradle includes built-in cleanup; manual removal is a last resort requiring re-downloads from verified sources.

## 7. Diagnosing Open Handles on Windows

On Windows, file sharing modes can block deletion or renaming even when ACLs grant Modify permissions.

### 7.1. Appropriate Tools

- **Microsoft Sysinternals Process Explorer**: search handles/DLLs by path.
- **Microsoft Sysinternals Handle**: query open handles from the command line.
- **Resource Monitor**: view associated handles.
- PowerShell `Get-CimInstance Win32_Process`: inspect process PID and command line.
- Task Manager: confirm process activity.

If official `handle.exe` is installed:

~~~powershell
handle.exe "build\libs"
~~~

This is a read-only lookup; the tool may require elevation to inspect all handles. Correlate results by PID and path rather than assuming an approximate match is the lock owner.

**Never force-close handles** using a tool just to get `clean` through. Closing handles forcibly can corrupt process state or crash apps. Shut down the application or IDE debug session gracefully.

### 7.2. Processes That Commonly Hold Outputs

| Process | Scenario | Resolution |
| --- | --- | --- |
| IntelliJ/Gradle Tooling API | IDE syncing or building | Wait for or cancel that specific sync |
| Test JVM or `JavaExec` | App/test holds JAR/report/log open | Stop that Run/Debug session |
| Explorer preview/file viewer | PDF/HTML/log still open | Close viewer |
| Antivirus/endpoint security | Scanning newly written/deleted files | Gather evidence for IT; do not disable broadly |
| OneDrive/cloud sync | Workspace inside a synced folder | Use an unsynced local workspace |
| Another Gradle terminal | Two builds targeting same outputs | Wait for the other build to finish |
| Language server | Code indexing / Java extension | Restart only that subsystem if needed |

### 7.3. ACLs and File Attributes

Read-only inspection:

~~~powershell
Test-Path -LiteralPath '.\build'
Get-Item -LiteralPath '.\build' | Format-List FullName,Attributes
Get-Acl -LiteralPath '.\build' | Format-List
icacls ".\build"
~~~

If `build` does not yet exist, `Get-Item`/`Get-Acl` will fail—use the exact path from the stacktrace. NTFS ACLs involve inheritance, explicit denies, and group memberships; a user may have read permission without delete/rename permission.

**Never do by default:**
- `icacls /grant Everyone:(F)`.
- Running IDE/Gradle as Administrator.
- Disabling Windows Defender or endpoint protection.
- Resetting ACLs across the entire user profile.

Apply least-privilege fixes only on paths you own and per policy.

## 8. Linux/macOS: Ownership, Mode, Mounts, Open Files

### 8.1. Checking User and Permissions

~~~bash
id
pwd
ls -ld .
ls -ld build
ls -l gradlew
~~~

If `build` does not exist, `ls -ld build` reports missing; check the actual failing path. On POSIX:
- Reading a file requires read permission.
- Writing a file requires write permission.
- Traversing a directory requires execute/search permission on each parent directory.
- Creating/deleting entries in a directory generally requires write + execute on the parent directory (subject to ACLs, sticky bit, and flags).

Linux provides `namei -l /path/to/file` to inspect each path component, and `getfacl` if installed. macOS provides `ls -le`/`stat` for ACLs and attributes.

### 8.2. `gradlew: Permission denied`

Check:

~~~bash
ls -l gradlew
~~~

If the file is editable and lacks the executable bit:

~~~bash
chmod u+x gradlew
./gradlew --version
~~~

In Git:

~~~bash
git ls-files --stage gradlew
git update-index --chmod=+x gradlew
~~~

Commit the executable mode if appropriate. However, if the workspace is mounted `noexec`, `chmod +x` alone is insufficient; adjust mount policy or move to an appropriate workspace. Do not alter mount flags on shared runners without authorization.

### 8.3. Querying Open Files

Where `lsof` is available:

~~~bash
lsof -- build/libs/app.jar
~~~

Linux provides `fuser` when installed:

~~~bash
fuser -v build/libs/app.jar
~~~

These are read-only commands to list processes holding a path open. Empty output does not prove no lock exists on another path. On Linux/macOS, unlink semantics differ from Windows, so an open file does not normally block deletion.

### 8.4. Disk/Mount/Quota

~~~bash
df -h .
df -i .
~~~

`df -i` inspects inodes on supported filesystems. If quota/inodes are exhausted or the mount is read-only, `chmod` and `--stop` cannot fix the root cause.

### 8.5. Root-Owned Build Outputs

If `sudo ./gradlew` was ever run, `build/` or `.gradle/` may be owned by root. Normal users will hit `AccessDenied`/`Permission denied`. Diagnose exact UID/GID and fix ownership **scoped to the authorized project directory**. Avoid unconditional recursive `sudo chown -R` across home or shared volumes, and never keep using `sudo` as a workaround.

## 9. Windows Long Paths: `MAX_PATH` and App Compatibility

A deep checkout can yield paths like:

~~~text
C:\Users\dev\OneDrive\Documents\Company\Training\Java\Lessons\VeryLongModule\build\classes\java\main\...
~~~

### 9.1. `MAX_PATH` Is Not an Absolute Limit for All Modern Programs

Traditional Win32 APIs enforce `MAX_PATH` at roughly **260 characters** (including null terminator). Windows 10 version 1607+ supports long paths for many Unicode APIs when:
1. Machine policy/registry **`LongPathsEnabled`** is enabled.
2. The application has a **`longPathAware`** manifest and actually supports long paths.

Therefore, merely enabling long paths in the registry **does not** guarantee every plugin, IDE, Java/native library, ZIP tool, or process launcher handles them. Tools also enforce their own component/filename length limits and command-line length limits.

Microsoft Learn is the authoritative reference for these conditions; never push registry edits outside your organization's IT policy.

### 9.2. Diagnosing Long Paths

1. Copy the **full path** from the root-cause log, not just the filename.
2. Inspect total absolute length and individual segments.
3. Check whether the workspace sits inside OneDrive, Sync, UNC, or a network share.
4. Identify whether the error originates in Java NIO, Gradle, the JDK compiler, a ZIP unpacker, or an external process.
5. Test checking out the project at a short, trusted root such as `C:\src\app`.
6. If Gradle User Home is overly long, use a short dedicated home for the user/job.
7. If it still fails, check each app's support and OS long-path policy.
8. Do not blindly prepend `\\?\` to arbitrary path strings.

### 9.3. Measuring Checkout Root Path Length in PowerShell

~~~powershell
$root = (Resolve-Path -LiteralPath '.').Path
$root
$root.Length
~~~

The output is the string length of the **project root** in PowerShell, excluding nested package and generated file paths. It helps reveal overly deep roots, though it does not prove tools support arbitrary long paths.

### 9.4. `CreateProcess error=206` Differs from File Path Limits

Win32 process creation errors can stem from overly long command lines/classpath arguments or executable paths. Remedies include shortening the classpath, using Java argument files where supported, changing how the plugin launches processes, or upgrading the tool—not necessarily just enabling `LongPathsEnabled`.

### 9.5. Git/ZIP/IDE Have Their Own Limits

Git for Windows offers options such as `core.longpaths`, which do not lift limits in other processes. IDEs, unzip utilities, and native compilers may still fail. For build outputs:
- Shorten the project root.
- Use a local filesystem.
- Avoid unnecessary nested generated directory names.
- Keep files under Gradle `layout.buildDirectory` instead of hardcoding long absolute paths.
- Do not force learners to rename Java packages just to work around an undiagnosed path error.

### 9.6. Shorter `GRADLE_USER_HOME`

A home like `C:\gradle-cache\developer1` reduces nesting for downloaded modules and toolchain paths, provided:
- Permissions are properly scoped.
- It is not shared writable across untrusted users/containers.
- You account for changed global settings, init scripts, and cached distributions.
- You do not delete the old home while builds are running.

## 10. How IDE and Terminal Environments Differ

### 10.1. IntelliJ IDEA

Check:
- Is the Gradle distribution the Wrapper or an installed Gradle?
- Which JDK is configured as Gradle JVM?
- What do terminal `JAVA_HOME` and `./gradlew --version` report?
- Are background Gradle sync, indexing, or Run/Debug processes active?
- Does the IDE hold open an output JAR, report, or file?
- Are multiple projects sharing Gradle User Home?

When suspecting the IDE holds a file:
1. Wait for or cancel **that specific** Gradle sync.
2. Stop the Run/Debug application cleanly.
3. Check Process Explorer/`lsof` if the OS still reports a lock.
4. Run the task in a standalone terminal to compare.
5. Invalidate IDE caches only with evidence of index corruption—never to fix OS ACLs or Gradle dependency locks.

### 10.2. Eclipse Buildship and VS Code Java Extensions

These tools rely on the Gradle Tooling API and Java language servers and may use different JVMs than the terminal. Diagnose using output views, IDE Gradle JDK, process IDs, and logs. Restart **the specific extension or language server** instead of killing every Java process.

### 10.3. IDE Clean Project Differs from Gradle `clean`

IDE caches/indexes are separate from project `.gradle` and Gradle User Home. `./gradlew clean` removes build outputs without resetting all IDE indexes. IDE Invalidate Caches does not fix external processes holding files or ACLs. Target the right tool for the layer.

### 10.4. Diagnosing Multiple JDKs/Daemons

Terminal JDK 17 and IDE Gradle JVM 21 can spawn distinct daemons. Using a JDK 17 Java toolchain for the compiler does not force the Gradle daemon JVM to run JDK 17. Separate:
- Java launching the Wrapper.
- Gradle daemon JVM.
- Java compiler toolchain.
- Test/`JavaExec` launcher.
- IDE Gradle JVM.

## 11. CI and Gradle Caches: Preventing Locks Across Jobs

### 11.1. Two Builds in the Same Project Directory

Never allow two independent Gradle processes to write concurrently to `build/` and project `.gradle` in a shared workspace without isolation. Task outputs collide, task history locks contend, and one job's cleanup wipes another job's outputs.

Each CI job should have its own workspace. Within one build, Gradle manages its own task graph, parallel scheduling, and dependencies safely.

### 11.2. Shared Writable Dependency Cache Across Containers

Gradle dependency cache locking coordinates when Gradle processes can communicate. Isolated containers usually cannot. **Do not** mount the same writable `~/.gradle/caches` into multiple containers assuming Gradle handles all locks.

Solutions:
- Private writable `GRADLE_USER_HOME` per job.
- Ordered CI cache restore/save with proper permissions.
- Remote build cache with trust and access policies where needed.
- Portable read-only seeded dependency cache per Gradle documentation; omit `*.lock`/`gc.properties` from the seed.
- Separate untrusted PR caches from trusted release caches.

### 11.3. Do Not Turn Shared Caches Into Secret Stores

Gradle User Home can hold `gradle.properties`, init scripts, daemon logs, and configuration cache encryption keys. Never upload the entire home as a build artifact or share it across users of differing trust levels. Do not treat a cache hit as proof an artifact passed security verification.

### 11.4. OS-Specific CI Practices

**Windows runners:**
- Short workspace root.
- Local unsynced directory.
- Do not disable antivirus broadly.
- Wait for tasks/`JavaExec`/test JVMs to exit before cleanup.
- Dedicated Gradle User Home per job.
- IT-reviewed long-path policy.

**Linux/macOS runners:**
- Run as a non-root user.
- Proper UID/GID on bind-mounted workspaces.
- Executable `gradlew` script.
- Writable filesystem with sufficient quota/inodes.
- Do not share writable init scripts or global caches across untrusted jobs.

## 12. Hands-On Lab: Java 17 Testing Write Permissions and Isolated File Locks

This lab never touches Gradle's `*.lock` files. It uses:
- A Gradle task `writeReport` declaring `@OutputFile`.
- Java `AccessProbe` with a `write` mode to create, write, read, and delete a temp file.
- A `lock` mode using `FileChannel.tryLock()` **on a lab-created file**, without locking Gradle's cache.
- Standalone `javac`/`java` commands to verify output.
- Gradle Groovy DSL + JDK 17.

### 12.1. Structure

~~~text
gradle-diagnostics-lab/
├── settings.gradle
├── build.gradle
├── src/main/java/dev/example/diagnostics/AccessProbe.java
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
~~~

Requires a compatible, trusted Wrapper and JDK 17. Run commands at the project root. Uses no external Gradle plugins or libraries.

### 12.2. `settings.gradle`

~~~groovy
rootProject.name = 'gradle-diagnostics-lab'
~~~

### 12.3. `build.gradle` — Complete File

~~~groovy
import java.nio.charset.StandardCharsets
import java.nio.file.Files
import java.nio.file.Path

import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.TaskAction
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17
}

application {
    mainClass = 'dev.example.diagnostics.AccessProbe'
}

abstract class WriteReportTask extends DefaultTask {

    @OutputFile
    abstract RegularFileProperty getReportFile()

    @TaskAction
    void writeReport() {
        Path path = getReportFile().get().asFile.toPath()
        Files.createDirectories(path.getParent())
        Files.writeString(
            path,
            "Gradle report OK\n",
            StandardCharsets.UTF_8
        )
        logger.lifecycle('REPORT_WRITE=PASS')
    }
}

tasks.register('writeReport', WriteReportTask) {
    group = 'verification'
    description = 'Create a Gradle-owned diagnostic report'
    reportFile.set(
        layout.buildDirectory.file('diagnostics/report.txt')
    )
}
~~~

**Explanation:**
1. `application` is a core Gradle plugin, requiring no third-party plugin downloads.
2. `java.toolchain` and `options.release=17` enforce Java 17 JDK/API targeting.
3. `WriteReportTask` extends `DefaultTask` with a managed `RegularFileProperty` output.
4. `@OutputFile` informs Gradle the file is owned by the task.
5. `@TaskAction` writes only during execution, never during configuration.
6. The file sits under the project build directory; nothing writes to global caches.
7. On a writable filesystem, `TaskAction` creates parent directories and writes UTF-8.
8. When outputs and task implementation are unchanged, subsequent runs can be `UP-TO-DATE` and skip printing `REPORT_WRITE=PASS`.
9. If `AccessDeniedException` occurs, it is a real filesystem error; do not catch/swallow it and report success.
10. Unique task and project names avoid conflicts with built-in `clean`.

### 12.4. `src/main/java/dev/example/diagnostics/AccessProbe.java`

~~~java
package dev.example.diagnostics;

import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class AccessProbe {

    private AccessProbe() {
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Usage: AccessProbe write|lock <lab-directory>"
            );
        }

        Path directory = Path.of(args[1])
            .toAbsolutePath()
            .normalize();

        if ("write".equals(args[0])) {
            probeWrite(directory);
        } else if ("lock".equals(args[0])) {
            probeLock(directory);
        } else {
            throw new IllegalArgumentException(
                "Unknown mode: " + args[0]
            );
        }
    }

    private static void probeWrite(Path directory) throws IOException {
        Files.createDirectories(directory);
        Path temporary = Files.createTempFile(
            directory,
            "write-probe-",
            ".tmp"
        );

        try {
            Files.writeString(
                temporary,
                "write-ok\n",
                StandardCharsets.UTF_8
            );

            String actual = Files.readString(
                temporary,
                StandardCharsets.UTF_8
            );
            if (!"write-ok\n".equals(actual)) {
                throw new IOException("Readback mismatch");
            }
        } finally {
            Files.deleteIfExists(temporary);
        }

        System.out.println("WRITE_TEST=PASS");
    }

    private static void probeLock(Path directory) throws IOException {
        Files.createDirectories(directory);
        Path target = directory.resolve("lock-probe.dat");

        try (FileChannel channel = FileChannel.open(
                target,
                StandardOpenOption.CREATE,
                StandardOpenOption.WRITE
        )) {
            FileLock lock = null;
            try {
                lock = channel.tryLock();
                if (lock == null) {
                    System.out.println("LOCK_TEST=BUSY");
                } else {
                    System.out.println("LOCK_TEST=ACQUIRED");
                }
            } catch (OverlappingFileLockException ex) {
                System.out.println("LOCK_TEST=BUSY_SAME_JVM");
            } finally {
                if (lock != null && lock.isValid()) {
                    lock.release();
                }
            }
        }
    }
}
~~~

**This Java code is complete and imports no Gradle APIs.** It compiles and runs with `javac`/Java 17 alone.

### 12.5. Understanding the Probe Accurately

- `probeWrite` tests create, write, read, and delete **inside the given directory**. Only after cleanup succeeds does it print PASS.
- `Files.createDirectories` can fail due to ACLs, path issues, read-only filesystems, or quotas.
- `probeLock` attempts non-blocking `FileChannel.tryLock()` on the lab's **`lock-probe.dat`**.
- When no competing lock exists and the filesystem supports locking, it normally prints `LOCK_TEST=ACQUIRED`.
- If another process holds a conflicting lock, `tryLock()` may return `null` and print `LOCK_TEST=BUSY`.
- If the same JVM already holds an overlapping lock, it catches `OverlappingFileLockException`.
- Finally, the lock is released and the channel is closed.
- **The continued existence of `lock-probe.dat` does not mean the lock is still held.**
- Lock semantics on Linux are commonly advisory; on Windows, sharing modes introduce additional rules. This probe **does not** simulate full Gradle cache locking or Windows delete-sharing semantics.

Only pass test folders like `build/probe`. Never pass paths containing sensitive data or another application's caches.

### 12.6. Running the Report-Writing Task

Linux/macOS:

~~~bash
./gradlew writeReport --console=plain
cat build/diagnostics/report.txt
~~~

**Exact file contents:**

~~~text
Gradle report OK
~~~

On the first run, `TaskAction` also logs the lifecycle line:

~~~text
REPORT_WRITE=PASS
~~~

That is **one log line printed by the task itself**, not the full Gradle console output. If `writeReport` is `UP-TO-DATE` on the second run, `TaskAction` does not run, so that log line does not repeat.

PowerShell:

~~~powershell
.\gradlew.bat writeReport --console=plain
Get-Content '.\build\diagnostics\report.txt'
~~~

### 12.7. Running the Java Write Probe via Gradle

~~~bash
./gradlew run --quiet --args="write build/probe"
~~~

**Exact stdout when create/read/write/delete succeed:**

~~~text
WRITE_TEST=PASS
~~~

Windows:

~~~powershell
.\gradlew.bat run --quiet --args="write build/probe"
~~~

If the OS denies an operation, Java throws `IOException` and does not print PASS. This serves as evidence for **`build/probe` at runtime**, not a guarantee that global caches are writable.

### 12.8. Running the Java Lock Probe via Gradle

~~~bash
./gradlew run --quiet --args="lock build/probe"
~~~

On a local filesystem supporting locking with no competing locks:

~~~text
LOCK_TEST=ACQUIRED
~~~

If busy, it may print `LOCK_TEST=BUSY` or raise an OS exception. Do not treat a passing lock probe as proof that the project's Gradle daemon/cache locks are healthy.

### 12.9. Standalone Java 17 Compile and Run

~~~bash
javac --release 17 -encoding UTF-8 -d standalone src/main/java/dev/example/diagnostics/AccessProbe.java
java -cp standalone dev.example.diagnostics.AccessProbe write build/probe
java -cp standalone dev.example.diagnostics.AccessProbe lock build/probe
~~~

**Exact stdout with a writable filesystem and no competing lock:**

~~~text
WRITE_TEST=PASS
LOCK_TEST=ACQUIRED
~~~

These two lines come from **two sequential Java commands**, not Gradle task logs.

### 12.10. Java `Files.isWritable` Is Not an Absolute Guarantee

`Files.isWritable(path)` reflects only a point-in-time check by the filesystem provider. Permissions can change right afterward or another process can claim a handle. Probing create/write/read/delete on a temp file reflects real behavior more closely, yet still does not guarantee all subsequent commands succeed on every path.

### 12.11. What the Lab Does Not Prove

- It does not identify which process holds a **Gradle cache** lock.
- It does not prove the IDE isn't holding another JAR.
- It does not diagnose daemon socket or OOM crashes.
- It does not prove every directory is writable just because `build/probe` is writable.
- It does not test all OS or native tool long-path limits.
- It does not prove network-mounted file locks behave like local locks.

Real Gradle troubleshooting requires combining logs, PIDs, handles, ACL/path checks, and CI state.

## 13. Wrong Reflexes When Encountering Gradle Errors

### 13.1. Deleting `~/.gradle` Immediately

Wrong because it stores global properties, init scripts, caches, Wrapper distributions, JDK toolchains, and potentially credentials. Deleting it can break concurrent builds, erase settings, and force re-downloads. Check exact paths and provenance and verify no processes are active before touching specific caches.

### 13.2. Deleting `*.lock` Files

Wrong without knowing the owner. A live OS lock is not merely the presence of a filename. Gradle relies on locks to protect metadata. Never delete lock markers while processes are active.

### 13.3. Killing All `java.exe` Processes

Wrong because it can kill IDEs, Java servers, debuggers, tests, and other users' processes. Prefer `--stop` and PID inspection, shutting down only the right process gracefully.

### 13.4. Running Gradle as Administrator / Root

Elevates privileges for build scripts/plugins and leaves outputs/caches with different ownership. Fix the proper ACL or UID/GID instead of escalating privileges repeatedly.

### 13.5. `chmod -R 777` or `Everyone Full Control`

Weakens security and fails to solve Windows file-sharing locks, read-only mounts, or long paths. Grant least-privilege permissions to the exact user and path.

### 13.6. Disabling Antivirus Completely

Unacceptable. For enterprise endpoint protection, gather process/path evidence and coordinate with IT to apply narrow policy exclusions if warranted.

### 13.7. Using `--no-daemon` for Every Error

Does not resolve permissions, path limits, disk quotas, or external process locks, and may still launch a single-use daemon. Use it solely as a controlled daemon-reuse test.

### 13.8. Changing Multiple Things at Once

Upgrading Gradle, swapping JDKs, moving the project, wiping caches, and editing ACLs simultaneously makes identifying the root cause impossible. Change one thing, record the outcome, and keep a rollback path.

## 14. Quick Decision Table

| Scenario | Check | Controlled Remedy |
| --- | --- | --- |
| Timeout waiting for Gradle cache lock | Log owner PID, `--status`, IDE sync | Wait for/close proper process, check shared cache |
| `--status` omits an older daemon | Different Gradle version | `jps -lv` / OS process tools |
| `--stop` then `clean` still fails to delete JAR | External open handle | Process Explorer/`lsof`, close app cleanly |
| Windows path under OneDrive too deep | Full absolute length, offending tool | Shorter workspace root |
| `LongPathsEnabled` enabled yet still fails | Process lacks `longPathAware` | Update tool or shorten path |
| Linux `gradlew` won't execute | Executable bit / mount | `chmod u+x`/Git mode or mount policy |
| Linux build files root-owned | `id`, `ls -ld`, ACL | Scoped ownership fix, non-root Gradle |
| Windows ACL denies delete | `icacls`/`Get-Acl` | Least-privilege ACL correction |
| CI containers contend over global cache | Shared writable `GRADLE_USER_HOME` | Job-specific writable home |
| Test JVM still holds file open | IDE/debug/process list | Stop that test/app process |
| Daemon disappeared | Daemon log / OS OOM / JDK | Fix resource/JVM/network per evidence |
| Missing dependency network timeout | HTTP logs/repository | Fix proxy/network; do not delete lock files |
| Build filesystem read-only | Mount/volume permissions | Choose writable workspace/mount |
| `No space left on device` | Quota/inodes/`df` | Clean authorized targets or raise quota |
| Project `.gradle` suspected corrupt | Isolate Gradle User Home/logs | Back up/rename specific state when processes stop |
| IDE Gradle JVM differs from terminal JDK | IDE Gradle settings/`JAVA_HOME` | Align per policy; do not confuse with toolchain |

## 15. Questions and Answers

### Exercise 1 — `--status` and `--stop`

**Question:** Does `--stop` from a Gradle 8 Wrapper stop a Gradle 9 daemon?

**Answer:** No, per documented behavior; it stops daemons of the same Gradle version used to invoke it.

### Exercise 2 — IDE Sync

**Question:** IntelliJ is syncing and the terminal reports a lock timeout. Should you delete `.gradle`?

**Answer:** No. Check the PID and active build/sync first; wait for or cancel the IDE task appropriately, then retry.

### Exercise 3 — Windows Open JAR

**Question:** Process Explorer shows a Java application holding `app.jar` open, so `clean` cannot delete it. Next step?

**Answer:** Stop that application gracefully, verify the handle closed, and re-run `clean`.

### Exercise 4 — Linux Unlink

**Question:** Does a process holding a file open always block `unlink` on POSIX?

**Answer:** No; depending on OS/filesystem semantics, the directory entry can typically be unlinked while the process keeps the inode.

### Exercise 5 — Cache Folders

**Question:** Do `build/` and `~/.gradle/caches/modules-2` serve the same role?

**Answer:** No. `build/` holds project outputs, while `modules-2` is the dependency cache in Gradle User Home.

### Exercise 6 — Locks and Containers

**Question:** Is having two isolated containers write to the same Gradle dependency cache safely supported by default?

**Answer:** Do not assume so. Gradle file locking requires processes to be able to communicate; give each job a private writable Gradle User Home.

### Exercise 7 — Long Paths

**Question:** Is enabling `LongPathsEnabled` on Windows sufficient for every Gradle plugin and native tool?

**Answer:** No. Applications must support long paths and may enforce their own limits; shorten the workspace path where appropriate.

### Exercise 8 — File Permissions

**Question:** A POSIX file grants read permission, yet cannot be deleted because the parent directory lacks write permission. Is that a contradiction?

**Answer:** No. Deletion modifies the parent directory entry and requires parent permissions.

### Exercise 9 — `sudo ./gradlew`

**Question:** What is the risk of using `sudo` to bypass `Permission denied`?

**Answer:** Runs build scripts/plugins with elevated privileges and creates root-owned outputs/caches that break subsequent non-root runs.

### Exercise 10 — `GRADLE_USER_HOME`

**Question:** Switching user home to a temp directory made the error vanish—does that prove the old cache was corrupt?

**Answer:** Not necessarily. It also changes global properties, init scripts, Wrapper caches, and environment; compare the real differences.

### Exercise 11 — Daemon JVM

**Question:** Does Java toolchain 17 guarantee the daemon runs on Java 17?

**Answer:** No. The Daemon JVM has separate configuration and compatibility rules.

### Exercise 12 — `--no-daemon`

**Question:** Does this flag guarantee no background daemon JVM is spawned?

**Answer:** No. Gradle may still launch a single-use daemon.

### Exercise 13 — File Lock Probe

**Question:** Java `FileChannel.tryLock()` acquired the lock on the lab file. Does that prove Gradle cache locks are uncontested?

**Answer:** No. It tests only that specific file and OS locking protocol at that moment.

### Exercise 14 — File Existence

**Question:** After the Java program exits, `lock-probe.dat` still exists. Does that mean the lock is still active?

**Answer:** No. File existence does not equate to kernel lock ownership.

### Exercise 15 — Report Task

**Question:** Run `writeReport` twice with no changes. What can the second run show?

**Answer:** `UP-TO-DATE` when Gradle has valid execution history and output snapshots; `TaskAction` does not re-print `REPORT_WRITE=PASS`.

### Exercise 16 — Read-Only Mount

**Question:** The workspace is on a read-only volume. Can `chmod 777` fix it?

**Answer:** No. Use a writable mount or another workspace per policy.

### Exercise 17 — Java Stdout

**Question:** When `AccessProbe write build/probe` succeeds, what is stdout?

**Answer:** `WRITE_TEST=PASS` followed by a newline. When `AccessProbe lock build/probe` finds no competing lock, stdout is normally `LOCK_TEST=ACQUIRED`.

### Exercise 18 — Verification Practice

1. Create the Gradle Groovy DSL + Java 17 project per Section 12.
2. Run `./gradlew writeReport` and inspect `build/diagnostics/report.txt`.
3. Run it again and observe `UP-TO-DATE` when history is valid.
4. Run `./gradlew run --quiet --args="write build/probe"` and verify stdout.
5. Run `./gradlew run --quiet --args="lock build/probe"` with no competing lock and verify stdout.
6. Compile and run `AccessProbe` standalone with `javac`/`java`.
7. Run `./gradlew --status` and `jps -lv`, comparing PIDs.
8. Wait for jobs to finish, then run `./gradlew --stop`.
9. Compare IDE Gradle JVM with the terminal and Java toolchain.
10. Use Process Explorer/`lsof` read-only when suspecting open file handles.
11. On Windows, measure workspace absolute path length and test a short root where allowed.
12. Draft a CI checklist using private writable Gradle User Home per job.
13. Write a brief report distinguishing cache locks, access denied, file too long, daemon connection, and disk quota.
14. Document a remediation plan without deleting global caches or killing processes indiscriminately.

**Passing criteria:** Accurately distinguish the four root-cause categories, read PIDs/logs/ACLs, understand long-path caveats, and run a non-destructive Java 17 diagnostic lab.

## 16. IDE/Gradle Support Checklist

- [ ] Captured full exception, path, PID, and Gradle version, not just the last line.
- [ ] Identified accurately whether the path is `build`, project `.gradle`, or Gradle User Home.
- [ ] Checked active IDE sync, Run/Debug sessions, and terminal builds.
- [ ] Remembered `--status` lists only the matching Gradle version.
- [ ] Cross-checked `jps -lv`/OS process list when different JVM versions exist.
- [ ] Read the daemon log matching PID and version.
- [ ] Ran `--stop` only after confirming no builds need to continue.
- [ ] Never killed all Java processes.
- [ ] Never deleted active `*.lock` files.
- [ ] Never wiped all of `~/.gradle` as a first step.
- [ ] Located Windows handles via Process Explorer/Handle/Resource Monitor.
- [ ] Checked POSIX modes/ACLs and parent directory execute/write permissions.
- [ ] Checked NTFS ACLs, sharing flags, and file attributes.
- [ ] Checked read-only mounts, quotas, and disk inodes.
- [ ] Avoided running Gradle as root/Administrator as a workaround.
- [ ] Avoided `chmod 777` or `Everyone Full Control`.
- [ ] On Windows, recognized `MAX_PATH`/`longPathAware` does not fix all tools automatically.
- [ ] Preferred short local project paths over OneDrive or cloud-synced directories.
- [ ] Avoided disabling antivirus broadly.
- [ ] Assigned each CI job its own workspace and private writable Gradle User Home.
- [ ] Avoided sharing writable dependency caches across isolated containers.
- [ ] Distinguished Java toolchain vs. Gradle daemon JVM vs. IDE Gradle JVM.
- [ ] Tested `--no-parallel`/`--max-workers=1` selectively when suspecting concurrency.
- [ ] Used `--no-configuration-cache` to isolate configuration cache issues, not as a permission fix.
- [ ] Documented the solution and conditions to prevent recurrence.

## 17. Official Documentation

- [Gradle — Gradle Daemon](https://docs.gradle.org/current/userguide/gradle_daemon.html): daemon lifecycle, `--status`, `--stop`, PID/JVM, and logs.
- [Gradle — Troubleshooting Builds](https://docs.gradle.org/current/userguide/troubleshooting.html): daemon connection issues and Gradle errors.
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): `--info`, `--stacktrace`, `--no-daemon`, parallel/worker flags.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): cache locking and sharing conditions across Gradle processes.
- [Gradle — Gradle-managed Directories and Caches](https://docs.gradle.org/current/userguide/directory_layout.html): project `.gradle`, Gradle User Home, module caches, and daemon logs.
- [Gradle — Build Environment](https://docs.gradle.org/current/userguide/build_environment.html): `JAVA_HOME`, `GRADLE_USER_HOME`, JVM args.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): compiler/test toolchains vs. daemon.
- [Gradle — Securing the Build Tool](https://docs.gradle.org/current/userguide/securing_build_tool.html): Gradle User Home credentials and access permissions.
- [Microsoft Learn — Maximum Path Length Limitation](https://learn.microsoft.com/en-us/windows/win32/fileio/maximum-file-path-limitation): `MAX_PATH`, `LongPathsEnabled`, and `longPathAware`.
- [Microsoft Sysinternals — Process Explorer](https://learn.microsoft.com/en-us/sysinternals/downloads/process-explorer): identifying processes holding open files.
- [Microsoft Sysinternals — Handle](https://learn.microsoft.com/en-us/sysinternals/downloads/handle): command-line file-handle diagnosis.
- [Java 17 FileChannel API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/FileChannel.html): `tryLock`, `FileLock` semantics.
- [Java 17 Files API](https://docs.oracle.org/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): create/write/read/delete on the filesystem.