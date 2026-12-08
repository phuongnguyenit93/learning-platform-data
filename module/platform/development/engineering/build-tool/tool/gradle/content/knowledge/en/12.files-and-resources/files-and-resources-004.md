# Copying with Copy, Synchronizing with Sync, and Deleting with Delete in Gradle

## 1. Understanding the Three File and Resource Operations

In a Java project or other Gradle-based applications, building involves more than compiling code. We also need to gather documentation, copy resources, create a staging directory for a release, refresh distribution bundles, and clean up outputs we no longer want to keep. Gradle provides three built-in tasks commonly used for this work: `Copy`, `Sync`, and `Delete`.

- **`Copy`** copies matching files from sources to a destination. Its job is not to delete all older files that only exist in the destination directory.
- **`Sync`** copies according to rules similar to `Copy`, and then makes the destination directory reflect the synchronized set of files: extra files in the destination can be deleted.
- **`Delete`** deletes specified files/directories. It is not a copy task; it does not use a `from`–`into` pair.

Imagine the source has `a.txt` and `b.txt`, while the destination initially has `a.txt` and `old.txt`:

```text
Source: [a.txt, b.txt]                 Destination before: [a.txt, old.txt]

Copy -> [a.txt, b.txt, old.txt]        (keeps extra file)
Sync -> [a.txt, b.txt]                 (removes extra file)
Delete(destination) -> [folder gone]   (deletes target)
```

This illustrative model assumes both source files are selected by filters, the tasks succeed, and no special rules intervene. Because of what `Sync` and `Delete` do, **the destination path is the single most important safety decision**. Restrict them to regenerable output directories, such as a dedicated subtree under `build/`.

## 2. Comparison Table to Choose the Right Task

| Criterion | `Copy` | `Sync` | `Delete` |
| --- | --- | --- | --- |
| Responsibility | Copy/update files | Synchronize destination directory contents | Delete target paths |
| Input declaration | `from(...)` | `from(...)` | Does not use `from` like copy tasks |
| Target declaration | `into(...)` | `into(...)` | `delete(...)` |
| Uses `include`/`exclude` | Yes, via `CopySpec` | Yes, via `CopySpec` | Does not use the same `CopySpec` mechanism |
| Files only in destination | Typically preserved | Can be removed | Deleted if inside target |
| Source file matching destination filename | Can overwrite destination version | Can overwrite destination version | Not applicable |
| Primary risk | Overwriting files, keeping stale files | Deleting data outside the synced set | Accidentally deleting an entire directory tree |
| Use case | Gathering docs/assets into staging | Preparing a consistent release mirror | Cleaning up a generated directory |

**Do not confuse:** "`Copy` does not delete extra files" does not mean "it does not overwrite files with the same name". A source file whose path matches an existing destination file can still update that destination file's contents.

`Sync` is **not** a two-way sync tool like a cloud document sync service: it treats the **declared sources** as the desired state of the destination. Files edited directly in the destination are never sent back to the source.

## 3. `CopySpec`: The Common Model Behind `Copy` and `Sync`

`Copy` and `Sync` tasks accept copying rules through **`CopySpec`**. You will commonly encounter:

| API | Effect |
| --- | --- |
| `from(source)` | Sets the source as a file, directory, file collection, or Gradle-supported source |
| `into(destination)` | Sets the destination directory location |
| `include('**/*.txt')` | Selects files whose paths match the pattern |
| `exclude('**/draft-*')` | Excludes files matching the pattern from the selected set |
| `rename { name -> ... }` | Renames the **copy** when placing it at the destination |
| `eachFile { details -> ... }` | Customizes how each file is processed |
| `duplicatesStrategy` | Chooses how to handle multiple sources mapping to the same destination path |
| `filter` / `expand` | Optionally transforms text content while copying |

Patterns typically follow Ant-style syntax, not general regex. `**/*.txt` selects `.txt` files across multiple directory levels. When the source is a **directory**, copying conventionally places **the contents inside** that directory into the destination, preserving relative paths unless renaming/relocation rules are configured.

Example:

```groovy
tasks.register('copyText', Copy) {
    from('src/handouts') {
        include '**/*.txt'
        exclude '**/draft-*'
    }
    into(layout.buildDirectory.dir('text'))
}
```

