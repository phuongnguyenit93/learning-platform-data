# Designing the dist Target and Distribution Directory Structure

After Java code has been compiled and packaged into a JAR, a project still needs to prepare the files users need to run the application: dependency libraries, configuration files, startup scripts, documentation, and license information. A single JAR file is usually not enough to represent an entire distribution.

In Apache Ant, the `dist` target is typically responsible for assembling the built components into a **distribution directory** with a stable structure. From this directory, the build can create a ZIP or TAR archive to deliver to users, CI, or a release system. Good design helps recipients extract the package and find the right files in expected locations, while helping the development team reproduce the same package from the same source code and configuration.

## 1. What Is the dist Target Used For?

The name `dist` is commonly used for the distribution preparation step. This is a target naming convention, not a special Ant task. Inside the target, the buildfile author combines tasks such as:

- `mkdir`: create directories in the staging area.
- `copy`: copy the JAR, configuration files, scripts, and documentation to the right locations.
- `jar`: create the application JAR if it does not already exist.
- `zip`: package the directory structure into a ZIP archive.
- `tar`: create a TAR archive, optionally combined with gzip or bzip2 if needed.
- `delete`: delete old staging directories or archives to avoid leftover files from a previous build.

The `dist` target typically performs tasks in order:

1. Ensure the application artifact has been created.
2. Create a clean staging directory.
3. Copy the main artifact into staging.
4. Copy runtime dependencies into the `lib` directory.
5. Copy configuration, scripts, and documentation into their corresponding directories.
6. Create the distribution archive from staging.

```mermaid
flowchart TD
    A["Source code and resources"] --> B["compile / jar"]
    B --> C["Application artifact"]
    D["Runtime dependencies"] --> F["dist target"]
    E["Config, scripts, documentation"] --> F
    C --> F
    F --> G["Staging directory"]
    G --> H["Distribution ZIP / TAR"]
```

The `dist` target assembles existing outputs and creates a layout that end users can understand. It should not become a place containing raw source code or temporary compiler files.

## 2. Distinguishing Build Output, Staging, and Distribution Archive

These three concepts are related to each other but are not the same:

| Area | Role | Example |
|---|---|---|
| Build output | Intermediate results or artifacts of compile/package targets | `build/classes`, `build/artifacts/inventory.jar` |
| Staging directory | Complete directory structure prepared for distribution | `build/distribution/inventory-2.4.1/` |
| Distribution archive | Compressed file containing staging for upload or delivery | `dist/inventory-2.4.1.zip` |

You should not copy the entire `build` directory into staging. Build output may contain test classes, reports, temporary files, or debug data that do not belong in a release. Select the exact components to distribute using specific paths and FileSets.

The staging directory is the most important place to inspect the package layout before creating the archive. If staging is correct, the archive is usually just the step of repackaging that exact directory tree.

## 3. Designing the Distribution Directory Structure

A command-line Java application can use this structure:

```text
inventory-2.4.1/
├── inventory.jar
├── lib/
│   ├── json-parser.jar
│   └── logging-api.jar
├── conf/
│   └── application.properties.example
├── bin/
│   ├── run.sh
│   └── run.bat
├── README.md
└── LICENSE
```

Meaning:

| Path | Contents | Reason for placing here |
|---|---|---|
| `inventory.jar` | JAR containing application classes and manifest | Main artifact, easy to recognize at the root directory |
| `lib/` | Runtime dependency JARs | Separate external libraries from the application artifact |
| `conf/` | Sample or default configuration files | Separate deployment configuration from code |
| `bin/` | Startup scripts or helper scripts | Group launch commands by operating system |
| `README.md` | Installation and usage guide | Help recipients understand how to run the package |
| `LICENSE` | Terms of use or license | Distribute legal information along with the product |

Directory names can vary depending on the type of application. Server applications may have `config/`, `logs/`, or `plugins/`; desktop applications may have `runtime/` or a native library directory. What matters is that the layout is stable and documented.

### 3.1. Keep the Package Structure Simple

The package recipient should be able to answer quickly:

- Which JAR is the main program?
- Where are the dependency libraries located?
- Which configuration file needs to be edited before running?
- Where is the startup command?
- Where are the accompanying documentation and license?

Do not include directories such as `src`, `.git`, `build/test-classes`, or test reports in the release package if users do not need them.

