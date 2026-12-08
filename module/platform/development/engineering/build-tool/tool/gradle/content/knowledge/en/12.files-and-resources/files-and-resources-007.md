# Duplicate File Policies, Permissions, and Preserving Structure in Gradle

## Lesson Objectives

When Gradle **copies resources**, **synchronizes directories**, or **packages ZIP/TAR/JAR archives**, three concerns determine output quality:

1. **Duplicate destination files:** two sources can produce the same relative path in the output; you must decide whether to fail, keep the first, allow multiple entries, or warn.
2. **Permissions:** which read/write permissions files need, whether scripts need the execute bit, how directory permissions differ from file permissions, and whether archives preserve or normalize filesystem permissions.
3. **Directory structure:** at which level source files land in the output, whether relative paths are preserved, whether files are renamed or relocated, whether empty directories are kept, and whether files outside the managed scope might accidentally be deleted.

This is a **Gradle file/resource handling** lesson using **CopySpec** and the **Copy**, **Sync**, **Zip**, and **Tar** tasks. The main examples use **Groovy DSL** (**build.gradle**), with **Kotlin DSL** comparisons. The lesson assumes a modern Gradle version; specifically, the **filePermissions/dirPermissions** configuration API was introduced in Gradle **8.3**. Check your actual version with **./gradlew --version**, and do not apply newer APIs to an older Wrapper.

After this lesson, you will be able to read and design **DuplicatesStrategy** policies, use **from/into**, **include/exclude**, **rename**, **eachFile**, **filePermissions**, **dirPermissions**, and **includeEmptyDirs**, and verify outputs without guessing from task names.

## 1. Distinguishing Source Paths and Destination Paths

Consider a hypothetical directory tree:

~~~text
demo/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
└── src/dist/
    ├── common/
    │   ├── README.txt
    │   ├── conf/app.properties
    │   ├── docs/manual.txt
    │   └── bin/start.sh
    ├── addons/
    │   └── NOTICE.txt
    └── overrides/
        └── conf/app.properties
~~~

Assume the file contents are as follows:

| Source file | Simple content |
| --- | --- |
| **common/README.txt** | **Demo release** |
| **common/conf/app.properties** | **mode=base** |
| **common/docs/manual.txt** | **Read this manual.** |
| **common/bin/start.sh** | **#!/bin/sh** then **echo "Started"** |
| **addons/NOTICE.txt** | **Optional notice** |
| **overrides/conf/app.properties** | **mode=override** |

These files are **practice fixtures**: create them before running commands, keeping exact paths. The examples demonstrate policies—they do not auto-generate source files and require no external libraries.

### 1.1. `from(directory)` Copies Contents, Not the Directory Name Itself

~~~groovy
tasks.register('copyCommon', Copy) {
    from('src/dist/common')
    into(layout.buildDirectory.dir('copied'))
}
~~~

The resulting layout will be:

~~~text
build/copied/
├── README.txt
├── conf/app.properties
├── docs/manual.txt
└── bin/start.sh
~~~

**Not** **build/copied/common/README.txt**. When **from** receives a directory, child files are evaluated by their **relative paths inside the source directory**. The **common** segment is the root from which contents are drawn, so it is not automatically added to the destination.

To keep a **common** directory layer, use **into** on a child `CopySpec`:

~~~groovy
tasks.register('copyCommonUnderName', Copy) {
    into(layout.buildDirectory.dir('copied-by-name'))

    from('src/dist/common') {
        into('common')
    }
}
~~~

The result will contain **build/copied-by-name/common/README.txt**, **.../common/conf/app.properties**, and the other child files. This is **intentional structure preservation**, not a "preserve everything" switch.

### 1.2. How Destination Paths Are Calculated

For each file traversed by a `CopySpec`, think of it as:

~~~text
relative destination path
  = prefix from child spec's into(...)
  + relative path from from(...)
  + modifications from rename/eachFile
~~~

This is an explanatory model, not a universal formula for every API. **Two files are considered duplicates when, after all mappings, they target the same destination path within the same copy/archive operation**, regardless of whether they came from two different source folders.

**Relative paths** are distinct from machine-specific absolute paths. Do not design builds depending on directories such as **C:\Users\...** or **/home/someone/...** unless genuinely required; prefer **layout.projectDirectory**, **layout.buildDirectory**, and Providers from file-producing tasks.

## 2. `CopySpec`: Shared Foundation for `Copy`, `Sync`, and Archives

**CopySpec** describes sources, destination prefixes inside the copy, filtering, renaming, permissions, and duplicate handling. **Copy**, **Sync**, **Zip**, **Tar**, and **Jar** all share `CopySpec` concepts, while each task type has its own output behavior.

| API | Purpose | Caveats |
| --- | --- | --- |
| **from(...)** | Selects one or more sources | A directory is treated as a hierarchy; the root folder name is not copied by default |
| **into(...)** | Sets the task's destination directory or a child spec's prefix | For archives, child **into** sets a path *inside the archive* |
| **include(...)** | Keeps only paths matching the pattern | Patterns typically use Ant globs |
| **exclude(...)** | Drops unwanted paths | Excludes override includes |
| **rename(...)** | Renames files while copying | Mainly changes the **basename**; not a general tool for rewriting directory layers |
| **eachFile { ... }** | Processes each entry: inspect/modify path, drop entry, change duplicate policy | Requires understanding destination paths after transforms |
| **duplicatesStrategy** | Handles multiple sources mapping to the same destination | Does not fix filenames or prevent logical collisions automatically |
| **filePermissions { ... }** | Permissions for destination files | Separate from directory permissions |
| **dirPermissions { ... }** | Permissions for destination directories | Directories need execute/traverse permission on Unix |
| **includeEmptyDirs** | Whether to keep empty directories in the copy | Empty directories can be omitted by setting **false** |

