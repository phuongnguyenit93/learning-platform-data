# Inventorying Targets, Dependencies, Artifacts, and Tools in an Existing Ant Build

Migrating a Java project from **Apache Ant** to a new build tool often runs into seemingly mysterious issues: the code still compiles, yet the distribution differs from before; the test suite fails to run; a code-generation step is skipped; or the release relies on a script that no one remembers Ant was invoking. These discrepancies arise from migrating configurations without fully understanding **the behavior of the existing build**.

Within the **Build Tool Ant** module, under the **Build Migration** topic, this lesson guides you through creating an inventory profile covering four groups: **targets**, **dependencies**, **output artifacts**, and **execution tools**. The goal is to establish a clear *baseline* so that you can later compare the new build system's output against the behavior currently used by the project and CI.

## 1. What Is a Build Inventory?

A good inventory answers the following questions:

- Who invokes Ant: developers, CI, release scripts, or maintenance jobs? Which commands and profiles are used?
- Which targets exist, which ones run when an entry point is invoked, in what order do they run, and what conditions cause them to be skipped?
- What data sources does each target read, what libraries does it use, and which artifacts from other targets does it depend on?
- What files, directories, reports, or artifacts does it produce? Does it delete data or interact with external systems?
- Where do Ant/JDK and external tools, Antlibs, and custom tasks come from, and which versions do they run with?
- Which XML line, script, log, or artifact provides evidence for each conclusion?

It is necessary to distinguish between **static inventory** and **dynamic observation**:

| Method | Collection | Strengths | Limitations |
|---|---|---|---|
| Static reading | `build.xml`, imported files, properties, scripts, `ivy.xml`, CI | Discovers branches that have not been executed | Dynamic properties and targets can make results differ from actual runs |
| Runtime observation | Ant logs, directory state, test reports, post-build archives | Shows the actual execution path of a configuration | Only covers the conditions/profiles that were activated |

These two sources complement each other. A target that does not appear in the most recent log **is not necessarily an unused target**. It might only run on release CI, on Windows, or when a specific property is enabled.

## 2. Lock the Inventory Scope and Capture a Baseline

Before analyzing XML, identify all existing use cases:

| Scope | Illustrative Command | Expected Output |
|---|---|---|
| Developer | `ant compile` | Classes, compiled resources |
| CI testing | `ant -Dprofile=ci test` | Test reports, coverage |
| Distribution | `ant -Drelease=true dist` | JAR/WAR/ZIP and runtime libraries |
| Release | `ant publish` | Artifacts pushed to a repository or external environment |
| Maintenance | `ant clean` | Directories/files that get deleted |

These commands are only examples; you must obtain the commands **actually used** from CI, scripts, and project documentation.

Record a baseline profile:

~~~text
Repository / commit  :
Build file entry      :
Ant version / path    :
JDK vendor / version  :
OS / shell / runner   :
Command line          :
Property/profile      :
Workspace clean?      :
Result / log path     :
Artifact locations    :
Build date            :
~~~

Do not record passwords or tokens in the profile. For properties like `-Drepository.password=...`, only note that the build requires credentials and its secure provider.

You should establish separate baselines for critical configurations. For example, `ant dist` on a developer machine and `ant -Drelease=true dist` on CI may produce **two different sets of artifacts**. If the goal is to migrate the entire workflow, both execution paths belong in the inventory scope.

## 3. Discover All Related Ant Files

A project may contain:

~~~text
project/
├── build.xml
├── build-ci.xml
├── build.properties
├── ant/
│   ├── common.xml
│   ├── release.xml
│   └── custom-tasks.xml
├── ivy.xml
├── ivysettings.xml
├── lib/
├── scripts/
├── src/
└── test/
~~~

Do not assume all configuration resides in `build.xml`. You need to find files loaded by Ant via `<import>`, `<include>`, invoked via `<ant>`/`<subant>`, as well as CI scripts using the `-f` flag to select a different build file.

With ripgrep, you can find candidates by name:

~~~bash
rg --files \
  -g 'build*.xml' \
  -g '*ant*.xml' \
  -g 'ivy*.xml' \
  -g '*.properties' \
  -g '*.jar' \
  -g '*.sh' \
  -g '*.cmd' \
  -g '*.bat'
