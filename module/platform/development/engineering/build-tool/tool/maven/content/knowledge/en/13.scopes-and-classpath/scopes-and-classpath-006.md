# Maven `system` scope, local machine paths, and portability limitations

In Maven, **`scope=system`** is a special way of declaring a dependency: instead of asking Maven to find an artifact by coordinates from local/remote repositories, you provide the **path to an existing JAR file on the machine running the build** via `<systemPath>`. This used to be common with commercial libraries, pre-installed SDKs, or a JAR that a team had not yet published to a repository.

Condensed example:

```xml
<dependency>
    <groupId>org.example.vendor</groupId>
    <artifactId>vendor-sdk</artifactId>
    <version>1.0.0</version>
    <scope>system</scope>
    <systemPath>${project.basedir}/../vendor-lib/vendor-sdk.jar</systemPath>
</dependency>
```

**This is an XML snippet inside `<dependencies>` of a POM**, not an entire POM. Maven simply uses the file at the interpolated path; it **does not download this JAR from Maven Central or a repository manager**, even though `groupId:artifactId:version` looks like normal Maven coordinates.

Apache Maven still documents `system` scope, yet **discourages using it** because it locks the build to a local path, reduces portability, and makes artifact management difficult. A better long-term approach is to **place properly licensed libraries into a managed Maven repository**, then declare the dependency as `compile`, `provided`, `runtime`, or `test` as appropriate.

This lesson aims to explain the exact mechanics of `system`, walk through a Java 17 example that compiles and runs, identify how builds break across CI/Windows/Linux/containers, and show how to migrate away from `systemPath` without dropping critical dependencies.

## 1. What does scope determine?

A Maven dependency carries metadata such as `groupId`, `artifactId`, `version`, `type`, `classifier`, and `scope`. Scope determines how the dependency participates in classpaths and whether it propagates along transitive dependency relationships.

| Scope | Core meaning | How is the JAR sourced? |
| --- | --- | --- |
| `compile` (default) | Usually needed at compile time and runtime; can propagate transitively. | Maven resolves the artifact from repositories/reactor. |
| `provided` | Needed at compile/test time, while the JDK/container is expected to supply it at runtime; does not propagate transitively. | Normally still resolves the artifact by repository coordinates. |
| `runtime` | Not needed for main compile, yet needed when running or testing. | Maven resolves by repository coordinates. |
| `test` | For test compile/test execution; not propagated to consumers. | Maven resolves by repository coordinates. |
| **`system`** | Uses a specified local file, intended for special legacy scenarios; does not rely on repositories. | **The exact file at `systemPath`.** |
| `import` | Used only for `bom`-style POMs inside `dependencyManagement`. | Imports a list of managed dependencies, not a regular JAR. |

Some Maven documentation describes `system` as close to `provided` in that the dependency is not distributed in the usual way; dependency mechanism documentation also notes that system libraries may be required for compilation and execution. Do not infer that Maven will **automatically copy or bundle** that JAR into the product. In practice, check plugin classpaths and how the application is packaged/launched; the hands-on section below explicitly passes the JAR to `java -cp`.

**The exact definition of `system` is selecting a local artifact source and defining how the scope participates in dependency resolution**, not an instruction to "embed the JAR into the app file." If you want a fat JAR, WAR, or distribution, configure an appropriate packaging plugin and inspect the output contents.

## 2. Four parts of a `system` dependency

In a Maven POM, a system dependency normally has:

```xml
<dependency>
    <groupId>org.example.vendor</groupId>
    <artifactId>vendor-sdk</artifactId>
    <version>1.0.0</version>
    <scope>system</scope>
    <systemPath>${project.basedir}/../vendor-lib/vendor-sdk.jar</systemPath>
</dependency>
```

- **`groupId` and `artifactId`**: logical names identifying the dependency in the Maven model.
- **`version`**: the version label you attach to the dependency; it **does not turn the path into a repository artifact** and does not make Maven download the JAR over the network.
- **`scope=system`**: instructs Maven to use a file path instead of standard repository resolution.
- **`systemPath`**: path to the pre-supplied JAR. Maven validates the path and target file; a missing file causes build/model validation failure.

For system dependencies, **`<systemPath>` is only valid when scope is `system`**. Do not leave `systemPath` behind after switching scope to `compile` or `provided`: remove that element.

The `systemPath` **must resolve to an absolute path after interpolation**. For example:

```xml
<systemPath>C:/sdk/vendor/vendor-sdk.jar</systemPath>
```

may be an absolute path on one Windows machine, yet does not exist on Linux/macOS. The form:

```xml
<systemPath>${project.basedir}/../vendor-lib/vendor-sdk.jar</systemPath>
```

