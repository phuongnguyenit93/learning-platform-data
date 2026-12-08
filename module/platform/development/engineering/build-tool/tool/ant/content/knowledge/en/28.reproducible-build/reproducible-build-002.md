# Eliminating Implicit Dependencies on Personal Machines and User Directories in Apache Ant Builds

An Ant project may succeed on the author's machine yet fail when a teammate clones the source code, switches login accounts, or runs it on CI. Often the cause does not lie in the Java code: `build.xml` has silently read libraries, configurations, tools, or intermediate files that only exist on the original machine.

In the context of **Build Tool Ant → Reproducible Builds**, the goal of this lesson is to turn those dependencies into **explicit, controllable inputs**. A build must be able to determine where it gets its source code, which versions of tools and libraries it uses, how it receives configuration, and where it places outputs—without knowing who is running it or where their home directory lives.

## 1. Identifying Implicit Dependencies

Consider the following `build.xml` snippet:

```xml
<project name="legacy-app" default="compile">
    <property name="lib.dir" location="${user.home}/my-jars"/>
    <property name="private.config"
              location="C:\Users\alice\Desktop\app.properties"/>

    <target name="compile">
        <mkdir dir="build/classes"/>
        <javac srcdir="src" destdir="build/classes"
               classpath="${lib.dir}/common.jar"
               includeantruntime="true"/>
    </target>
</project>
```

On Alice's machine, both files may exist, so the `compile` target succeeds. After cloning the project to another machine, `${user.home}` points to the new user's home directory; the path `C:\Users\alice\...` still points to Alice's machine; and `common.jar` has neither a declared source nor a version in the project. Allowing Ant's classpath to leak into the compiler also makes the output depend on JARs installed alongside Ant.

This is an **implicit dependency**: a build input that exists outside managed sources without being described as a reproducible requirement.

Not every absolute path is wrong. A CI machine may intentionally pass a path to a JDK or a secret configuration file. The difference is that such a path is **declared, provided, and publicly checked** in the build process, rather than hard-coded to an individual's environment.

### Three Levels to Distinguish

| Concept | Practical Requirement | Example |
| --- | --- | --- |
| **Portable build** | Build runs across different directories and accounts when prerequisites are met | Does not use `C:\Users\alice` or `/home/alice` |
| **Reproducible build** | Given defined inputs and tool versions, the output is generated consistently | Same source, JDK, Ant, libraries, and configuration |
| **Hermetic build** | Only authorized inputs affect the build process | Toolchain and dependencies provisioned in an isolated environment |

Removing home-directory dependencies is an important step toward portability and reproducibility, but **it does not automatically guarantee byte-for-byte identical JARs**: timestamps, packaging order, JDK/Ant versions, and the compilation environment can still introduce differences.

## 2. Why Do `user.home` and Personal Machine Paths Cause Failures?

Ant runs on the JVM, so it can inspect Java system properties, including `user.home`. The `<property environment="env"/>` task also imports environment variables into properties such as `${env.HOME}` or `${env.USERPROFILE}`, depending on the operating system and environment.

Those values describe **the host machine**, not **the project structure**. They are unsuitable as default locations for input JARs, source code, or configuration files that affect build artifacts.

Typical warning signs:

| Sign in Script | Risk | Remediation |
| --- | --- | --- |
| `C:\Users\...`, `/Users/...`, `/home/...` | Tied to username and operating system | Move required data into the project structure or declare explicit inputs |
| `${user.home}/lib`, `${env.HOME}/tools` | Configuration varies per machine | Use a directory inside the repository or explicit parameters |
| `${user.home}/.m2/repository/...jar` | Accidentally uses pre-existing cached JARs | Declare dependency source versions and retrieval method |
| `classpath="${java.class.path}"` | Pulls JARs from the running JVM/Ant | Create a dedicated `<path>` classpath for the project |
| `includeantruntime="true"` in `<javac>` | Compiler sees Ant runtime libraries | Set `includeantruntime="false"` |
| Invoking `git`, `node`, `protoc` without specifying version | Uses the first executable found on `PATH` | Pin version and provisioning method; validate inputs |
| Reading `../shared/config.xml` outside the repository | Standalone project clone may lack the file | Bring the file into source or declare path and provisioning source |
| Writing artifacts directly to Desktop/Documents | Build is not account-independent, hard to clean | Place outputs under a standardized build directory |