~~~

On PowerShell, the syntax is straightforward:

~~~powershell
rg --files -g 'build*.xml' -g '*ant*.xml' -g 'ivy*.xml' -g '*.properties' -g '*.jar'
~~~

Search for meaningful declarations:

~~~bash
rg -n '<(target|import|include|antcall|subant|ant|taskdef|typedef|macrodef|presetdef|scriptdef|property|path|fileset|javac|junit|jar|war|zip|tar|copy|exec|java)\b' -g '*.xml'
~~~

The `rg` commands are used to **locate** targets and declarations. Avoid analyzing relationships purely by plain-text string matching: XML can contain comments, macros, namespaces, and properties that make target names or paths resolvable only at runtime.

One particularly important point: `<import>` and `<include>` have different naming, namespace, and override mechanisms. If targets share the same name, read Ant's rules and the actual configuration to determine which definition is used. Create a cross-reference table:

| File | Invoked/Loaded From | Role | Notable Targets or Tasks |
|---|---|---|---|
| `build.xml` | Main entry | Orchestration | `compile`, `test`, `dist` |
| `ant/common.xml` | `import` | Shared configuration | `init`, `clean` |
| `ant/release.xml` | `import` | Release | `package`, `publish` |
| `modules/api/build.xml` | `ant` | Subproject | `compile`, `jar` |

These are illustrative rows, not mandatory file names across every project.

## 4. Inventorying Targets: Entry Points, Conditions, and Execution Relationships

### 4.1. Required Fields

| Field | What to Record |
|---|---|
| Target name | Exact `name` value |
| File/location | XML file and declaration line |
| Purpose | `description` or task performed |
| Entry point | Ant default, CLI command, CI script, called by another target |
| Depends | List of `depends` in declaration order |
| Additional invocations | `antcall`, `ant`, `subant`, orchestrating macros |
| Conditions | `if`, `unless`, `condition`, `available`, profile |
| Tasks used | `javac`, `junit`, `jar`, `exec`, custom tasks |
| Inputs | Sources, classpath, config, generated files |
| Outputs/side effects | Files, reports, packages, file deletion, uploads |
| Evidence | XML line, logs, actual files |
| Confidence level | Declared; observed; unverified |

Ant provides commands to aid discovery:

~~~bash
ant -version
ant -f build.xml -projecthelp
ant -f build.xml -projecthelp -verbose
~~~

`-projecthelp` (short form `-p`) lists help information and targets; `-verbose` mode can additionally display targets without a `description`. This output does not replace reading imported files or subprojects, and it is not a standard command for exporting the entire execution graph.

### 4.2. Example Analysis of a `build.xml` File

Suppose a project already has Java sources, libraries in `lib/`, and the class `com.example.Main`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="legacy-app" default="dist" basedir=".">

    <property file="build.properties"/>
    <property name="src.dir" location="src"/>
    <property name="classes.dir" location="build/classes"/>
    <property name="dist.dir" location="dist"/>

    <path id="compile.path">
        <fileset dir="lib" includes="*.jar"/>
    </path>

    <target name="prepare" description="Create directories">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${dist.dir}"/>
    </target>

    <target name="compile" depends="prepare">
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               includeantruntime="false">
            <classpath refid="compile.path"/>
        </javac>
    </target>

    <target name="package" depends="compile">
        <jar destfile="${dist.dir}/app.jar"
             basedir="${classes.dir}">
            <manifest>
                <attribute name="Main-Class"
                           value="com.example.Main"/>
            </manifest>
        </jar>
    </target>

    <target name="dist" depends="package"
            description="Create distribution">
        <copy todir="${dist.dir}/lib">
            <fileset dir="lib" includes="*.jar"/>
        </copy>
    </target>

    <target name="clean">
        <delete dir="build"/>
        <delete dir="dist"/>
    </target>
</project>
~~~

This is an **illustrative build** for inventorying, not a complete project without the required sources, libraries, and configuration.

Dependency graph of the default target `dist`:

~~~text
dist
  |
  v