uses `project.basedir` (the Maven project directory containing the current POM) to form an absolute path on the build machine. That **avoids hardcoding drive letters or usernames**, yet **does not make the dependency fully portable**: the file must still exist in the exact relative layout and be provisioned to every machine/runner.

### What happens if the JAR is not at that path?

Maven **does not fall back to a JAR in `~/.m2/repository`**, does not query Maven Central, and does not search elsewhere by the name `vendor-sdk`. Errors typically report things like "file at systemPath does not exist or is invalid", "systemPath must specify an absolute path", or validation warnings, depending on the Maven version and mistake.

By contrast, with normal scopes, Maven resolves artifacts by coordinates across the reactor, local repository, and configured remote repositories according to Maven Resolver rules.

## 3. Why `groupId`/`version` cannot rescue portability

Compare two machines:

```text
Machine A:
    /workspace/legacy-system-demo/
        app/pom.xml
        vendor-lib/vendor-sdk.jar    <-- present
    Result: Maven reads the JAR in place

Machine B/CI:
    /workspace/legacy-system-demo/
        app/pom.xml
        vendor-lib/                  <-- empty
    Result: Maven cannot find the required file
```

Even if:

```xml
<groupId>org.example.vendor</groupId>
<artifactId>vendor-sdk</artifactId>
<version>1.0.0</version>
```

matches the coordinates of a JAR previously installed in the Maven cache, `system` still mandates **the local path**. Therefore, "it worked on my machine" does not prove CI can build it.

Another facet is **version control**. If developers A and B both have a file named `vendor-sdk.jar` with different bytecode contents, the same POM can compile or behave differently even though the XML version never changed. Maven does not automatically use repository checksums/metadata to ensure consistency for files declared via `systemPath`.

Portability here has at least three layers:

1. **Path:** does the file exist at the exact location on the build machine?
2. **Contents:** does the file have the exact version, checksum, license, and compatible API?
3. **Distribution:** is the file delivered validly to where the application runs or gets packaged?

Fixing the first layer with `${project.basedir}` does not solve the remaining two layers.

## 4. Runnable example: creating a local JAR and declaring `system`

This example uses **JDK 17 or newer** to build a small JAR library, then writes a Maven application depending on it via `system`. All values in the lesson are simulated and contain no proprietary SDKs or real secrets.

### 4.1. Directory layout

```text
legacy-system-demo/
├── vendor-src/
│   └── org/example/vendor/
│       └── VendorGreeting.java
├── vendor-classes/              (created by javac)
├── vendor-lib/
│   └── vendor-sdk.jar           (created by jar)
└── app/
    ├── pom.xml
    └── src/main/java/org/example/app/
        └── App.java
```

`vendor-sdk.jar` is placed **outside the `app` Maven project**, avoiding a common warning when `systemPath` points directly to a JAR inside the project directory itself. This layout is **strictly for learning**, not a long-term solution: an external sibling file can still be missing when checking out only the module or running CI.

### 4.2. Creating directories

Linux/macOS, from the parent directory where you want to create the example:

```bash
mkdir -p legacy-system-demo/vendor-src/org/example/vendor
mkdir -p legacy-system-demo/vendor-classes
mkdir -p legacy-system-demo/vendor-lib
mkdir -p legacy-system-demo/app/src/main/java/org/example/app
cd legacy-system-demo
```

Windows PowerShell, from the parent directory where you want to create the example:

```powershell
New-Item -ItemType Directory -Force -Path "legacy-system-demo/vendor-src/org/example/vendor" | Out-Null
New-Item -ItemType Directory -Force -Path "legacy-system-demo/vendor-classes" | Out-Null
New-Item -ItemType Directory -Force -Path "legacy-system-demo/vendor-lib" | Out-Null
New-Item -ItemType Directory -Force -Path "legacy-system-demo/app/src/main/java/org/example/app" | Out-Null
Set-Location legacy-system-demo
```

`vendor-classes` and `vendor-lib` start empty. The `jar` command will create the JAR after compiling the vendor source.

### 4.3. Writing the external non-Maven library code

File `vendor-src/org/example/vendor/VendorGreeting.java`:

```java
package org.example.vendor;

public final class VendorGreeting {
    private VendorGreeting() {
    }

    public static String text(String name) {
        return "Hello, " + name + " (vendor)!";
    }
}
```

This is a Java 17+ class that compiles standalone with no dependencies outside the JDK.

From `legacy-system-demo`, compile the class and create the JAR:

```bash
javac -d vendor-classes vendor-src/org/example/vendor/VendorGreeting.java
jar --create --file vendor-lib/vendor-sdk.jar -C vendor-classes .
```

These commands work similarly in PowerShell when `javac` and `jar` are on `PATH`. Once successful, the JAR contains `org/example/vendor/VendorGreeting.class`. You can verify with:

```bash
jar --list --file vendor-lib/vendor-sdk.jar
```