With `src/handouts/hello.txt` and `src/handouts/notes/steps.txt`, those two files are copied to `build/text/hello.txt` and `build/text/notes/steps.txt`, respectively. If `draft-work.txt` also exists, it is excluded by `exclude` despite its `.txt` extension.

Rules can be nested. One task can have multiple `from` blocks, each with its own `include`, `exclude`, or child `into`. Task-level `into` sets the root destination; `into` inside a `from` block only adjusts that block's subset of files.

## 4. Complete, Safe, and Runnable Hands-On Lab

This example uses **Gradle Groovy DSL** and writes outputs only under `build/lab/`. No separate JDK is required to compile Java code, since these three file-handling tasks are core Gradle features. A JVM and a compatible Gradle version are still required to run Gradle or the Wrapper.

### 4.1. Input File Tree

```text
file-task-lab/
├── settings.gradle
├── build.gradle
└── src/
    └── handouts/
        ├── welcome.txt
        ├── draft-work.txt
        └── notes/
            └── steps.txt
```

**`settings.gradle`:**

```groovy
rootProject.name = 'file-task-lab'
```

**`src/handouts/welcome.txt`:**

```text
Welcome to Gradle file tasks.
```

**`src/handouts/notes/steps.txt`:**

```text
1. Copy
2. Sync
3. Delete
```

**`src/handouts/draft-work.txt`:**

```text
This draft should not be distributed.
```

**`build.gradle` — complete file:**

```groovy
import org.gradle.api.file.DuplicatesStrategy

plugins {
    id 'base'
}

def handouts = layout.projectDirectory.dir('src/handouts')
def copiedDir = layout.buildDirectory.dir('lab/copied')
def syncedDir = layout.buildDirectory.dir('lab/synced')

// Copy task: does not clean up leftover files already in the destination directory.
tasks.register('copyHandouts', Copy) {
    group = 'learning'
    description = 'Copy eligible handouts'

    from(handouts) {
        include '**/*.txt'
        exclude '**/draft-*'
    }

    into(copiedDir)
    duplicatesStrategy = DuplicatesStrategy.FAIL
}

// Sync task: synchronizes a dedicated destination, allowed to remove extra files.
tasks.register('syncHandouts', Sync) {
    group = 'learning'
    description = 'Synchronize handout mirror'

    from(handouts) {
        include '**/*.txt'
        exclude '**/draft-*'
    }

    into(syncedDir)
    duplicatesStrategy = DuplicatesStrategy.FAIL
}

// Delete task: deletes one specific output branch, not sources.
tasks.register('deleteCopiedDir', Delete) {
    group = 'learning'
    description = 'Delete build/lab/copied'

    delete(copiedDir)
}

// Aggregate task: requires Copy and Sync, does not require Delete.
tasks.register('prepareHandouts') {
    group = 'learning'

    dependsOn(
        tasks.named('copyHandouts'),
        tasks.named('syncHandouts')
    )

    doLast {
        println '[DONE] Handouts prepared'
    }
}
```

These choices are intentional:

1. `src/handouts` is developer-managed input. No task writes to or deletes it.
2. `copiedDir` and `syncedDir` are separate. Two tasks do not compete for ownership of the same output directory.
3. `deleteCopiedDir` deletes only `build/lab/copied`. It is not a dependency of `prepareHandouts`.
4. `DuplicatesStrategy.FAIL` fails the build if two source files map to the same destination path during copying.
5. The `base` plugin provides `clean` to wipe overall build outputs, while we also have a targeted `Delete` task to compare scopes.

### 4.2. Running with the Gradle Wrapper

If the project already has a Gradle Wrapper, use it. If you created a fresh directory with only the files above, you need a pre-installed compatible Gradle version to generate the Wrapper once:

```bash
gradle wrapper
```

After generating `gradlew`, `gradlew.bat`, and `gradle/wrapper`, on Linux/macOS:

```bash
./gradlew --console=plain prepareHandouts
```

On Windows PowerShell:

```powershell
.\gradlew.bat --console=plain prepareHandouts
```

If successful, the line printed by the **aggregate task itself** is:

```text
[DONE] Handouts prepared
```

Additional Gradle log lines such as task names, `UP-TO-DATE`, or timing vary across runs. Because `copyHandouts` and `syncHandouts` are two independent dependencies, do not assume one always appears before the other in logs.

Expected output file tree:

```text
build/
└── lab/
    ├── copied/
    │   ├── welcome.txt
    │   └── notes/
    │       └── steps.txt
    └── synced/
        ├── welcome.txt
        └── notes/
            └── steps.txt
```

`draft-work.txt` is omitted due to the exclude rule. `welcome.txt` and `steps.txt` keep their original contents.

### 4.3. Testing How `Copy` and `Sync` Treat Stale Files

Add an `old.txt` file to **each destination**, without adding it to the source. On Linux/macOS:

```bash
mkdir -p build/lab/copied build/lab/synced
printf 'old\n' > build/lab/copied/old.txt
printf 'old\n' > build/lab/synced/old.txt
./gradlew --console=plain copyHandouts syncHandouts
```

On Windows PowerShell, write two separate directory creation commands to avoid line-ending syntax issues:

```powershell
New-Item -ItemType Directory -Force build/lab/copied | Out-Null
New-Item -ItemType Directory -Force build/lab/synced | Out-Null
Set-Content build/lab/copied/old.txt -Value old
Set-Content build/lab/synced/old.txt -Value old
.\gradlew.bat --console=plain copyHandouts syncHandouts
```

After the tasks actually execute successfully:

| Path | Expected | Explanation |
| --- | --- | --- |
| `build/lab/copied/old.txt` | Present | `Copy` does not remove extra files |
| `build/lab/synced/old.txt` | Removed | `Sync` removes files not in the source set |
| `build/lab/copied/welcome.txt` | Present | Eligible source |
| `build/lab/synced/notes/steps.txt` | Present | Eligible source with relative path preserved |
| `src/handouts/welcome.txt` | Unchanged | No task writes into sources |

You can verify on Linux/macOS:

```bash
test -f build/lab/copied/old.txt && echo "Copy kept old.txt"
test ! -e build/lab/synced/old.txt && echo "Sync removed old.txt"
```

If right, the two lines printed by `echo` are:

```text
Copy kept old.txt
Sync removed old.txt
```

On Windows PowerShell:

```powershell
Test-Path build/lab/copied/old.txt
Test-Path build/lab/synced/old.txt
```

The expected results are `True` and `False`, respectively. If you customized the script, inspect the actual source and destination paths before comparing.

**This is the most important practical difference:** when the requirement is "the destination must contain exactly the selected set of files", choose `Sync` and give it a dedicated destination directory. If you only want to add/update certain files without deleting others, `Copy` is the right choice.

### 4.4. Testing the `Delete` Task

Run separately:

```bash
./gradlew --console=plain deleteCopiedDir
```

The task deletes the `build/lab/copied` branch if it exists. It **does not** delete `build/lab/synced` and **does not** delete `src/handouts`. Running `./gradlew prepareHandouts` afterward regenerates the copied branch from sources.

A `Delete` command is safe here only because in this example **the exact target is fixed under `build/lab/copied`**. Never infer that `Delete` is safe for any arbitrary file just because a Gradle command ran cleanly.

## 5. `Copy`: Sources, Destinations, Relative Paths, and Duplicate Filenames

### 5.1. Source Directory Name Is Not Included in the Destination by Default

Example:

```groovy
tasks.register('copyAssets', Copy) {
    from('src/assets')
    into(layout.buildDirectory.dir('assets'))
}
```

If the source contains `src/assets/icon.svg` and `src/assets/theme/dark.css`, the destination typically contains `build/assets/icon.svg` and `build/assets/theme/dark.css` — not `build/assets/src/assets/icon.svg`. Gradle preserves **paths relative to the source root** unless extra path-transformation rules are added.

When `from` receives a single file directly, that filename is used at the destination. When `from` receives multiple sources, they are combined via copy specs and destination names can collide.

### 5.2. Two Sources Mapping to the Same Destination Path

Suppose:

```text
src/source-a/config.txt
src/source-b/config.txt
                |
                v
build/combined/config.txt   (conflict)
```

If you declare both sources without putting them into separate subdirectories, both will try to occupy `config.txt` at the destination. Available strategies:

| `DuplicatesStrategy` | Meaning |
| --- | --- |
| `FAIL` | Fails the build when source files collide at a destination path |
| `EXCLUDE` | Skips subsequent duplicate entries |
| `INCLUDE` | Allows processing entries with the same path; outcome depends on destination type/order |
| `WARN` | Allows processing while logging a duplicate warning |
| `INHERIT` | Inherits the rule from the parent copy spec when available |