package
  |
  v
compile
  |
  v
prepare

clean       (not on the dist execution path)
~~~

Arrows point to the **target that must execute first**. The actual execution order is `prepare → compile → package → dist`. The `clean` target still must be inventoried because it affects how builds are re-run from a clean workspace.

| Target | Depends | Action | Output/Side Effects |
|---|---|---|---|
| `prepare` | None | Create directories | `build/classes/`, `dist/` |
| `compile` | `prepare` | Compile with JARs from `lib/` | `build/classes/**/*.class` |
| `package` | `compile` | Create JAR and manifest | `dist/app.jar` |
| `dist` | `package` | Copy runtime dependencies | `dist/lib/*.jar` |
| `clean` | None | Delete artifacts | Deletes `build/` and `dist/` |

### 4.3. `depends` Does Not Cover Every Invocation

Two examples that require recording **separate invocation edges**:

~~~xml
<target name="build-module">
    <ant antfile="modules/api/build.xml"
         target="package"/>
</target>

<target name="call-compile">
    <antcall target="compile"/>
</target>
~~~

`<ant>` can run a target in another project. `<subant>` can invoke a set of sub-builds. `<antcall>` invokes a target using Ant's new-project mechanism and can cause the same work to run again, unlike adding a name to `depends` within the same build flow. Record the calling target, called file, passed properties and references, and observed invocation frequency.

Do not assume that a target outside `depends` is unused: it may be triggered exclusively from a shell script or a separate CI job.

### 4.4. Conditions Can Obscure Dependencies

~~~xml
<target name="integration-test"
        depends="compile"
        if="integration.enabled">
    <echo message="Run integration tests"/>
</target>
~~~

If `integration.enabled` is not set, the target body is skipped, yet **Ant still processes the targets in `depends` before evaluating the condition** of `integration-test`. Record this behavior as well so that the migration does not produce a different execution order.

Properties can also come from the CLI:

~~~bash
ant -Dprofile=dev compile
ant -Dprofile=release -Dintegration.enabled=true dist
~~~

Standard Ant properties are immutable under the "first value set wins" rule; `-D` values can change the result compared to file defaults. The inventory needs to record the value source (CLI, property file, environment, default) and the resolved value for **each baseline**.

## 5. Inventorying Dependencies Across Three Layers

In Ant, "dependency" can refer to:

1. **Target dependency:** `depends` edges or a relationship where one target produces an artifact consumed by another.
2. **Input dependency:** sources, configs, templates, schema files, local JARs, or tools required to run a task.
3. **External dependency:** libraries downloaded via Apache Ivy, repositories, or download scripts, including transitive dependencies.

| Group | Examples | Data to Record |
|---|---|---|
| Source | `src/**/*.java`, `test/**/*.java` | Paths, includes/excludes, source-generation steps |
| Local JAR | `lib/*.jar` | Actual file name, version, origin, hash, scope |
| Ivy/managed | `ivy.xml`, `ivysettings.xml` | Org/module/revision, resolver, transitive dependencies |
| Generated input | `build/generated/**/*.java` | Producing target, consuming target, update conditions |
| Configuration | `build.properties`, `filters.properties` | Profile, overrides, data types |
| Toolchain | JDK, Ant, `PATH` | Version, path, installation method |
| External services | Test DB, Maven proxy, API | Address, credentials, access requirements |
| Subprojects | `modules/*/build.xml` | Build file, targets, exchanged artifacts |

### 5.1. Capture the Actual Classpath, Not Just Patterns

~~~xml
<path id="compile.classpath">
    <fileset dir="lib" includes="*.jar"/>
    <pathelement location="build/generated/classes"/>
</path>

<javac srcdir="src"
       destdir="build/classes"
       classpathref="compile.classpath"/>
~~~

The `*.jar` pattern depends on the contents of the `lib` directory on the build machine. To make migration reproducible, you must list **the actual resolved JARs** in the baseline: which files, which versions, their origins, and their scopes of use. Also record the `build/generated/classes` path because it may be the output of another target that compilation must wait for.