## 4. Declaring Properties for dist

Define paths and version information at the top of `build.xml`:

```xml
<property name="app.name" value="inventory"/>
<property name="app.version" value="2.4.1"/>
<property name="main.class" value="com.acme.inventory.Main"/>

<property name="src.main.dir" location="src/main/java"/>
<property name="resources.dir" location="src/main/resources"/>
<property name="classes.dir" location="build/classes"/>
<property name="runtime.lib.dir" location="lib/runtime"/>

<property name="build.dir" location="build"/>
<property name="artifact.dir" location="${build.dir}/artifacts"/>
<property name="dist.stage.parent" location="${build.dir}/distribution"/>
<property name="distribution.name" value="${app.name}-${app.version}"/>
<property name="dist.stage.dir" location="${dist.stage.parent}/${distribution.name}"/>
<property name="dist.dir" location="dist"/>
<property name="dist.archive" location="${dist.dir}/${distribution.name}.zip"/>
```

These properties help centrally manage the product name, version, artifact, staging, and archive. When bumping the version, you can change `app.version` or pass it from the command line:

```bash
ant -Dapp.version=2.4.2 dist
```

Ant properties are immutable; values passed from the command line are set before default values in the buildfile. Therefore, default declarations in the file do not override `-D` values.

## 5. compile and jar Targets to Create the Application Artifact

The `dist` target should depend on the target that creates the main artifact. Minimal example:

```xml
<target name="prepare-classes">
    <mkdir dir="${classes.dir}"/>
</target>

<target name="compile" depends="prepare-classes">
    <javac srcdir="${src.main.dir}"
           destdir="${classes.dir}"
           encoding="UTF-8"
           includeantruntime="false"/>
</target>

<target name="jar" depends="compile">
    <mkdir dir="${artifact.dir}"/>

    <jar destfile="${artifact.dir}/${app.name}.jar"
         basedir="${classes.dir}">
        <fileset dir="${resources.dir}"/>
        <manifest>
            <attribute name="Main-Class" value="${main.class}"/>
        </manifest>
    </jar>
</target>
```

The `compile` target compiles sources into `build/classes`. The `jar` target packages classes along with application resources into `build/artifacts/inventory.jar` and writes `Main-Class` to the manifest.

The example above does not yet add external libraries to the manifest. Runtime dependencies will be handled separately in the dist step. If the application requires external JARs to run, they must be provided in the package and configured so the JVM can find them.

## 6. Preparing the Staging Directory

Staging must be cleaned before assembling files. If you only copy over an old directory, files that were removed from source may remain in staging and slip into the new archive.

```xml
<target name="prepare-dist">
    <delete dir="${dist.stage.dir}" quiet="true"/>

    <mkdir dir="${dist.stage.dir}"/>
    <mkdir dir="${dist.stage.dir}/lib"/>
    <mkdir dir="${dist.stage.dir}/conf"/>
    <mkdir dir="${dist.stage.dir}/bin"/>
</target>
```

`delete` only removes the staging directory of the current distribution. Do not mistakenly point `dist.stage.dir` to a source directory or a directory containing user data. `mkdir` recreates the required directory tree.

If you need to keep multiple staging versions for comparison, you can name the directory by version as in the example. The target above only deletes the staging directory of the current version.

## 7. Copying the Artifact and Runtime Dependencies

After staging is created, copy the application JAR into the root directory:

```xml
<copy file="${artifact.dir}/${app.name}.jar"
      todir="${dist.stage.dir}"/>
```

Copy runtime dependencies into `lib`:

```xml
<copy todir="${dist.stage.dir}/lib">
    <fileset dir="${runtime.lib.dir}">
        <include name="*.jar"/>
    </fileset>
</copy>
```

The FileSet restricts input to JARs in `lib/runtime`. Do not pull all JARs from the build directory or development tools directory, because that could accidentally include the compiler, JUnit, Checkstyle, or test-only dependencies.

If the project has libraries in multiple locations, declare separate FileSets and identify exactly which runtime dependencies need to be released.

### 7.1. Copying Configuration

Suppose the project has default configuration at `src/dist/conf`:

```xml
<copy todir="${dist.stage.dir}/conf">
    <fileset dir="src/dist/conf">
        <include name="**/*"/>
    </fileset>
</copy>
```

