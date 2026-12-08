# Isolating Output Directories by Project and Build Run in Apache Ant

## 1. Why Isolate Outputs?

A build does more than read source code: it also produces `.class` files, JARs, test reports, logs, temporary files, and intermediate artifacts. If multiple projects or multiple runs write to the same directory such as `build/` or `dist/`, those files can overwrite one another or be deleted accidentally by a `clean` task.

For example, two jobs build project `alpha` using two different source versions. Both compile into `build/classes` and package into `dist/app.jar`. The later job can erase the earlier job's classes; the packaged result can include stale files; and a failed job can even wipe out the other job's logs. Similarly, `alpha` and `beta` can accidentally share `dist/app.jar` if output paths are hard-coded.

In **reproducible builds**, the first requirement is that each run reads only designated inputs and writes only into an output area it owns. A useful convention is:

```text
<output-base>/<project-id>/<run-id>/<artifact-type>
```

Under this convention:

- **`output-base`**: root directory for all generated products, located outside the source tree.
- **`project-id`**: stable identifier of the project or module, such as `alpha`, `beta`.
- **`run-id`**: identifier of a build execution, such as `ci-284-job-1` or `local-001`.
- **Artifact type**: `classes/`, `dist/`, `reports/`, `logs/`, and any other directories the build actually uses.

Two different runs can build the same project; two projects can use the same `run-id` without colliding. However, **two jobs writing concurrently to the same `(project-id, run-id)` pair will still conflict**. Therefore, `run-id` must distinguish jobs that can execute in parallel.

## 2. Planning the Directory Tree

Suppose a repository contains one shared `build.xml` and two simple Java projects:

```text
repository/
├── build.xml
├── projects/
│   ├── alpha/
│   │   └── src/main/java/demo/App.java
│   └── beta/
│       └── src/main/java/demo/App.java
└── .ant-out/                       # generated during builds
    ├── alpha/
    │   ├── ci-284-job-1/
    │   │   ├── classes/
    │   │   ├── dist/
    │   │   ├── reports/
    │   │   └── logs/
    │   └── ci-285-job-1/
    │       ├── classes/
    │       ├── dist/
    │       ├── reports/
    │       └── logs/
    └── beta/
        └── ci-284-job-1/
            ├── classes/
            ├── dist/
            ├── reports/
            └── logs/
```

Here, `alpha`'s source code lives under `projects/alpha/`; every file produced by building `alpha` with `run-id=ci-284-job-1` goes under `.ant-out/alpha/ci-284-job-1/`. Files from `beta` or run `ci-285-job-1` stay outside that scope.

Add to the repository's `.gitignore`:

```gitignore
.ant-out/
```

Outputs are regenerable data and should not be committed alongside source code. If the CI system needs to preserve JARs or reports, publish that exact job's product directory as an artifact after a successful build.

## 3. Implementation with `build.xml`

The following example requires the caller to supply two parameters: `project.id` and `run.id`. Ant uses them to derive all paths, validate formats, create directories, and compile/package a simple Java application.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="isolated-ant-build" default="package" basedir=".">

    <!-- Shared input root: repository/projects/<project.id>/... -->
    <property name="projects.base" location="projects"/>

    <!-- Output root; do not place inside each project's source directory. -->
    <property name="output.base" location=".ant-out"/>

    <!-- Centralize all paths in one place. -->
    <property name="source.dir"
              location="${projects.base}/${project.id}/src/main/java"/>
    <property name="run.dir"
              location="${output.base}/${project.id}/${run.id}"/>
    <property name="classes.dir" location="${run.dir}/classes"/>
    <property name="dist.dir" location="${run.dir}/dist"/>
    <property name="reports.dir" location="${run.dir}/reports"/>
    <property name="logs.dir" location="${run.dir}/logs"/>

    <!-- Validate identifiers before any write or delete operation. -->
    <target name="validate-ids">
        <fail unless="project.id"
              message="Thiếu -Dproject.id=alpha"/>
        <fail unless="run.id"
              message="Thiếu -Drun.id=ci-284-job-1"/>

        <condition property="ids.valid">
            <and>
                <matches string="${project.id}"
                         pattern="^[A-Za-z0-9][A-Za-z0-9_-]*$"/>
                <matches string="${run.id}"
                         pattern="^[A-Za-z0-9][A-Za-z0-9_.-]*$"/>
            </and>
        </condition>
        <fail unless="ids.valid"
              message="project.id/run.id chỉ được chứa chữ, số, _, -; run.id có thể có dấu chấm; phải bắt đầu bằng chữ hoặc số"/>
    </target>

    <target name="validate-source" depends="validate-ids">
        <available file="${source.dir}" type="dir"
                   property="source.exists"/>
        <fail unless="source.exists"
              message="Không tìm thấy thư mục nguồn: ${source.dir}"/>
    </target>

    <!-- Each package invocation starts with a clean output area for that run. -->
    <target name="reset-run" depends="validate-source">
        <delete dir="${run.dir}"/>
    </target>

    <target name="prepare" depends="reset-run">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${dist.dir}"/>
        <mkdir dir="${reports.dir}"/>
        <mkdir dir="${logs.dir}"/>
        <echo message="Project=${project.id}; Run=${run.id}; Output=${run.dir}"/>
    </target>

    <target name="compile" depends="prepare">
        <javac srcdir="${source.dir}"
               destdir="${classes.dir}"
               includeantruntime="false"
               source="17" target="17"
               encoding="UTF-8"/>
    </target>

    <target name="package" depends="compile">
        <jar destfile="${dist.dir}/${project.id}.jar"
             basedir="${classes.dir}"/>
    </target>

    <!-- Delete only artifacts belonging to a specific project.id/run.id pair. -->
    <target name="clean-run" depends="validate-ids">
        <delete dir="${run.dir}"/>
    </target>