Patterns such as `includes`, `excludes`, `fileset`, `dirset`, and `refid` elements are part of the input contract. Converting them to "read the entire directory" risks adding dev-only files to the artifact or missing required resources.

### 5.2. Transitive Dependencies and Download Repositories

A project using Apache Ivy might define:

~~~xml
<ivy-module version="2.0">
    <info organisation="com.example"
          module="legacy-app"/>
    <dependencies>
        <dependency org="org.apache.commons"
                    name="commons-lang3"
                    rev="3.14.0"/>
    </dependencies>
</ivy-module>
~~~

This configuration describes a direct dependency; the resolver may pull additional transitive dependencies from the library's metadata. The inventory must record **the list of artifacts actually selected**, their versions, repositories, and caches, rather than merely quoting `ivy.xml`. If dynamic revisions or multiple repositories are involved, explicitly note cases that need stabilization during migration.

Some projects do not use Ivy and instead run:

~~~xml
<get src="https://example.org/artifacts/tool.jar"
     dest="lib/tool.jar"/>

<exec executable="curl">
    <arg value="-o"/>
    <arg value="lib/another.jar"/>
    <arg value="https://example.org/artifacts/another.jar"/>
</exec>
~~~

The URLs above are illustrative; in a real project, record the approved source, version, checksum, and update mechanism. Directly downloaded dependencies must also be included in the inventory, even if they are not declared as a "dependency" using a dedicated DSL.

### 5.3. Producers and Consumers

For a file like `build/generated/Version.java`, the table should specify:

| Artifact | Generated By Target | Consumed By Targets | Conditions |
|---|---|---|---|
| `build/generated/Version.java` | `generate-version` | `compile` | Version/property |
| `build/classes/` | `compile` | `test`, `package` | JDK/classpath |
| `build/reports/tests/` | `test` | CI report publisher | Test runner |
| `dist/app.jar` | `package` | `dist`, `publish` | Release profile |

If you simply copy the `javac` command to the new system without generating `Version.java`, the build may fail intermittently when run from a clean checkout or in parallel builds.

## 6. Inventorying Every Output Artifact

Outputs can be intermediate files, release artifacts, reports, or changes outside the workspace.

| Task / Task Group | Artifacts or Side Effects to Inspect |
|---|---|
| `javac` | Classes, generated metadata |
| `jar`, `war`, `zip`, `tar` | Archives, manifests, internal files and metadata |
| `copy`, `move` | Copied/moved files, applied filters |
| `junit`, `junitlauncher` | XML, text, HTML reports, logs |
| `javadoc` | API documentation |
| `replaceregexp`, `fixcrlf`, `filterset` | Transformed file contents |
| `tstamp`, `propertyfile`, `touch` | Versions or timestamps |
| `delete` | Deleted files/directories |
| `exec`, `java`, custom task | Outputs produced by subprocesses, network calls, or side effects |

### 6.1. Artifact Sheet

| Field | Example |
|---|---|
| Artifact | `dist/app.jar` |
| Producer | Target `package` |
| Input | `build/classes/`, manifest, resources |
| Consumer | `dist` or release pipeline |
| Contract | Name, structure, `Main-Class`, runtime libraries |
| Profile | Dev, release, OS |
| Cleanup | Whether `clean` target deletes it |
| Evidence | XML declaration, archive in baseline |

Do not just note "JAR exists." Open the archive structure and identify which files, resources, manifest attributes, or executable permissions other systems depend on:

~~~bash
jar tf dist/app.jar
sha256sum dist/app.jar
~~~

On PowerShell:

~~~powershell
jar tf .\dist\app.jar
Get-FileHash .\dist\app.jar -Algorithm SHA256
~~~

Hashes identify exact artifact bytes, but archives can vary in timestamps or entry order between builds. When comparing migrations, define the real criterion: whether every byte must match, or whether file contents and critical metadata must be equivalent.

### 6.2. Outputs That May Change When Switching Tools