Do not copy configuration files containing real environment passwords or tokens into a public distribution package. Usually you should include sample files or default configurations without secrets; the deployer provides secrets via the environment or a configuration management system.

### 7.2. Copying Scripts and Documentation

```xml
<copy todir="${dist.stage.dir}/bin">
    <fileset dir="src/dist/bin">
        <include name="run.sh"/>
        <include name="run.bat"/>
    </fileset>
</copy>

<copy file="README.md" todir="${dist.stage.dir}"/>
<copy file="LICENSE" todir="${dist.stage.dir}"/>
```

Scripts should use paths relative to the location of the script itself or the package directory. Do not hardcode a developer's checkout path.

On Linux/macOS, `run.sh` needs execute permission. A standard copy task does not always guarantee executable permissions are preserved across all filesystems; check file permissions in staging/archive and use an appropriate packaging mode mechanism if needed. On Windows, `run.bat` is invoked using Command Prompt or PowerShell.

## 8. Manifest Class-Path for the Application to Find Dependencies

If you want to launch the application with `java -jar inventory.jar`, the main JAR can declare `Class-Path` in the manifest. The paths in this attribute are relative URIs resolved from the location of the main JAR.

Suppose staging has:

```text
inventory-2.4.1/
├── inventory.jar
└── lib/
    ├── json-parser.jar
    └── logging-api.jar
```

Because `inventory.jar` is in the root directory and dependencies are in `lib`, the manifest needs to specify:

```text
Main-Class: com.acme.inventory.Main
Class-Path: lib/json-parser.jar lib/logging-api.jar
```

Ant declaration in the `jar` task:

```xml
<property name="runtime.classpath.manifest"
          value="lib/json-parser.jar lib/logging-api.jar"/>

<jar destfile="${artifact.dir}/${app.name}.jar"
     basedir="${classes.dir}">
    <fileset dir="${resources.dir}"/>
    <manifest>
        <attribute name="Main-Class" value="${main.class}"/>
        <attribute name="Class-Path" value="${runtime.classpath.manifest}"/>
    </manifest>
</jar>
```

When copying dependencies into `dist.stage.dir/lib`, the paths in the manifest match the final layout. Users can run:

```bash
java -jar inventory.jar
```

The command must be run from the package directory or with the appropriate path to the JAR. Manifest `Class-Path` does not copy dependencies automatically; the `dist` target must still place those JARs in the right location.

### 8.1. Keeping the Manifest and lib Directory in Sync

If you add `new-library.jar` to runtime lib but forget to add it to `runtime.classpath.manifest`, the application may fail to find classes at runtime. Conversely, a manifest pointing to a file that was not copied also causes runtime errors.

For projects with few dependencies, declaring the list explicitly via a property is easy to read. For larger projects, you should manage dependencies from a single unified configuration source and generate both the Path and manifest from the same list; avoid maintaining two independent lists that can drift out of sync.

## 9. Complete dist Target

The targets can be combined as follows:

```xml
<target name="dist" depends="jar,prepare-dist">
    <!-- Application artifact. -->
    <copy file="${artifact.dir}/${app.name}.jar"
          todir="${dist.stage.dir}"/>

    <!-- Runtime dependencies. -->
    <copy todir="${dist.stage.dir}/lib">
        <fileset dir="${runtime.lib.dir}" includes="*.jar"/>
    </copy>

    <!-- Default configuration. -->
    <copy todir="${dist.stage.dir}/conf">
        <fileset dir="src/dist/conf" includes="**/*"/>
    </copy>

    <!-- Launch scripts. -->
    <copy todir="${dist.stage.dir}/bin">
        <fileset dir="src/dist/bin">
            <include name="run.sh"/>
            <include name="run.bat"/>
        </fileset>
    </copy>

    <!-- Documentation and license. -->
    <copy file="README.md" todir="${dist.stage.dir}"/>
    <copy file="LICENSE" todir="${dist.stage.dir}"/>

    <!-- Create the archive with one top-level product directory. -->
    <mkdir dir="${dist.dir}"/>
    <delete file="${dist.archive}" quiet="true"/>
    <zip destfile="${dist.archive}">
        <zipfileset dir="${dist.stage.dir}" prefix="${distribution.name}"/>
    </zip>
</target>
```