The output of `jar --list` may include a manifest and directory entries; do not assume a fixed line order. What matters is the `org/example/vendor/VendorGreeting.class` entry.

When working with a real SDK, do not rebuild the JAR or alter vendor-provided files if licensing or integrity controls forbid it. This example creates a dummy class so learners can practice without relying on any company's proprietary files.

### 4.4. Application POM: `app/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.demo</groupId>
    <artifactId>system-scope-app</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.example.vendor</groupId>
            <artifactId>vendor-sdk</artifactId>
            <version>1.0.0</version>
            <scope>system</scope>
            <systemPath>${project.basedir}/../vendor-lib/vendor-sdk.jar</systemPath>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Breakdown:

- The Maven project root in this example is **`app`**, not `legacy-system-demo`. Use `mvn -f app/pom.xml ...` when running from the parent root to select the right POM.
- `${project.basedir}` resolves to the absolute path of `legacy-system-demo/app`.
- `/../vendor-lib/vendor-sdk.jar` locates the JAR in the sibling directory next to `app`.
- Maven obtains `org.example.vendor:vendor-sdk:1.0.0` from **the file at `systemPath`**, without resolving it from repositories.
- The compiler plugin can use `VendorGreeting` when compiling `App.java`.
- `<packaging>jar</packaging>` is the application's packaging type; **it does not mean the vendor JAR is embedded inside the application JAR**.

Maven may emit warnings about `system` dependencies or paths depending on Maven version and layout. That is a signal to change how artifacts are managed in a real project; do not ignore warnings merely because compilation succeeds.

### 4.5. Application code: `app/src/main/java/org/example/app/App.java`

```java
package org.example.app;

import org.example.vendor.VendorGreeting;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println(VendorGreeting.text("Maven"));
    }
}
```

The line `import org.example.vendor.VendorGreeting` shows the app source **directly uses the API** from the vendor JAR. The compiler must find that class on the compile classpath. Without an appropriate classpath, errors like `package org.example.vendor does not exist` will occur.

### 4.6. Building and running the application

From `legacy-system-demo` (which already contains the vendor JAR built in section 4.3):

```bash
mvn -version
mvn -B -ntp -f app/pom.xml clean package
```

If the machine has a compatible JDK/Maven and can download required Maven plugins, the build succeeds and creates the app JAR in `app/target`. **Full Maven logs** depend on plugin versions, caches, and environment, so do not expect a fixed verbatim log.

Run the program by **putting both the application's class directory and the vendor JAR on the runtime classpath**.

Linux/macOS:

```bash
java -cp "app/target/classes:vendor-lib/vendor-sdk.jar" org.example.app.App
```

Windows PowerShell:

```powershell
java -cp "app\target\classes;vendor-lib\vendor-sdk.jar" org.example.app.App
```

**Exact stdout of the Java program** after running properly:

```text
Hello, Maven (vendor)!
```

The classpath entry separator on Linux/macOS is `:`, while on Windows it is `;`. When running a real app from its JAR, prepare an appropriate manifest/launcher/classpath or packaging setup. This example uses `target/classes` and a separate JAR to avoid the misconception that `mvn package` automatically packs every dependency into `system-scope-app-1.0.0.jar`.

## 5. What happens when the JAR is moved or deleted?

Suppose the JAR lives at:

```text
legacy-system-demo/vendor-lib/vendor-sdk.jar
```

Then you rename `vendor-lib`, check out only `app` on another machine, or CI fails to create `vendor-sdk.jar`. When you run:

```bash
mvn -B -ntp -f app/pom.xml clean package
```

Maven cannot use the system dependency because the file at the configured path does not exist. The error may surface during model validation, dependency checks, or compilation depending on the case; **never expect Maven to automatically download another copy from Maven Central**.

Check with OS tools before building.

Linux/macOS, from `legacy-system-demo`:

```bash
test -f vendor-lib/vendor-sdk.jar && echo 'JAR exists'
```

PowerShell:

```powershell
Test-Path -LiteralPath "vendor-lib/vendor-sdk.jar" -PathType Leaf
```

If the file does not exist, fix the file-provisioning process rather than just re-running `mvn -U`. Updating repository metadata cannot generate a local JAR missing from `systemPath`.

Do not expect `mvn clean` or `mvn install` on the application to magically build a vendor JAR outside the project sources. In this example, the vendor JAR was created **separately with `javac` and `jar`** before Maven built the application.

## 6. How Maven uses coordinates and classpaths with `system`

This is an easy point to misunderstand:

```xml
<groupId>org.example.vendor</groupId>
<artifactId>vendor-sdk</artifactId>
<version>1.0.0</version>
<scope>system</scope>
<systemPath>${project.basedir}/../vendor-lib/vendor-sdk.jar</systemPath>
```