| Output | Category | Handling During Migration |
|---|---|---|
| `build/classes/` | Intermediate | Path can change if producer/consumer are wired properly |
| `build/generated-sources/` | Code generation | Must preserve generate-before-compile relationship |
| `build/reports/tests/` | Reports | Keep format and CI read path, or update CI in sync |
| `dist/app.jar` | Release artifact | Keep name/content contract if required by consumers |
| `dist/lib/` | Runtime dependencies | Keep sufficient libraries/versions needed to run |
| `logs/` | Logs | Define retention and storage location |
| `cache/` | Cache | Can change, but source and clearing method must be understood |

If a target generates a configuration file via token replacement, record the **generated content**, affecting properties, and encoding/line endings if cross-platform scripts are involved.

### 6.3. Non-File Side Effects

Example:

~~~xml
<target name="publish" depends="dist">
    <exec executable="sh" failonerror="true">
        <arg value="scripts/upload-release.sh"/>
    </exec>
</target>
~~~

The XML only states that Ant invokes a script; a complete inventory requires reading `scripts/upload-release.sh` to see where it uploads, whether it overwrites releases, where it obtains credentials, and whether it invokes other tools.

Do not run a `publish`, `deploy`, `db-reset`, or `clean-remote` target merely to "observe" it without understanding its side effects. Gather CI logs and read the script first; if execution is needed, run it in an environment prepared for that purpose.

## 7. Inventorying Tools, Extension Tasks, and Environment

Ant does not operate independently of the build machine. The same XML with a different JDK, different task JARs, or a different shell can yield different results.

| Category | Examples | Traces |
|---|---|---|
| Ant | Version, launcher, `ANT_HOME` | `ant -version`, CI, `-f`, `-lib` |
| JDK | Vendor, version, compiler | `java -version`, `javac -version`, `fork`, `executable` |
| Testing | JUnit, test runner, coverage | `junit`, `junitlauncher`, `taskdef` |
| Dependency manager | Ivy, Maven CLI | `ivy.xml`, `ivy:resolve`, `exec` |
| Custom tasks | Antlib/JAR, macro, scriptdef | `taskdef`, `typedef`, `macrodef` |
| External tools | Git, shell, Node, protoc, Docker | `exec`, wrapper scripts |
| Release | jarsigner, zip, GPG, upload CLI | Package/publish targets |
| CI system | Agent, image, environment variables | Job definition, runner config |

Useful commands on Linux/macOS:

~~~bash
ant -version
java -version
javac -version
command -v ant
command -v java
printf 'JAVA_HOME=%s\n' "$JAVA_HOME"
printf 'ANT_HOME=%s\n' "$ANT_HOME"
~~~

On PowerShell:

~~~powershell
ant -version
java -version
javac -version
Get-Command ant,java,javac | Select-Object Name,Source
$env:JAVA_HOME
$env:ANT_HOME
~~~

`ant -diagnostics` can help inspect the classpath and installation configuration. Diagnostic output sometimes contains internal paths or data, so store and share it only within an appropriate scope.

### 7.1. Identifying Custom Tasks

~~~xml
<taskdef name="generateApi"
         classname="com.example.ant.ApiGeneratorTask">
    <classpath>
        <pathelement location="tools/api-generator-task.jar"/>
    </classpath>
</taskdef>

<target name="generate">
    <generateApi input="schemas/api.yaml"
                 output="build/generated"/>
</target>
~~~

If you only read the name `generateApi` and ignore the task JAR, you do not know what code produces the output. You must record the JAR, class, provider source, version, classpath, inputs/outputs, and behavior within the task.

`macrodef`, `presetdef`, and `scriptdef` can also hide real logic behind a short task name. For macros, read the `<sequential>` body. For custom tasks, inspect the class/JAR or accompanying documentation instead of guessing behavior solely from the name.

### 7.2. Implicitly Loaded Libraries and Tools

Locations to catalog:

~~~text
ANT_HOME/lib/
~/.ant/lib/
ant -lib ...
CLASSPATH
ANT_OPTS
project/lib/
Ivy cache
CI tool cache
~~~

Libraries may be loaded from the environment even when not declared in `build.xml`. When moving to a new environment, the "it was already installed on the old machine" condition is a frequent cause of missing tasks or classes. Explicitly document environment dependencies and how they are installed.

## 8. Ready-to-Use Inventory Template

