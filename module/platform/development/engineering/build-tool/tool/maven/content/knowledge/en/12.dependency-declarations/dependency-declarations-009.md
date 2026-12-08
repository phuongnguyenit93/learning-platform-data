# Local JAR Libraries: Limitations of `systemPath` and Managing via Maven Repositories

## 1. Scenario: Having a `.jar` File Not Available on Maven Central

A team receives a binary Java library from a partner, such as `legacy-math-1.0.0.jar`. The provider did not publish it to Maven Central, yet the application needs to import a class inside that JAR to compile.

A common quick workaround is placing the file in a `lib/` folder and declaring a dependency with `<scope>system</scope>` and `<systemPath>` in `pom.xml`. This may let the project **compile on the machine that has the file**, yet easily breaks CI, teammates' machines, IDEs, container builds, and downstream modules reusing the library.

Maven officially supports `system` scope, yet **discourages its use**. The preferred direction is managing binaries via Maven coordinates `groupId:artifactId:version` (**GAV**) and artifact repositories, rather than tying the POM to a disk location.

This lesson walks from having a standalone JAR to Maven-compatible management:

1. Understand `system` scope, `systemPath`, how Maven locates JARs, and practical limitations.
2. Distinguish the project's `lib/` directory, the Maven local repository, and remote repositories.
3. Put a JAR absent from Maven Central into the local repository via `maven-install-plugin:install-file`.
4. Declare a normal Maven dependency and verify with Java 17 code.
5. Publish a third-party JAR to an internal repository via `maven-deploy-plugin:deploy-file` so CI/teammates can download it.
6. Manage POM metadata, transitive dependencies, versions, checksums, licenses, and access permissions.
7. Diagnose common errors and plan the gradual replacement of `systemPath` in existing projects.

**Key message:** a local repository only lets **one machine** resolve the dependency. A controlled remote repository is the standard way for **every build environment** to access the same artifact with a clear version.

## 2. Three Ways to Bring a JAR Library into a Maven Application

| Approach | Where Does Maven Get the JAR? | Where Used? | Main Drawback |
| --- | --- | --- | --- |
| `scope=system` + `systemPath` | Fixed file path on the machine | Temporary, very limited situations | Bypasses Maven repositories; build depends on file paths; lacks transitive dependency metadata |
| `install:install-file` then normal dependency | Local Maven repository on the machine | Development/testing on a single machine | CI and other machines do not automatically have that JAR |
| `deploy:deploy-file` to private repo then normal dependency | Declared/mirrored hosted remote repository | Development teams, CI, shared artifacts | Requires managing the repository, publish permissions, metadata, security, and version policy |

The Maven local repository usually lives at:

~~~text
~/.m2/repository/
~~~

on Linux/macOS, and correspondingly `%USERPROFILE%\.m2\repository` on Windows. The actual path can be changed via Maven settings or `-Dmaven.repo.local`.

A dependency with GAV `dev.vendor:legacy-math:1.0.0` is normally stored with the layout:

~~~text
~/.m2/repository/
└── dev/
    └── vendor/
        └── legacy-math/
            └── 1.0.0/
                ├── legacy-math-1.0.0.jar
                └── legacy-math-1.0.0.pom
~~~

**Important:** a `lib/` directory inside the project is **not** a local Maven repository, even though both are folders on disk. Copying a JAR into `lib/` does not turn it into a GAV-addressed dependency. Nor should you manually copy files into a guessed path under `.m2/repository`, because a Maven repository also maintains POM structure, metadata, checksums, and resolver state.

## 3. How Do `system` Scope and `systemPath` Work?

Example of directly depending on a local JAR:

~~~xml
<dependencies>
    <dependency>
        <groupId>dev.vendor</groupId>
        <artifactId>legacy-math</artifactId>
        <version>1.0.0</version>
        <scope>system</scope>
        <systemPath>${project.basedir}/lib/legacy-math-1.0.0.jar</systemPath>
    </dependency>
</dependencies>
~~~

This is a snippet inside `<project>` of a POM. On a project having the file at the matching path, Maven can place that JAR onto the compile classpath.

Meaning:

- `groupId`, `artifactId`, and `version` are still declared, yet **Maven does not look up the JAR in repositories** when the dependency carries `scope=system`.
- `systemPath` points to the physical file on disk. For system dependencies, Maven requires the file path to resolve to an absolute path; using `${project.basedir}` turns it into an absolute path for the current project.
- If the file does not exist, was renamed, or was deleted, Maven cannot resolve the dependency.
- `system` makes the dependency available on certain compile and run classpaths of **the declaring project itself**, yet does not turn the binary into a repository-shareable dependency.
- `system` scope is not used to manage transitive dependencies via a library's POM like a normal dependency.
- `systemPath` only has meaning with `scope=system`; adding it alongside `scope=compile` will not force Maven to use that file.

### 3.1. Common Warnings

Maven may emit a warning similar to:

~~~text
'dependencies.dependency.systemPath' ... should not point at files within the project directory
~~~