Note: dependency download caches or system temp directories may be used for **speed optimization**. Problems arise when the cache becomes the **only** place holding a required input, or when cache contents determine which library version gets used.

## 3. Choosing a Path Anchor: Ant's `basedir`

For a normal Ant project, `basedir` is the project's root directory: by default tied to the location of the selected build file, or determined by the `basedir` attribute on `<project>`. Instead of concatenating the runner's home directory, anchor paths to this directory.

```xml
<project name="portable-app" default="package" basedir=".">
    <property name="src.dir" location="src/main/java"/>
    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="dist.dir" location="${build.dir}/dist"/>
</project>
```

When using the `location` attribute, Ant resolves paths relative to the project base and normalizes them to OS-appropriate paths. As a result, this style does not depend on whether the user clones the repository into `D:\work`, `/srv/ci/workspace`, or another location.

Comparison:

```xml
<!-- Fragile: data is kept outside the project on the author's machine. -->
<property name="src.dir" location="C:\Users\alice\project\src"/>
<property name="build.dir" location="${user.home}/Desktop/build-output"/>

<!-- Portable: paths live inside the project structure. -->
<property name="src.dir" location="src"/>
<property name="build.dir" location="build"/>
```

The shell's current working directory should not be an undocumented assumption. Both invocations below must resolve the exact same source and output when pointing to the same `build.xml`:

```bash
# Run from the project directory.
ant -f build.xml package

# Run from any directory, explicitly pointing to the repository's build file.
ant -f /path/to/repository/build.xml package
```

The path `/path/to/repository` in the example is a placeholder replaced by the actual clone location; it is not a value to embed in `build.xml`.

### When Do You Need the Location of an Imported Build File?

In Ant, an `<import>`ed file normally executes within the **main project's basedir**. Therefore, if an imported target needs to read a resource sitting next to the **imported file itself**, do not assume `${basedir}` is that file's directory. Ant provides properties of the form `ant.file.<project-name>` for named imported projects; you can determine its directory using `<dirname>` when truly needed.

```xml
<!-- Inside common.xml containing <project name="common">. -->
<dirname property="common.dir" file="${ant.file.common}"/>
<property name="common.template"
          location="${common.dir}/templates/config.xml"/>
```

This handles dependencies located alongside an imported file instead of relying on the home directory or the directory where the user typed the command.

## 4. A User-Directory-Independent Ant Project

The minimal example below only requires source code checked into the repository and the right versions of Ant and the JDK. It needs no files on Desktop, `~/.ant`, `~/.m2`, or any personal directory.

```text
portable-ant/
├── build.xml
├── build.properties
├── src/
│   └── main/
│       └── java/
│           └── com/example/App.java
└── build/                 # Generated by Ant, do not commit
```

**File `build.properties`** — committed with source code:

```properties
java.release=17
source.encoding=UTF-8
```

**File `src/main/java/com/example/App.java`:**

```java
package com.example;

public final class App {
    public static void main(String[] args) {
        System.out.println("Portable Ant build");
    }
}
```

**Complete `build.xml` file:**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="portable-ant" default="package" basedir=".">
    <!-- Project properties controlled by version control. -->
    <property file="${basedir}/build.properties"/>

    <!-- All default paths are anchored to project basedir. -->
    <property name="src.dir" location="src/main/java"/>
    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="dist.dir" location="${build.dir}/dist"/>

    <target name="init">
        <mkdir dir="${classes.dir}"/>
    </target>

    <target name="compile" depends="init">
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               release="${java.release}"
               encoding="${source.encoding}"
               includeantruntime="false"/>
    </target>

    <target name="package" depends="compile">
        <mkdir dir="${dist.dir}"/>
        <jar destfile="${dist.dir}/app.jar"
             basedir="${classes.dir}">
            <manifest>
                <attribute name="Main-Class" value="com.example.App"/>
            </manifest>
        </jar>
    </target>

    <target name="clean">
        <delete dir="${build.dir}"/>
    </target>
</project>
```

Run from the project directory:

```bash
ant clean package
java -jar build/dist/app.jar
```

The expected output from the program is `Portable Ant build`. This example is intended for **JDK 17** and an Ant version that supports the `release` attribute on the `javac` task (Ant 1.10.x is suitable). On CI, explicitly select the Java and Ant versions rather than defaulting to whatever pre-installed version happens to exist.

Effect of each decision:

- `build.properties` holds the required language version and encoding, managed alongside source code.
- Input/output directories are always resolved from `basedir`.
- `includeantruntime="false"` prevents `javac` from picking up Ant's own libraries.
- `build/` is generated output that can be deleted and rebuilt; add `build/` to `.gitignore`.
- `clean` clears old outputs to catch inputs that previously existed only because of an earlier build.

This example has no dependencies outside the JDK. If an application needs third-party libraries, handle them according to the next section.

## 5. Removing "Borrowed" JARs from Home and Global Classpaths

A common but risky configuration is:

```xml
<property name="junit.jar"
          location="${user.home}/Downloads/junit-4.13.2.jar"/>