You can store the inventory as a Markdown document or spreadsheet with five tables linked by ID.

### Table A — Entry Points

| ID | Source | Command/Job | Property/Profile | Role |
|---|---|---|---|---|
| E01 | Developer | `ant compile` | Default | Compile |
| E02 | CI | `ant -Dprofile=ci test` | CI | Test |
| E03 | Release CI | `ant -Drelease=true dist` | Release | Artifact |
| E04 | Release script | `ant publish` | Credentials from runner | Upload |

### Table B — Targets

| ID | Target | File | Depends/Calls | Conditions | Tasks and Outputs |
|---|---|---|---|---|---|
| T01 | `prepare` | `build.xml` | None | None | `mkdir` |
| T02 | `compile` | `build.xml` | `prepare` | None | `javac`, classes |
| T03 | `package` | `build.xml` | `compile` | None | JAR |
| T04 | `dist` | `build.xml` | `package` | None | Copy libs |
| T05 | `clean` | `build.xml` | None | None | Delete outputs |

### Table C — Dependencies

| ID | Type | Name/Path | Producer/Source | Consumer | Unknowns |
|---|---|---|---|---|---|
| D01 | Source | `src/**/*.java` | Repository | Compile | Excludes? |
| D02 | JAR | `lib/*.jar` | Vendor/repository | Compile | Version/hash |
| D03 | Intermediate | `build/classes/` | Compile | Package | Profile |
| D04 | Config | `build.properties` | Repository/CI | Multiple tasks | Overrides |
| D05 | Tool | JDK | Runner | Compile | Fork? |

### Table D — Artifacts

| ID | Artifact | Produced By | Consumed By | Conditions/Contract |
|---|---|---|---|---|
| O01 | `build/classes/` | Compile | Test/package | Valid classes |
| O02 | `dist/app.jar` | Package | Runtime/CI | Manifest, resources |
| O03 | `dist/lib/` | Dist | Runtime | Complete JARs and right versions |
| O04 | `build/reports/tests/` | Test | CI | XML/report path |

### Table E — Tools

| ID | Tool | Used By Targets | Version/Source | Environment |
|---|---|---|---|---|
| K01 | Ant | Whole project | CI installation | `ANT_HOME` |
| K02 | JDK | Compile/test | Vendor/version | `JAVA_HOME` |
| K03 | Custom task | Generate | `tools/*.jar` | Ant classpath |
| K04 | Upload CLI | Publish | Vendor/version | `PATH`, credentials |