Because when the file resides inside the project, its path may no longer be valid for another project consuming this POM as a dependency. Exact log wording depends on the Maven version and path, yet the essence of the warning is: **the POM is not portable**.

Do not treat `mvn package` succeeding on a laptop as proof that a `systemPath` configuration is suitable for sharing or promoting to production.

### 3.2. `system` Scope Differs from `compile`, `provided`, `runtime`, `test`

| Scope | Key Characteristic |
| --- | --- |
| `compile` | Default; Maven resolver fetches the artifact from repositories; can participate in transitive dependencies per rules |
| `provided` | Needed for compilation/testing; runtime container/JDK expected to supply it; omitted from Maven's runtime dependency classpath |
| `runtime` | Not used to compile main source; used at runtime/test |
| `test` | Used for compiling/running tests; not for application runtime |
| `system` | Uses a JAR file at a local path, bypassing repository resolution; should not be used as a distribution mechanism |
| `import` | Meaningful only in `dependencyManagement` for `type=pom` dependencies, typically to import a BOM |

Do not use `system` merely because a library is "an internal company library"; internal libraries **should still** be published to a private Maven repository and declared as `compile`, `runtime`, or `test` per actual need.

### 3.3. Java EE History Does Not Apply Directly to Java 17+

Some older documentation illustrated `systemPath` pointing to JARs inside the JDK, such as Java 8's `rt.jar`. **Java 9 and later, including Java 17, no longer have the old `rt.jar` structure.** Do not copy `${java.home}/lib/rt.jar` configurations from legacy projects into modern Java projects. APIs belonging to the JDK do not need a `system` dependency declared; Java EE/Jakarta EE libraries outside the JDK need proper dependencies and scopes.

## 4. Risks of `systemPath` in Real Projects

### 4.1. Machine-Dependent Builds

If the path is `C:\vendor\lib\legacy.jar`, Linux machines or CI runners may lack that file. Even a path relative to `${project.basedir}` is only valid relative to the current project's directory.

Two developers can share the exact same `pom.xml` while the JAR at the same path contains **different bytes**—for instance, if one developer received an unversioned patch from a partner. Both record `version=1.0.0`, yet they are actually building against two different binaries.

### 4.2. No Dependency Metadata Like Repository Artifacts

A `.jar` file contains only bytecode and resources; by itself it does not guarantee a POM describing transitive dependencies, licenses, coordinated versions, or dependency exclusions. `scope=system` does not give Maven a standard artifact for the resolver to query such information.

If `legacy-math.jar` actually needs `commons-io.jar` at runtime, the compiler may see classes inside the JAR, yet running the application raises `NoClassDefFoundError` because the second dependency was neither declared nor present on the classpath.

### 4.3. Other Projects Cannot Automatically Reuse It

Module A declaring a system-scoped dependency does not cause module B depending on A to **automatically download** that system path file on another machine. Library A's POM contains a path meaningful in the environment that built A, without guaranteeing consumption when A is published.

### 4.4. Difficult Deployment, Packaging, and Auditing

Shaded/assembly packaging plugins, Docker images, and runtime-building plugins handle dependencies differently. Do not assume a system-scoped JAR automatically gets included in a fat JAR or every package format. Inspect actual output and runtime classpaths.

SBOM, vulnerability scanning, and license compliance tools also work far better when artifacts have clear identifiers/versions and provenance. Manually copied JARs easily lose provenance, lack version data, and create audit gaps.

### 4.5. Security and Legal Concerns

A file sent via email or downloaded from an untrusted site may contain malware or tampered classes. Before putting it into an internal repository: verify the vendor, license/internal distribution rights, signatures or checksums from a trusted source, scan for vulnerabilities, and record provenance. **Having a checksum only proves the file has not changed relative to that reference checksum; it does not prove the publisher is trustworthy if both came from the same untrusted source.**

## 5. Approach 1: Installing a JAR into the Local Maven Repository with `install-file`

This is a **Maven-coordinate-compliant** solution when you need to test on a single machine. Apache Maven Install Plugin provides the `install:install-file` goal for libraries absent from repositories.

Example command with Maven Install Plugin **3.2.0**:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-install-plugin:3.2.0:install-file -Dfile=vendor/build/legacy-math-1.0.0.jar -DgroupId=dev.vendor -DartifactId=legacy-math -Dversion=1.0.0 -Dpackaging=jar -DgeneratePom=true
~~~

This is a single-line command run in the folder containing the JAR path. Parameters:

| Parameter | Role |
| --- | --- |
| `-Dfile=...` | Path to the binary JAR to install |
| `-DgroupId=dev.vendor` | Artifact namespace |
| `-DartifactId=legacy-math` | Artifact name |
| `-Dversion=1.0.0` | Managed version |
| `-Dpackaging=jar` | File/packaging type |
| `-DgeneratePom=true` | Generates a minimal POM if no POM accompanies it |

Maven places the artifact and POM metadata into the **current local repository**. `install-file` is designed for third-party JARs; do **not** equate it with `mvn install`: `mvn install` runs the lifecycle of the project being built, whereas `install-file` takes an existing binary file.