<javac srcdir="src" destdir="build/classes"
       classpath="${junit.jar}:${java.class.path}"/>
```

It relies on a manually downloaded file and a Unix-style `:` classpath separator, while also injecting the global classpath into the compiler. On Windows, the classpath format and contents may differ.

### Option A: Managing JARs in the Repository

For small projects, approved and provenance/license-checked JARs can be stored in the project's `lib/` directory, with exact versions controlled via commits and checksums.

```text
portable-ant/
├── build.xml
├── lib/
│   ├── example-api-1.2.3.jar
│   └── example-core-2.4.0.jar
└── src/...
```

Declare the classpath using `<path>` and `<fileset>` so Ant automatically applies the OS-specific path separator:

```xml
<property name="lib.dir" location="lib"/>

<path id="compile.classpath">
    <fileset dir="${lib.dir}" includes="*.jar"/>
</path>

<target name="compile" depends="init">
    <javac srcdir="${src.dir}"
           destdir="${classes.dir}"
           release="${java.release}"
           encoding="${source.encoding}"
           includeantruntime="false">
        <classpath refid="compile.classpath"/>
    </javac>
</target>
```

This is a **replacement for the `compile` target** from the previous example when a real project has JARs in `lib/`; do not insert it alongside the old one to create two targets with the same name. The `lib/` directory must exist and the required JARs must be present; otherwise, the build must fail rather than searching the personal machine.

### Option B: Resolving Dependencies from a Managed Source

For larger projects, instead of committing JARs, you can use **Apache Ivy** or an organization-approved artifact management mechanism. Clearly specify:

1. Artifact coordinates and **exact versions**; avoid dynamic versions such as "latest".
2. Allowed download repositories, required credentials, and CI compatibility.
3. Integrity verification methods (checksums or repository authentication mechanisms).
4. Cache policy: caching may speed up builds, but clearing the cache must not change which version is selected.
5. Clear failure behavior if the dependency source is unavailable, rather than silently falling back to a pre-existing JAR in `~/.m2` or `~/Downloads`.

Core Ant lacks full coordinate-based dependency management and version locking like modern build tools; if using Ivy, declare the plugin, configuration, and version of Ivy itself. Never assume Ivy is already present in the runner's user directory.

## 6. Environment-Specific Configuration: Allowed to Vary, but Must Be Explicit

A project may need test endpoints, artifact signing keys, certificate locations, or CI-specific configuration files. Secrets do not need to be committed. The right approach is to **make them required parameters or provide safe defaults**, with documentation clearly stating the provisioning source.

Ant properties generally follow the rule that **the first value set takes precedence**. Values passed via `-D` on the command line are set before `<property>` declarations in the build file, so they can override a default configuration. Set defaults for stable data and allow intentional overrides.

```xml
<!-- Committed default containing no secrets. -->
<property name="config.file" location="config/build-default.properties"/>

<target name="validate-config">
    <available file="${config.file}" property="config.available"/>
    <fail unless="config.available"
          message="Không tìm thấy config.file. Truyền -Dconfig.file=..."/>
</target>
```

Run with the default configuration:

```bash
ant validate-config
```

Or CI explicitly provides another file:

```bash
ant -Dconfig.file=/ci/config/build-ci.properties validate-config
```

The `validate-config` target here demonstrates **input existence checking**. In a real build, any target needing the config file must declare `depends="validate-config"` and subsequent steps read the verified file. If configuration requires secrets, CI must supply them through an appropriate secret mechanism; do not print secrets to logs and do not accidentally package them into JARs.

Avoid the pattern below:

```xml
<!-- Every machine is forced to keep a private config inside home. -->
<property name="config.file"
          location="${user.home}/.mycompany/build.properties"/>