Add an **Evidence** column to all five tables (e.g., `ant/release.xml:42`, CI job log #N, artifact path), and add a **Status** column with values such as `Observed`, `Declared only`, and `Unverified`. This separates verified knowledge from items still requiring investigation.

## 9. Generating a Raw Target List with a Read-Only Script

For relatively simple projects, Python can produce a **draft table** from a single XML file:

~~~python
# inventory_ant.py
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

if len(sys.argv) != 2:
    raise SystemExit("Usage: python inventory_ant.py build.xml")

file = Path(sys.argv[1])
project = ET.parse(file).getroot()

print("Project:", project.get("name", "(unknown)"))
print("Default:", project.get("default", "(none)"))
print("TARGET | DEPENDS | IF | UNLESS | DIRECT TASKS")

for target in project.findall("target"):
    tasks = ",".join(
        child.tag for child in target
        if isinstance(child.tag, str)
    )
    print(
        f'{target.get("name", "")} | '
        f'{target.get("depends", "")} | '
        f'{target.get("if", "")} | '
        f'{target.get("unless", "")} | {tasks}'
    )
~~~

Run on a trusted build file:

~~~bash
python inventory_ant.py build.xml
~~~

This script reads only **a single XML file**; it does not resolve imports, properties, target overrides, macros, subprojects, or classpaths. Therefore, its output is only a starting point for populating the target table. Do not use it as sole proof that the entire build has been inventoried.

## 10. Observing Behavior via Logs and Artifacts

Once you verify that a target can run safely in the inventory environment, record a run:

~~~bash
ant -f build.xml -verbose dist > inventory-dist.log 2>&1
~~~

On PowerShell:

~~~powershell
ant -f build.xml -verbose dist *> inventory-dist.log
~~~

Cross-check the log against the static table:

| Signal | What to Extract |
|---|---|
| Target names in log | Execution order of the run path |
| `[javac]` | Compilation sources, classpath, compiler, class output location |
| `[junit]` or test reports | Suites executed, test counts, report paths |
| `[jar]`/`[zip]` | Created artifacts, files included in the archive |
| `[copy]`/`[delete]` | Files added or deleted |
| `[exec]`/`[java]` | External programs, exit codes, separate logs |
| Custom tasks | Behavior to trace back to a JAR or macro |

Some tools redirect stdout/stderr to separate files, so the Ant log might not contain every event. Inspect both task-generated logs and post-build artifacts.

For release build paths, record both **clean** and **incremental** states if incremental builds are required:

~~~bash
ant clean dist
ant dist
~~~

Before running `clean`, read the scope of what the target deletes; an older project may define deletion paths beyond `build/`. Use a workspace dedicated to investigation. The two commands above illustrate a typical case and are not mandatory for every project.

A single run cannot cover every profile. If `if="release.enabled"` is present, mark that branch unverified when only the development profile has been run. Do not treat the presence of a stale artifact as proof that a target just succeeded.

## 11. Commonly Missed Cases

### 11.1. Macros Calling Subprojects

~~~xml
<macrodef name="compile-module">
    <attribute name="module"/>
    <sequential>
        <ant antfile="modules/@{module}/build.xml"
             target="compile"/>
    </sequential>
</macrodef>

<target name="compile-all">
    <compile-module module="api"/>
    <compile-module module="worker"/>
</target>
~~~

Looking only at `compile-all`'s `depends` will miss both subprojects. You must open the macro definition and inventory `modules/api/build.xml` and `modules/worker/build.xml`.

### 11.2. OS-Specific Conditions

~~~xml
<exec executable="sh" osfamily="unix">
    <arg value="scripts/build-native.sh"/>
</exec>
~~~

A build on Linux does not validate the Windows branch. If the project has `.cmd`/`.bat` scripts or platform-specific targets, include both in the inventory and document the required environments.

### 11.3. Outputs Computed from Properties

~~~xml
<property name="release.version" value="1.0.0"/>
<property name="release.dir" location="dist/${release.version}"/>
~~~

Record both the path expression **and the resolved value** in the baseline. If CI passes `-Drelease.version=2.0.0`, the output differs from the default. The new project must preserve the same versioning rule, or all consumers must be updated when it changes.

### 11.4. Artifacts Left Over from Previous Runs

If `package` did not run yet `dist/app.jar` remains on disk, listing files after the build can lead to false conclusions. Combine logs, timestamps, a clean workspace, and target relationships to determine which outputs were actually produced during the inspection run.

### 11.5. Build Success Depending on Machine State

One machine may have `~/.ant/lib` or a pre-populated Ivy cache; another machine lacks the JAR and fails immediately. Treat cached JAR versions and Ant library locations as real inputs until the project defines an explicit setup step. Also record external services such as test databases or artifact repositories.

### 11.6. Publish/Deploy Is Not the Same as Package

The `package` target may only create files, whereas `publish` uploads or overwrites releases. When switching tools, do not accidentally fold release operations into the default build. The inventory must document the destination, trigger condition, and required permissions for every side effect.

## 12. From Inventory to a Migration Comparison Map

Once behavior is known, build a table describing **the contract to preserve**:

| Ant Behavior | Existing Contract | What to Verify in New Tool |
|---|---|---|
| `compile` reads specific sources | Classes compiled from exact source set and classpath | Source sets, compiler options |
| `generate` before `compile` | Generated sources ready before compiler runs | Task relationships and output tracking |
| `test` produces XML reports | CI reads test results in expected format | Framework, filters, report path |
| `package` creates JAR | Correct manifest, classes, resources | Archive task and configuration |
| `dist` copies runtime libs | Appropriate library set for execution | Runtime dependencies/distribution |
| `publish` calls script | Correct artifact, target, and conditions | Separate release step |
| `clean` cleans outputs | No stale files affecting build | Output/cache management approach |

Classify each behavior: **strictly equivalent**, **change with controlled approval**, or **insufficient information**. Not every Ant target needs a identically named task in the new system; what matters is that users and CI receive the expected results and failure conditions are preserved.

A comparison map is far more valuable than a list saying "20 targets, 50 JARs" because it reveals which targets are entry points, which dependencies are hidden, and which outputs form the actual contract.

## 13. Step-by-Step Inventory Procedure

1. **Collect entry points.** Find Ant commands in CI, scripts, and project docs. Record commit, OS, and properties/profiles.
2. **Map build files.** Locate `build.xml`, imports/includes, subprojects, and configuration files.
3. **Build the target table.** Start from `name`/`depends`/`if`/`unless`, then add `antcall`/`ant`/`subant` and macros.
4. **Build the dependency table.** Inspect classpaths, filesets, Ivy, local JARs, generated sources, properties, and external sources.
5. **Build the artifact table.** Mark producers/consumers, archives, reports, temporary outputs, deletion steps, and side effects.
6. **Build the toolchain table.** Record Ant/JDK, Antlibs, custom tasks, CLIs, shells, and CI environment.
7. **Verify against baseline.** Observe logs and artifacts across key configurations; flag branches not yet executed.
8. **Log information gaps.** For unknowns, note the missing evidence and where to look—never fill them in by guessing.
9. **Prepare for migration.** Use the contract table to verify behavioral equivalence after conversion.

This sequence prioritizes understanding the build accurately before editing configurations. For large systems, you can start with the most critical release build path and expand to less-used branches, provided any missing scope is clearly documented.

## 14. Hands-On Exercise

Given an unexamined Ant repository, create a `build-inventory.md` document with the following sections:

- **Entry points:** default command and at least one CI/release command.
- **Targets:** table of names, conditions, dependencies, and graph from the release entry point.
- **Dependencies:** sources, JARs, Ivy, configuration files, and inputs generated by other targets.
- **Outputs:** classes, reports, JAR/WAR/ZIP, manifest, runtime libs, and side effects.
- **Tools:** Ant/JDK, custom tasks, and external tools.
- **Evidence:** XML file:line, logs, actual artifacts, and unverified items.

A high-quality finding can be written like this:

> Target `package` depends on `compile` and creates `dist/app.jar` from `build/classes`. Target `dist` copies runtime JARs from `lib/`. On CI, entry `ant -Drelease=true dist` executes an additional release branch. Two local JARs currently have unknown origin and version; they need verification before being replaced with managed dependencies.

This note documents **relationships, evidence, and remaining work**, directly supporting the migration.

## 15. Summary

Inventorying an Apache Ant build means constructing an **evidence-backed behavior map**. Start from entry points and profiles; analyze targets and call/dependency graphs; trace dependencies, producers, and consumers; list outputs and side effects; and finally identify toolchains, custom JARs, and environment details. Combining static declarations with runtime logs and actual artifacts uncovers conditional branches and hidden dependencies.

The inventory serves as the baseline against which the new build system can be concretely verified: what must run, under what conditions, what it consumes, what it produces, and who consumes those results.

### References

- [Apache Ant Manual — Using Ant](https://ant.apache.org/manual/using.html)
- [Apache Ant Manual — Running Ant](https://ant.apache.org/manual/running.html)
- [Apache Ant Manual — Import task](https://ant.apache.org/manual/Tasks/import.html)
- [Apache Ant Manual — Include task](https://ant.apache.org/manual/Tasks/include.html)
- [Apache Ant Manual — Ant task](https://ant.apache.org/manual/Tasks/ant.html)
- [Apache Ant Manual — AntCall task](https://ant.apache.org/manual/Tasks/antcall.html)
- [Apache Ant Manual — SubAnt task](https://ant.apache.org/manual/Tasks/subant.html)
- [Apache Ant Manual — Property task](https://ant.apache.org/manual/Tasks/property.html)
- [Apache Ant Manual — FileSet](https://ant.apache.org/manual/Types/fileset.html)
- [Apache Ivy — Documentation](https://ant.apache.org/ivy/)