Ant processes target dependencies in the order listed in `depends`: `jar` runs first, then `prepare-dist`; only then do the tasks inside `dist` execute. Thus, the artifact already exists before copying and staging is cleaned before receiving files.

The ZIP archive has a single top-level directory `inventory-2.4.1/`, containing the JAR, `lib`, `conf`, `bin`, and documentation. When extracting, users receive a complete product directory instead of loose files mixed into the current directory.

If the project needs to build/test before releasing, you can create a separate target:

```xml
<target name="release" depends="test,dist"/>
```

When invoking `ant release`, Ant runs tests first and then creates the distribution. If tests fail, the `dist` target is not executed. Keeping the `dist` target independent is also useful when you only need to repackage an already verified artifact.

## 10. Creating User Launcher Scripts

A launcher spares recipients from having to remember a long classpath. Example `src/dist/bin/run.sh`:

```bash
#!/usr/bin/env sh
set -eu

SCRIPT_DIR=$(CDPATH= cd "$(dirname "$0")" && pwd)
APP_HOME=$(CDPATH= cd "$SCRIPT_DIR/.." && pwd)

exec java -jar "$APP_HOME/inventory.jar" "$@"
```

The script determines its own directory, derives the package root directory, and runs the main JAR. Use `exec` so the Java process replaces the shell script and receives OS signals directly.

The example script uses a fixed JAR name. If the version is in the JAR filename, you can use a stable name `inventory.jar` inside the package as in the examples above; the outer archive name still carries the version.

On Windows, `src/dist/bin/run.bat` can be:

```bat
@echo off
setlocal

set "SCRIPT_DIR=%~dp0"
set "APP_HOME=%SCRIPT_DIR%.."

java -jar "%APP_HOME%\inventory.jar" %*
exit /b %ERRORLEVEL%
```

The script uses `%~dp0` to get the directory containing the batch file, then constructs the path to the JAR. `exit /b %ERRORLEVEL%` returns Java's exit code to the calling program.

If the application does not use manifest `Class-Path` and needs the launcher to construct the classpath itself, the script must include the main JAR and files in `lib` in the classpath according to the OS syntax. Do not use a hardcoded classpath separator for both Windows and Linux/macOS.

## 11. Managing Deployment Configuration in the Package

A distribution should usually include a sample or default configuration file:

```text
conf/
├── application.properties.example
└── logging.properties
```

The `.example` file shows deployers which values need to be provided without containing secrets. The README can instruct copying it to the actual file:

```bash
cp conf/application.properties.example conf/application.properties
```

On Windows:

```bat
copy conf\application.properties.example conf\application.properties
```

If the application reads configuration relative to the working directory, the launcher should change to the distribution root directory before running or pass the configuration path explicitly. Do not assume users always run commands from the exact current directory.

### 11.1. Separating Configuration Files by Environment

If you need to provide configurations for multiple environments, you can organize them as:

```text
conf/
├── application-development.properties
├── application-staging.properties
└── application-production.example.properties
```

Do not include production passwords or real API keys in the release ZIP if the archive may be stored or widely distributed. Secrets should be provided at deployment time via environment variables, a secret manager, or the configuration mechanism used by the organization.

## 12. Packaging Additional Documentation and Metadata

An easy-to-use package typically includes:

- `README.md`: Java requirements, how to configure, run command, how to stop, and log location.
- `LICENSE`: product license.
- `NOTICE`: dependency copyright notice information if required by licenses.
- `CHANGELOG.md`: notable changes between versions.
- `conf/*.example`: configuration templates without secrets.

You can copy these files in the `dist` target:

```xml
<copy todir="${dist.stage.dir}">
    <fileset dir="src/dist/docs">
        <include name="README.md"/>
        <include name="LICENSE"/>
        <include name="NOTICE"/>
        <include name="CHANGELOG.md"/>
    </fileset>
</copy>
```

If README is in the repository root directory, use `copy file=... todir=...`. If documentation is grouped in `src/dist/docs`, use a FileSet as in the example. Include only documentation needed by the package recipient; do not copy internal logs, development notes, or temporary files.

## 13. Creating ZIP and TAR Archives

ZIP works across many operating systems and is easy to extract. Ant has the `<zip>` task:

```xml
<zip destfile="${dist.archive}">
    <zipfileset dir="${dist.stage.dir}" prefix="${distribution.name}"/>
</zip>
```