On a real filesystem directory, **two different files cannot occupy the exact same path** simultaneously. Therefore, choose `FAIL` to catch bugs early, or separate sources into stably named subdirectories. `duplicatesStrategy` resolves conflicts **among items being copied**, not stale-file deletion from prior builds.

### 5.3. Multiple Sources and Nested Destination Structure

```groovy
tasks.register('assembleDocs', Copy) {
    from('docs/manual') {
        include '**/*.md'
    }

    from('docs/legal') {
        include 'LICENSE.txt'
        into('legal')
    }

    into(layout.buildDirectory.dir('assembled-docs'))
}
```

Markdown files from `docs/manual` are placed directly under `build/assembled-docs`; `LICENSE.txt` from `docs/legal` is placed under `build/assembled-docs/legal`. The `into('legal')` rule applies only within the `docs/legal` copy spec branch.

Do not rely on the declaration order of two `from` blocks as a strong contract for handling name collisions. If two sources have overlapping paths, fix the layout or specify an explicit strategy.

## 6. `Sync`: Data Deletion Risk and Usage Conditions

Minimal `Sync` configuration:

```groovy
tasks.register('syncPackage', Sync) {
    from('src/distribution') {
        include '**/*.txt'
    }
    into(layout.buildDirectory.dir('distribution-text'))
}
```

If the destination contains `welcome.txt` and `custom.js`, while the filtered source set contains only `welcome.txt`, `Sync` can delete `custom.js` at the destination. That file is not managed by the task's sources, even if someone copied it there manually.

**A `Sync` destination must be an output area owned exclusively by that task**, or else have carefully designed and tested preserve rules. Never point `Sync` at a shared directory containing:

- sources in `src/main/resources`;
- source documentation tracked by Git;
- user-uploaded or manually edited files;
- data outside the project scope;
- outputs written independently by another task.

If the `Sync` source shrinks (source files deleted or `include`/`exclude` changed), the mirror shrinks accordingly. Do not rely on assuming "if the source has no files, Sync definitely won't delete anything": true behavior must be verified against the task contract and observed runs, not guesswork.

**`Sync` is not bidirectional.** It does not push files appearing at the destination back to the source, does not resolve conflicts, and does not replace backups for user data.

### 6.1. Why Should `Copy` and `Sync` Not Share the Same Destination?

Suppose a `Copy` task places `preview.txt` into `build/site`, while a `Sync` task places other documentation files into the same `build/site`. Because `preview.txt` is not part of `Sync`'s source set, the next `Sync` run can delete it. The outcome depends on task execution order, making it especially unpredictable when tasks are independent.

Solution: give each task its own output directory and create an intentional assembly task; or move all needed sources into **one single `Sync` task** so it manages the complete desired file set.

## 7. `Delete`: Deleting Exact Targets, Not Acting During Configuration

The `Delete` task takes target paths via `delete(...)`:

```groovy
tasks.register('removeScratch', Delete) {
    delete(layout.buildDirectory.dir('scratch'))
}
```

When running `./gradlew removeScratch`, Gradle deletes the declared `build/scratch` path (along with child files if it is a directory). If the path does not exist, cleanup still finishes normally without creating source data.

Multiple explicit output branches can be deleted:

```groovy
tasks.register('removeTemporaryOutputs', Delete) {
    delete(
        layout.buildDirectory.dir('scratch'),
        layout.buildDirectory.dir('temporary-reports')
    )
}
```

**Dangerous example — do not execute:**

```groovy
tasks.register('unsafeDelete', Delete) {
    delete(projectDir)
}
```

`projectDir` is the project directory containing sources and build scripts; deleting all of it can destroy unrecoverable files. The snippet above only illustrates a design error—never add such a task to a real project.

Do not perform deletion at the top level of `build.gradle`:

```groovy
// Discouraged: runs immediately when the build script is evaluated.
delete(layout.buildDirectory.dir('scratch'))
```

Top-level calls can execute even when you only run `help`. A `Delete` task puts the work into the task execution phase, running only when selected or required by task dependencies.

### 7.1. Targeted `Delete` vs. `clean`

With the `base` or Java plugin, `clean` typically deletes **the entire project-managed build output directory**. By contrast, `removeScratch` deletes only `build/scratch`. When you want to clear a temporary branch without wiping reports and other artifacts, a narrowly scoped `Delete` task is easier to control.