Important characteristic: **CopySpecs can be nested**. Child specs inherit many settings from parents; you can set filters or permissions for just one group of sources rather than applying one policy to all resources.

### 2.1. Example of Filter Scoping

~~~groovy
tasks.register('copyDocsOnly', Copy) {
    into(layout.buildDirectory.dir('docs-only'))

    from('src/dist/common') {
        include('docs/**')
    }

    from('src/dist/addons') {
        into('addons')
    }
}
~~~

**include('docs/**')** applies only to the **common** source because it sits inside `from('src/dist/common')`'s child spec. The **addons** source is unaffected by that filter. If **include('docs/**')** were placed at the task root, it could filter the other sources too and unintentionally drop **addons/NOTICE.txt**.

**Filtering rule:** if no include/exclude is declared, the entire source content is normally included. When includes are present, only matching paths are included; excludes can drop paths even if they match an include. To match files deep in the tree, use glob patterns like **'**/*.txt'**, not just **'*.txt'** at the root directory level.

## 3. `DuplicatesStrategy`: Exact Definition of Each Option

When two source files map to the same **relative destination path**, Gradle uses **org.gradle.api.file.DuplicatesStrategy** to decide what to do. Values:

| Strategy | When a second entry shares the same destination | Commonly used when |
| --- | --- | --- |
| **FAIL** | Throws **DuplicateFileCopyingException** and fails the task | Tight control needed to prevent unintended data loss |
| **EXCLUDE** | Skips subsequent entries, keeps the first entry created | Intentionally preferring the first source; order should be guaranteed |
| **INCLUDE** | Allows both; on a filesystem that cannot store two files at one path, later entries may overwrite earlier ones | Cases where duplicates are genuinely acceptable |
| **WARN** | Same as INCLUDE, plus logs a warning | Investigating collisions while still allowing copying |
| **INHERIT** | Uses the parent `CopySpec`'s strategy | When a child should follow the common policy |

**The default value on a `CopySpec` is `INHERIT`.** If no concrete strategy is inherited and a duplicate file is encountered, modern Gradle fails the build. Even so, for important packaging tasks, **explicitly declare `FAIL`** rather than relying on assumptions from older Gradle versions or other plugins.

### 3.1. Demonstrating a Collision

Two sources in the fixture:

~~~text
src/dist/common/conf/app.properties
src/dist/overrides/conf/app.properties
~~~

If you use:

~~~groovy
import org.gradle.api.file.DuplicatesStrategy

tasks.register('checkDuplicates', Copy) {
    from('src/dist/common')
    from('src/dist/overrides')
    into(layout.buildDirectory.dir('checks/duplicates'))
    duplicatesStrategy = DuplicatesStrategy.FAIL
}
~~~

both files attempt to create **conf/app.properties**. When both source files exist and are selected, **checkDuplicates** fails due to the conflict; this is the **expected behavior of the check**, not a syntax error.

**Do not confuse a collision between two sources in one operation with "a file already sitting at the destination from an earlier build".** Duplicate strategy primarily resolves competing entries within a copy operation, not a protection mechanism for every pre-existing file on disk. To avoid accidentally overwriting files in output areas, use build-owned directories and clear workflows.

### 3.2. `EXCLUDE`: First Entry Wins, Only If Ordering Is Reliable

~~~groovy
tasks.register('firstWins', Copy) {
    from('src/dist/common')
    from('src/dist/overrides')
    into(layout.buildDirectory.dir('checks/first-wins'))
    duplicatesStrategy = DuplicatesStrategy.EXCLUDE
}
~~~

With the two sources listed in fixed order in this example, **conf/app.properties** from **common** is chosen first, and the one from **overrides** is skipped. Hence the expected destination content is **mode=base**.

However, **`EXCLUDE` does not express a metadata-driven priority merge policy**. If the source list is generated dynamically from a `FileTree`, plugin, or runtime classpath whose order you do not control, "whichever arrives first" may not match business expectations. When overrides matter, **separate paths**, **exclude the conflicting source intentionally**, or write a tested merge workflow instead of relying on implicit ordering.

### 3.3. `INCLUDE` and `WARN`: Watch Out When Packaging ZIP/JAR

~~~groovy
tasks.register('warnOnDuplicates', Copy) {
    from('src/dist/common')
    from('src/dist/overrides')
    into(layout.buildDirectory.dir('checks/warn'))
    duplicatesStrategy = DuplicatesStrategy.WARN
}
~~~

**WARN** behaves like **INCLUDE**, while logging a warning. Because a regular filesystem cannot hold two files at one path, a later entry can **overwrite** an earlier one. By contrast, a **ZIP/JAR** can store multiple archive entries **with the exact same name**; unzip tools or JAR loaders may handle duplicate entries inconsistently. Never use **INCLUDE/WARN** to "solve" collisions among important configuration resources.

Risk example: two dependencies contain **META-INF/services/com.example.Service**. If you combine JARs naively, **EXCLUDE** can drop a needed provider, while **INCLUDE** can create duplicate entries with inconsistent loading behavior. When you need to **merge service descriptors**, use a dedicated merging mechanism (such as a resource-merging tool) and verify the resulting content; changing duplicate policy does not perform text merging.

### 3.4. Scoping the Strategy Narrowly

You can set the strategy for the whole task:

~~~groovy
duplicatesStrategy = DuplicatesStrategy.FAIL
~~~

Or on a child spec:

~~~groovy
from('src/dist/overrides') {
    duplicatesStrategy = DuplicatesStrategy.EXCLUDE
}
~~~