`zipfileset` allows adding contents from staging and setting a prefix so the archive has a top-level directory named after the product.

If gzipped TAR is needed for Linux environments, you can use the `<tar>` task:

```xml
<tar destfile="${dist.dir}/${distribution.name}.tar.gz"
     compression="gzip">
    <tarfileset dir="${dist.stage.dir}" prefix="${distribution.name}"/>
</tar>
```

The TAR task supports compression types appropriate for the Ant version in use. For shell scripts that need to preserve executable permissions, check the capabilities and mode configuration of `tarfileset` for your version; ZIP does not always preserve file permission metadata in the same way across all extraction tools.

Both archives can be created from the same staging directory:

```xml
<target name="dist-archives" depends="dist">
    <delete file="${dist.dir}/${distribution.name}.tar.gz" quiet="true"/>
    <tar destfile="${dist.dir}/${distribution.name}.tar.gz"
         compression="gzip">
        <tarfileset dir="${dist.stage.dir}" prefix="${distribution.name}"/>
    </tar>
</target>
```

The `dist` target in the earlier example already created the ZIP and staging. `dist-archives` simply adds the gzipped TAR from the same staging, so both formats have the same file structure.

## 14. clean Target and Distribution Reproducibility

There should be a target to clean distribution outputs:

```xml
<target name="clean-dist">
    <delete dir="${dist.stage.parent}" quiet="true"/>
    <delete dir="${dist.dir}" quiet="true"/>
</target>
```

This target deletes staging and archives. Use it only if `dist.stage.parent` and `dist.dir` are project output directories; do not point them to deployment data directories or directories containing user files.

To recreate the distribution from scratch:

```bash
ant clean-dist dist
```

If a general `clean` target already deletes all of `build`, you can let `prepare-dist` recreate staging after `jar` finishes. Do not let the `clean` target delete the `dist` directory if the project wants to retain archives from multiple versions.

### 14.1. Avoiding Old Files Slipping Into New Packages

Suppose the previous version had `lib/old-driver.jar`, which the current version no longer needs. If the `dist` target only copies new files into old staging, `old-driver.jar` may still remain. Therefore, delete staging before copying.

Similarly, if an old ZIP archive is not deleted, the zip task may update the existing archive by adding/updating entries; old entries no longer in staging may remain depending on how the archive is recreated. Deleting the target archive before creating a new one helps avoid leftover old state.

### 14.2. Package Stability

So that two builds from the same revision produce equivalent distributions:

- Pin the JDK version and build dependencies.
- Use explicit input file lists.
- Do not copy temporary files or non-deterministically generated files.
- Do not include timestamps, personal machine paths, or unnecessary environment data in artifacts.
- Clean staging before assembling files.
- Delete old archives before creating new ones.
- Use consistent version properties and filenames.

Archives may still differ byte-for-byte due to timestamps or file metadata. If builds need to be completely reproducible by checksum, you must control timestamps, entry ordering, and packaging metadata according to the capabilities of the Ant tasks/version.

## 15. Inspecting Contents Before Release

After the `dist` target completes, inspect staging and the archive:

```text
build/distribution/inventory-2.4.1/
├── inventory.jar
├── lib/
├── conf/
├── bin/
├── README.md
└── LICENSE
```

Inspect the ZIP archive with the command:

```bash
jar tf dist/inventory-2.4.1.zip
```

Or use the `unzip` tool:

```bash
unzip -l dist/inventory-2.4.1.zip
```

Check these points:

1. The main JAR is in the archive and has the correct name.
2. Required runtime dependencies are in `lib`.
3. Manifest `Main-Class` and `Class-Path` point to the right locations.
4. Sample configuration files are present and contain no secrets.
5. Launchers use relative paths matching the package layout.
6. README and LICENSE are copied.
7. There are no test classes, reports, temporary files, or unnecessary source files.
8. The archive has a single top-level directory if that is the project's distribution convention.

An important check is to extract the package into a new directory and test running it from there. This catches cases where the application accidentally depends on files in the build workspace or absolute paths on a developer's machine.

## 16. Common Mistakes When Designing dist