If you already have a **real POM from the vendor**, prefer `-DpomFile` over generating a minimal POM:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-install-plugin:3.2.0:install-file -Dfile=vendor/build/legacy-math-1.0.0.jar -DpomFile=vendor/legacy-math-1.0.0.pom
~~~

A real POM can describe GAV, license, and dependencies required by the binary. Do not blindly trust a POM from an unverified source: **check metadata and compatibility against the exact JAR**. If the vendor's POM omits or misstates dependencies, supplement them with evidence rather than expecting Maven to infer them from bytecode.

### 5.1. Artifact Coordinates Matter More Than the Filename

The input file `legacy-math-1.0.0.jar` is installed under the GAV you pass; Maven uses GAV to construct the filename in the repository. Do not pick fake GAVs matching public artifacts: that can cause collisions or dependency confusion if repositories are added later.

Recommended rules:

- Choose a `groupId` in a namespace controlled by your organization, such as `com.example.vendor` or `dev.company.thirdparty`, per policy.
- Keep `artifactId` stable for the same library.
- Use a `version` reflecting the exact binary release; if the vendor releases a new patch, use a new version rather than silently swapping bytes under the old release.
- If classifiers such as `tests`, `sources`, or `native` exist, manage classifier/extension properly instead of renaming files arbitrarily.

### 5.2. Never Reinstall Different Bytes Under the Same GAV

`install-file` can overwrite the local artifact at the same coordinates. If on machine A `dev.vendor:legacy-math:1.0.0` is one binary and on machine B it is another binary, builds are no longer reproducible.

When receiving a new binary: check its checksum and origin, decide on a new version, and update consumer POMs to the new version; never silently overwrite an existing release. You can record the SHA-256 in artifact management records or repository provenance metadata.

### 5.3. Local Repositories Do Not Sync to CI

After successful installation, the project on that machine resolves the dependency. However, `~/.m2/repository` **is not committed to Git and is not automatically shared** with CI.

When CI runs on a clean runner, Maven will not find an artifact that exists only in a laptop's local repository. That is not a compile error: it is a **missing artifact distribution source**. You must deploy to a remote repository, or in special testing cases have a controlled, verified file-installation step on each environment.

## 6. Runnable Practice on Java 17: Build a JAR and Consume It via the Local Repository

The example has two parts:

- **vendor:** builds a plain Java 17 JAR using `javac`/`jar`, simulating a binary delivered by a third party.
- **consumer:** a Maven application declaring a standard GAV dependency without `systemPath`.

The goal is to prove the JAR is found via the local repository. Neither JUnit nor external libraries are needed; JDK 17+ and Maven with ability to download plugins on first run are required.

Structure:

~~~text
local-jar-lab/
├── vendor/
│   ├── src/dev/vendor/LegacyMath.java
│   └── build/                       (created during compilation)
└── consumer/
    ├── pom.xml
    └── src/main/java/dev/consumer/Main.java
~~~

### 6.1. Write the Class to Package into the JAR

Create `vendor/src/dev/vendor/LegacyMath.java`:

~~~java
package dev.vendor;

public final class LegacyMath {
    private LegacyMath() {
    }

    public static int add(int left, int right) {
        return left + right;
    }
}
~~~

The class has an `add` method returning the sum of two numbers. Using no other libraries, this test JAR **has no additional runtime dependencies**.

### 6.2. Use `javac` and `jar` to Build the Binary

Run from **`local-jar-lab`** on Linux/macOS:

~~~bash
mkdir -p vendor/build/classes
javac --release 17 -d vendor/build/classes vendor/src/dev/vendor/LegacyMath.java
jar --create --file vendor/build/legacy-math-1.0.0.jar -C vendor/build/classes .
jar --list --file vendor/build/legacy-math-1.0.0.jar
~~~

`javac --release 17` produces Java 17-compatible bytecode; `jar --create` archives the contents of the classes directory. `jar --list` should show at least:

~~~text
dev/vendor/LegacyMath.class
~~~

It may also print `META-INF/` and the manifest, so the snippet above is **not the entire fixed stdout**.

On Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force .\vendor\build\classes | Out-Null
javac --release 17 -d .\vendor\build\classes .\vendor\src\dev\vendor\LegacyMath.java
jar --create --file .\vendor\build\legacy-math-1.0.0.jar -C .\vendor\build\classes .
jar --list --file .\vendor\build\legacy-math-1.0.0.jar
~~~

You must run **JDK 17+** because `--release 17` is unsupported on older JDKs. On either OS, if the Java source has no errors, `vendor/build` contains `legacy-math-1.0.0.jar`.

### 6.3. Install the JAR into the Local Repository

From the `local-jar-lab` directory:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-install-plugin:3.2.0:install-file -Dfile=vendor/build/legacy-math-1.0.0.jar -DgroupId=dev.vendor -DartifactId=legacy-math -Dversion=1.0.0 -Dpackaging=jar -DgeneratePom=true
~~~

This command can run **without a POM in the current directory** because `install-file` processes a binary file independently of a project build. Success creates the artifact in the local repository, usually:

~~~text
~/.m2/repository/dev/vendor/legacy-math/1.0.0/
    legacy-math-1.0.0.jar
    legacy-math-1.0.0.pom
~~~

If you have a custom local repository configured in `settings.xml` or `-Dmaven.repo.local`, check the actual path instead of always assuming `~/.m2/repository`.

### 6.4. Consumer POM — Standard Dependency

Create the complete `consumer/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.consumer</groupId>
    <artifactId>local-jar-consumer</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>dev.vendor</groupId>
            <artifactId>legacy-math</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

`<scope>` is omitted, so Maven uses the default **`compile`**. There is no `<systemPath>`; Maven Resolver selects the artifact based on GAV from the local repository or configured remote repositories. `exec-maven-plugin` runs the main class with the dependency classpath, avoiding manual classpath assembly differences between Windows and Linux.

### 6.5. `Main.java` and Stdout

Create `consumer/src/main/java/dev/consumer/Main.java`:

~~~java
package dev.consumer;

import dev.vendor.LegacyMath;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        int result = LegacyMath.add(7, 5);
        System.out.println("Local repository dependency OK: " + result);
    }
}
~~~

In the **`local-jar-lab/consumer`** directory:

~~~bash
mvn -B -ntp clean package
mvn -B -ntp org.codehaus.mojo:exec-maven-plugin:3.5.1:java -Dexec.mainClass=dev.consumer.Main
~~~

`clean package` compiles and packages the project after Maven Resolver finds `dev.vendor:legacy-math:1.0.0`. `exec:java` runs the compiled class using the project's dependency classpath. The line **printed to stdout by the application** is:

~~~text
Local repository dependency OK: 12
~~~

Maven logs include additional plugin, build, timing, and dependency info; **do not mistake those for the entire stdout**.

If `mvn clean package` reports `Could not find artifact dev.vendor:legacy-math:jar:1.0.0`, check whether the `install-file` step succeeded on the **same local repository** and whether the GAV in the POM matches exactly.

### 6.6. Proving `systemPath` Is No Longer Needed

In `consumer/pom.xml`, **without**:

~~~xml
<scope>system</scope>
<systemPath>...</systemPath>
~~~

it still compiles and runs. That is proof for one machine: the library is now managed by Maven via GAV. To inspect the graph Maven actually reads:

~~~bash
mvn -B -ntp dependency:tree
~~~

In the dependency tree, look for matching coordinates:

~~~text
dev.vendor:legacy-math:jar:1.0.0:compile
~~~

The snippet above is an **identification pattern**; exact log formatting may vary by Maven Dependency Plugin and version. Because the sample library contains only a plain Java class, it brings no transitive dependencies along.

### 6.7. Crucial Test: Running on a Clean Runner

`install-file` only makes the test succeed **on the machine where the JAR was installed**. If `consumer` is built inside a container/CI with a clean local repository and no remote repository hosting `dev.vendor:legacy-math:1.0.0`, the resolver will not find the JAR; that is expected behavior.

`mvn -o` (offline) uses only cached artifacts. An offline build passing on a laptop with the JAR installed **does not prove** teammates or CI can fetch that artifact automatically. Proof of reproducibility is a passing build on a **clean machine/runner** with only managed repository configuration and valid credentials, **without manually installing the JAR file**.

## 7. Approach 2: Publishing the JAR to an Organization-Managed Remote Repository

For libraries shared across developers, CI, and modules, the recommended choice is a **hosted Maven repository** with access control and version management. Common solutions include Nexus Repository, Artifactory, or cloud-provider Maven-compatible artifact repository services. Those products are **infrastructure examples**, not mandatory choices.

Workflow:

~~~text
Vendor / partner
    |
    v
JAR file verified for origin, checksum, license
    |
    v
Attach accurate GAV and POM metadata
    |
    v
maven-deploy-plugin:deploy-file
    |
    v
Hosted private Maven repository
    |                         |
    v                         v
Developer Maven            CI Maven
(resolver downloads)       (resolver downloads)
    |                         |
    v                         v
same GAV + same bytes + controlled version
~~~

**Do not upload proprietary libraries to Maven Central or a public repository** if you do not have publishing rights. Use a **private** repository with read/write policies and access controls.

### 7.1. `deploy-file` for Third-Party Artifacts

Once the internal repository has been created by administrators, use Maven Deploy Plugin. Complete **template** example, where the `repo.example.invalid` domain is intentionally **non-functional** and must be replaced by a real URL with publish permissions:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-deploy-plugin:3.2.0:deploy-file -Dfile=vendor/build/legacy-math-1.0.0.jar -DgroupId=dev.vendor -DartifactId=legacy-math -Dversion=1.0.0 -Dpackaging=jar -DgeneratePom=true -DrepositoryId=internal-thirdparty -Durl=https://repo.example.invalid/repository/third-party-releases/
~~~

Parameters:

| Parameter | Meaning |
| --- | --- |
| `-Dfile` | Verified JAR file |
| `-DgroupId`, `-DartifactId`, `-Dversion` | Artifact coordinates consumers will use |
| `-Dpackaging=jar` | JAR packaging type |
| `-DgeneratePom=true` | Generates a minimal POM if no matching POM exists |
| `-DrepositoryId` | ID matched to credentials in `settings.xml` |
| `-Durl` | **Hosted** repository URL accepting uploads (not a web UI page or normal proxy URL) |

This is a **publishing command that modifies a remote repository**: in real environments run it only when authorized to publish and after checking license, contents, version, and permissions. Do not run against arbitrary URLs, do not pass passwords on the command line, and do not publish binaries of unverified origin.

If a valid vendor-supplied POM exists, use:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-deploy-plugin:3.2.0:deploy-file -Dfile=vendor/build/legacy-math-1.0.0.jar -DpomFile=vendor/legacy-math-1.0.0.pom -DrepositoryId=internal-thirdparty -Durl=https://repo.example.invalid/repository/third-party-releases/
~~~

When using `-DpomFile`, the plugin can extract GAV/packaging from that POM. Verify that the POM and JAR **belong to the same version**, and do not assume all vendor metadata is flawless.

### 7.2. Credentials in `settings.xml`

Sample `~/.m2/settings.xml` configuration:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <servers>
        <server>
            <id>internal-thirdparty</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_TOKEN}</password>
        </server>
    </servers>
</settings>
~~~

This is a **settings element template**, omitting other configurations that may exist on the machine; do not replace an entire corporate `settings.xml` with this example if mirrors/proxies/profiles already exist. The `id` inside `<server>` must match `-DrepositoryId=internal-thirdparty` **exactly**.

`MAVEN_REPO_USER` and `MAVEN_REPO_TOKEN` should be provided securely by CI/credential managers; never commit a `settings.xml` containing real secrets to Git. Maven supports encrypting/passing credentials per its mechanisms and version, yet CI secret stores, short-lived tokens, and least privilege remain essential.

### 7.3. Consumer Configuration for Downloading Artifacts

If the organization already configures a Maven mirror or repository manager via settings, the consumer may **not need to add `<repositories>` to the POM**. Repository routing is usually best managed centrally so each module does not maintain its own URL list.

If you need to illustrate a specific repository in a POM:

~~~xml
<repositories>
    <repository>
        <id>internal-thirdparty</id>
        <url>https://repo.example.invalid/repository/third-party-releases/</url>
        <releases>
            <enabled>true</enabled>
        </releases>
        <snapshots>
            <enabled>false</enabled>
        </snapshots>
    </repository>
</repositories>
~~~

This is a snippet under `<project>`, **not a full POM**. The URL is an intentionally unreachable placeholder; replace it with the repository **read URL** provided by your infrastructure team (which may differ from the publish URL). This configuration tells Maven where to **read dependencies**, whereas `-Durl` in `deploy-file` tells it where to **write artifacts**.

In many organizations, the repository manager creates a group/virtual repository combining a Maven Central proxy and internal hosted repos; users then need only a single unified read URL. Do not point every developer to the publish endpoint if organizational policy separates read and write permissions.

### 7.4. `settings.xml` for Read Authentication

If the read repository requires authentication, `<server><id>` in settings must match the corresponding `<repository><id>`. With a mirror configuration, the ID Maven uses for credentials may be the **mirror** ID rather than the original repository ID. When hitting 401/403, verify IDs and permissions instead of putting usernames/passwords directly in `pom.xml`.

### 7.5. Why Not Use `distributionManagement` to Download Dependencies?

`<distributionManagement>` in a POM **specifies the publication destination for the project's own artifacts** when running `mvn deploy`. It is **not** a repository list for Maven to download dependencies from.

To download artifacts, Maven uses `<repositories>`, active settings profiles, mirrors, and resolver rules. To deploy an existing third-party file, `deploy:deploy-file` takes `repositoryId`/`url`. The two flows are distinct operations.

## 8. POM Metadata and the Transitive Dependencies Problem

### 8.1. `generatePom` Only Creates a Minimal POM

When `install:install-file` or `deploy:deploy-file` is invoked with `-DgeneratePom=true`, the plugin can generate a minimal POM with GAV/packaging. This suffices for Maven to know the artifact's coordinates, yet **does not infer transitive dependencies from `.class` files**.

Suppose a real JAR needs a parser library X at runtime. If you publish the JAR with only a minimal POM, users may compile cleanly yet fail with:

~~~text
java.lang.NoClassDefFoundError: example/parser/Parser
~~~

This is a runtime classpath error, not necessarily a resolver error for the primary JAR.

**Proper handling:** obtain the official POM/metadata from the vendor, read the vendor's dependency documentation and publish a POM accurately describing dependencies, or declare needed dependencies directly in the consumer when a proper POM cannot yet be built. Do not "guess" artifact names from class names and publish inaccurate metadata.

### 8.2. Example of a Self-Managed Metadata POM

If the provider **supplies no POM**, the project team can author a metadata POM following vendor docs and verification procedures. Illustrative example for the **standalone** JAR from the hands-on exercise:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.vendor</groupId>
    <artifactId>legacy-math</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>
    <name>Legacy Math demo artifact</name>
    <description>Independent Java 17 training artifact</description>
</project>
~~~

Save the file as `vendor/legacy-math-1.0.0.pom`. It **has no `<dependencies>`** because the `LegacyMath` class in the exercise uses no other libraries.

For **real binaries**, metadata may need `dependencies`, `licenses`, `developers`, `scm`, or appropriate provenance details. Never fabricate valid licenses or claim unverified publisher names. If the license is unclear and repository policy requires it, **do not publish** until verified.

### 8.3. One Artifact and One Meaningful Version Label

If a JAR was published as `dev.vendor:legacy-math:1.0.0` and the vendor later sends a modified file, do not secretly replace the file under the same `1.0.0` release. Create a new version per policy—such as `1.0.1` or an approved internal version. "Immutable releases" is typically a repository policy, not an automatic guarantee on every repository.

For SNAPSHOT artifacts, semantics and metadata differ from releases; do not use `-SNAPSHOT` to arbitrarily distribute production binaries without a clear policy.

## 9. How to Migrate from `systemPath` to a Repository Without Breaking the Project

### Step 1: Inventory JARs and Usage Sites

Search source-controlled POMs for:

~~~text
<scope>system</scope>
<systemPath>...</systemPath>
~~~

Record which files are used, real versions, publishers, SHA-256 hashes, licenses, which modules use them, and related dependencies. Check JAR filenames against actual contents using `jar --list --file` or appropriate analysis tools.

### Step 2: Verify Provenance and Usage Rights

Request version info, checksums/signatures, license, and POM/dependency lists from the vendor if available. Do not upload unverified JARs picked off personal machines. For proprietary binaries, keep the repository private with proper access controls.

### Step 3: Determine GAV

Choose a controlled internal namespace; use one version per verified binary content. Avoid colliding with public artifact GAVs and avoid spoofing official vendor coordinates without authorization.

### Step 4: Test Local Install First

Run `install:install-file` in development and switch the consumer POM from `systemPath` to a regular dependency. Run `mvn clean verify`; if the application must run, test runtime via `exec:java` or corresponding integration tests.

### Step 5: Deploy to a Hosted Repository

When authorized, publish the JAR and accurate POM with `deploy:deploy-file`. Separate read and write permissions and retain publish logs, checksums, and approver records if required by process.

### Step 6: Remove `system` Scope from the Consumer

**Before:**

~~~xml
<dependency>
    <groupId>dev.vendor</groupId>
    <artifactId>legacy-math</artifactId>
    <version>1.0.0</version>
    <scope>system</scope>
    <systemPath>${project.basedir}/lib/legacy-math-1.0.0.jar</systemPath>
</dependency>
~~~

**After:**

~~~xml
<dependency>
    <groupId>dev.vendor</groupId>
    <artifactId>legacy-math</artifactId>
    <version>1.0.0</version>
</dependency>
~~~

`<scope>compile</scope>` is unnecessary because it is the default, though it can be written explicitly if team conventions require it. If the library only serves tests, use `<scope>test</scope>`; if supplied by the container at runtime, consider `provided` per real semantics. **Do not mechanically convert every system-scoped dependency to `compile`.**

### Step 7: Verify the Build in a Clean Environment

Run on a fresh runner/container configured for repository read access:

~~~bash
mvn -B -ntp clean verify
mvn -B -ntp dependency:tree
~~~

Expected evidence: dependencies resolve via GAV; no manually copied `lib/` files are needed per machine; build/test/run pass all project checks. If CI lacks repository read permissions, fix permissions and settings rather than reverting to `systemPath`.

### Step 8: Clean Up Redundant Files and Dependency Traces

Only after verifying releases and CI success, update onboarding docs, remove the "copy JAR into lib" step, and decide whether to retain original JARs in an internal archive for auditing. Do not delete originals from approved storage; do not automatically delete other developers' local files.

## 10. Common Errors and How to Handle Them

### 10.1. `Could not find artifact dev.vendor:legacy-math:jar:1.0.0`

**Possible causes:** `install-file` was not run on this machine; installed into a different local repository; wrong GAV; artifact not published/accessible from remote; wrong repo/proxy/mirror URL; CI lacks credentials.

**How to handle:** compare consumer `pom.xml` with installed/deployed GAV; verify repository path and publish status; check settings, mirrors, and 401/403/404 details. Avoid changing versions randomly or reinstalling different JAR contents under the same GAV.

### 10.2. `'systemPath' should not point to files within the project directory`

**Cause:** the POM uses `scope=system` pointing to a JAR inside the project directory, making the POM non-portable across other projects.

**How to handle:** migrate to a repository as instructed. Changing `${project.basedir}/lib/...` to another absolute path only suppresses certain warnings and **does not solve** non-portability.

### 10.3. `The specified file ... not exists`

**Cause:** wrong `systemPath` or input file `-Dfile` for `install-file` does not exist relative to the current working directory.

**How to handle:** verify with OS file tools and check the working directory. If the path contains spaces, quote parameters/paths properly for your shell. Do not blame Maven Central when Maven was directed to use `systemPath`.

### 10.4. JAR Is in `lib/`, Yet Maven Does Not Find It

**Cause:** Maven Resolver does not automatically scan a `lib/` folder for standard dependencies.

**How to handle:** use `install:install-file` or upload to a remote repository; do not add the directory to the POM via `system` scope as a long-term solution.

### 10.5. JAR Installed Successfully, Yet the IDE Still Shows Errors

**Cause:** IDE has not reloaded the Maven project, uses a different local repository or settings, has a mismatched `version`, or lacks dependency metadata.

**How to handle:** Maven reload/reimport, check the IDE's Maven home/settings/local repo, and run `mvn dependency:tree` and `mvn compile` in the terminal to separate IDE issues from Maven issues.

### 10.6. `NoClassDefFoundError` at Runtime

**Cause:** compiler saw the primary JAR, yet runtime lacks a transitive library or the packaged application omitted dependencies.

**How to handle:** inspect real POM metadata, runtime scope, `dependency:tree`, and package/distribution contents. Do not fix by stuffing random JARs into `lib/` while ignoring version management.

### 10.7. JAR Works on a Laptop, Yet CI Cannot Find It

**Cause:** each machine has a separate local repository; `install-file` does not sync artifacts to CI.

**How to handle:** publish the artifact to a hosted remote repository and configure proper read URL/credentials. Test on a clean runner to confirm the build is truly reproducible.

### 10.8. `deploy-file` Receives HTTP 401/403

**Cause:** mismatched server ID, expired token or missing publish permission, read-only repo endpoint, or credentials not loaded.

**How to handle:** check `-DrepositoryId`, `<servers><server><id>`, permissions, and write URL; use secret stores and least privilege. Never paste tokens into tickets or repositories.

### 10.9. `deploy-file` Receives HTTP 400/409

**Possible causes:** repository policy disallows overwriting releases with the same version, deploying a snapshot into a releases repo, missing metadata, or invalid artifact path.

**How to handle:** check repository policies and coordinates/version. If it is a new binary, use a new version; do not try to bypass release immutability.

### 10.10. CI Downloads Dependencies from the Wrong Repository

**Cause:** `settings.xml` has different `<mirrors>`, active profiles, or repository ordering, or the URL in the POM does not match the team's repository.

**How to handle:** inspect `mvn help:effective-settings` and resolver logs. Do not place credentials in `pom.xml`. When enabling `-X` debug logging, scrub sensitive info before sharing logs publicly.

### 10.11. Offline Build Only Works on One Machine

**Cause:** `mvn -o` uses only cached artifacts. The machine that ran `install-file` has the JAR; others do not.

**How to handle:** enable online access in environments permitted to reach remote repos or seed the cache through an approved process; offline mode is not an artifact distribution mechanism.

### 10.12. `system` Scope Lacks Transitive Dependencies

**Cause:** `system` bypasses fetching artifact/POM metadata from repositories. The referenced JAR does not describe its dependencies for consumers.

**How to handle:** publish the JAR alongside a POM containing accurate dependency metadata; until then, declare genuinely needed dependencies directly and test runtime. Avoid publishing "guessed" POMs that produce wrong dependency graphs.

## 11. Repository Management and the Software Supply Chain

When a team starts managing JARs outside Maven Central, establish clear rules:

1. **Provenance:** record URL/publisher, release details, SHA-256, and approver where appropriate.
2. **License:** verify usage rights, internal distribution rights, and license obligations; proprietary JARs must generally not be published publicly.
3. **Versioning:** each release GAV has immutable bytes per policy; bugfix builds use a new version.
4. **Metadata:** prefer vendor POMs; if self-authored, state GAV/dependencies accurately without fabrication.
5. **Permissions:** separate publish accounts from read accounts, using expiring tokens and least privilege.
6. **Security:** vulnerability/SBOM scanning if required by workflow; note cases where binaries lack source code or vendor signatures.
7. **Repositories:** distinguish hosted, proxy, and group/virtual repos; publish to the right hosted repo and resolve through the team-defined read URL.
8. **Reproducibility:** build on clean runners without relying on artifacts someone previously installed locally.
9. **Auditing:** retain publish logs and change records; do not delete or overwrite widely built/deployed artifacts.
10. **Revocation:** if a critical defect is found in a JAR, have a process to revoke access, block the version, and migrate to a replacement version.

**Note on file-based repositories:** Maven can support `file://` URLs in some situations, yet using shared network folders or committing a repository directory into source control often creates write-permission, consistency, and maintenance problems. For real teams/CI, prefer a repository manager with metadata and access control.

