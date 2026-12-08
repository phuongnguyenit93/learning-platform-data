# Packaging Startup Scripts, Sample Configuration, and Accompanying Documentation

## 1. Components of a Release Package

A Java application may run fine on a development machine because the IDE has configured the classpath, environment variables, and working directory. Recipients of a release artifact need to know which command to run, which JDK to use, where to place configuration, and where to find instructions.

A distribution typically consists of:

- **Application and runtime dependencies**: the main JAR along with JARs required at runtime.
- **Startup scripts**: providing a uniform way to run across supported operating systems.
- **Sample configuration**: listing options that deployers need to set.
- **Documentation**: guides for installation, configuration, startup, upgrading, and troubleshooting.
- **Legal and version information**: license, third-party library notices, changelog, and release metadata when needed.

Apache Ant can assemble these components into a distribution directory and then create a ZIP or TAR archive. Recipients can extract the package and launch the application without knowing the source tree or internal build steps.

## 2. Designing the Release Directory Structure

A clear layout allows scripts and documentation to reference components using relative paths. Example:

```text
myapp-1.0.0/
├── bin/
│   ├── run.sh
│   └── run.bat
├── conf/
│   └── app.properties.example
├── lib/
│   ├── app.jar
│   └── gson-2.11.0.jar
├── docs/
│   ├── INSTALL.md
│   ├── CONFIGURATION.md
│   └── CHANGELOG.md
├── LICENSE
├── NOTICE
└── README.md
```

| Component | Role |
|---|---|
| `bin/` | Scripts to run the application or administrative utilities |
| `conf/` | Configuration external to the JAR |
| `lib/` | Application JAR and runtime dependencies |
| `docs/` | Installation, configuration, and upgrade guides |
| `LICENSE` | Project licensing terms |
| `NOTICE` | Copyright notices or attributions required for distribution |
| `README.md` | Quick introduction and links to detailed guides |

Not every project needs all of the files above. Include only the documentation and metadata that actually apply to the product. If the application has no external dependencies, the `lib/` directory may contain only the main JAR.

Distinguish the source tree from the distribution tree. Directories like `src/main/java`, `build/classes`, and build tool configuration files are inputs or intermediate products. Installers do not need the entire source tree if the product is distributed strictly in binary form.

## 3. Preparing Input Components in the Repository

Team-maintained distribution files can be stored in dedicated directories:

```text
project/
├── build.xml
├── src/
│   └── main/
│       ├── java/
│       └── resources/
├── lib/
│   └── gson-2.11.0.jar
├── dist-src/
│   └── bin/
│       ├── run.sh
│       └── run.bat
├── conf/
│   └── app.properties.example
├── docs/
│   ├── INSTALL.md
│   ├── CONFIGURATION.md
│   └── CHANGELOG.md
├── LICENSE
├── NOTICE
└── README.md
```

Files in `dist-src/`, `conf/`, and `docs/` are inputs for Ant to copy into the distribution. They do not need to live inside the application JAR.

Separate sample configuration from actual deployment configuration. The repository should contain `app.properties.example` with safe illustrative values. Installers copy it to `app.properties` and adjust it for their environment. Files containing passwords, tokens, private keys, or internal secrets should not be placed in the sample package or committed to source control.

## 4. Startup Scripts on Linux and macOS

A POSIX shell script should determine its own location before locating the JAR and configuration file. That way, users can invoke the script from any directory without depending on the current working directory.

Example `dist-src/bin/run.sh`:

```sh
#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
APP_HOME=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)

if [ -n "${JAVA_HOME:-}" ]; then
    JAVA="$JAVA_HOME/bin/java"
else
    JAVA=java
fi

if [ ! -x "$JAVA" ] && [ "$JAVA" != "java" ]; then
    echo "Java executable not found: $JAVA" >&2
    exit 1
fi

APP_JAR="$APP_HOME/lib/app.jar"
APP_CONFIG="$APP_HOME/conf/app.properties"
SAMPLE_CONFIG="$APP_HOME/conf/app.properties.example"

if [ ! -f "$APP_JAR" ]; then
    echo "Application JAR not found: $APP_JAR" >&2
    exit 1
fi

if [ ! -f "$APP_CONFIG" ]; then
    echo "Configuration file not found: $APP_CONFIG" >&2
    echo "Copy $SAMPLE_CONFIG to $APP_CONFIG and edit it first." >&2
    exit 1
fi

exec "$JAVA" \
    "-Dapp.config=$APP_CONFIG" \
    -jar "$APP_JAR" "$@"
```

Points to note:

- `SCRIPT_DIR` is the `bin/` directory; `APP_HOME` is the distribution root directory.
- `JAVA_HOME` allows selecting a specific JDK. If unset, the script uses the `java` command found via `PATH`.
- `exec` replaces the shell process with the JVM, allowing the application's exit code and signals to pass through more directly.
- `"$@"` preserves each argument passed by the user to the script, including arguments with spaces.
- The script checks the JAR and configuration before launching to provide clear error messages.

Mark the script executable before running or packaging on Unix:

```bash
chmod 755 bin/run.sh
./bin/run.sh
```

If the script is stored in Git, you can commit the executable bit so checkouts preserve the permission. When creating an archive on Windows, explicitly check permissions inside the archive; the `.sh` extension does not automatically make a file executable on Linux.

If you want to pass additional JVM options, design a clear configuration rule. Do not use `eval` to execute environment variable contents. A `JAVA_OPTS` string with spaces and shell characters can be parsed differently across shells; if arbitrary options must be supported, define controlled syntax and parsing or use a JVM arguments file per application requirements.

## 5. Startup Scripts on Windows

Windows can use a Command Prompt script with the `.bat` extension. Example `dist-src/bin/run.bat`:

```bat
@echo off
setlocal

set "APP_HOME=%~dp0.."
for %%I in ("%APP_HOME%") do set "APP_HOME=%%~fI"

if defined JAVA_HOME (
    set "JAVA=%JAVA_HOME%\bin\java.exe"
) else (
    set "JAVA=java"
)

set "APP_JAR=%APP_HOME%\lib\app.jar"
set "APP_CONFIG=%APP_HOME%\conf\app.properties"

if not exist "%APP_JAR%" (
    echo Application JAR not found: "%APP_JAR%" 1>&2
    exit /b 1
)

if not exist "%APP_CONFIG%" (
    echo Configuration file not found: "%APP_CONFIG%" 1>&2
    echo Copy app.properties.example to app.properties and edit it first. 1>&2
    exit /b 1
)

"%JAVA%" "-Dapp.config=%APP_CONFIG%" -jar "%APP_JAR%" %*
exit /b %ERRORLEVEL%
```

`%~dp0` is the directory containing the batch file. From there, the script resolves the distribution root directory. `setlocal` scopes environment variables to the script, avoiding leftover changes in the calling Command Prompt window.

`%*` forwards received arguments to the application. If the application needs to accept arguments with complex quoting rules, test with Command Prompt and real-world Windows invocations. Do not concatenate user values into another command string yourself.

Both scripts should provide the same core behavior: select Java, locate the application directory, check required inputs, and launch the same JAR with the same configuration file. Differences in path separators and shell syntax remain contained in each script.

## 6. External Sample Configuration

Example `conf/app.properties.example`:

```properties
# Application configuration template.
# Copy this file to app.properties and adjust values for your environment.

app.name=My Application
app.environment=development
server.host=127.0.0.1
server.port=8080
logging.level=INFO
data.directory=../data
```

The application can read the configuration file path from the `app.config` system property, passed by the script using `-Dapp.config=...`. In Java, you can read the system property and load the file as follows:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

public final class AppConfig {
    private AppConfig() {
    }