The **eachFile** / **filesMatching** APIs can also set the strategy per entry. Nevertheless, the safest and clearest approach is usually **FAIL at the root**, then resolving the root cause by fixing the directory layout, filtering, or intentional renaming. Avoid stacked overrides that make it hard to tell which file survives.

## 4. Common Causes of Duplicate Files

### 4.1. Two `from` Sources Pointing to Trees with Identical Relative Paths

~~~groovy
from('src/dist/common')
from('src/dist/overrides')
~~~

Both contain **conf/app.properties**, so they collide. You can prevent this by adding a prefix to one source:

~~~groovy
from('src/dist/common')
from('src/dist/overrides') {
    into('overrides')
}
~~~

The result has two distinct paths: **conf/app.properties** and **overrides/conf/app.properties**.

### 4.2. Renaming Creates New Collisions

Suppose the same directory contains **config-draft.txt** and **config.txt**. If you use:

~~~groovy
rename { name -> name.replace('-draft', '') }
~~~

both can turn into **config.txt**. Duplicate strategy checks the **post-rename destination path**. To fix this, choose non-colliding names, exclude one of the files, or define an explicit precedence policy.

**rename** in `CopySpec` changes the **entry name**, not a mechanism guaranteed to preserve all directory relationships. To rewrite full paths, use **eachFile** or organize child specs.

### 4.3. Flattening Structure Causes Filenames to Collide

Suppose:

~~~text
src/dist/common/docs/readme.txt
src/dist/common/conf/readme.txt
~~~

If you strip directory layers and keep only basenames, both become **readme.txt** in the same destination directory.

Example **intentionally triggering a collision** to see the mechanism:

~~~groovy
tasks.register('flattenText', Copy) {
    from('src/dist/common')
    include('**/*.txt')
    into(layout.buildDirectory.dir('flattened'))
    includeEmptyDirs = false
    duplicatesStrategy = DuplicatesStrategy.FAIL

    eachFile { details ->
        details.path = details.name
    }
}
~~~