```

When a file outside the repository genuinely needs to be selected, use `-Dconfig.file=...` or an equivalent mechanism and fail with a helpful error if the caller omits it. The external path is then a **declared input**, not an implicit dependency.

### Watch Out for Immutable Properties and Load Order

`<property>` does not behave like an arbitrarily reassignable variable. If a build loads a property from a file first, a later declaration with the same name usually will not replace the existing value. Therefore:

- Define a clear precedence order: caller/CI `-D` parameters, committed project configuration, and then remaining defaults.
- Do not load an entire personal configuration file into the build without controlling which properties it is permitted to alter.
- Do not use `${env.HOME}` as a "convenient" default for required sources or dependencies.
- If multiple environments exist, document which properties may be overridden and which must remain fixed to preserve reproducibility.

## 7. Tools Outside Ant Are Also Build Inputs

A target may contain no home directory paths yet still depend on a personal machine through an executable on `PATH`:

```xml
<target name="generate">
    <exec executable="protoc" failonerror="true">
        <arg value="--version"/>
    </exec>
</target>
```

This snippet uses whichever `protoc` binary the machine happens to find first. If machines have different versions, generated source code may differ. For tools external to Ant:

- Prefer Ant tasks or version-controlled libraries when appropriate.
- If `<exec>` is needed, specify the tool version; CI can provide it via a pinned image/toolchain or an explicitly passed path.
- Set a specific working directory when commands read relative paths; use `dir="${basedir}"` for commands executed at the project root.
- Use `<arg value="..."/>`, `<arg file="..."/>`, or `<arg path="..."/>` instead of concatenating command strings that depend on spaces and path separators.
- Enable `failonerror="true"` when an external process failure must fail the build.

Example of explicit tool path configuration:

```xml
<target name="verify-tool">
    <fail unless="protoc.executable"
          message="Cần truyền -Dprotoc.executable=PATH_TO_PROTOC"/>
    <exec executable="${protoc.executable}"
          dir="${basedir}" failonerror="true">
        <arg value="--version"/>
    </exec>
</target>
```

The passed path may still differ across CI/Linux/Windows, but the goal is **a known tool and version**. Checking `--version` alone does not guarantee matching binaries; the pipeline also needs a pinning policy or validation against accepted versions.

## 8. Procedure for Migrating a Legacy Ant Build to a Reproducible Configuration

### Step 1 — Inventory All Actual Inputs

Read `build.xml` and all files invoked via `<import>`, `<include>`, or `<ant>`. Record:

- Required sources, resources, configuration files, templates, JARs, plugins, and scripts.
- Tools: JDK, Ant, code generators, additional compilers, shell utilities, external executables.
- System configuration: environment variables, Java system properties, home directories, `PATH`, locale/encoding.
- Outputs and intermediate directories: classes, generated sources, reports, packages, caches.

You can search for indicators in **Git-tracked** files using:

```bash
git grep -n -e 'user.home' -e 'env.HOME' \
  -e 'USERPROFILE' -e '/Users/' -e '/home/' \
  -e '.m2/repository' -e 'java.class.path' \
  -- '*.xml' '*.properties' '*.sh' '*.bat'