    public static Properties load() throws Exception {
        String configuredPath = System.getProperty("app.config");
        if (configuredPath == null || configuredPath.isBlank()) {
            throw new IllegalStateException(
                "Missing required system property: app.config");
        }

        Path path = Path.of(configuredPath);
        if (!Files.isRegularFile(path)) {
            throw new IllegalStateException(
                "Configuration file does not exist: " + path);
        }

        Properties properties = new Properties();
        try (InputStream input = Files.newInputStream(path)) {
            properties.load(input);
        }
        return properties;
    }
}
```

This example uses `Properties.load(InputStream)`, which reads the traditional Java Properties format with ISO-8859-1 encoding rules and Unicode escapes. If the file needs to store Vietnamese or Unicode characters directly, choose explicit UTF-8 reading, such as `Files.newBufferedReader(path, StandardCharsets.UTF_8)` combined with `Properties.load(Reader)`, and document that encoding clearly in the configuration guide.

Configuration external to the JAR allows changing the port, log level, or data directory without rebuilding the application. When upgrading, keep the existing `app.properties` file and compare it against the new version's sample file to add new keys. Startup scripts should never silently overwrite a configuration file already edited by the deployer.

## 7. Writing Accompanying Documentation

Release documentation should guide users in task order:

- **README.md** introduces the product, version, main features, required JDK, and quick start. README links to detailed guides.
- **INSTALL.md** describes package extraction, directory structure, script execution permissions, Java selection, and steps to create the real configuration.
- **CONFIGURATION.md** lists each key in `app.properties`, its meaning, value type, default value, and valid range.
- **CHANGELOG.md** records changes by version, especially configuration changes affecting upgrades.

Sample installation guide excerpt:

```markdown
# Installing My Application

## Requirements

- A JDK compatible with the release version.
- Read permission on the installation directory and write permission on data directories used by the application.

## Preparation

1. Copy the sample configuration file conf/app.properties.example to conf/app.properties.
2. Edit the values in conf/app.properties.
3. Verify Java with the command java -version.

## Startup

On Linux or macOS:

    chmod 755 bin/run.sh
    ./bin/run.sh

On Windows:

    bin\run.bat

## Upgrading

- Back up configuration files and data before replacing the version.
- Keep conf/app.properties.
- Read CHANGELOG and compare the new version's sample configuration.
- Only add or change configuration keys as instructed.
```

Configuration documentation should include a table like:

| Key | Meaning | Example | Notes |
|---|---|---|---|
| `app.environment` | Runtime environment | `production` | Choose per environment |
| `server.host` | Bind address | `0.0.0.0` | Open only on required interfaces |
| `server.port` | Service port | `8080` | Must not already be in use by another process |
| `logging.level` | Log level | `INFO` | Choose per operational policy |
| `data.directory` | Data directory | `../data` | Requires appropriate write permission |

Values in the table are examples. Real documentation must match the keys the application actually reads; do not include illustrative keys in production configs if the code does not support them.

## 8. Packaging the Distribution With Ant

Ant can create the distribution directory using `mkdir`, `copy`, `fileset`, `chmod`, and `zip` tasks. The example below assumes the `jar` target has created `build/lib/app.jar`, dependency JARs reside in `lib/`, and scripts and documentation are in the source tree as structured above.

```xml
<project name="myapp" default="package-release" basedir=".">
    <property name="app.version" value="1.0.0"/>
    <property name="build.dir" value="build"/>
    <property name="dist.dir"
              value="${build.dir}/distribution/myapp-${app.version}"/>
    <property name="release.dir" value="${build.dir}/releases"/>

    <!-- Project compile and jar targets are declared in the corresponding build section. -->

    <target name="stage-distribution" depends="jar">
        <delete dir="${dist.dir}"/>

        <mkdir dir="${dist.dir}/bin"/>
        <mkdir dir="${dist.dir}/conf"/>
        <mkdir dir="${dist.dir}/lib"/>
        <mkdir dir="${dist.dir}/docs"/>

        <copy file="${build.dir}/lib/app.jar"
              todir="${dist.dir}/lib"/>

        <copy file="lib/gson-2.11.0.jar"
              todir="${dist.dir}/lib"/>

        <copy todir="${dist.dir}/bin">
            <fileset dir="dist-src/bin"/>
        </copy>

        <copy file="conf/app.properties.example"
              todir="${dist.dir}/conf"/>

        <copy todir="${dist.dir}/docs">
            <fileset dir="docs"/>
        </copy>

        <copy file="README.md" todir="${dist.dir}"/>
        <copy file="LICENSE" todir="${dist.dir}"/>
        <copy file="NOTICE" todir="${dist.dir}"/>
    </target>

    <condition property="is.unix">
        <os family="unix"/>
    </condition>

    <target name="set-launcher-permissions"
            depends="stage-distribution"
            if="is.unix">
        <chmod file="${dist.dir}/bin/run.sh" perm="755"/>
    </target>

    <target name="package-release"
            depends="set-launcher-permissions">
        <mkdir dir="${release.dir}"/>

        <zip destfile="${release.dir}/myapp-${app.version}.zip">
            <zipfileset dir="${dist.dir}"
                        prefix="myapp-${app.version}"/>
        </zip>
    </target>