**FileCopyDetails.path** is the relative destination path, using **/** as separator across all platforms. **details.path = details.name** strips all parent directories; the code above **should only be used when flattening is intentional** and unique basenames are verified. If no two basenames match, the task places all TXT files directly into **build/flattened**. If a collision occurs, `FAIL` catches it instead of silently overwriting.

### 4.4. Selecting the Same File via `include`/`fileTree`/`zipTree`

Other causes: the same file appears in two **from(...)** calls; using **zipTree(...)** to unpack multiple archives sharing an entry; using **from(sourceSets.main.output)** while also manually copying the same resources; or duplicated sources across shared plugins/configurations.

Focus on the **resulting path tree after all `CopySpec`s**, not just source filenames before copying. When a collision error occurs, trace both source paths and the **single destination path**, then fix the mapping or input data.

## 5. Preserving Directory Structure: `from`, `into`, `include`, and Empty Directories

### 5.1. Preserving the Relative Tree by Default

~~~groovy
tasks.register('copyTree', Copy) {
    from('src/dist/common')
    into(layout.buildDirectory.dir('tree'))
}
~~~

This is the simplest way to **keep subdirectories** inside a source. **docs/manual.txt** stays at **build/tree/docs/manual.txt**. The root folder **common** does not appear automatically.

### 5.2. Keeping One Extra Named Folder Layer

~~~groovy
tasks.register('copyParentFolder', Copy) {
    from('src/dist') {
        include('common/**')
    }
    into(layout.buildDirectory.dir('tree-with-parent'))
}
~~~

The output contains **build/tree-with-parent/common/docs/manual.txt**. Because the **from** root is now **src/dist**, **common/** is part of the preserved relative path.

Another way is **from('src/dist/common') { into('common') }**, as in section 1. Pick whichever clearly communicates your source and desired destination structure.

### 5.3. Placing Resources into a Release Layout

~~~groovy
tasks.register('layoutRelease', Copy) {
    into(layout.buildDirectory.dir('layout-release'))

    from('src/dist/common') {
        include('docs/**')
        into('share')
    }

    from('src/dist/addons') {
        into('notices')
    }
}
~~~

**docs/manual.txt** becomes **build/layout-release/share/docs/manual.txt**; **NOTICE.txt** becomes **build/layout-release/notices/NOTICE.txt**.

Inside **share**, the **docs** level still exists because child **into('share')** only **prepends a prefix**; it does not strip existing subdirectories. If you want **share/manual.txt**, use **from('src/dist/common/docs') { into('share') }**.

### 5.4. Empty Directories and `includeEmptyDirs`

`CopySpec` has the **includeEmptyDirs** property (default **true**) to control whether empty directories are copied to the destination:

~~~groovy
tasks.register('copyWithoutEmptyDirs', Copy) {
    from('src/dist/common')
    into(layout.buildDirectory.dir('no-empty-dirs'))
    includeEmptyDirs = false
}
~~~

Do not assume a filtering operation always preserves a directory just because it exists in the source. If an application genuinely needs an empty directory (such as a `logs` folder on install), declare and verify that requirement. For ZIP/TAR, inspect archive entries to confirm wanted directories are included.

### 5.5. Distinguishing `FileTree` and `FileCollection`

**FileTree** is a file set carrying **relative structure**, useful when copying whole trees. **FileCollection** can be a list of files **without a clear shared root directory**; passing individual files into a `CopySpec` can preserve paths differently than intended.

To preserve the **src/main/resources/** layout, usually write:

~~~groovy
from('src/main/resources')
~~~

instead of walking files manually and calling **from(files(...))** without tree metadata. When building an archive from diverse sources, apply **into** intentionally for each source.

### 5.6. Patterns Do Not Guarantee Consistent Casing Across Filesystems

`CopySpec`'s **caseSensitive** controls how `include`/`exclude` match (default `true`), but Windows/macOS/Linux filesystems differ in **case sensitivity** and path behavior. Two files named **Readme.txt** and **README.txt** may coexist on one filesystem yet collide on another. Avoid relying solely on case differences to distinguish portable artifacts.

## 6. Permissions: `filePermissions`, `dirPermissions`, and Unix Mode Bits

**File permissions** and **directory permissions** differ:

- Files generally need **read** to read, **write** to edit, and **execute** to run as programs/scripts per OS rules.
- Directories need **execute/search** to traverse and access entries inside them, alongside appropriate read/list and write/create permissions.
- Unix permissions are grouped into **user/owner**, **group**, and **other**; they are not the full Windows ACL model.

Common modes:

| Mode | Permission string | Typical meaning |
| --- | --- | --- |
| **0644** | **rw-r--r--** | Data file: owner read/write, group/other read |
| **0600** | **rw-------** | Private file: owner read/write only; does not replace full secret protection |
| **0755** | **rwxr-xr-x** | Standard directory or executable script |
| **0750** | **rwxr-x---** | Directory for owner and group |
| **0700** | **rwx------** | Owner-only private directory |
| **0777** | **rwxrwxrwx** | Open permissions to everyone; usually unsafe, avoid using casually |

### 6.1. Configuring File and Directory Permissions per `CopySpec`

Gradle Groovy DSL example:

~~~groovy
tasks.register('copyWithModes', Copy) {
    from('src/dist/common')
    into(layout.buildDirectory.dir('with-modes'))

    filePermissions {
        unix('0644')
    }

    dirPermissions {
        unix('0755')
    }
}
~~~

- **filePermissions** sets the mode for **destination files**.
- **dirPermissions** sets the mode for **destination directories**.
- **unix('0644')** and **unix('0755')** take octal mode strings; they do not modify permissions on source files.
- Every file in the `CopySpec` scope above gets **0644** by default, including **bin/start.sh**; if a script must run directly on Unix, give scripts their own **0755** policy.
- Gradle creates needed destinations when `Copy` runs, though final permission enforcement depends on the OS and copy implementation.

If **no permissions are set explicitly** in a normal **Copy/Sync**, Gradle attempts to preserve source permissions as far as the copy implementation supports. For **archive tasks**, default permissions follow separate policies for reproducibility; see section 9.

### 6.2. Assigning Different Permissions to Data Files and Scripts

Instead of setting **0755 on every file**, separate sources using child specs:

~~~groovy
import org.gradle.api.file.DuplicatesStrategy

tasks.register('stageRelease', Copy) {
    into(layout.buildDirectory.dir('staging/release'))
    duplicatesStrategy = DuplicatesStrategy.FAIL
    includeEmptyDirs = false

    filePermissions {
        unix('0644')
    }
    dirPermissions {
        unix('0755')
    }

    // Data, docs, configs: do not grant execute.
    from('src/dist/common') {
        exclude('bin/**')
    }

    // Scripts only: grant execute.
    from('src/dist/common/bin') {
        into('bin')
        filePermissions {
            unix('0755')
        }
    }

    // Keep addons in a separate directory to prevent name collisions.
    from('src/dist/addons') {
        into('addons')
    }
}
~~~

This is the **main hands-on task**. Sources match the section 1 fixtures, there are no collisions, and the destination is under **build/**.

Expected destination tree:

~~~text
build/staging/release/
├── README.txt
├── conf/app.properties
├── docs/manual.txt
├── bin/start.sh
└── addons/NOTICE.txt
~~~

Expected permissions on filesystems supporting Unix modes:

- **README.txt**, **conf/app.properties**, **docs/manual.txt**, and **addons/NOTICE.txt**: **0644**.
- **bin/start.sh**: **0755** via its dedicated child `CopySpec`.
- Output directories follow the **0755** policy where the copy implementation applies permissions.

**Why not just `chmod 0755` every file?** Making every file executable prevents permissions from reflecting function, weakens security posture, and complicates artifact auditing.

### 6.3. Permissions on a Specific File via `eachFile`

Gradle supports:

~~~groovy
tasks.register('copyScriptWithPerFileMode', Copy) {
    from('src/dist/common')
    into(layout.buildDirectory.dir('per-file-mode'))

    eachFile {
        if (name == 'start.sh') {
            permissions {
                user.execute = true
            }
        }
    }
}
~~~

**This illustrates the API**, not the default choice for tasks that should support up-to-date checks. According to Gradle docs, **configuring explicit per-file permissions this way is incompatible with `UP-TO-DATE` checks**: tasks configured like this may have to run every time. Whenever possible, group sources into **child `CopySpec.filePermissions`**, as in **stageRelease**, to keep policies clear and avoid that side effect.

**OS note:** Windows NTFS uses ACLs and execution rules that differ from Unix. Unix modes inside ZIP/TAR and modes on a host filesystem are not the same thing. Test on the actual deployment platform if the application relies on execute bits or owner/group metadata; never claim a copy automatically preserves full POSIX owners, ACLs, symlinks, and metadata across all OSes.

## 7. Running and Verifying the `stageRelease` Task

Ensure the project has a valid Gradle Wrapper and the fixture files. On Linux/macOS:

~~~bash
./gradlew stageRelease
find build/staging/release -type f -print
~~~

On Windows PowerShell:

~~~powershell
.\gradlew.bat stageRelease
Get-ChildItem .\build\staging\release -Recurse -File |
    ForEach-Object { $_.FullName }
~~~

Do not copy "exact logs" verbatim because Gradle versions/configs vary; **compare the file tree** against section 6.2.

On Linux, you can check modes if the filesystem supports them:

~~~bash
stat -c '%a %n' build/staging/release/README.txt
stat -c '%a %n' build/staging/release/bin/start.sh
stat -c '%a %n' build/staging/release/conf
~~~

When permissions are applied as in the example, the expected mode digits are **644**, **755**, and **755**, respectively (leading zeroes need not appear in the output). On macOS BSD, **stat** uses different flags; for example:

~~~bash
stat -f '%Lp %N' build/staging/release/bin/start.sh
~~~

On Windows, **Get-Acl** inspects filesystem access control, which is **not directly equivalent** to Unix modes in a tarball. To inspect an artifact destined for Linux, check permissions inside the archive and verify after extracting on Linux.

**Verify file content:** open **build/staging/release/conf/app.properties** and verify **mode=base** (not the overrides file, since the task did not add that source at the same destination). With **FAIL**, if another source later maps to the same path, the build will catch it rather than silently overwriting.

## 8. `Copy` vs. `Sync`: Risk of Deleting Destination Files

| Task | Main behavior | Notable risk |
| --- | --- | --- |
| **Copy** | Copies selected files to destination | Can overwrite destination files; normally leaves files no longer in sources |
| **Sync** | Makes destination match the selected source set | Can **delete destination contents not copied**, including user-created files |
| **Zip/Tar** | Packages entries into an archive | Can create duplicate entries, alter modes/timestamps, or shift layout if `into` is wrong |

Example **strictly for a Gradle-managed build directory**:

~~~groovy
tasks.register('syncRelease', Sync) {
    from('src/dist/common')
    into(layout.buildDirectory.dir('synced-release'))
    duplicatesStrategy = DuplicatesStrategy.FAIL
    includeEmptyDirs = false
}
~~~

On the first run, the task copies sources into **build/synced-release**. If you later delete a source file and **syncRelease** executes, the corresponding file at the destination is removed so the destination matches the sources. **This is `Sync`'s intended feature, not a bug.**

### 8.1. Why Should You Never `Sync` into User Data Directories?

An unsafe configuration:

~~~groovy
// DO NOT USE on folders containing user data or sources to keep.
tasks.register('unsafeSync', Sync) {
    from('src/dist/common')
    into('src')   // Dangerous: can delete contents outside the selected source set
}
~~~

Do not run **unsafeSync**. It solely illustrates an unsafe target scope. **`Sync` does not know which directories are "important to the user"**; when using `Sync`, specify an isolated destination owned by the task, and never point it at the project root, `src`, home directory, or a live deployment folder.

### 8.2. `preserve` Is Only for Controlled Exceptions

You can configure **preserve { ... }** to keep matching destination files when `Sync` cleans up files absent from sources:

~~~groovy
tasks.register('syncWithPreserve', Sync) {
    from('src/dist/common')
    into(layout.buildDirectory.dir('synced-preserve'))

    preserve {
        include('keep-local.txt')
    }
}
~~~

If **build/synced-preserve/keep-local.txt** already exists, `preserve` keeps it while `Sync` cleans the destination. However, **`preserve` is not a backup mechanism**: it does not protect unlisted files and does not resolve cases where a source file has the same path as a preserved file. Use it only when you know the exact scope.

### 8.3. Empty Source Case

Recent Gradle versions have special handling for `Sync` when sources contain no files or directories: the task may be skipped, or the destination handled according to build ownership. Some Gradle versions provide **skipWhenSourceIsEmpty** (an incubating API) to control this behavior.

**Never assume "if the source is empty, `Sync` always wipes everything" or "always leaves everything intact".** Check documentation for your exact version and test inside **build/** before deploying. Regardless of skip or preserve settings, pointing at a destination free of irreplaceable data remains the core safety rule.

## 9. Inside ZIP/TAR: Internal Paths, Duplicate Entries, and Permissions

Archive tasks like **Zip**, **Tar**, and **Jar** also use `CopySpec`. The difference is that the destination is **an archive file**, so **into('release')** defines a directory **inside the archive**, not a path on the host machine.

### 9.1. Example Creating a ZIP from Staging with Explicit Policies

After defining **stageRelease** in section 6.2, add:

~~~groovy
tasks.register('zipRelease', Zip) {
    dependsOn(tasks.named('stageRelease'))

    archiveFileName = 'release.zip'
    destinationDirectory = layout.buildDirectory.dir('packages')
    duplicatesStrategy = DuplicatesStrategy.FAIL
    includeEmptyDirs = false

    filePermissions {
        unix('0644')
    }
    dirPermissions {
        unix('0755')
    }

    // Data/doc group typically gets mode 0644.
    from(layout.buildDirectory.dir('staging/release')) {
        exclude('bin/**')
        into('release')
    }

    // Script group must have execute bit inside the archive.
    from(layout.buildDirectory.dir('staging/release/bin')) {
        into('release/bin')
        filePermissions {
            unix('0755')
        }
    }
}
~~~

Key takeaways:

- **dependsOn** declares that the ZIP task needs staging ready first. In this example the dependency is declared explicitly.
- **archiveFileName** sets the name **release.zip**; **destinationDirectory** sets the folder on disk containing the ZIP.
- Both **from** blocks define **entry paths** inside the ZIP. **docs/manual.txt** becomes **release/docs/manual.txt**.
- **start.sh** is placed at **release/bin/start.sh**, without being included twice because the first branch uses **exclude('bin/**')**.
- Data files get mode **0644**, scripts get **0755**, and directories get **0755** inside the archive.
- **duplicatesStrategy = FAIL** maintains the strict prohibition against duplicate archive entry paths.

Run:

~~~bash
./gradlew zipRelease
~~~

Output file path: **build/packages/release.zip**.

You can list entries with the JDK tool:

~~~bash
jar tf build/packages/release.zip
~~~

On Windows PowerShell:

~~~powershell
jar tf .\build\packages\release.zip
~~~

In the listing, look for the paths:

~~~text
release/README.txt
release/conf/app.properties
release/docs/manual.txt
release/bin/start.sh
release/addons/NOTICE.txt
~~~

The archive may also list directory entries; display order alone should not be treated as complete proof of layout. Use **unzip -l** to inspect names and sizes, or **zipinfo -v** (if available) to check permissions inside the ZIP. **jar tf** mainly verifies entry names, not full permission metadata.

### 9.2. Why Avoid `INCLUDE` with ZIP Unless Certain?

A ZIP can hold two entries both named **release/conf/app.properties**. On duplicates, **INCLUDE** allows writing both, and **WARN** allows both while logging a warning. ZIP extraction tools may pick one entry or fail. Therefore:

- Choose **FAIL** for independent, reproducible artifacts.
- To prefer one file: exclude the other via `include`/`exclude`, adjust child **into**, or merge explicitly.
- To combine the contents of two files: use a dedicated merge task/logic rather than setting **INCLUDE**.

The same rule applies to **Jar** and **Tar** when assembling archives from multiple sources.

### 9.3. Permissions and Archive Reproducibility Starting in Gradle 9

According to current Gradle documentation, **starting in Gradle 9**, **AbstractArchiveTask**s (including ZIP/JAR/TAR) build reproducible archives by default:

- Entry order is deterministic.
- Timestamps are fixed per archive format.
- Default directory mode is **0755**.
- Default file mode is **0644**.

This **differs from regular `Copy`**, which tries to preserve source permissions when none are specified explicitly. Consequence: if a shell script has the executable bit on disk and is packaged into a Gradle 9+ ZIP/JAR/TAR with the default file mode **0644**, the script can **lose its executable bit inside the archive** unless a specific mode is configured or filesystem permissions are preserved.

Depending on needs, configure explicitly:

~~~groovy
tasks.register('zipScripts', Zip) {
    archiveFileName = 'scripts.zip'
    destinationDirectory = layout.buildDirectory.dir('packages')
    from('src/dist/common/bin')
    duplicatesStrategy = DuplicatesStrategy.FAIL

    filePermissions {
        unix('0755')
    }
    dirPermissions {
        unix('0755')
    }
}
~~~

This archive **contains only scripts** from the fixture, so file mode **0755** makes sense.

### 9.4. When You Genuinely Want to Preserve Filesystem Permissions/Timestamps

Gradle 9+ provides **useFileSystemPermissions()** on archive tasks to pull modes from the filesystem instead of fixed defaults. Use **only when release policy requires it**:

~~~groovy
tasks.register('zipWithSourcePermissions', Zip) {
    archiveFileName = 'source-permissions.zip'
    destinationDirectory = layout.buildDirectory.dir('packages')
    from('src/dist/common')
    duplicatesStrategy = DuplicatesStrategy.FAIL
    useFileSystemPermissions()
}
~~~

This can make archives differ across OSes/checkouts when source file modes vary. Enabling **preserveFileTimestamps = true** similarly reduces reproducibility if filesystem timestamps change; **reproducibleFileOrder = false** carries the same risk. Do not turn on all three just because their names sound like "preserve structure": they govern **metadata and ordering**, not the directory tree defined by `from`/`into`.

**Preserving structure** and **preserving metadata** are independent requirements. You may want to preserve directory layout while normalizing timestamps and permissions for reproducibility.

### 9.5. How Do TAR and ZIP Differ in Inspection?

The **Tar** task uses TAR format and supports appropriate **compression** options; **Zip** builds ZIP files. For TAR, **tar -tf** lists entries, while **tar -tvf** typically shows modes and archive metadata as well. For ZIP, **jar tf** or **unzip -l** lists entries, while checking modes requires tools like **zipinfo -v**.

Regardless of archive format, inspect **after packaging**, not just after staging: permissions may be right in **build/staging/** yet altered by reproducible archive defaults.

## 10. Choosing a Policy per Scenario

### Scenario A — Two Different Folders Both Contain `config/app.properties`

**Goal:** include both in the artifact so users can inspect them.

**Good approach:** apply explicit prefixes:

~~~groovy
tasks.register('copyBothConfigs', Copy) {
    into(layout.buildDirectory.dir('both-configs'))
    duplicatesStrategy = DuplicatesStrategy.FAIL

    from('src/dist/common') {
        into('defaults')
    }
    from('src/dist/overrides') {
        into('overrides')
    }
}
~~~

The output tree has **defaults/conf/app.properties** and **overrides/conf/app.properties**. Neither collides, and the business intent is clear.

### Scenario B — Strictly One `config/app.properties` Must Exist

**Goal:** one source is the source of truth.

**Good approach:** determine the authoritative source in build logic and copy only from that source. For example, take only the override:

~~~groovy
tasks.register('copySelectedConfig', Copy) {
    from('src/dist/overrides') {
        include('conf/app.properties')
    }
    into(layout.buildDirectory.dir('selected-config'))
    duplicatesStrategy = DuplicatesStrategy.FAIL
}
~~~

No need for **EXCLUDE** to enforce precedence when only one source is selected. If two contents must be merged, design a real merge task with explicit inputs/outputs and tested conflict rules.

### Scenario C — Scripts Need Execute Permission on Linux; JSON/TXT Files Do Not

**Goal:** different modes only for the script group.

**Good approach:** set **filePermissions** on a child `CopySpec` dedicated to scripts, default **0644** for data, and **dirPermissions 0755** for directories. When packaging ZIP/TAR, **check modes inside the archive**, not only in staging.

### Scenario D — Keep the `docs` Folder, Drop the `sourceRoot` Folder

**Goal:** **out/docs/guide.txt** from **src/sourceRoot/docs/guide.txt**.

**Good approach:** **from('src/sourceRoot')**, **into('out')**; the **sourceRoot** name does not appear automatically. If you want **out/sourceRoot/docs/guide.txt**, use child **into('sourceRoot')** or choose the parent directory as the `from` root.

### Scenario E — Keep Artifact Clean, Removing Files Deleted from Sources

**Goal:** output always matches managed sources.

**Good approach:** **Sync** into a **dedicated directory under build/**. Never `Sync` into a multi-writer folder or one holding user data. If exceptions are needed, use **preserve** sparingly and test empty-source behavior.

### Scenario F — Unpacking a Third-Party ZIP

You can use **zipTree('path/to/archive.zip')** inside **from(...)** of a `Copy` task:

~~~groovy
tasks.register('extractArchive', Copy) {
    from(zipTree('vendor/demo.zip'))
    into(layout.buildDirectory.dir('extracted'))
    duplicatesStrategy = DuplicatesStrategy.FAIL
}
~~~

This is an **illustrative configuration snippet** that runs only when **vendor/demo.zip** is a valid, trusted archive. Duplicates are not the only concern: when handling external archives, watch out for **abnormal entry paths**, untrusted content, unpacked data volume, and output permissions. Never assume an external archive always has safe structure.

## 11. Verification Checklist After `Copy`/`Sync`/`Zip`

| Question | How to verify |
| --- | --- |
| Were the right files copied? | List **build/staging** tree and compare against fixtures/inputs |
| Was an extra source folder layer accidentally added? | Check whether **README.txt** is at root or under **common/** |
| Did child files keep their relative paths? | Check **conf/**, **docs/**, **bin/** |
| Do two sources collide? | Set **DuplicatesStrategy.FAIL**, test on colliding fixtures |
| Did `rename` cause a collision? | Check for identical basenames after renaming |
| Are data file permissions right? | Linux: **stat -c '%a %n'**; check by file type |
| Are executable script permissions right? | Inspect **bin/start.sh** on deploy host or inside archive |
| Do directories have traverse permission? | Verify **0755** or desired mode |
| Does the archive contain duplicate entries? | List ZIP/TAR entries and check for repeated paths |
| Does the ZIP preserve execute bits? | Use archive metadata inspection tools; test unpacking on Linux |
| Did `Sync` delete anything unintentionally? | Test only in isolated outputs by seeding dummy leftover files |
| Is the build reproducible? | Compare archives built in controlled environments; avoid random timestamps/permissions |

**Never judge solely by `BUILD SUCCESSFUL`.** A task can succeed while producing the wrong layout, overwriting the wrong config, or losing execute bits. A sound policy verifies **names, paths, contents, permissions, and execution in the target environment**.

## 12. Common Errors and Fixes

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| **Entry ... is a duplicate** | Two sources map to the same path with no permissive policy | Keep `FAIL` to locate sources, fix mapping/rename/filters; do not silence errors blindly |
| **EXCLUDE** keeps the wrong file | Source order does not reflect intended business priority | Copy only the chosen source or implement a tested merge |
| ZIP contains two entries with the same name | **INCLUDE/WARN** permitted duplicates | Switch to `FAIL` and fix source data/order |
| Destination file overwritten without duplicate error | File already existed before `Copy`, not a source-entry collision | Use a build-owned output directory, review publish steps |
| Missing **common** folder layer | **from(common)** copies contents, not root name | Use child **into('common')** or shift `from` up one level |
| Extra unexpected directory layer | **from** points to a higher parent or child **into** adds prefix | Trace relative paths through every `CopySpec` |
| Empty **docs/** missing | **includeEmptyDirs=false** or filter excluded directories | Check empty-dir requirements and setting |
| Script fails to execute after packaging | Archive normalized file mode to **0644** | Set mode **0755** for scripts, inspect archive metadata |
| Every file has the execute bit | Root **filePermissions** set to **0755** | Set **0755** only for executable groups |
| Permissions differ between Linux and Windows | Filesystem/ACL/Unix modes are not equivalent | Test on target OS and inspect archive metadata |
| Task loses `UP-TO-DATE` after `eachFile.permissions` | Per-file permission overrides affect up-to-date checks | Prefer grouping with child `CopySpec` and explicit group permissions |
| `Sync` deletes important files | Destination holds data not owned by `Sync` | Switch to an isolated build folder, review `preserve`/`Copy` |
| **filePermissions** not found | Gradle Wrapper is too old | Check version; use version-supported APIs or upgrade safely |
| Paths vary across machines | Used absolute paths, CWD, or case-sensitivity assumptions | Use `ProjectLayout`/`Provider`, relative paths, and portable naming |
| CI and local produce different ZIP bytes | Different timestamps, source modes, entry order, plugin/runtime, or content | Apply reproducible policies and compare input conditions |
| Copying another task's output lacks ordering | Read path manually instead of wiring `Provider`/task output | Pass task output `Provider` to `from`, or declare explicit dependency |
| ZIP has right structure but wrong permissions | Checked only staging folder | Inspect and configure permissions directly on the `ArchiveTask` |

## 13. Practice Exercises with Answers

### Exercise 1 — Destination Path

Source is **src/dist/common/docs/manual.txt**. Task:

~~~groovy
tasks.register('practice1', Copy) {
    from('src/dist/common')
    into(layout.buildDirectory.dir('practice1'))
}
~~~

**Question:** where does the file end up?

**Answer:** **build/practice1/docs/manual.txt**. The **common** directory does not automatically become a layer in the destination because it is the source root.

### Exercise 2 — Detecting Collisions

Two sources contain **conf/app.properties**. A task uses two **from** blocks without child prefixes and **duplicatesStrategy = DuplicatesStrategy.FAIL**.

**Answer:** when both source files exist and are selected, the task fails due to colliding path **conf/app.properties**. You can fix this with child **into('overrides')** or by selecting only one source.

### Exercise 3 — `INCLUDE` vs. `EXCLUDE` in ZIP

**Question:** Should you use **INCLUDE** to combine two entries named **META-INF/services/service.Name**?

**Answer:** do not treat that as merging. `INCLUDE` puts duplicate entries in the ZIP, and how consumers read them is unpredictable. Merge contents via dedicated rules and verify the result.

### Exercise 4 — Modes for Data Files and Scripts

**Question:** When data needs `0644`, scripts need `0755`, and directories need `0755`, where should permissions be set?

**Answer:** set **filePermissions { unix('0644') }** and **dirPermissions { unix('0755') }** on the root `CopySpec`; set **filePermissions { unix('0755') }** on a dedicated child spec for scripts, or use another mechanism with tested semantics.

### Exercise 5 — Preserving the Root Folder Name

**Question:** How do you produce **build/out/common/conf/app.properties** from **src/dist/common/conf/app.properties**?

**Answer:** **from('src/dist/common') { into('common') }** with root **into(layout.buildDirectory.dir('out'))**, or **from('src/dist') { include('common/**') }**.

### Exercise 6 — Why Is `Sync` Dangerous?

**Question:** Is syncing a set of config files into a user home directory safe if **EXCLUDE** is set for duplicates?

**Answer:** no. **DuplicatesStrategy** handles collisions among source entries; **Sync** can still delete existing files in the destination that are not part of the copy set. Choose a dedicated build destination or use a different copy/deploy mechanism.

### Exercise 7 — Do Permissions Change Inside a ZIP?

**Question:** Source **start.sh** has mode `0755` on Linux. Using a default Gradle 9+ `Zip` task with no mode configuration, is `start.sh` guaranteed to keep mode `0755` inside the ZIP?

**Answer:** no. Gradle 9+ uses default file mode **0644** for reproducible archives; configure **filePermissions** for scripts or intentionally call **useFileSystemPermissions()**, then inspect the real archive.

### Exercise 8 — Paths After Renaming

Given **config-draft.txt** and **config.txt**, applying **rename { it.replace('-draft','') }** with **FAIL**.

**Answer:** both entries become **config.txt** if targeting the same destination directory, causing a collision; `FAIL` catches it.

## 14. Production Project Design Checklist

Before adding a `Copy`/`Sync`/`Zip`/`Tar` task, answer:

1. **Source of truth:** which files are allowed into the artifact? Which sources come from other tasks?
2. **Destination ownership:** is the destination directory owned exclusively by this build/task?
3. **Path mapping:** have you sketched the destination file tree and checked every **from/into/rename** layer?
4. **Duplicate policy:** is `FAIL` declared explicitly, or is there a compelling reason for another policy?
5. **Filtering:** are `include`/`exclude` placed at root or child scope? Are required files safe from exclusion?
6. **File permissions:** do data files need `0644`/`0600`, scripts `0755`, directories `0755`/`0750`, or other modes?
7. **Platform:** have permissions in the archive and on the deployment OS been tested?
8. **Empty directories:** do empty directories need to be preserved?
9. **Metadata:** do you truly need to preserve source timestamps and permissions, or should you choose reproducible outputs?
10. **Sync risk:** is there any chance of deleting unmanaged files?
11. **Verifiability:** can CI list the tree, inspect contents, verify permissions, and detect duplicate paths?
12. **Compatibility:** do the active Gradle Wrapper and plugins support these permission/reproducibility APIs?

## Official Documentation

- [Gradle — Working with Files](https://docs.gradle.org/current/userguide/working_with_files.html): `Copy`/`Sync`, tree structure, filtering, permissions, and archives.
- [Gradle API — CopySpec](https://docs.gradle.org/current/javadoc/org/gradle/api/file/CopySpec.html): `from`, `into`, `include`/`exclude`, permissions, `duplicatesStrategy`.
- [Gradle API — DuplicatesStrategy](https://docs.gradle.org/current/javadoc/org/gradle/api/file/DuplicatesStrategy.html): `FAIL`, `EXCLUDE`, `INCLUDE`, `WARN`, `INHERIT`, and exact semantics.
- [Gradle API — FileCopyDetails](https://docs.gradle.org/current/javadoc/org/gradle/api/file/FileCopyDetails.html): `path`, `name`, `relativePath`, permissions, and per-file duplicate policy.
- [Gradle API — ConfigurableFilePermissions](https://docs.gradle.org/current/javadoc/org/gradle/api/file/ConfigurableFilePermissions.html): octal and symbolic modes.
- [Gradle DSL — Copy](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.Copy.html): copy task and properties.
- [Gradle DSL — Sync](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.Sync.html): synchronization and `preserve`.
- [Gradle DSL — AbstractArchiveTask](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.bundling.AbstractArchiveTask.html): ZIP/TAR/JAR, permissions, and reproducible archives.

**Summary:** handle **duplicate files with explicit policies**, **permissions per file/directory type**, and **destination layouts via verified `from`/`into` rules**. For important artifacts, a pragmatic default is **DuplicatesStrategy.FAIL**, build-owned inputs/outputs, clear data/script permissions, and inspecting the **final archive itself** rather than relying solely on Gradle reporting success.