Maven keeps `groupId:artifactId:version` in the dependency model, and tools can display those coordinates. However, **the bytecode source used by the compiler is the file pointed to by `systemPath`**, not a repository artifact bearing those coordinates.

By nature, this imposes several limitations:

- **No automatic transitive dependency resolution:** a standalone JAR file does not cause Maven to look up POM metadata in a repository to construct the library's own full dependency graph.
- **Not a reliable transitive dependency for consumers:** another project using the app's JAR from a repository cannot by default resolve a system file located at a path on your machine.
- **Not automatically published:** running `mvn install` or `mvn deploy` on the application does not mean the vendor JAR at `systemPath` is uploaded as an independent Maven artifact.
- **Not automatically packaged:** the default application JAR normally contains only the app's own bytecode and resources; external dependencies must be supplied/packaged via another mechanism.
- **Coordinates do not validate bytecode:** Maven does not use `version` to verify that the local file is truly vendor SDK 1.0.0. If someone swaps the file while keeping the name, the risk of divergent builds rises.

In large projects, the consequence can be **builds succeeding on a developer machine while deployment fails with `NoClassDefFoundError`**, because the packaging process or launch script omitted the vendor JAR from the runtime classpath.

That a scope is supported in Maven does not mean that artifact-management pattern should be chosen for an application needing reproducible builds.

## 7. Comparing `system`, `provided`, `compile`, and `test` through scenarios

### 7.1. `system`: file present only on a specific machine

An SDK residing on disk created by an external installer:

```xml
<dependency>
    <groupId>org.example.vendor</groupId>
    <artifactId>vendor-sdk</artifactId>
    <version>1.0.0</version>
    <scope>system</scope>
    <systemPath>${env.VENDOR_HOME}/lib/vendor-sdk.jar</systemPath>
</dependency>
```

Here `VENDOR_HOME` is an environment variable set **before Maven runs**. If the variable is unset, the interpolated path may be invalid. This avoids hardcoding an absolute path, yet forces every machine/CI runner to install the SDK and configure the matching variable.

Note: `${env.VENDOR_HOME}` only reads the environment variable; it **does not download the SDK**, verify file contents, or guarantee Maven resolved a valid value when the variable is unset.

### 7.2. `provided`: artifact still fetched via repository, runtime supplied by platform

For example, an API expected to be supplied by a container:

```xml
<dependency>
    <groupId>org.example.platform</groupId>
    <artifactId>platform-api</artifactId>
    <version>1.0.0</version>
    <scope>provided</scope>
</dependency>
```

Coordinates are illustrative only. Maven resolves the API from a repository; the app compiles against that artifact, while when running on the container, the container must supply a compatible API.

**Do not use `system` simply because a library is "provided by the server."** If the library can be published to a repository for compilation, `provided` usually models the runtime expectation much better.

### 7.3. `compile`: regular library

```xml
<dependency>
    <groupId>org.example.vendor</groupId>
    <artifactId>vendor-sdk</artifactId>
    <version>1.0.0</version>
</dependency>
```

Omitting `scope` means `compile` by default. For real libraries published to a repository, this is usually the right choice when the application uses the API at compile time and needs the code at runtime.

### 7.4. `test`: library used only in tests

```xml
<dependency>
    <groupId>org.example.test</groupId>
    <artifactId>test-helper</artifactId>
    <version>1.0.0</version>
    <scope>test</scope>
</dependency>
```

If only unit tests need `test-helper`, `test` scope keeps it out of the main application dependencies.

**Caution:** replacing `system` with `test` or `provided` just to silence a warning **does not guarantee correct semantics**. Determine which stage actually needs the library, who supplies it at runtime, and whether it has been published to a repository.

## 8. Things that make `systemPath` machine-dependent

### 8.1. Hardcoded absolute paths

For example:

```xml
<systemPath>C:/Users/alice/Desktop/sdk/vendor-sdk.jar</systemPath>
```

That path is meaningful only on that specific machine or drive. Teammates have different usernames, drives, folders, or permissions. On Linux/macOS, a Windows path syntax is not a valid local absolute path.

Using `${project.basedir}` or `${env.VENDOR_HOME}` **describes the path contextually**, yet every machine must still provide the file with identical bytecode.

### 8.2. Relative paths not interpolated to absolute

For example:

```xml
<systemPath>lib/vendor-sdk.jar</systemPath>
```

Error: Maven requires `systemPath` to be an absolute path after interpolation. Do not rely on the terminal's current working directory to interpret a relative string. You can write `${project.basedir}/lib/vendor-sdk.jar` for a learning example, though Maven may warn when a system dependency sits **inside the project directory** because that POM is hard to resolve for other consuming projects.

### 8.3. JAR committed in a Git repository

Some projects keep `lib/vendor-sdk.jar` inside Git and write:

```xml
<systemPath>${project.basedir}/lib/vendor-sdk.jar</systemPath>
```

This can make a checkout more runnable, yet **does not eliminate the non-portable nature** of `system` scope. Maven may warn that the path points inside the project directory and cannot be resolved for other projects depending on this artifact. There are also risks around Git repository bloat, redistribution licensing, checksum verification, security updates, and SBOMs.

If the library is licensed for internal distribution, a **private Maven repository** is usually a much better place to manage binary artifacts. If the license prohibits uploading or redistributing, consult licensing governance and design an SDK installation workflow before picking another architecture.

### 8.4. IDE paths differing from Maven paths

An IDE might add a JAR directly in project settings, letting a developer compile code inside the IDE. However, Maven CLI/CI builds use **the POM and the Maven session's environment**. When the IDE classpath differs from the Maven classpath, results diverge.

Cross-check:

- The JDK used by the IDE.
- The JDK shown by `mvn -version`.
- `systemPath` after interpolation.
- The actual file on disk.
- The actual POM/module selected on the CLI via `-f`.
- The classpath used by compile/test/launcher plugins.

Do not patch the IDE classpath as a workaround for a broken POM if the project must be built by CI.

### 8.5. Docker/containers and ephemeral CI runners

A fresh Docker image or runner has its own filesystem. A file at `C:/sdk` on a developer's laptop or `/opt/vendor` on the host **does not automatically exist** inside the container. When mounting volumes or copying files, verify permissions, architecture, version, and distribution policy.

Do not bake secrets or license-restricted binaries into public Docker build contexts to "fix" a `systemPath` error. Managing dependencies via a repository allows pipelines to control download permissions, versions, and caching cleanly.

## 9. Which tools show how Maven is using `systemPath`?

### 9.1. Inspecting the effective POM

```bash
mvn -f app/pom.xml help:effective-pom
```

Maven Help Plugin prints the effective POM model. Locate the dependency with `<scope>system</scope>` and `<systemPath>`; verify that the interpolated path matches the right `app` directory and filename.

Do not assume every placeholder is evaluated identically in every plugin context; for filesystem issues, **directly checking file existence** remains critical.

### 9.2. Viewing the app's dependency tree

```bash
mvn -f app/pom.xml dependency:tree
```

The tree can display `org.example.vendor:vendor-sdk:jar:1.0.0:system` (formatting varies by plugin version). This confirms the dependency is registered in the app's graph, **yet does not prove**:
- Whether the JAR is published to a repository;
- Whether the JAR is inside the packaged application artifact;
- Whether another machine has the same file at the same path;
- Whether the file actually contains the labeled version.

`dependency:tree` may need to download Maven Dependency Plugin on its first run. Do not confuse an error downloading a **Maven plugin** from a repository with Maven trying to download a **system dependency**.

### 9.3. Inspecting classes inside the JAR

From the example root:

```bash
jar --list --file vendor-lib/vendor-sdk.jar
```

The output should contain `org/example/vendor/VendorGreeting.class`. If the class is missing, you may be pointing to the wrong JAR even though the file exists.

To inspect the JDK, run:

```bash
java -version
javac -version
mvn -version
```

On Java 17+, `java` and `javac` must match the library's bytecode target. File existence alone does not guarantee binary compatibility with the JDK/architecture or the API expected by code.

## 10. Alternative 1: installing the JAR into the local Maven repository

If you have a JAR and need a quick test on **one machine**, Maven Install Plugin lets you assign coordinates and install the file into the local repository:

```bash
mvn org.apache.maven.plugins:maven-install-plugin:3.2.0:install-file \
  -Dfile=vendor-lib/vendor-sdk.jar \
  -DgroupId=org.example.vendor \
  -DartifactId=vendor-sdk \
  -Dversion=1.0.0 \
  -Dpackaging=jar
```

This command uses `\` line continuation for Bash on Linux/macOS, run from `legacy-system-demo`. In Windows PowerShell, write it on **one line** to avoid shell line-continuation mismatches:

```powershell
mvn org.apache.maven.plugins:maven-install-plugin:3.2.0:install-file -Dfile=vendor-lib/vendor-sdk.jar -DgroupId=org.example.vendor -DartifactId=vendor-sdk -Dversion=1.0.0 -Dpackaging=jar
```

Maven Install Plugin reads the real JAR from `vendor-lib/vendor-sdk.jar` and installs the artifact/POM metadata into the **local repository of the user running Maven**. The local repository path may be customized in settings, not always `~/.m2/repository`.

After `install-file` succeeds, replace the app dependency with:

```xml
<dependency>
    <groupId>org.example.vendor</groupId>
    <artifactId>vendor-sdk</artifactId>
    <version>1.0.0</version>