```

The multiline command uses Unix shell `\` continuation; in PowerShell, enter it on **one line** or use the corresponding line-continuation syntax. Text search only finds known patterns; you must also inspect scripts invoking external commands, untracked files, and dependencies pulled indirectly from the classpath.

### Step 2 — Classify Paths and Decide Ownership

| Input Type | Where It Should Be Managed |
| --- | --- |
| Source code, resources, non-secret templates | Repository |
| Java/Ant versions and extra compilers | Toolchain documentation + pinned CI configuration/image |
| External JARs or dependencies | Managed `lib/` or artifact repository with pinned versions |
| Common configuration, e.g., non-secret | Committed configuration files |
| Secrets or CI-only parameters | CI secrets/config and explicit parameters; check for missing values |
| Outputs, reproducible generated code | Standardized `build/` or `dist/` directory, not committed |
| Caches used for speed | Controlled cache location, never as the sole source of truth |

### Step 3 — Replace Personal Paths with Project Paths

Keep `<project basedir=".">` or set a justified basedir; define `src.dir`, `resource.dir`, `build.dir`, and `dist.dir` properties using `location`. If multiple targets share a path, declare it once and reference it. Avoid duplicating full paths across `copy`, `javac`, and `jar`.

### Step 4 — Pin Classpaths and Toolchains

Use `<path>`, `<fileset>`, and `<classpath refid="..."/>` so Ant manages paths per platform. Set `includeantruntime="false"`. Declare encoding and Java target release, keeping JDK, Ant, and dependency versions consistent between local and CI. Eliminate any mechanism that scans personal download directories for the first matching JAR.

### Step 5 — Declare and Validate Mutable Configuration

For each environment variable or optional property, decide:

- Is there a safe, shared default?
- If required, where must the build fail and with what message?
- If it must vary on CI, who supplies it—via `-D` or an external config file?
- Can its value affect artifact contents, and is it recorded among build inputs?

A script that removes `/home/alice` yet falls back to `${env.HOME}` to search for JARs still has not solved the root cause.

### Step 6 — Decouple the Build from Leftover Host State

Verify running after `clean` and in a fresh clone. Do not allow targets to succeed because of classes, generated sources, or temporary files from a previous run. If using a valid cache, run once with an empty cache to verify the exact dependency source and download availability.

## 9. Verifying Across Different Environments

A useful test is not merely re-running inside the old development directory, but changing the exact conditions that used to cause hidden dependencies.

| Scenario | What to Observe |
| --- | --- |
| Clone project to a different path | No edits to `build.xml` needed; source/output remain valid |
| Run Ant via `-f` from another directory | Targets do not read files relative to the shell working directory |
| Run under a different user account or CI runner | Does not look for files inside the old user's home |
| Delete `build/` and rebuild | Does not need classes/JARs left over from a previous run |
| Empty dependency cache | Uses a declared dependency source or fails with a clear error |
| Use pinned JDK/Ant versions | Build runs with tools matching the published contract |
| Missing required config | Fails early with instructions to pass parameters, without silently using another config |

Example verification commands in an independent clone:

```bash
ant -version
java -version
ant -f build.xml clean package
java -jar build/dist/app.jar
```

Build outputs can be compared via checksums if **bit-for-bit reproducibility** is required. That also requires normalizing archive metadata, timestamps, file ordering, code generators, and environment-dependent factors. Switching paths to `${basedir}` alone is not enough to guarantee identical JAR checksums.

### Notes for Running on CI

CI should check out the repository into an isolated workspace, install/provision exact JDK and Ant versions, supply dependencies via the standard process, and run `ant clean package`. Secrets should be injected only when targets require them; artifacts should be stored in a project location collected by CI. Do not tie the pipeline to `/home/<runner-name>` or a build host's specific user directory.

If a build succeeds only when an IDE is open or after a manual command was run beforehand, identify **which command produces the missing input** and turn it into a declared target or preparation step in the pipeline.

## 10. Common Misconceptions

**"Is changing `C:\Users\alice` to `${user.home}` enough?"** No. That removes Alice's name but still keeps dependencies inside each user's private home directory. It is only suitable for personal data *explicitly declared as external configuration*, not for required sources or dependencies.

**"Can `${ant.home}` be used?"** It can be used to locate the Ant installation, but `${ant.home}/lib` should not be used as compilation libraries for the application. Ant installation paths and bundled JARs may vary across machines.

**"Can caches in `~/.m2` or `~/.ivy2` be used?"** Yes, if the cache only stores artifacts resolved from dependency configurations with a clear restoration/verification source. Pointing a classpath directly to an existing JAR inside the cache without declaring how it was produced is an implicit dependency.

**"Must every absolute path be banned?"** No. A JDK or certificate path passed by CI via a property, validated and documented, is an explicit input. Hard-coding a personal path inside `build.xml` is what breaks portability.

**"Does running well on CI mean the build is completely reproducible?"** Not necessarily. CI can accidentally reuse caches, mutable images, dynamic dependencies, or changing tool versions. Both input sources and the toolchain must be controlled to raise the guarantee level.

## 11. Build Model After Removing Personal Dependencies

```mermaid
flowchart TD
    S["Sources, resources, and shared config<br/>inside the repository"] --> A["Ant build.xml<br/>paths anchored to basedir"]
    D["Exact-version dependencies<br/>clear source and integrity"] --> A
    T["JDK, Ant, external tools<br/>pinned versions"] --> A
    C["Required private config/secrets<br/>explicitly provided and checked"] --> A
    A --> O["build/classes, build/dist<br/>rebuildable outputs"]
```

When reading a `build.xml`, the most useful question is: **if the entire repository is moved to a clean machine, can every file and tool needed by the targets be found from a declared source?** If the answer is yes, Ant no longer depends implicitly on personal machines or the author's home directory. This provides the foundation for controlling versions, metadata, and environments to achieve a higher level of reproducible builds.
