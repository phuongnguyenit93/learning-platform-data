# Maven Wrapper: Purpose and Relationship to Local Maven Installations

## 1. What Problem Does Maven Wrapper Solve?

In Java projects using Maven, the `mvn` command typically points to the **Apache Maven installed on the machine and found via PATH**. Two developers may have two different Maven versions installed; a CI runner may have a third version. This causes discrepancies when Maven, plugins, or project configuration depend on version-specific behavior.

**Maven Wrapper** is a set of scripts bundled with the project source code: `mvnw` for Linux/macOS and `mvnw.cmd` for Windows. Instead of relying on whatever Maven installation exists in PATH, the scripts use **the Maven version specified by the project** in `.mvn/wrapper/maven-wrapper.properties`. If that distribution is not yet in the Wrapper's cache, the script downloads and extracts it before executing the supplied Maven goals.

Therefore, when a project already includes the Wrapper, someone newly cloning the project can run builds **without installing Maven system-wide**. A suitable Java environment for Maven and the project is still required, along with a download tool/network connectivity during initialization if the distribution is not yet cached.

## 2. How Does `mvn` Differ from `mvnw`?

| Aspect | `mvn` | `./mvnw` or `mvnw.cmd` |
| --- | --- | --- |
| Where does the command get Maven? | Pre-installed Maven found by the shell via PATH. | Maven configured by the Wrapper of the **current project**. |
| Must Maven be pre-installed on the machine? | Yes, to invoke `mvn`. | No, if the project has the complete Wrapper files and download/runtime prerequisites are met. |
| How is the version chosen? | Whichever installation is invoked from PATH. | The `distributionUrl` property in `.mvn/wrapper/maven-wrapper.properties`. |
| Automatically downloads needed Maven? | Normally no. | Yes, when the configured distribution is not yet cached. |
| Build goals and phases? | `mvn clean verify`. | `./mvnw clean verify` runs the same `clean` and `verify` goals. |
| Impact on machine-installed Maven? | Uses that installation directly. | Does not upgrade, uninstall, or replace Maven in PATH. |

**Concrete scenario:** machine A has Maven 3.8.x installed, machine B has Maven 3.9.x; the project configures the Wrapper to download Maven 3.9.9 (example version). Running `mvn -version`, the two machines may display two different versions. Standing at the project root and running `./mvnw -version` (or `.\mvnw.cmd -version` on Windows), both converge on Maven 3.9.9 once the Wrapper prepares that distribution. Java version, operating system, and other factors may still differ.

**Common misconception:** if a machine already has Maven 3.9.9 installed globally, the Wrapper **does not automatically reuse that system-wide installation directory**. It manages its own distribution according to the Wrapper's configuration and cache.

## 3. Where Are the Wrapper Files Located?

Example project structure after initializing an `only-script` Wrapper:

```text
my-app/
├── pom.xml
├── mvnw
├── mvnw.cmd
├── .mvn/
│   └── wrapper/
│       └── maven-wrapper.properties
└── src/
    └── ...
```

- `mvnw`: shell script for Linux/macOS.
- `mvnw.cmd`: script for Windows.
- `.mvn/wrapper/maven-wrapper.properties`: declares the Maven distribution URL and related properties.
- `pom.xml`: remains the Maven project configuration (dependencies, plugins, modules...). The Wrapper does not replace `pom.xml`.

Additional files **depend on the Wrapper type**. For instance, `bin` may include `.mvn/wrapper/maven-wrapper.jar`; `source` may include `.mvn/wrapper/MavenWrapperDownloader.java`. With `only-script` (the default in the current Apache Maven Wrapper Plugin), those two files are not needed.

In team workflows, commit the scripts and properties file to Git. With `bin`, commit the Wrapper JAR as well if that distribution choice requires it. If Wrapper files are missing, a fresh clone may fail to run `mvnw`.

## 4. How Does the Wrapper Select and Run a Maven Version?

Basic flow when running `./mvnw clean verify`:

1. The Wrapper script at the project root reads `.mvn/wrapper/maven-wrapper.properties`.
2. The Wrapper identifies `distributionUrl` — the URL of the required Maven distribution.
3. If that Maven version is not yet prepared in cache, the Wrapper downloads and extracts it. Under typical configuration, distributions are stored under `~/.m2/wrapper/dists`; location may vary with environment configuration.
4. The Wrapper invokes Maven from the selected distribution, forwarding the arguments `clean verify`.
5. Maven reads `pom.xml`, resolves plugins/dependencies, and executes the lifecycle like a standard Maven run.