</dependency>
```

**Both `scope=system` and `systemPath` are removed.** Omitting scope lets Maven default to `compile`. The compiler looks up the dependency by coordinates in the repository; the app POM no longer relies on `systemPath`.

**However, this is not yet a complete solution for teams or CI.** `install-file` only populates the cache of **the machine that ran the command**. Another developer or clean CI runner still lacks this artifact. You must provide a separate installation step per machine, or better yet, publish the artifact to a shared repository where permissions and licensing allow.

### Pros of the intermediate step

- The app POM conforms much more closely to standard Maven declarations.
- Normal scopes can be used.
- Easy to test changing dependencies without modifying application code.
- `dependency:tree` and other Maven tools can inspect it by coordinates.

### Limitations of the intermediate step

- Local repositories **do not sync automatically** across developers and runners.
- If someone else manually installs a different file under the same coordinates, build integrity is still unverified.
- Minimal POM metadata generated when installing a standalone JAR may not accurately describe transitive dependencies of a real SDK. If the vendor provides an accompanying POM, use valid metadata instead of assuming the library has zero dependencies.
- Never install/redistribute a library in violation of licenses or security policies simply because Maven tools permit it.

This is a **transitional step for verification**, not an enterprise-scale artifact management solution.

## 11. Alternative 2: using a private Maven repository

When a project involves multiple developers and CI, an **internal artifact repository manager** is the standard recommendation from Apache Maven instead of `system`.

Model:

```text
Vendor / approved artifact
                   |
                   v
       Verify license, checksum,
       provenance, and version
                   |
                   v
      Private Maven repository
      - groupId: org.example.vendor
      - artifactId: vendor-sdk
      - version: 1.0.0
                   |
       +-----------+-----------+
       |                       |
       v                       v
 Developer A                 CI runner
 mvn package                 mvn verify
       |                       |
       +------- same GAV ------+
```

Where distribution rights allow, administrators can publish the JAR and proper POM metadata to an access-controlled repository. The project uses a standard Maven dependency:

```xml
<dependency>
    <groupId>org.example.vendor</groupId>
    <artifactId>vendor-sdk</artifactId>
    <version>1.0.0</version>
</dependency>
```

Maven configures repositories or mirrors and credentials per organization standards. Any machine with network access and permissions can resolve the exact same coordinates instead of needing local JAR paths.

What must be governed:

1. **Stable GAV and version:** never overwrite the JAR contents already published under a release coordinate.
2. **Accurate POM metadata:** if the SDK has transitive dependencies, declare them accurately so Maven resolution works.
3. **Access control:** keep credentials in settings/CI secret stores; never hardcode passwords in POMs.
4. **Provenance:** verify checksums/signatures/vendor approvals where available.
5. **Licensing:** only upload and redistribute when authorized.
6. **Security/SBOM scanning:** ensure the artifact is tracked, assessed, and updated.
7. **Lifecycle:** maintain a process to upgrade, revoke, or replace versions when bugs are found.

The benefit goes beyond "builds run on every machine"; a well-managed artifact improves dependency traceability, version upgrades, and consistent policy enforcement.

## 12. Alternative 3: if you have the source code, create a Maven module

If the team **owns the library source code** and has permission to build it, you can create a Maven module instead of building a JAR manually.

For example:

```text
multi-module/
├── pom.xml
├── vendor-adapter/
│   ├── pom.xml
│   └── src/main/java/...
└── app/
    ├── pom.xml
    └── src/main/java/...
```

The aggregator POM lists `<modules>` for both modules; `app`'s POM declares a dependency on `vendor-adapter`'s coordinates with a normal scope. Maven reactor orders the build and can supply the upstream module's artifact within the same invocation.

**Do not confuse aggregation with dependency**: merely listing a module in `<modules>` does not put its classes onto `app`'s classpath. `app` must still declare `<dependency>` with the right coordinates.

This option fits when you truly maintain the source and want a unified Maven build/release. It does not solve distribution rights for a commercial SDK whose source or redistribution license you lack.

## 13. Why `system` does not replace `dependencyManagement`

Some POMs have `dependencyManagement`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example.vendor</groupId>
            <artifactId>vendor-sdk</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

`dependencyManagement` manages versions and dependency metadata when referenced appropriately; **it does not create JAR files** and does not put a new dependency onto any classpath without a matching declaration or dependency path.

If the app keeps using `scope=system` and `systemPath`, managing the version in the parent **does not make Maven download the JAR from a repository**. To drop the local-file constraint, migrate the dependency to normal repository resolution or another properly governed design.

Likewise, `repositories`, `mirrors`, and `settings.xml` do not replace `systemPath`. Those settings govern resolution of repository artifacts, **not whether a `system` library magically appears on the filesystem**.

## 14. Classpath mechanics and post-packaging risks

In Java, the **compile classpath** helps the compiler locate classes and APIs when producing `.class` files; the **runtime classpath** lets the JVM load classes when the application runs.

In our example:

```text
app/src/main/java/org/example/app/App.java
    |
    | import org.example.vendor.VendorGreeting
    v