</project>
```

To provide minimal compilable data, `projects/alpha/src/main/java/demo/App.java` can contain:

```java
package demo;

public class App {
    public static void main(String[] args) {
        System.out.println("Hello from alpha");
    }
}
```

For `beta`, create a corresponding file and change the message to `Hello from beta`. The example uses Java 17 syntax; the execution host needs a suitable JDK and Apache Ant. When adapting to a real project, adjust `source.dir`, JDK configuration, classpath, and packaging tasks to match the project structure.

### 3.1. How Ant Resolves Paths

`basedir="."` sets the root directory of the Ant project—here, the directory containing `build.xml`. With the `location` attribute, Ant resolves relative paths into OS paths anchored at `basedir`. Thus, users invoking Ant from different working directories still share a consistent anchor when pointing to the right build file.

Derived properties all follow one formula:

```text
run.dir = output.base + "/" + project.id + "/" + run.id
```

`<javac>` writes classes to `${classes.dir}`; `<jar>` reads classes from there and writes to `${dist.dir}`. No task needs to reconstruct `build/` or `dist/` paths elsewhere. When adding tests, reports, API docs, or template-generated files, direct their output destinations to the corresponding subdirectories under `${run.dir}`.

Ant properties are **largely immutable**: once a property has a value, an ordinary `<property>` declaration will not overwrite it. Properties passed via `-D` from the command line are loaded before definitions in `build.xml`. This example intentionally omits defaults for `project.id` and `run.id` so every invocation must explicitly state its identity before computing outputs.

### 3.2. Why Is `validate-ids` Necessary?

If arbitrary input is concatenated directly into paths, values like `../other-project` could escape the intended directory subtree. The `<matches>` pattern in the example restricts each ID to a single directory-name component, with no `/` or `\` characters and not starting with a dot. Thus, an ID value cannot directly inject a parent traversal `../` into the formula.

This protects the `project.id` and `run.id` inputs; it does not replace securing the entire Ant configuration against untrusted options. For instance, because `-D` properties take precedence, someone authorized to pass `-Drun.dir=...` arbitrarily could still alter the derived path. In a pipeline, allow parameterization only for controlled IDs, restrict permissions to edit build files, and do not invoke `clean-run` with arbitrary path properties from untrusted sources.

`validate-source` is separated from `validate-ids` so `clean-run` can still clean up an old run even if the source directory was moved or deleted. Meanwhile, `package` must verify that the source exists before wiping that run's output area.

### 3.3. Why Does `reset-run` Come Before `prepare`?

Ant can compile incrementally: if `<javac>` runs over a directory containing old class files, a class deleted from source code can remain on disk. A new JAR then risks carrying classes that do not belong to the current revision. `reset-run` deletes **only** `${run.dir}`, and `prepare` recreates empty directories before compilation. This choice prioritizes cleanliness and reproducible results over incremental build speed.

If intentional incremental builds are desired, design a dedicated cache and explicitly define cache keys based on inputs. Never silently reuse an output directory between two different runs.

## 4. Running Multiple Projects and Multiple Builds

From the `repository/` directory, run:

```bash
# Project alpha, first run
ant -f build.xml -Dproject.id=alpha -Drun.id=ci-284-job-1 package