Never store the only copy of important data inside `build`, because both `clean` and valid cleanup tasks can delete its contents.

### 7.2. Do Not Target the Same Destination with `Delete` and `Copy` Without Ordering

If a command invokes both `deleteCopiedDir` and `copyHandouts`, do not rely on the order of task names on the command line to determine the final result. Two independent tasks touching the same path is an error-prone design. When you need "delete then re-copy", use an explicit dependency chain or choose `Sync` on a dedicated destination if the true contract is maintaining a mirror.

Attaching a `finalizedBy` task that deletes outputs also requires care: if a newly generated report is deleted immediately after the main task, users have no file left to inspect.

## 8. Advanced `CopySpec` Techniques

### 8.1. Renaming Copies with `rename`

```groovy
tasks.register('renameHandout', Copy) {
    from('src/handouts') {
        include '**/*.txt'
        exclude '**/draft-*'
        rename { String name ->
            name == 'steps.txt' ? 'guide.txt' : name
        }
    }

    into(layout.buildDirectory.dir('lab/renamed'))
}
```

The source file `src/handouts/notes/steps.txt` is copied as `build/lab/renamed/notes/guide.txt`. The `notes` folder is kept; the original filename under `src` is not changed.

This also uses an **independent third destination directory**, without overlapping `copied` and `synced` from the main example.

### 8.2. Per-File Customization with `eachFile`

```groovy
tasks.register('copyWithDetails', Copy) {
    from('src/handouts') {
        include '**/*.txt'
        exclude '**/draft-*'
        eachFile { details ->
            if (details.name == 'welcome.txt') {
                details.name = 'introduction.txt'
            }
        }
    }

    into(layout.buildDirectory.dir('lab/details'))
}
```

`eachFile` is suitable when decisions depend on each entry, such as renaming or changing its relative path. For simple renaming, `rename` is easier to read. Always specify a clear strategy when combining `rename`, `eachFile`, and `duplicatesStrategy`, since they can all affect the same destination path.

### 8.3. Transforming Resource Contents

`CopySpec` can also filter/substitute text contents using `filter` or `expand`. This differs from a byte-for-byte copy: transformed outputs may no longer match the source bytes.

Safe practice requires distinguishing text files from binary files, specifying encoding when needed, and never embedding real tokens/passwords into packaged files. If a template file is generated from configuration values, ensure those influencing values are known and properly tracked as task inputs by Gradle.

## 9. `Copy` and `Sync` in the Java Resource Pipeline

The Java plugin already includes tasks for copying resources:

```text
src/main/resources ----> processResources ----> build/resources/main
src/test/resources ----> processTestResources -> build/resources/test
```

Thus, in a standard Java project, there is no need to write your own `Copy` task to reimplement all standard behavior of `processResources`. To add another resource source, configure the existing resource-processing task.

In **a separate Java project**, for example with `shared-resources/labels.txt`:

```groovy
plugins {
    id 'java'
}

tasks.named('processResources', Copy) {
    from('shared-resources') {
        include '**/*.txt'
    }
}
```

This block adds text files from `shared-resources` into `main`'s resource output; by convention it does not remove `src/main/resources`. When running `classes`, the corresponding resource will typically be at `build/resources/main/labels.txt`.

Java 17 can read that file from the classpath:

**`src/main/java/demo/ResourceDemo.java`:**

```java
package demo;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

public final class ResourceDemo {
    private ResourceDemo() {
    }

    public static void main(String[] args) throws IOException {
        try (InputStream in =
                ResourceDemo.class.getResourceAsStream("/labels.txt")) {
            if (in == null) {
                throw new IllegalStateException("Missing labels.txt");
            }
            System.out.println(
                    new String(in.readAllBytes(), StandardCharsets.UTF_8)
                            .strip()
            );
        }
    }
}
```

**`shared-resources/labels.txt`:**

```text
Gradle resources ready
```

With the Java plugin configured, a matching JDK 17 ready, and using the Gradle Wrapper:

```bash
./gradlew classes
java -cp "build/classes/java/main:build/resources/main" demo.ResourceDemo
```

On Windows PowerShell, the classpath separator is a semicolon:

```powershell
.\gradlew.bat classes
java -cp "build\classes\java\main;build\resources\main" demo.ResourceDemo
```