Example main content of `.mvn/wrapper/maven-wrapper.properties`:

```properties
distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.zip
```

This is an **illustrative URL for Maven 3.9.9**, which does not imply 3.9.9 is the latest version. Normally, the team chooses a Maven version suited to the project, verifies the official URL, and commits the change to Git.

There are two cache locations easily confused:

- `~/.m2/wrapper/dists`: where the Wrapper stores downloaded **Maven distributions**.
- `~/.m2/repository`: local repository for **dependency/plugin artifacts** used by Maven.

Having Maven in the Wrapper cache does not mean every library is already in the local repository. A build may still need network access to download dependencies or plugins.

## 5. Generating a Wrapper for an Existing Project

At the **initial Wrapper creation** stage, the person setting it up needs a working `mvn` command to invoke the Maven Wrapper Plugin. From the root directory containing `pom.xml`, run:

```bash
mvn -N wrapper:wrapper -Dmaven=3.9.9
```

Explanation:

- `-N` / `--non-recursive`: executes the goal at the root project without recursing into submodules; useful for multi-module projects.
- `wrapper:wrapper`: goal of Apache Maven Wrapper Plugin that generates or updates Wrapper files.
- `-Dmaven=3.9.9`: instructs the Wrapper to use Maven 3.9.9; this is **separate** from the Maven version running the initialization command.
- If `-Dmaven` is omitted, the plugin usually defaults to the version of Maven executing the goal. Therefore, specify the version deliberately.

You can specify the plugin version explicitly for reproducible initialization, for example:

```bash
mvn -N org.apache.maven.plugins:maven-wrapper-plugin:3.3.4:wrapper -Dmaven=3.9.9 -Dtype=only-script
```

The second command requests Maven Wrapper Plugin 3.3.4, generates an `only-script` Wrapper, and selects Maven 3.9.9. **The Wrapper Plugin version (3.3.4) is distinct from the Maven version downloaded/run by the Wrapper (3.9.9)**.

Afterward, verify and commit `mvnw`, `mvnw.cmd`, `.mvn/wrapper/maven-wrapper.properties` (and any extra files required by the chosen Wrapper type). On Linux/macOS, if the script lacks execute permission, run `chmod +x mvnw` and ensure Git records the executable bit.

## 6. Using the Wrapper on Clone, Development, and CI

In the project root directory that already has a Wrapper:

**Linux/macOS (shell):**

```bash
./mvnw -version
./mvnw clean verify
```

**Windows PowerShell:**

```powershell
.\mvnw.cmd -version
.\mvnw.cmd clean verify
```

`-version` checks which Maven is actually running. With the example configuration above, the expected Maven version is `3.9.9`; details on Java, OS, and paths may vary across machines. Compare with `mvn -version` if you want to see the difference between the system-wide Maven and the Wrapper-selected Maven.

In Linux CI, you can run:

```bash
./mvnw -B -ntp verify
```

Here `-B` enables batch mode for CI and `-ntp` reduces download progress output. CI needs to supply a suitable JDK and network/cache configuration. Invoking the Wrapper explicitly in the pipeline also prevents CI from accidentally using a pre-installed Maven.

A sound team workflow:

1. Project maintainers select a Maven version, generate the Wrapper, and commit the files.
2. New team members clone the repo, prepare the JDK, and run the Wrapper script matching their OS.
3. CI likewise invokes the Wrapper from the repo.
4. When upgrading Maven is needed, the team updates the Wrapper version in a controlled manner, tests the build, and commits the update.

## 7. Maven Wrapper Types and Practical Meaning

Apache Maven Wrapper Plugin supports several bootstrap modes:

| Type | Main mechanism | When worth considering |
| --- | --- | --- |
| `only-script` | Scripts download the Maven distribution directly using OS tools; no `maven-wrapper.jar`. | Lightweight default for new projects; requires a suitable download tool on the first run. |
| `script` | Scripts download the Wrapper helper JAR if needed, then use the JAR to prepare Maven. | Want the JAR-based Wrapper mechanism without committing a binary upfront. |
| `bin` | Includes `maven-wrapper.jar` directly in the repo. | Want to avoid downloading the Wrapper JAR separately, while accepting binary file management. |
| `source` | Includes Java source to download the Wrapper JAR. | Need a Java-source fallback to download the JAR in certain environments. |