## 12. When Might `systemPath` Still Appear?

Some legacy codebases or binary SDKs with special distribution terms still use `system` scope. If **forced** to keep it short-term, manage the risk:

- Document the legal/technical reason and a removal deadline.
- Ensure the path exists on every supported build environment; use `${project.basedir}` if temporarily inside the project while accepting Maven warnings.
- Verify the JAR has the exact checksum and version on each environment.
- Test runtime and packaging, because compilation success is insufficient.
- Do not publish a module POM containing a system path assuming downstream consumers will resolve it automatically.
- Plan migration to an internal repository as soon as rights and infrastructure allow.

**Do not:** use `systemPath` to work around resolver errors caused by mistyping GAV; keep JARs in Git without license records; clear the local Maven cache as a first-resort fix; or put repository passwords in POMs.

## 13. Hands-On Exercises

**Exercise 1 — identify the flaw:**

~~~xml
<dependency>
    <groupId>dev.vendor</groupId>
    <artifactId>legacy-math</artifactId>
    <version>1.0.0</version>
    <scope>system</scope>
    <systemPath>${project.basedir}/lib/legacy-math-1.0.0.jar</systemPath>
</dependency>
~~~

Why can a build succeed on machine A yet fail on CI? **Answer:** the JAR at the project path may not exist in CI; Maven does not download system dependencies from repositories. This scope also lacks standard metadata-backed artifact distribution.