# Project beta, same run ID but different project
ant -f build.xml -Dproject.id=beta -Drun.id=ci-284-job-1 package

# Project alpha, another run
ant -f build.xml -Dproject.id=alpha -Drun.id=ci-285-job-1 package
```

These commands write artifacts into isolated paths:

| Build Command | Classes Directory | Packaged File |
|---|---|---|
| `alpha`, `ci-284-job-1` | `.ant-out/alpha/ci-284-job-1/classes/` | `.ant-out/alpha/ci-284-job-1/dist/alpha.jar` |
| `beta`, `ci-284-job-1` | `.ant-out/beta/ci-284-job-1/classes/` | `.ant-out/beta/ci-284-job-1/dist/beta.jar` |
| `alpha`, `ci-285-job-1` | `.ant-out/alpha/ci-285-job-1/classes/` | `.ant-out/alpha/ci-285-job-1/dist/alpha.jar` |

To delete only `alpha`'s artifacts from run `ci-284-job-1`:

```bash
ant -f build.xml -Dproject.id=alpha -Drun.id=ci-284-job-1 clean-run
```

This command targets `.ant-out/alpha/ci-284-job-1/`; it does not require deleting all of `.ant-out/alpha/` or `.ant-out/`. Pruning older runs based on retention policies should be handled by a dedicated maintenance job that avoids active runs.

**Note on re-running:** running `package` a second time with the same `(project.id, run.id)` deletes and recreates that pair's outputs due to `reset-run`. This is useful for *controlled retries*, but unsafe if two jobs use the same ID pair concurrently. When outputs from multiple attempts must be kept simultaneously, include the attempt in `run.id`.

## 5. Naming `run-id` in CI and on Local Machines

`run-id` should represent an **execution instance authorized to write to a directory**. A commit hash is a good source identifier, but insufficient if one commit is built multiple times or concurrently across different jobs.

| Context | Example `run-id` | Rationale |
|---|---|---|
| Standalone manual build | `local-20261113-01` | Runner assigns a sequence number to keep outputs separate |
| Pipeline build | `pipeline-284-job-2` | Distinguishes pipeline and job |
| Retry after failure | `pipeline-284-job-2-attempt-2` | Avoids overwriting the previous attempt's output |
| Multi-JDK / multi-OS matrix | `pipeline-284-jdk17-linux` | Distinguishes parallel combinations |
| Matrix with retry | `pipeline-284-jdk17-linux-a2` | Separates both configuration and attempt |

Pull identifiers from the CI system (run number, job identifier, attempt, matrix axis) and normalize them to the character set accepted by `validate-ids`. Do not assume one-second-precision timestamps are unique when multiple jobs start simultaneously. If job names contain spaces, `/`, `:`, or characters outside the allowed set, sanitize them **before** invoking Ant.

For example, a CI job with ID `pipeline-284-job-2-attempt-1` can invoke:

```bash
ant -f build.xml \
  -Dproject.id=alpha \
  -Drun.id=pipeline-284-job-2-attempt-1 \
  package