| Symptom | Possible cause | How to resolve |
|---|---|---|
| Archive is missing the main JAR | `dist` target runs before `jar` target or artifact path is wrong | Declare `depends="jar"` and check the artifact property |
| App runs on developer machine but not from package | Missing runtime dependency or wrong manifest `Class-Path` | Check `lib` and relative paths in the manifest |
| Package contains JUnit or Checkstyle libraries | Copied the entire `lib` directory instead of only runtime dependencies | Separate `lib/runtime` and `lib/test`/`lib/tools` |
| Old files remain in archive | Staging or old ZIP was not deleted before recreating | Delete staging and target archive before copy/zip |
| Archive has unexpected loose files at root | Used `basedir`/`zipfileset` without setting prefix | Use `zipfileset prefix="${distribution.name}"` |
| Production config file contains secrets | Copied real config from workspace or repository | Only package templates; inject secrets at deployment time |
| Script does not run on Linux/macOS | File lacks execute permission or wrong shebang | Set appropriate file permissions in packaging step and test launcher |
| Windows script cannot find JAR | Used absolute path or miscalculated `%~dp0` | Compute `APP_HOME` relative to script location |
| Manifest `Class-Path` cannot find libraries | Manifest paths do not match JAR locations after copy | Compute relative paths from main JAR and keep lists in sync |
| Archive is too large | Included source, test output, reports, or unnecessary dependencies | Use specific FileSet includes for each input group |
| Distribution structure differs across machines | Relied on existing workspace files or local paths | Create clean staging and declare all inputs in the buildfile |

## 17. Integrating dist Into the Release Process

The `dist` target only assembles and packages. An overall release target can place verification steps before it:

```xml
<target name="release" depends="clean,test,dist"/>
```

With this relationship, Ant runs `clean`, then `test`, then `dist`. If tests fail, the `dist` target is not run. Projects can also separate verification targets and archive creation targets so CI runs independent steps.

A typical CI workflow:

1. Check out the revision to release.
2. Set up the JDK and dependency toolchain at the right versions.
3. Run tests and quality gates.
4. Run the `dist` or `release` target.
5. Store the ZIP/TAR file in CI artifact storage.
6. Generate checksums and release metadata if required by the process.
7. Release the artifact only after verification steps complete.

Do not automatically copy the distribution to a production machine just because the `dist` target succeeded. Deployment is a separate step with its own environment configuration and access permissions.

## 18. Complete Buildfile Example

The example below combines `compile`, `jar`, `prepare-dist`, `dist`, and `clean-dist`. It assumes runtime dependencies are placed in `lib/runtime`, sample configuration in `src/dist/conf`, scripts in `src/dist/bin`, along with README and LICENSE in the root directory.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="inventory" default="dist" basedir=".">

    <property name="app.name" value="inventory"/>
    <property name="app.version" value="2.4.1"/>
    <property name="main.class" value="com.acme.inventory.Main"/>

    <property name="src.main.dir" location="src/main/java"/>
    <property name="resources.dir" location="src/main/resources"/>
    <property name="classes.dir" location="build/classes"/>
    <property name="artifact.dir" location="build/artifacts"/>
    <property name="runtime.lib.dir" location="lib/runtime"/>

    <property name="build.dir" location="build"/>
    <property name="distribution.name" value="${app.name}-${app.version}"/>
    <property name="dist.stage.parent" location="${build.dir}/distribution"/>
    <property name="dist.stage.dir" location="${dist.stage.parent}/${distribution.name}"/>
    <property name="dist.dir" location="dist"/>
    <property name="dist.archive" location="${dist.dir}/${distribution.name}.zip"/>

    <property name="runtime.classpath.manifest"
              value="lib/json-parser.jar lib/logging-api.jar"/>

    <target name="clean">
        <delete dir="${build.dir}" quiet="true"/>
    </target>

    <target name="prepare-classes">
        <mkdir dir="${classes.dir}"/>
    </target>

    <target name="compile" depends="prepare-classes">
        <javac srcdir="${src.main.dir}"
               destdir="${classes.dir}"
               encoding="UTF-8"
               includeantruntime="false"/>
    </target>

    <target name="jar" depends="compile">
        <mkdir dir="${artifact.dir}"/>
        <jar destfile="${artifact.dir}/${app.name}.jar"
             basedir="${classes.dir}">
            <fileset dir="${resources.dir}"/>
            <manifest>
                <attribute name="Main-Class" value="${main.class}"/>
                <attribute name="Class-Path" value="${runtime.classpath.manifest}"/>
            </manifest>
        </jar>
    </target>

    <target name="prepare-dist">
        <delete dir="${dist.stage.dir}" quiet="true"/>
        <mkdir dir="${dist.stage.dir}"/>
        <mkdir dir="${dist.stage.dir}/lib"/>
        <mkdir dir="${dist.stage.dir}/conf"/>
        <mkdir dir="${dist.stage.dir}/bin"/>
    </target>

    <target name="dist" depends="jar,prepare-dist">
        <copy file="${artifact.dir}/${app.name}.jar"
              todir="${dist.stage.dir}"/>

        <copy todir="${dist.stage.dir}/lib">
            <fileset dir="${runtime.lib.dir}" includes="*.jar"/>
        </copy>

        <copy todir="${dist.stage.dir}/conf">
            <fileset dir="src/dist/conf" includes="**/*"/>
        </copy>

        <copy todir="${dist.stage.dir}/bin">
            <fileset dir="src/dist/bin">
                <include name="run.sh"/>
                <include name="run.bat"/>
            </fileset>
        </copy>

        <copy file="README.md" todir="${dist.stage.dir}"/>
        <copy file="LICENSE" todir="${dist.stage.dir}"/>

        <mkdir dir="${dist.dir}"/>
        <delete file="${dist.archive}" quiet="true"/>
        <zip destfile="${dist.archive}">
            <zipfileset dir="${dist.stage.dir}" prefix="${distribution.name}"/>
        </zip>
    </target>

    <target name="clean-dist">
        <delete dir="${dist.stage.parent}" quiet="true"/>
        <delete dir="${dist.dir}" quiet="true"/>
    </target>