**Exercise 2 — switch to a standard dependency:** rewrite the POM leaving only `groupId`, `artifactId`, and `version`. What must happen beforehand? **Answer:** install the JAR into the local repo of the environment running the build, or publish it to a remote repo Maven can read; then verify GAV and classpath.

**Exercise 3 — GAV and layout:** for `com.example.vendor:invoice-sdk:2.4.0`, state the expected path under `~/.m2/repository`. **Answer:** `com/example/vendor/invoice-sdk/2.4.0/invoice-sdk-2.4.0.jar` and the POM at the same coordinates when installed/published properly.

**Exercise 4 — prove locality:** run the Section 6 practice on a machine where the JAR was installed, then consider a machine lacking the JAR and without remote access. Why do results differ? **Answer:** local repositories are not shared automatically; a clean machine/CI needs a remote repository or a controlled installation step.

**Exercise 5 — distinguish `install` and `deploy`:** which command is for a laptop, and which allows the whole team to download? **Answer:** `install:install-file` writes to the local repo; `deploy:deploy-file` publishes to a remote hosted repository.

**Exercise 6 — metadata:** JAR A needs JAR B at runtime, yet A was published with `generatePom=true` producing a minimal POM. What happens? **Answer:** Maven does not infer dependency B; an accurate real POM or a direct dependency in the consumer is needed.