Stdout produced by the Java program:

```text
Gradle resources ready
```

Note the distinction: `processResources` places files into **the main source set's output**, while Java code loads them from the classpath. Do not rely on `Path.of("src/main/resources/...")` when running a packaged application; resources may live inside a JAR.

Never use a `Sync` task to synchronize back into `src/main/resources`. That is a **source** directory, not a task output directory where extra files may be deleted. If you need generated resources, produce them under `build/generated` and connect the generator task's output to `processResources` using proper input/output relationships.

## 10. Task Graph, Providers, and File Tracking

Declaring a task does not run it. When configuring:

```groovy
tasks.register('packageHandouts') {
    dependsOn(tasks.named('copyHandouts'))
    doLast {
        println '[PACKAGE] Copy completed'
    }
}
```

the `packageHandouts` task tells Gradle to execute `copyHandouts` first. `dependsOn` expresses **task ordering/work dependency**, but does not by itself describe all files consumed. If `packageHandouts` actually reads an output file, it should also declare the corresponding input and wire to the producer's output so Gradle tracks changes.

`copiedDir` and `syncedDir` in the main example come from `layout.buildDirectory.dir(...)`, which returns a Provider for a directory under the build output. Using `ProjectLayout` is better than arbitrary string path concatenation because the build directory can be configured to a non-default location.

Letting two tasks write to the same file or directory without a clear ownership boundary creates **overlapping outputs**. This hampers Gradle's up-to-date/cache evaluation and can produce nondeterministic results. That is why the lab tasks use two independent outputs, while the rename task uses its own `lab/renamed` branch.

Diagnostic commands:

```bash
./gradlew --console=plain tasks --all
./gradlew --console=plain prepareHandouts --dry-run
./gradlew --console=plain --info copyHandouts
./gradlew --console=plain --info syncHandouts
```

`--dry-run` only prints the task execution plan **without copying or deleting anything**. `--info` helps trace why a task ran or was skipped. A task reporting `UP-TO-DATE` can be a valid optimization when inputs/outputs are unchanged; do not force every task to re-run just to see log lines.

Do not assume from `--build-cache` that every `Copy`/`Sync` will report `FROM-CACHE`: only cacheable tasks with a matching cache hit under applicable policies restore outputs from cache. Build cache and up-to-date checks are separate mechanisms.

## 11. Safety Checklist Before Using `Sync` and `Delete` in Real Projects

1. **Verify sources vs. outputs.** Sources such as `src`, documentation, and Git-tracked files must never be treated as disposable output areas.
2. **Inspect destination paths.** Check `into(...)` or `delete(...)`; verify the destination sits under a dedicated output branch and is not the project root, home directory, or source folder.
3. **Never place unrecoverable data in a `Sync` destination.** Every file in the destination must be owned by the sync operation.
4. **Verify patterns.** `include`, `exclude`, and `rename` determine which files are selected and therefore which files risk being deleted at the destination.
5. **Check tasks writing to the same destination.** Never allow independent `Copy`, `Sync`, and `Delete` tasks to touch the same directory in the same task graph without clearly designed ownership and ordering.
6. **Test on dummy data.** The `build/lab` area in the hands-on lab is an appropriate place to verify behavior with `old.txt`.
7. **Do not treat `--dry-run` as data verification.** Dry-run only shows the plan; execute in a safe area and inspect actual outputs.
8. **Use backups if the target is not regenerable.** Deletion is a real filesystem mutation that Gradle cannot undo.
9. **Never delete during the configuration phase.** Cleanup actions must be registered and executed as tasks, not run when the build script is evaluated.
10. **Watch out for symlinks and parameterized paths.** Do not assume a path looking like it's under `build` is always safe when symlinks or reconfigured paths are involved; check the actual environment and permissions.

## 12. Common Errors and Remedies