Do not assume every project with a Wrapper must contain `maven-wrapper.jar`. Check the Wrapper type in use and actual file layout. To explicitly choose a type when creating/updating, pass `-Dtype=only-script`, `-Dtype=script`, `-Dtype=bin`, or `-Dtype=source`.

## 8. What the Wrapper Guarantees—and What It Does Not

The Wrapper **standardizes the Maven version executed**. However, for reproducible builds, you must also control:

- **JDK:** The Wrapper does not lock or install Java. The Java version used typically depends on `JAVA_HOME`, runtime environment, and tool configuration. Projects can use Maven Enforcer, Maven Toolchains, or CI configuration to enforce the JDK.
- **Dependencies and plugins:** declarations and versions belong to `pom.xml`, parent POMs, BOMs, repositories, and related settings. Avoid uncontrolled dynamic/snapshot versions when stable builds are desired.
- **Download environment:** the first run may require Internet or an internal proxy/repository; subsequent builds may still need to download dependencies/plugins. A populated Wrapper cache does not guarantee full offline capability.
- **User configuration:** `settings.xml`, mirrors, proxies, credentials, and other Maven settings can still affect the build.
- **IDE:** An IDE may use its own Maven installation unless configured to use the Wrapper. Inspect the IDE's Maven settings and compare with CLI commands.

To strengthen download trust, Maven Wrapper supports `distributionSha256Sum` (and `wrapperSha256Sum` where applicable for the Wrapper JAR). Populate only SHA-256 checksums verified from a trusted source; do not enter placeholder or guessed checksums. In enterprise infrastructure, you can configure download URLs pointing to approved repositories/mirrors.

## 9. Common Errors and How to Check

| Symptom | Causes to check | How to handle |
| --- | --- | --- |
| `mvn` works, but `./mvnw` reports file not found | In the wrong directory, or the repo lacks the scripts. | Navigate to the project root and verify the Wrapper files were committed/cloned. |
| `./mvnw: Permission denied` on Linux/macOS | The script lacks execute permission. | `chmod +x mvnw`; save the executable bit in Git. |
| `mvn` and `./mvnw` show different versions | The two commands resolve Maven from two different sources. | Check `mvn -version`, `./mvnw -version`, and `distributionUrl`; this may be expected behavior. |
| Wrapper fails while downloading Maven | Wrong URL, offline machine, blocked proxy/TLS, or unreachable download source. | Check `distributionUrl`, connectivity, and the environment's proxy/repository settings. |
| Wrapper finds Maven, but the build still fails | Incompatible JDK, plugin/dependency errors, unreachable repository, or code errors. | Read the Maven log and `java -version`; distinguish Wrapper startup errors from project build errors. |
| Running offline immediately after cloning fails | Maven distribution or artifacts are not yet cached. | Populate the required caches before running offline; do not assume the Wrapper downloaded everything. |

For deeper diagnostics, you can enable `MVNW_VERBOSE=true` per Apache Maven Wrapper documentation. Avoid putting proxy/repository passwords into committed files; use the environment's secrets management.

## 10. Comprehension Self-Check

1. The project sets `distributionUrl` to Maven 3.9.9, and the machine has Maven 3.8.x installed. Which version does `mvn verify` use? **Whichever Maven the shell finds via PATH (here, 3.8.x)**. Which version does `./mvnw verify` use? **3.9.9 per the Wrapper**.
2. Uninstall global Maven and clone a project with a fully committed Wrapper: can it still build? **Yes, if** a compatible JDK and download/runtime conditions are met; run `mvnw` or `mvnw.cmd`.
3. Only `pom.xml` is committed without `mvnw`, `mvnw.cmd`, and properties: can a new teammate automatically use the Wrapper? **You cannot invoke the Wrapper from files that are not present**.
4. Does the Wrapper pinning Maven 3.9.9 mean every machine will use the same JDK and produce identical output bytecode? **No**. The Wrapper handles only the Maven version; JDK, dependencies, plugins, and build environment must still be managed separately.

## Official Documentation

- [Apache Maven Wrapper — overview, usage, changing versions, checksums](https://maven.apache.org/tools/wrapper/)
- [Apache Maven Wrapper Plugin — Usage and distribution types](https://maven.apache.org/tools/wrapper/maven-wrapper-plugin/usage.html)
- [Apache Maven Wrapper Plugin — parameters of goal wrapper:wrapper](https://maven.apache.org/tools/wrapper/maven-wrapper-plugin/wrapper-mojo.html)