vendor-lib/vendor-sdk.jar
```

During Maven compilation, the `system` dependency can supply `VendorGreeting` bytecode to the compiler. However, after `mvn package` builds:

```text
app/target/system-scope-app-1.0.0.jar
```

a plain application JAR **does not automatically contain the vendor library**. Running with a launcher that lacks the vendor JAR on its classpath can fail when invoking vendor classes.

Items to verify at release time:
- Is the runtime JVM supplied with the exact vendor JAR?
- Does the launcher, container, WAR, or distribution place the JAR in the right spot?
- Is that vendor JAR version compatible with the JDK and application?
- When creating a fat JAR or container image, does the plugin actually package this dependency per policy?
- Does the target host have a valid license to run the commercial SDK/driver?

**A successful build does not automatically prove the product can deploy elsewhere.** That is the inherent risk of relying on local files without a verified distribution process.

## 15. Common errors and fixes

### Error 1 — `systemPath` is a relative path

```xml
<systemPath>lib/vendor-sdk.jar</systemPath>
```

Maven requires an absolute path after interpolation. Use an appropriate path property like `${project.basedir}` if maintaining or diagnosing a local example; for real projects, prefer eliminating `system`.

### Error 2 — Confusing `project.basedir` with the terminal's working directory

If you stand at `legacy-system-demo` root and pass `-f app/pom.xml`, `project.basedir` still refers to the `app` Maven project directory. `../vendor-lib` navigates up from `app`, not from an arbitrary current working directory.

### Error 3 — Installing the JAR into `~/.m2` while keeping `system` in the POM

Maven still follows `systemPath`. It does not switch to the repository merely because a matching artifact appears in the local Maven repository. To use the installed artifact, remove `systemPath`, switch to a normal dependency scope, and verify coordinates.

### Error 4 — Copying Windows paths onto Linux

A path like `C:/...` cannot resolve on Linux. Even a seemingly "cross-platform" local path still requires the real JAR to exist on disk with read permissions.

### Error 5 — Committing only the POM and forgetting to provision the JAR in CI

A fresh checkout lacks local SDK files stored outside Git. Without an authorized mechanism to fetch the SDK, CI fails before compilation. Standardize artifact provisioning via a repository or an authorized SDK setup step.

### Error 6 — Renaming the JAR without updating `systemPath`

Maven checks the exact declared path; it does not scan a directory guessing which file shares the API. Verify the actual filename, path, and read permissions.

### Error 7 — Writing version 2.0 while the file still holds 1.0 bytecode

`version` in a `system` POM does not validate the contents of the referenced JAR. Editing the version tag creates a false sense of security. Use checksums and provenance to manage binaries.

### Error 8 — Assuming `system` dependencies propagate transitively to consumers

An app artifact published to a repository does not carry along the JAR from a path on the build machine. Downstream consumers may fail to resolve that dependency. Do not use `system` as a library distribution contract.

### Error 9 — Running `mvn -U` to fix a missing `system` JAR

`-U` affects certain repository update checks; it cannot generate or download a file specified in `systemPath`. Fix the JAR provisioning source or migrate to a repository dependency.

### Error 10 — Using `system` instead of `provided` for APIs available in repositories

If an API is supplied by a servlet container and has a published artifact, `provided` is usually far more appropriate. `system` unnecessarily binds the build to a local file.

### Error 11 — Packaging the app JAR and assuming the vendor JAR is inside

The default Maven JAR Plugin does not build an uber JAR. Inspect the artifact contents, manifest, runtime classpath, and packaging setup. The example uses `java -cp` to pass the vendor JAR explicitly.

### Error 12 — Committing restricted binaries into Git or public container images

That Maven works technically does not grant the organization rights to redistribute an SDK. Check licenses and internal review policies before uploading to repositories, Git, or image registries.

### Error 13 — Using shell commands to build a JAR without checking exit codes

If `javac` fails and a script still runs `jar` against a stale classes directory, it can produce a broken binary. In CI, stop when compilation or artifact generation fails; clear old output directories before building when needed.

### Error 14 — Comparing only filenames while ignoring SHA-256/checksums

Two files with the same name can hold different bytecode. When forced to handle vendor binaries, catalog version/checksum, provenance, and license. Checksum verification does not replace signature/origin verification if policy demands stronger assurance.

## 16. Checklist for migrating from `system` to repository dependencies

For a project currently using `scope=system`, a migration workflow should include:

1. **List all `system` dependencies** in current and parent POMs, checking the effective POM of the right module.
2. **Identify files and usage rights**: vendor name, version, source, license, checksum, and Java classes needed by the app.
3. **Check whether a matching artifact exists in a Maven repository**, without substituting a similarly named dependency before verifying its API.
4. To test quickly on one machine, use `install:install-file` to validate coordinates and the updated configuration.
5. For teams/CI, **publish to a private repository** via authorized processes along with proper metadata.
6. **Update the POM** from `system` to the proper scope: remove `<scope>system</scope>` and `<systemPath>`; add the appropriate scope if not defaulting to `compile`.
7. **Inspect the dependency graph/classpath** of the right module using `dependency:tree` and relevant goals.
8. **Run builds in a clean environment** to ensure no reliance on personal local files or manually populated caches.
9. **Verify runtime/packaging**, because compile success does not guarantee every required binary is distributed.
10. **Review CI, security, and licensing** before switching release pipelines to the new repository source.

If a library is tied to an installer or policy prohibiting uploads, an SDK installation step on runners/hosts may still be necessary. Treat that as a **documented, managed system constraint** with existence/version/checksum checks, rather than treating `systemPath` as a substitute for standard dependency governance.

## 17. Knowledge-check exercises

**Q1.** The POM declares `org.example.vendor:vendor-sdk:1.0.0` with `scope=system`. The local Maven repository already has those coordinates, while `systemPath` points to a non-existent JAR. Will Maven automatically fall back to the repository copy?

**Answer:** No, not under `system` scope mechanics. Maven still expects the file at the specified path; you must either provide the file or switch to a standard repository dependency scope.

**Q2.** Why can `${project.basedir}/lib/vendor-sdk.jar` build on two machines yet still not be considered good portable practice?

**Answer:** Both machines must still provision the exact file with the right contents, license, and layout; the build system does not manage JAR distribution via repository resolution. Maven may also warn when a system dependency resides inside the project directory.

**Q3.** When the app is packaged into a JAR, is the vendor JAR guaranteed to be copied inside that file?

**Answer:** No. Default `jar` packaging does not build a fat/uber JAR. Check the launcher/runtime classpath or the actual packaging plugin.

**Q4.** How do `system` and `provided` differ regarding artifact source?

**Answer:** `system` requires a file at `systemPath` and does not download from repositories; `provided` normally still resolves artifacts by Maven coordinates while assuming the platform supplies the API at runtime.

**Q5.** If one machine uses `/opt/sdk/vendor-sdk.jar` and another uses `D:/sdk/vendor-sdk.jar`, what is wrong with hardcoding an absolute path?

**Answer:** The path is machine/OS-dependent. Properties or environment variables can reduce hardcoding, yet for better reproducibility artifacts/versions should be managed via a repository or a standardized SDK provisioning flow.

**Q6.** Does running `mvn install:install-file` make the JAR available on every CI machine?

**Answer:** No. It installs the artifact into the local repository of the machine running the command. CI machines need their own installation step or to fetch the artifact from a managed remote repository.

**Q7.** After migrating a dependency from `system` to `compile` in the POM, may you keep `<systemPath>` as a "fallback"?

**Answer:** No. `systemPath` is only valid on `system` dependencies; it must be removed for normal repository dependencies.

**Q8.** An SDK's license forbids redistribution. Should you upload it to Maven Central or public Git just so CI passes?

**Answer:** No. Comply with licensing and organizational policy; consider an authorized SDK setup step on runners or a restricted repository with proper access controls if permitted.

**Q9.** If app source has `import org.example.vendor.VendorGreeting;` yet Maven reports the package cannot be found, what should you check first?

**Answer:** Check `systemPath` after interpolation, whether the file exists, whether the JAR contains the class in the right package, whether the JDK/compiler matches, and whether the Maven command targets the right POM.

**Q10.** Why does a `system` dependency with a version in the POM still require file checksum verification?

**Answer:** Maven does not use the coordinate's version to verify the binary at a system path. The file can be swapped while keeping the same filename and POM version.

## Official references

- [Apache Maven – Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): scopes; the *System Dependencies* section explains `systemPath` usage and why Apache Maven discourages it.
- [Apache Maven – POM Reference](https://maven.apache.org/pom.html): `scope`, `systemPath`, absolute path requirements, and how Maven validates files.
- [Apache Maven – Dependencies](https://maven.apache.org/repositories/dependencies): concepts of dependency, scope, and classpath.
- [Apache Maven Install Plugin – Installing 3rd party JARs](https://maven.apache.org/guides/mini/guide-3rd-party-jars-local.html): placing non-Maven JARs into the local repository.
- [Apache Maven Install Plugin – install:install-file](https://maven.apache.org/plugins/maven-install-plugin/install-file-mojo.html): parameters for file, groupId, artifactId, version, and packaging.
- [Apache Maven Dependency Plugin – dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): inspecting the dependency graph per module.
- [Apache Maven – Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): aggregation, reactor, and module relationships.