```

The `\` line continuation in the example is for Unix-style shells. On Windows PowerShell or Command Prompt, write the command on one line or use the appropriate shell continuation syntax. The `-Dproject.id=...` and `-Drun.id=...` flags remain Ant parameters on both operating systems.

## 6. Ensuring **Every** Generated File Belongs to the Right Run

Creating `${run.dir}` is not enough if another task still writes files to a fixed location. When extending `build.xml`, map outputs for every task type:

| Task / Artifact | Ant Configuration Targeting the Run Directory |
|---|---|
| Java compilation | `<javac destdir="${classes.dir}" .../>` |
| JAR packaging | `<jar destfile="${dist.dir}/app.jar" .../>` |
| Copying resources | `<copy todir="${classes.dir}" .../>` or another suitable directory under `${run.dir}` |
| JUnit reports | `todir="${reports.dir}"` on the appropriate formatter/batchtest configuration |
| Generating Javadoc | `<javadoc destdir="${run.dir}/docs" .../>` |
| Log files, custom reports | Explicitly declare target files under `${logs.dir}` / `${reports.dir}` |

Some tools invoked by Ant have their own temp directories, caches, or default output paths. For example: `exec` calling external scripts, compiler plugins emitting auxiliary files, or test frameworks writing reports into the current directory. Configure those tools directly so they do not leak artifacts into `build/`, `target/`, `dist/`, the source directory, or a shared temp folder.

If the build invokes sub-builds via `<ant>` or `<subant>`, decide explicitly how to pass `project.id`, `run.id`, and base paths. Do not assume all sub-builds share the same `basedir` or should inherit every property: pass appropriate IDs for each project and apply the same convention wherever files are written. When running two sub-builds in parallel, ensure they never share the same `run.dir`.

Outputs that genuinely must persist across runs, such as dependency caches, need a separate contract: caches read/write by input key, handle concurrency control, and can be invalidated for clean rebuilds. Never use a cache as a substitute for an individual run's official artifacts.

## 7. How Does Output Isolation Relate to Reproducibility?

Isolating directories provides **isolation**: one run will not accidentally consume classes, JARs, or reports from another run. Cleaning `${run.dir}` before building also removes leftover state from an earlier run. This is an important foundation for controlling results, though it does not by itself mean two JARs will always share the same hash.

Achieving reproducibility in the sense that *identical inputs produce identical binary artifacts* requires controlling several additional factors:

1. **Sources and dependencies:** same commit, same library versions, no `latest` dependency fetches that vary over time.
2. **Toolchain:** same versions of Ant, JDK, and externally invoked tools.
3. **Environment:** locale, timezone, environment variables, file listing order, and compiler options can affect outputs.
4. **Metadata:** JAR/ZIP entry timestamps, manifests, hostnames, absolute paths, or build wall-clock times can make bytes differ.
5. **Additional data sources:** avoid depending on stray workspace files, unpinned network downloads, or shared temp directories.

For example, `alpha.jar` in `ci-284-job-1` and `ci-285-job-1` may contain functionally identical classes while differing in entry timestamp metadata. Path conventions keep the two products separate for comparison; for reliable hash comparison, packaging must also normalize metadata and other inputs. Furthermore, never embed `${run.dir}`—which varies by job—into compiled sources or manifests if byte-for-byte identical artifacts are the goal.

## 8. Common Design Mistakes

**Renaming only the JAR file while sharing `classes/`.** Two builds can compile into the same shared directory before packaging. Isolate everything from intermediate outputs to final artifacts.

**Creating per-run directories while `clean` deletes the entire output root.** One running job can lose its files when another job runs `delete dir="${output.base}"`. `clean-run` deletes only `${run.dir}` after IDs are validated.

**Using the commit hash as the sole `run-id`.** Two attempts or two matrix configurations for the same commit can still collide. Add run/job/attempt/variant to the identifier.

**Defaulting `run-id` to a constant for CI.** Any job that forgets to pass an ID will share the same directory. For isolated builds, requiring explicit declaration as in the example catches CI misconfigurations early.

**Assuming Ant automatically deletes stale classes.** `<javac>` may skip files it deems up to date, and classes from deleted source files do not disappear on their own. Wiping the run scope before a full build prevents orphan classes.

**Allowing IDs to contain `../` or path separators.** Outputs could be redirected outside the intended tree; use sanitized identifiers and guard path properties against overrides.

**Mixing outputs with caches.** A run's artifacts need clear ownership, whereas a cache can be reused across runs under its own policy. Sharing one directory for both makes traceability fragile.

## 9. Observational Practice Exercise

With the two source directories `alpha` and `beta`, run the three commands from Section 4. Observe that each ID pair creates its own `.ant-out/<project-id>/<run-id>/` branch. Edit `alpha`'s `App.java`, build with a new `run-id`, and compare the classes directory and JAR between the two runs; `beta`'s files remain untouched by `alpha`'s writes.

Next, run `clean-run` for `alpha/ci-284-job-1`, then verify that `alpha/ci-285-job-1` and `beta/ci-284-job-1` still exist. Finally, try running a build without `-Drun.id` or with `-Drun.id=../invalid`: `validate-ids` must block the configuration before any delete or compile task executes.

When moving from the example to a real project, establish one rule: **one job owns one run directory, every task writes inside that branch, and cleanup touches only the validated ownership scope**. This allows building multiple projects and concurrent runs without cross-contamination, while laying the groundwork for deeper reproducibility controls.