**Exercise 7 — security:** a partner sends a JAR without license documentation and without a verified checksum. Should you publish it immediately to the company repository? **Answer:** no; verify origin, license, and integrity per policy before distributing.

**Exercise 8 — deploy error:** `deploy-file` returns 403 even though you can download artifacts from the same URL. Why? **Answer:** the account may have read-only access; the endpoint may not be a hosted write repository, or `repositoryId` does not match credentials in settings.

## 14. Checklist Before Finishing Migration

- [ ] Identified the exact JAR file, version, publisher, and usage rights.
- [ ] Recorded checksum/provenance and verified against a trusted source.
- [ ] Chose an organization-controlled GAV without colliding with public artifacts.
- [ ] Used `install:install-file` to test on a development machine.
- [ ] Replaced `scope=system` and `systemPath` with a standard GAV dependency in the consumer POM.
- [ ] Verified compile, test, and runtime/classpath on appropriate Java 17+.
- [ ] Verified POM metadata and important transitive dependencies.
- [ ] If shared across a team, published to a remote hosted Maven repository with proper permissions.
- [ ] Configured consumer/CI with read URLs, mirrors, and secure credentials.
- [ ] Tested with a clean local repository or clean CI runner, without manual JAR installation.
- [ ] Verified consistent artifact bytes/versions without silently overwriting releases.
- [ ] Updated project documentation and removed manual JAR-copying steps if no longer needed.
- [ ] Kept revocation procedures/records in case a vulnerability or license issue is discovered.

## 15. Official Documentation

1. [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): dependency scopes, especially `system` and its deprecation/discouragement warning.
2. [Apache Maven — Guide to installing third-party JARs](https://maven.apache.org/guides/mini/guide-3rd-party-jars-local.html): putting a JAR into the Maven local repository.
3. [Maven Install Plugin — install-file](https://maven.apache.org/plugins/maven-install-plugin/install-file-mojo.html): syntax and parameters `file`, `groupId`, `artifactId`, `version`, `packaging`, and `pomFile`.
4. [Apache Maven — Guide to deploying third-party JARs](https://maven.apache.org/guides/mini/guide-3rd-party-jars-remote.html): deploying third-party artifacts to a remote repository.
5. [Maven Deploy Plugin — deploy-file](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-file-mojo.html): configuring `repositoryId`, `url`, `file`, and `pomFile`.
6. [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): `servers`, `mirrors`, repositories, proxies, credentials, and local repository.
7. [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html): distinguishing local/remote repositories and how Maven resolves artifacts.
8. [Apache Maven — POM Reference](https://maven.apache.org/pom.html): `dependencies`, `dependencyManagement`, `repositories`, and `distributionManagement`.