</project>
```

Usage commands:

```bash
# Compile and create JAR
ant jar

# Create staging and distribution ZIP
ant dist

# Delete staging and distribution archive
ant clean-dist

# Delete build output, then recreate distribution
ant clean dist

# Create package with passed-in version
ant -Dapp.version=2.4.2 dist
```

This is an illustrative skeleton. For a real project, add the dependency classpath for `javac` if source code uses external libraries; ensure JAR names in the manifest match the files actually copied; and configure runners, configuration files, and metadata according to product requirements.

## 19. Principles for Designing a Maintainable dist Target

- Use a single version property to generate directory and archive names.
- Keep build output, staging, and archives in separate locations.
- Clean staging before copying to prevent old files from slipping into the package.
- Copy only required artifacts and runtime dependencies.
- Separate test libraries and build tools from the release `lib`.
- Place deployment configuration files in `conf` and do not package secrets.
- Place launchers in `bin`, using paths relative to the distribution root.
- Include necessary README, LICENSE, and NOTICE files in the package.
- If using manifest `Class-Path`, ensure relative paths match the archive layout.
- Create the archive from completed staging and delete the old archive before creating a new one.
- Keep a single top-level directory in the archive so extracting does not mix files into the current directory.
- Verify the package by extracting it into a new directory and testing execution.
- Separate the `dist` target from production deployment targets.

## 20. Conclusion

The `dist` target in Apache Ant is where application artifacts, runtime dependencies, configuration, scripts, and documentation are assembled into a stable distribution directory structure. A common organization is creating staging under `build/distribution`, copying the JAR to the root directory, placing dependencies in `lib`, configuration in `conf`, scripts in `bin`, and then creating a ZIP or TAR in the `dist` directory.

The key points are cleaning staging before assembling files, selecting the right runtime components, synchronizing the manifest with copied libraries, and keeping launcher paths relative to the package location. When the `dist` target is clearly separated from compile, test, and deploy, the team can reproduce artifacts, inspect the structure before release, and move the same verified package across environments without depending on a developer's workspace.

## References

- [Apache Ant — Target](https://ant.apache.org/manual/targets.html)
- [Apache Ant — Copy Task](https://ant.apache.org/manual/Tasks/copy.html)
- [Apache Ant — Jar Task](https://ant.apache.org/manual/Tasks/jar.html)
- [Apache Ant — Zip Task](https://ant.apache.org/manual/Tasks/zip.html)
- [Apache Ant — Tar Task](https://ant.apache.org/manual/Tasks/tar.html)
- [Java — JAR Manifest and Class-Path](https://docs.oracle.com/en/java/javase/)