</project>
```

The targets perform these steps:

1. `stage-distribution` recreates the build-managed staging directory and copies components into the right locations.
2. `set-launcher-permissions` runs on Unix systems to set execute permission on `run.sh`. On other operating systems, the target is skipped.
3. `package-release` creates a ZIP with a top-level directory bearing the product name and version.

The `delete` task in the example only deletes the staging directory under `build/`, which is a regenerated intermediate product. Do not store actual deployment configuration or user data in this staging directory. If the project uses a distribution directory containing user-managed data, use a new build directory or clean only files owned by Ant.

Paths in the example are relative to the project's `basedir`. If the project has multiple modules or runs Ant from another directory, declare root paths explicitly and avoid relying on the shell's current working directory.

If both ZIP and TAR.GZ need to be released, use Ant's `tar` and `gzip` tasks. Verify executable permissions and archive structure after creation, especially when artifacts are built on Windows for installation on Linux.

## 9. Keeping Scripts, Configuration, and JARs Consistent

A common deployment mistake is having a script point to one path while Ant copies the JAR or configuration to a different location. Agree on a single layout and use it across the build file, scripts, and documentation.

| Component | Path in distribution |
|---|---|
| Linux/macOS script | `bin/run.sh` |
| Windows script | `bin/run.bat` |
| Main JAR | `lib/app.jar` |
| Dependency | `lib/gson-2.11.0.jar` |
| Actual configuration | `conf/app.properties` |
| Sample configuration | `conf/app.properties.example` |

If the JAR manifest declares dependencies using relative paths, those paths are resolved from the main JAR's location. With the layout above, `lib/app.jar`'s manifest can reference `gson-2.11.0.jar` because both files reside in `lib/`.

Scripts should compute `APP_HOME` from the script's location and pass an absolute configuration path to the JVM. This prevents running the script from another directory from causing the application to look for the wrong config file.

Do not rely on environment variables present only on the build machine to locate runtime dependencies. Every required JAR must reside inside the distribution or be explicitly documented as provided by the deployment environment.

## 10. Preserving Configuration and Data During Upgrades

Actual configuration usually differs across development, staging, and production. Therefore, deployment configuration should be managed independently from binary artifacts.

When releasing a new version:

1. Keep a backup of the active configuration and data.
2. Extract the new artifact into a new version directory or staging directory.
3. Compare the new `app.properties.example` against the current `app.properties`.
4. Add new keys as instructed and verify values.
5. Run checks before switching traffic or replacing the active version.
6. Maintain a fallback path to the previous version's artifact and configuration per operational policy.

Do not let packaging targets automatically delete or overwrite real configuration. Staging targets can create a clean new directory, but installing into a running environment needs a separate procedure with strict control over which files are replaced.

If configuration has breaking changes, state them clearly in the changelog and upgrade guide. If keys have been removed, explain how to migrate instead of silently ignoring them.

## 11. Verifying the Release Package After Creation

After Ant creates the archive, confirm required components are present:

```bash
jar tf build/distribution/myapp-1.0.0/lib/app.jar
unzip -l build/releases/myapp-1.0.0.zip
```

You can inspect the JAR manifest contents:

```bash
unzip -p build/distribution/myapp-1.0.0/lib/app.jar META-INF/MANIFEST.MF
```

Also verify:

- Both `run.sh` and `run.bat` are in the archive.
- Scripts reference `lib/app.jar` and `conf/app.properties` accurately.
- Sample configuration file is in `conf/`.
- README, installation guide, configuration guide, changelog, and license info are present as required.
- All runtime dependencies are copied and paths match the manifest.
- `run.sh` retains executable permission inside the archive when releasing for Unix.
- The archive has a top-level directory and version name following conventions.
- There are no actual configuration files, secrets, logs, caches, or temporary files from the build machine.

Final verification should be performed with the actual artifact extracted into a clean directory, without relying on the source tree. Test launching via the corresponding script on supported operating systems. This catches dependencies accidentally supplied by an IDE or local classpath.

## 12. Common Mistakes

### Script Only Runs When Invoked From the Project Directory

The script is using relative paths based on the current working directory. Determine the script directory using `%~dp0` on Windows or `dirname "$0"` on Unix and derive `APP_HOME`.

### Java Not Found

Check `JAVA_HOME`, `PATH`, and supported JDK versions. The script should report a clear error if `JAVA_HOME` points to a non-existent location.

### Configuration File Not Found

Ensure the installer has copied the sample file to the actual configuration file. Document this step clearly in INSTALL and do not let the script overwrite existing configuration.

### Runs on Development Machine but Missing Libraries on Release

The IDE classpath or a local directory may be providing dependencies. Check the manifest, the `lib/` directory, and test running the artifact after extracting it to a clean directory.

### Unix Script Lacks Execute Permission

Set the executable bit in Git or use `chmod 755` during staging. Confirm file permissions inside the archive on a Unix environment.

### Configuration File Has Wrong Encoding

Standardize the encoding across documentation and config-reading code. For Java Properties, distinguish `Properties.load(InputStream)` from `Properties.load(Reader)` to avoid Unicode character issues.

### Upgrade Wipes Configuration

Do not copy the sample file over the real configuration file on every release. Distribute only the `.example` file; instruct operators to back up and merge changes.

### Archive Contains Extra Files or Missing Documentation

Use an explicit input list for the distribution and inspect archive contents. Avoid copying the entire repository into the release package with an overly broad fileset.

## 13. Principles for Maintaining Release Packages

- Keep the distribution layout stable across versions so scripts and guides do not break unnecessarily.
- Package the JAR, runtime dependencies, launchers, sample configuration, and documentation as parts of a single artifact.
- Resolve paths from the script's location instead of assuming the user is in the installation directory.
- Set execute permission on Unix scripts and verify that permission inside the archive.
- Separate sample configuration from real configuration; never package secrets.
- Specify minimum JDK, launch commands, config files, and upgrade procedures clearly.
- Keep dependency licenses and notices as required for distribution.
- Create archives from a clean staging directory and verify by extracting and test-running.
- Use the same Ant target to produce reproducible artifacts for developers and CI.

A release package is easy to use when the recipient gets the JAR, dependencies, scripts, sample configuration, and documentation in a consistent layout. Ant handles building the layout and creating the archive; scripts resolve Java, application paths, and configuration; documentation explains installation and upgrading. When these parts are managed together, artifacts can be verified and deployed independently of the development environment.