| Symptom | Common cause | Fix |
| --- | --- | --- |
| `Copy` produces no destination files | Wrong source root or filter selects nothing | Check `from`, `include`, `exclude`, and source files |
| `.png` files missing from output | Only included `**/*.txt` | Add the needed pattern |
| Old files remain after `Copy` | `Copy` does not clean extra files | Use `Sync` with a dedicated mirror directory if needed |
| Manually created file at destination vanishes after `Sync` | Not in the synchronized source set | Do not store user data inside a `Sync` destination |
| Source files modified unexpectedly | Another task writes into sources or destination overlaps sources | Separate inputs/outputs, inspect the entire task graph |
| `Delete` does nothing | Target path does not exist or task was not selected | Verify task name, path, and execution state |
| `Delete` deletes too broadly | Target is a parent/root folder or path was miscomputed | Narrow to a specific output path, verify before running |
| Duplicate path causes failure | Multiple sources map to the same destination name | Set `FAIL`, then rename or use nested `into` |
| Running `--dry-run` creates no new files | Dry-run mode does not execute task actions | Remove `--dry-run`, run in a safe test area |
| `Copy` and `Sync` on the same destination give flaky results | Overlapping outputs, missing task ordering | Separate destinations and define task ownership |
| Task reports `UP-TO-DATE` on second run | Inputs/outputs are still valid | This is usually the right optimization, not an error |
| Java resource works in IDE but missing from JAR | Loaded via source path instead of classpath, or missing `processResources` config | Check `build/resources/main` and JAR contents |
| `clean` deletes files you needed to keep | Stored unique files inside `build` | Move source files to a permanently managed location |
| Sources wiped out by `Sync` | `into` pointed to a source folder by mistake | Never `Sync` into `src`; restrict destinations to build outputs |

## 13. Practice Exercises

**Exercise A — Observing stale files.** After running `prepareHandouts`, create `old.txt` in both the copied and synced directories as in section 4. Predict the outcome, then re-run both tasks. Why should you never put manually authored files inside a `Sync` destination?

**Exercise B — Changing filters.** Add `src/handouts/notes/draft-private.txt`. Run `prepareHandouts`. Does this file appear in the outputs? Explain how `include '**/*.txt'` and `exclude '**/draft-*'` interact.

**Exercise C — Trying rename.** Add the `renameHandout` task from section 8 and run it. Locate `build/lab/renamed/notes/guide.txt`. Where is the source file `steps.txt` now, and why?

**Exercise D — Distinguishing `Delete` and `clean`.** Run `deleteCopiedDir` and verify the synced area remains. Then run `clean` and observe which output branches remain. Explain why `clean` has a broader scope in this example with the `base` plugin.

**Exercise E — Multi-source conflict.** Create two sources containing `config.txt` and a `Copy` task combining both into `build/lab/combined`. Use `DuplicatesStrategy.FAIL` to observe the error, then fix it with nested `into('source-a')`/`into('source-b')`.

**Exercise F — Task graph.** Run `prepareHandouts --dry-run`. Why are both `copyHandouts` and `syncHandouts` selected while `deleteCopiedDir` is not? Can you reliably predict the execution order between `Copy` and `Sync` from the script alone?

**Exercise G — Java resources.** In a separate Java project, create `shared-resources/labels.txt`, configure `processResources`, and run `classes`. Verify the file in `build/resources/main`, then run the Java 17 class from section 9 and check stdout.

### Self-Check Questions

1. Why is `Copy` insufficient when the requirement is "the destination must match the source file set exactly"?
2. How does `Sync` treat files that exist only at the destination? What makes it riskier than `Copy`?
3. Which API does `Delete` use to specify targets? Does it require declaring sources?
4. Does `from('src/handouts')` automatically include the `src/handouts` folder name in the output path?
5. How do `include` and `exclude` filters interact?
6. Does `DuplicatesStrategy.FAIL` detect collisions across sources or delete stale files at the destination?
7. How does placing `into('legal')` inside a nested `from` differ from `into` at the task level?
8. Does `rename` rename the original file or the copy?
9. Why should multiple independent `Copy`/`Sync` tasks not share one output directory?
10. What does `--dry-run` show and what can it not verify?
11. With the Java plugin, which task processes `main` resources?
12. Why should resources be read from the classpath once an application is packaged?
13. When should you use a targeted `Delete` versus `clean`?
14. Does deleting build outputs mean files in Git or source directories are also deleted? When can a misconfiguration cause that?

**Remember:** `Copy` **adds/updates selected files while keeping extra files**, `Sync` **refreshes a dedicated destination directory and can delete extra files**, and `Delete` **deletes the exact target paths**. Always keep sources separate from outputs, assign each destination a single clear owner, declare filters and dependencies transparently, and verify on real files before running deletion operations in an important project.