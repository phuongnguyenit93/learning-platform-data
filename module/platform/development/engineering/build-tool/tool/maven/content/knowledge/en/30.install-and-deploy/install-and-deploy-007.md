# `install-file` and `deploy-file` for Libraries Without a Standard Maven Release Process

## 1. Scenario: you have a JAR, yet Maven cannot find the artifact

A Java 17 project uses a legacy vendor library. The vendor delivers `vendor-greeter-1.0.0.jar` through a company-approved channel, yet there is no artifact on Maven Central, no public Maven repository, and no official CI/CD pipeline building/publishing that library.

If you add to `pom.xml`:

~~~xml
<dependency>
    <groupId>com.acme.legacy</groupId>
    <artifactId>vendor-greeter</artifactId>
    <version>1.0.0</version>
</dependency>
~~~

Maven searches configured repositories for the artifact with coordinates `com.acme.legacy:vendor-greeter:1.0.0`. Maven **does not automatically scan your Downloads folder or `lib/` in the project** to match an arbitrary JAR file with a dependency declaration.

That is when two goals are used **as a controlled solution for an externally produced artifact**:

- **`install:install-file`** from the Maven Install Plugin: installs an existing JAR/POM file into the **local Maven repository** of the running environment.
- **`deploy:deploy-file`** from the Maven Deploy Plugin: uploads an existing JAR/POM file to **a target Maven repository**, usually an internal repository manager, so other build machines can resolve it.

These two goals solve an **artifact distribution problem**—they do not compile/test the library's source, do not guarantee binary compatibility, do not grant copyright/license rights, and do not scan for malware/CVEs. Nor do they replace a standard release pipeline if the team has source access and CI/CD.

Lesson goals: understand when to use each goal, assign valid Maven coordinates, handle POM/transitive dependencies, complete a runnable Java 17 lab from a manually built JAR, test publishing to a local `file://` repository, and know the safety prerequisites before publishing to an internal repository.

## 2. Comparing ways to provide a dependency

| Case | Appropriate approach | Scope of impact |
| --- | --- | --- |
| Library already exists on Maven Central | Declare `<dependency>` with GAV | Maven resolves automatically from allowed repositories |
| Library is in an internal Maven repository | Declare dependency and repository/mirror | Any authorized build can resolve it |
| Vendor JAR on a developer machine, one-off test | `install:install-file` | Only that machine's local repository |
| Vendor JAR needed by CI/team, no pipeline yet | `deploy:deploy-file` after review to a hosted repository | Consumers connected to the target repository |
| Library whose source and POM are team-owned | `mvn clean verify` then `mvn deploy` | Standard build/test/publish chain |
| Need to build sibling modules together | Maven Reactor from aggregator | Artifacts created/resolved within the same reactor |
| Physical JAR path inside the source tree | Only under special policy | Avoid `system`/`systemPath` as it hurts reproducibility |

**Do not pick `install-file` as a long-term CI process** just because it makes a personal laptop “work.” Clean CI agents and teammates will lack this local artifact unless provisioning is reliably repeated.

**Do not pick `deploy-file` just to test a library locally.** Deployment publishes an artifact to a repository; it can affect others, snapshots/releases, audits, and content licensing.

## 3. GAV, type, and classifier: Maven manages artifacts by coordinates

Maven typically identifies a dependency using:

~~~text
groupId:artifactId:version[:type[:classifier]]
~~~

For example:

~~~text
com.acme.legacy:vendor-greeter:1.0.0:jar
~~~

From there, the default Maven repository layout corresponds to:

~~~text
com/acme/legacy/vendor-greeter/1.0.0/
    vendor-greeter-1.0.0.jar
    vendor-greeter-1.0.0.pom
~~~

Role of each component:

- `groupId`: namespace of the organization or owning group, e.g., `com.acme.legacy`.
- `artifactId`: module/library name, e.g., `vendor-greeter`.
- `version`: **actual** version of the binary, e.g., `1.0.0`.
- `packaging`/`type`: typically `jar` for a Java library, or `pom`, `war`, `zip` depending on the target.
- `classifier`: label for a secondary artifact such as `sources`, `javadoc`, `tests`, `linux-x86_64`.

**Do not arbitrarily change versions to mask differing bytes.** If a vendor supplies a new patch, assign a clear new release identifier. Overwriting a release artifact at the same GAV with different content breaks reproducibility and causes cache conflicts.

### 3.1. `packaging` differs from `classifier`

Main library:

~~~text
com.acme.legacy:vendor-greeter:1.0.0:jar
~~~

Sources artifact:

~~~text
com.acme.legacy:vendor-greeter:1.0.0:jar:sources
~~~

An artifact with classifier `sources` is normally **not** a JAR containing compiled classes for runtime use. If you accidentally publish the sources JAR in place of the main artifact, downstream compilers will not find `VendorGreeter.class`.

When using `install-file`/`deploy-file` for the main JAR, **do not pass `-Dclassifier=sources`**. Only specify a classifier when actually publishing a secondary artifact.

## 4. How does `install-file` differ from `install`?

Maven lifecycle:

~~~bash
mvn clean install
~~~

runs phases up to `install`, typically including compile/test/package, and then **installs the artifact built by the current project** into the local repository.

Direct goal:

~~~bash
mvn org.apache.maven.plugins:maven-install-plugin:3.2.0:install-file ...
~~~

installs **an existing file** into the local repository under the declared GAV and metadata. It has no knowledge of the JAR's source, does not compile Java, does not run the vendor's tests, and does not publish to a server.

Comparison:

| | `mvn install` | `install:install-file` |
| --- | --- | --- |
| Artifact source | Currently building Maven project | Existing JAR/POM file |
| Compile/test project | Per lifecycle up to `install` | Performs no build/test on input file |
| Storage target | Local Maven repository | Local Maven repository |
| Use when | You own the standard project/POM build | External artifact not yet in a repository |
| Effect on clean CI | Project has source/pipeline to rebuild | Must re-supply file / re-provision local repo |

**The plugin version in this lesson** is `maven-install-plugin:3.2.0`. Invoking the **fully qualified goal** keeps behavior more predictable than bare `mvn install:install-file`, where plugin version may vary with plugin resolution/configuration.

## 5. How does `deploy-file` differ from `deploy`?

Maven lifecycle:

~~~bash
mvn clean deploy
~~~

is for a Maven project with a build/test/package workflow and appropriate `distributionManagement` configuration; upon reaching the `deploy` phase, the Maven Deploy Plugin publishes project artifacts, POM, and attachments to the chosen remote repository.

Direct goal:

~~~bash
mvn org.apache.maven.plugins:maven-deploy-plugin:3.2.0:deploy-file ...
~~~

is for an **existing file**. It needs:

- `-Dfile=...`: path to the source file.
- `-Durl=...`: destination repository URL.
- `-DrepositoryId=...`: ID used to look up credentials in Maven settings when needed.
- GAV/packaging or `-DpomFile=...`.
- Appropriate deploy permissions, especially for release repositories.

**`deploy-file` does not run `clean`, `test`, or `verify` on the project that produced the JAR.** Before publishing, you must have separate checks for source provenance, checksums/signatures, licenses, security, and dependency metadata.

Current documentation uses Maven Deploy Plugin **3.2.0**; avoid copying legacy plugin 2.x commands whose options/layouts changed without checking the corresponding documentation.

## 6. Local repository and remote repository: two different layers

For example, on Linux/macOS, the default local Maven repo is usually:

~~~text
~/.m2/repository/
    com/acme/legacy/vendor-greeter/1.0.0/
        vendor-greeter-1.0.0.jar
        vendor-greeter-1.0.0.pom
~~~

On Windows, the default local repository sits under the user's home directory, typically:

~~~text
%USERPROFILE%\.m2\repository\
~~~

It can be configured differently via Maven settings or for a single Maven invocation via `-Dmaven.repo.local=...`.

A **remote Maven repository** is a Maven Repository Manager endpoint or a repository following Maven layout, e.g.:

~~~text
https://repository.example.invalid/repository/thirdparty-releases/
~~~

The `.invalid` address above is only a **nonexistent example**, impossible to deploy to in reality; use an internal URL authorized by an administrator. Never try to upload an artifact to Maven Central or an arbitrary repository if you do not own/manage the namespace and publishing rights.

### 6.1. `install-file` does not solve clean CI

If you install a JAR into the local repo on a laptop:

~~~text
Laptop A: dependency resolution PASSES
Laptop B: artifact missing
Clean CI agent: artifact missing
~~~

Other machines do not automatically see laptop A's contents. For team reuse:

1. Maintain a proper internal repository manager (Nexus/Artifactory/managed Maven repository).
2. Publish the vetted JAR + POM to that repository.
3. Grant repository read permissions to consumers.
4. Configure Maven settings/mirrors or `<repositories>` per policy.
5. Use immutable versions; record provenance, checksums, and license details.
6. Verify from a clean local repo before concluding the artifact is distributed.

## 7. Java 17 lab: create a JAR without a Maven project, then install via `install-file`

To illustrate without needing a real vendor binary or server upload permissions, we build a minimal “vendor library” with `javac`/`jar`. We then simulate receiving **only the JAR**, with no Maven POM.

### 7.1. Lab structure

~~~text
thirdparty-lab/
├── vendor-src/
│   └── com/acme/legacy/
│       └── VendorGreeter.java
├── vendor/                       (JAR created here)
│   └── vendor-greeter-1.0.0.jar
├── build/                        (intermediate class output)
│   └── vendor-classes/...
└── consumer/
    ├── pom.xml
    └── src/
        ├── main/java/com/example/consumer/App.java
        └── test/java/com/example/consumer/AppTest.java
~~~

The `vendor/` and `build/` folders may not exist initially. **Do not commit third-party JARs to Git just because the lab has a `vendor/` folder**; real projects require binary artifact policies and separate license reviews.

### 7.2. Simulated library source

Create `vendor-src/com/acme/legacy/VendorGreeter.java`:

~~~java
package com.acme.legacy;

public final class VendorGreeter {

    private VendorGreeter() {
    }

    public static String hello(String name) {
        String cleaned = name == null ? "" : name.trim();

        if (cleaned.isEmpty()) {
            cleaned = "guest";
        }

        return "Hello, " + cleaned + "!";
    }
}
~~~

This is Java 17-compatible code with no external dependencies beyond the JDK. `hello(" Maven ")` returns `"Hello, Maven!"`, and `hello(null)` returns `"Hello, guest!"`. This lets us test **specific behavior**, not merely class existence.

### 7.3. Compile and create the JAR with JDK tools

Inside `thirdparty-lab/`. POSIX shell:

~~~bash
mkdir -p build/vendor-classes vendor
javac --release 17 -d build/vendor-classes vendor-src/com/acme/legacy/VendorGreeter.java
jar --create --file vendor/vendor-greeter-1.0.0.jar -C build/vendor-classes .
jar tf vendor/vendor-greeter-1.0.0.jar
~~~

On Windows PowerShell, directory creation step:

~~~powershell
New-Item -ItemType Directory -Force -Path "build/vendor-classes" | Out-Null
New-Item -ItemType Directory -Force -Path "vendor" | Out-Null
javac --release 17 -d build/vendor-classes vendor-src/com/acme/legacy/VendorGreeter.java
jar --create --file vendor/vendor-greeter-1.0.0.jar -C build/vendor-classes .
jar tf vendor/vendor-greeter-1.0.0.jar
~~~

The JAR listing includes entries:

~~~text
META-INF/
META-INF/MANIFEST.MF
com/
com/acme/
com/acme/legacy/
com/acme/legacy/VendorGreeter.class
~~~

Output of `jar tf` may vary slightly in order/entries by JDK, but must include **`com/acme/legacy/VendorGreeter.class`**. This proves the JAR contains the needed compiled class; it does not yet prove the class behaves properly or that the JAR is safe.

### 7.4. Install the JAR into the local Maven repository

From `thirdparty-lab/`:

~~~bash
mvn -B org.apache.maven.plugins:maven-install-plugin:3.2.0:install-file -Dfile=vendor/vendor-greeter-1.0.0.jar -DgroupId=com.acme.legacy -DartifactId=vendor-greeter -Dversion=1.0.0 -Dpackaging=jar -DgeneratePom=true
~~~

Full breakdown:

| Option | Value | Role |
| --- | --- | --- |
| `-Dfile` | `vendor/vendor-greeter-1.0.0.jar` | Existing file to install |
| `-DgroupId` | `com.acme.legacy` | Maven group namespace |
| `-DartifactId` | `vendor-greeter` | Artifact name |
| `-Dversion` | `1.0.0` | Version of the imported binary |
| `-Dpackaging` | `jar` | Artifact type/extension |
| `-DgeneratePom` | `true` | Generates a minimal POM since the vendor supplied none |

Once the goal finishes, the local Maven repository holds the artifact in GAV layout. The minimal POM may carry only essential metadata like GAV/packaging; **it does not infer any transitive dependencies** from bytecode references.

**Do not run `mvn clean install` in `thirdparty-lab` to install the vendor JAR.** That folder is not a Maven project with a vendor POM. The `install-file` goal takes **the file directly**.

### 7.5. Why is `generatePom=true` suitable only for standalone JARs or after checking dependencies?

`VendorGreeter` in the demo uses only the JDK, so a generic POM suffices for consumer dependency resolution.

In a real library, however:

~~~text
vendor-analytics.jar
    uses org.slf4j.Logger
    uses com.fasterxml.jackson.databind.ObjectMapper
    uses another-native-library...
~~~

If you publish only a generic POM with GAV, Maven **will not know** the vendor JAR also needs SLF4J, Jackson, or a native component. A consumer may compile or start partially and then fail with:

~~~text
java.lang.NoClassDefFoundError: org/slf4j/Logger
~~~

The right solution is to **obtain the official POM from the vendor** when available, or craft an approved POM describing accurate dependency metadata and test the runtime classpath in a clean environment. Do not guess transitive versions just to stop Maven from throwing `ClassNotFoundException` on a single test case.

## 8. Consumer project using the newly installed JAR

After `install-file` succeeds, create a Maven project with the corresponding GAV dependency. This project is an application **independent** of the vendor library.

### 8.1. Complete `consumer/pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>consumer</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.acme.legacy</groupId>
            <artifactId>vendor-greeter</artifactId>
            <version>1.0.0</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.7.0</version>
                <configuration>
                    <mainClass>com.example.consumer.App</mainClass>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Key points:**

- `com.acme.legacy:vendor-greeter:1.0.0` must match the **exact GAV** used with `install-file`.
- Default scope is `compile`, which is appropriate because the running program needs `VendorGreeter`.
- JUnit 5 is a separate `test` dependency unrelated to the vendor JAR.
- Compiler plugin 3.13.0 targets `--release 17` via the property.
- Surefire 3.5.2 runs JUnit Jupiter in the `test` phase.
- Exec Plugin specifies the main class and runs via `exec:java` when invoked from the CLI.
- The project **does not use** `systemPath` or manually add the vendor JAR via Java compiler classpath flags.
- `mvn -f consumer/pom.xml clean verify` tests the application against the library in the Maven repository; **it does not build the vendor source**.

### 8.2. `consumer/src/main/java/com/example/consumer/App.java`

~~~java
package com.example.consumer;

import com.acme.legacy.VendorGreeter;

public final class App {

    private App() {
    }

    public static String message(String name) {
        return VendorGreeter.hello(name);
    }

    public static void main(String[] args) {
        System.out.println(message("Maven"));
    }
}
~~~

### 8.3. `consumer/src/test/java/com/example/consumer/AppTest.java`

~~~java
package com.example.consumer;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {

    @Test
    void greetsNamedCaller() {
        assertEquals("Hello, Linh!", App.message(" Linh "));
    }

    @Test
    void greetsGuestWhenNameMissing() {
        assertEquals("Hello, guest!", App.message(null));
    }
}
~~~

Two assertions verify the vendor class's behavior from the JAR, including blank/`null` handling. This **does not replace QA/supply-chain auditing of external libraries**, yet proves the consumer connects to the right class and sample behavior.

### 8.4. Build, test, and run the application

From `thirdparty-lab/`:

~~~bash
mvn -B -f consumer/pom.xml clean verify
mvn -q -f consumer/pom.xml exec:java
~~~

**Stdout of the `App` application:**

~~~text
Hello, Maven!
~~~

Maven/Exec Plugin may print additional logs/diagnostics if quiet mode is not used, but the Java main prints only this line with a trailing newline.

Expected build behavior:

- Maven resolves `com.acme.legacy:vendor-greeter:1.0.0` from the local repository.
- Compiler finds `com.acme.legacy.VendorGreeter`.
- Surefire runs **2 test methods** and checks two expected strings.
- `verify` completes if tests pass.
- Exec Plugin runs `App.main` with the dependency classpath.

**Do not run `java -jar consumer/target/consumer-1.0.0.jar` expecting standalone execution**: the demo POM does not build a fat JAR or set a manifest `Main-Class`. Packaging a standalone executable requires separate configuration (e.g., Shade Plugin/distribution with dependencies); that is a different concern from `install-file`.

## 9. Reading the local repository and inspecting the artifact

Maven coordinates map to group paths:

~~~text
com.acme.legacy:vendor-greeter:1.0.0
    -> com/acme/legacy/vendor-greeter/1.0.0/
         vendor-greeter-1.0.0.jar
         vendor-greeter-1.0.0.pom
~~~

The default Maven local repository is usually `${user.home}/.m2/repository`, though settings can override it. On POSIX:

~~~bash
ls -l ~/.m2/repository/com/acme/legacy/vendor-greeter/1.0.0/
~~~

On Windows PowerShell:

~~~powershell
Get-ChildItem "$env:USERPROFILE\.m2\repository\com\acme\legacy\vendor-greeter\1.0.0"
~~~

These commands apply only when the local repository uses the default path. If CI or the user passes `-Dmaven.repo.local`, check that configured directory; **do not conclude an artifact is missing just because default `.m2` is empty**.

To see which GAV the consumer project uses:

~~~bash
mvn -B -f consumer/pom.xml dependency:tree
~~~

A relevant branch to look for:

~~~text
com.example:consumer:jar:1.0.0
  com.acme.legacy:vendor-greeter:jar:1.0.0:compile
~~~

This is an **illustrative shortened form**, not the full stdout of the Dependency Plugin, which also includes JUnit test dependencies.

### 9.1. Verifying bytes and provenance

Before installing or deploying a real library:

- Record vendor name, version, and authorized internal download source.
- Verify digital signatures when the vendor provides verifiable signatures.
- Compare the file's SHA-256 against a value obtained over a trusted channel.
- Scan for malware/vulnerabilities per policy.
- Check internal redistribution licensing; purchasing a license does not always grant redistribution rights.
- Record Java bytecode target/API compatibility.
- Record required dependencies and version constraints.

POSIX:

~~~bash
sha256sum vendor/vendor-greeter-1.0.0.jar
~~~

PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 vendor/vendor-greeter-1.0.0.jar
~~~

**A hash alone only proves bytes match a reference**, not that the source is trustworthy if the checksum came from the same untrusted source. A trusted channel is required for checksums/signatures/provenance.

## 10. Using `pomFile`: when a vendor POM beats a generic POM

If you receive an official or reviewed `vendor-greeter-1.0.0.pom`, prefer:

~~~bash
mvn -B org.apache.maven.plugins:maven-install-plugin:3.2.0:install-file -Dfile=vendor/vendor-greeter-1.0.0.jar -DpomFile=vendor/vendor-greeter-1.0.0.pom
~~~

The plugin reads GAV/packaging from the POM when present. The POM path must exist and match the binary. **If the POM is unapproved or has wrong coordinates/transitives, using `pomFile` does not automatically make it right.**

### 10.1. Example of a minimal yet deliberate metadata POM

For the demo library **with no dependencies outside the JDK**, a minimal complete POM can be:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.acme.legacy</groupId>
    <artifactId>vendor-greeter</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>
    <name>Vendor Greeter</name>
    <description>Java 17 demonstration artifact for an internal Maven lab</description>
</project>
~~~

Place this file at `vendor/vendor-greeter-1.0.0.pom` **if you choose the install-with-pom approach**. There is no need for `-DgeneratePom=true` when `-DpomFile` is supplied.

This POM fits **only** the self-built lab JAR. For real vendors, use accurate metadata and SCM/license information if available, and **do not declare a fake license** just to make compliance reports pass.

### 10.2. Example showing why transitive dependencies must be declared

A real binary might need:

~~~java
// Code excerpt illustrating a different vendor implementation:
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
~~~

If the vendor class references the SLF4J API at runtime, the publisher-provided POM may need the dependency:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.slf4j</groupId>
        <artifactId>slf4j-api</artifactId>
        <version>2.0.16</version>
    </dependency>
</dependencies>
~~~

**This is only an illustrative fragment for another JAR that uses SLF4J**, not a required dependency of `VendorGreeter` in the lab. For real artifacts, versions, scopes, exclusions, and runtime dependencies must be confirmed from the vendor, source, documentation, or testing.

If only a generic POM is generated, Maven cannot know about these dependencies. Errors may surface only when the consumer calls a method after deployment, because class loading can be deferred.

### 10.3. Do not treat a random POM grabbed from the Internet as a source of truth

A POM accompanying a JAR may contain repository URLs, transitive dependencies, plugin/build metadata, or license/SCM details. For unfamiliar artifacts, review references and resolution policies before placing them into production CI. Especially avoid blindly trusting a POM of unknown origin just because its filename matches the JAR.

## 11. `deploy-file`: testing safe publishing to a file-based Maven repository

You do not need an artifact server account to understand `deploy-file`. A Maven repository can have a `file://` URL pointing to a local directory; this is a **test of Maven repository layout**, not a real remote server or production publish.

### 11.1. Preparing the target directory

On POSIX/Linux/macOS, use the example:

~~~bash
mkdir -p /tmp/maven-thirdparty-repo
~~~

Corresponding repo URL:

~~~text
file:///tmp/maven-thirdparty-repo
~~~

On Windows, an example dedicated authorized directory:

~~~powershell
New-Item -ItemType Directory -Force -Path "C:\temp\maven-thirdparty-repo" | Out-Null
~~~

Corresponding repo URL:

~~~text
file:///C:/temp/maven-thirdparty-repo
~~~

These are **two OS-specific independent examples**; you will not normally run both verbatim on one machine. Choose an authorized path, never pointing to the default Maven local cache directory or a production server.

### 11.2. Deploying the demo JAR into a POSIX file repository

From `thirdparty-lab/`, using the POSIX URL:

~~~bash
mvn -B org.apache.maven.plugins:maven-deploy-plugin:3.2.0:deploy-file -Dfile=vendor/vendor-greeter-1.0.0.jar -DgroupId=com.acme.legacy -DartifactId=vendor-greeter -Dversion=1.0.0 -Dpackaging=jar -DgeneratePom=true -DrepositoryId=training-file-repo -Durl=file:///tmp/maven-thirdparty-repo
~~~

Replace `-Durl` with `file:///C:/temp/maven-thirdparty-repo` on Windows if using the Windows directory above.

**Explanation:**

- `-Dfile`: binary to publish.
- `-DgroupId`, `-DartifactId`, `-Dversion`, `-Dpackaging`: coordinates/metadata.
- `-DgeneratePom=true`: creates a minimal POM since the lab JAR has no upstream POM.
- `-DrepositoryId=training-file-repo`: repo ID used to look up server credentials when required; a local file repo normally needs no username/password.
- `-Durl=file:///...`: target repository layout.
- Maven Deploy Plugin may create Maven metadata/checksums per repository mechanics, depending on plugin version and transport.

This is a **command writing to the local filesystem**: run it only in the lab when the target path is permitted. Do not run a similar command with an internal release server URL without the owner's upload authorization.

### 11.3. Checking results in the file repository

On POSIX:

~~~bash
find /tmp/maven-thirdparty-repo/com/acme/legacy/vendor-greeter -type f
~~~

Key items must include:

~~~text
.../com/acme/legacy/vendor-greeter/1.0.0/vendor-greeter-1.0.0.jar
.../com/acme/legacy/vendor-greeter/1.0.0/vendor-greeter-1.0.0.pom
~~~

Checksums or `maven-metadata.xml` may also be present; filenames depend on the repository implementation and plugin version. **Do not use seeing a JAR in the destination folder as the sole proof**: inspect the POM, exact version, bytes, and the ability of a consumer to resolve from that repository.

### 11.4. Installing to the local repository is not the same as deploying to a file repository

These two paths differ:

~~~text
~/.m2/repository/com/acme/legacy/vendor-greeter/1.0.0/...
/tmp/maven-thirdparty-repo/com/acme/legacy/vendor-greeter/1.0.0/...
~~~

The first is the consumer's local Maven repository; the second is the **destination repository** published to by Maven Deploy Plugin via the `file://` URL. Although both reside on the same lab machine, they play different roles. In enterprises, the destination repository is usually an HTTPS hosted Maven repository.

## 12. Consumer resolving from the newly deployed repository

A consumer wishing to read an artifact from a `file://` repository must have that resolution source configured. When run against a Maven local repo that already holds the artifact from section 7, Maven can use the cache and **fail to verify the target repository**.

To properly test remote resolution behavior, configure a `<repository>` whose **id/url matches the test file repo**.

The POM snippet below goes directly inside `<project>` of `consumer/pom.xml` for the POSIX lab only:

~~~xml
<repositories>
    <repository>
        <id>training-file-repo</id>
        <url>file:///tmp/maven-thirdparty-repo</url>
        <releases>
            <enabled>true</enabled>
        </releases>
        <snapshots>
            <enabled>false</enabled>
        </snapshots>
    </repository>
</repositories>
~~~

In the Windows lab, the corresponding URL is `file:///C:/temp/maven-thirdparty-repo`. This is a **POM snippet to add to the project**, not a second standalone POM.

### 12.1. Using an isolated local repo to avoid false positives

POSIX shell:

~~~bash
mvn -B -Dmaven.repo.local=/tmp/maven-isolated-local-repo -f consumer/pom.xml clean verify
~~~

This command makes the consumer use a local repository **distinct from** the personal repository that received `install-file`. With internet/plugin repositories available, Maven downloads build plugins/JUnit from valid sources and downloads the vendor artifact from the declared file repository.

If the project only builds when `~/.m2/repository` has the JAR yet **fails** with an isolated local repo, publication/repository configuration is not yet proven right.

**Note:** specifying `-Dmaven.repo.local` isolates all artifacts, including Maven plugins and JUnit. A machine lacking network/cached artifacts in the isolated repo may fail due to missing plugins from Central. Distinguish repository/plugin connectivity errors from vendor artifact errors.

### 12.2. Do not commit personal file URLs into a production POM

The `file:///tmp/...` example is strictly for learning. Production consumers should use:

- A stable internal repository URL.
- A repository manager/mirror per organization policy.
- Read access control.
- Credentials in settings/CI secret infrastructure when required.
- Build reproducibility from a clean CI agent.

A `file:///C:/temp/...` path committed in a POM will not work on Linux CI. Do not treat copying a developer's entire `~/.m2/repository` as an artifact cache as a standard dependency management practice.

## 13. `deploy-file` into an internal hosted Maven repository

Once authorized by the repository owner, you can target an HTTPS hosted repo, e.g., an **illustrative non-working URL**:

~~~text
https://repo.example.invalid/repository/thirdparty-releases/
~~~

Command form:

~~~bash
mvn -B org.apache.maven.plugins:maven-deploy-plugin:3.2.0:deploy-file -Dfile=vendor/vendor-greeter-1.0.0.jar -DgroupId=com.acme.legacy -DartifactId=vendor-greeter -Dversion=1.0.0 -Dpackaging=jar -DgeneratePom=true -DrepositoryId=thirdparty-hosted -Durl=https://repo.example.invalid/repository/thirdparty-releases/
~~~

**Do not run this command verbatim to publish**: the `.invalid` URL is a placeholder and must be replaced with an authorized real repository. When writing to a repository, ensure authorization, checksums, POM metadata, legal/compliance approval, and version policies are in place.

### 13.1. `repositoryId` and `settings.xml`

Maven retrieves authentication credentials from `<servers>` in user/CI `settings.xml`. Use the same ID as `-DrepositoryId`:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <servers>
        <server>
            <id>thirdparty-hosted</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_TOKEN}</password>
        </server>
    </servers>
</settings>
~~~

This is a **sample `settings.xml` for controlled environments**, using environment placeholders instead of real passwords. Maven supports environment property interpolation in settings depending on version; CI can generate settings from a secret store. If environment variables are unset, authentication fails; never let Maven deploy with unresolved placeholder values.

**Do not commit `settings.xml` containing secrets to Git**, never print passwords/tokens in Maven commands, and never send credentials in chats/logs. Use TLS/HTTPS, short-lived tokens, and write permission scoped only to the required hosted repo.

### 13.2. Trap of matching `repositoryId` with a wrong URL

In Maven, `repositoryId` is used to look up server credentials. In certain versions/configurations, if an ID is paired with a URL different from the authorized repo, credentials risk being sent to an unintended endpoint. Newer Maven versions include mechanisms binding server credential origins, yet **do not rely solely on defaults**.

Before deploying:
- Confirm the exact `https://` URL from the repository admin.
- Confirm `repositoryId` and the corresponding `<server><id>`.
- Do not allow an untrusted project/POM to dictate a URL using an ID that holds credentials.
- Separate read tokens and write tokens, choosing minimal scope.
- Verify host/certificates; never disable TLS verification to “fix” errors.
- Use approvals and audit logs for publication.

### 13.3. Is `distributionManagement` required for `deploy-file`?

**No**, not for the `deploy:deploy-file` goal when you supply `-Durl` and `-DrepositoryId` directly. `distributionManagement` matters for the **project lifecycle `mvn deploy`**.

A standard configuration for a team-built project:

~~~xml
<distributionManagement>
    <repository>
        <id>releases-hosted</id>
        <url>https://repo.example.invalid/repository/releases/</url>
    </repository>
    <snapshotRepository>
        <id>snapshots-hosted</id>
        <url>https://repo.example.invalid/repository/snapshots/</url>
    </snapshotRepository>
</distributionManagement>
~~~

This is a **POM snippet**, used when the team owns the source and standard release flow; it does not need to be placed into the lab's consumer project just to read the library.

**`<repositories>` is where consumers look up dependencies; `<distributionManagement>` is where a project is published via its lifecycle.** Never substitute one for the other.

## 14. `pomFile` during deploy to preserve transitive metadata

If a valid vendor POM is available:

~~~bash
mvn -B org.apache.maven.plugins:maven-deploy-plugin:3.2.0:deploy-file -Dfile=vendor/vendor-greeter-1.0.0.jar -DpomFile=vendor/vendor-greeter-1.0.0.pom -DrepositoryId=training-file-repo -Durl=file:///tmp/maven-thirdparty-repo
~~~

This is an **alternative** to the GAV/generic POM command when the POM already holds metadata. Do not run two publish commands with **the same release coordinates** into the same repo if the repository enforces immutability; pick the accurate metadata approach **before publishing**.

### 14.1. Why not set `generatePom=false` by default?

- With `pomFile`: the plugin already has metadata.
- Without `pomFile`: the plugin can generate a generic POM when `generatePom=true`.
- If generation is disabled without supplying a POM, consumers may lack the required Maven descriptor or the repository holds an artifact hard to resolve cleanly.

Do not pass `-DgeneratePom=false` merely to silence warnings without understanding the consequences. For standalone JARs, a generic POM is minimal; for JARs with transitives, **a POM describing accurate dependencies** is essential.

### 14.2. When the vendor POM has a non-public parent/BOM

A vendor POM may reference a parent/BOM in a private repository. If you deploy only the JAR+POM without making those parent/BOM POMs resolvable by consumers, downstream builds will still fail.

Check:
- Parent POM coordinates and where to obtain them.
- Imported BOMs.
- Transitive dependencies and repository access.
- Java/platform requirements.
- Classifiers/extensions if the vendor distributes multiple artifacts.
- License terms for hosting the POM/binary.

Do not edit the POM to strip out all dependencies/parents and declare the error solved; that may only defer the failure until runtime.

## 15. Sources, Javadoc, and classifiers

Besides the main JAR, a vendor may deliver:

~~~text
vendor-greeter-1.0.0.jar
vendor-greeter-1.0.0-sources.jar
vendor-greeter-1.0.0-javadoc.jar
~~~

The Install Plugin has optional parameters `sources`, `javadoc`, `classifier`; the Deploy Plugin also has parameters for attachments.

If secondary files **actually exist and licensing permits**, they can be installed alongside the main artifact:

~~~bash
mvn -B org.apache.maven.plugins:maven-install-plugin:3.2.0:install-file -Dfile=vendor/vendor-greeter-1.0.0.jar -DgroupId=com.acme.legacy -DartifactId=vendor-greeter -Dversion=1.0.0 -Dpackaging=jar -DgeneratePom=true -Dsources=vendor/vendor-greeter-1.0.0-sources.jar -Djavadoc=vendor/vendor-greeter-1.0.0-javadoc.jar
~~~

**The command above only runs when both secondary files already exist.** In the default lab, they **have not been created**, so do not copy and run that command verbatim without creating/provisioning them first.

Rules:
- `sources`/`javadoc` artifacts are not automatically generated from a compiled JAR if the vendor did not supply them.
- Do not turn the main JAR into classifier `sources`.
- In the Deploy Plugin, when using `files`, `types`, `classifiers` for multiple attachments, **all three lists must have matching element counts**; mismatches fail.
- Usually the main artifact, POM, and sources/javadoc should be published together in a single reviewed workflow if source redistribution is permitted.

## 16. GAV/type/classifier must match the consumer

Suppose you install:

~~~text
com.acme.legacy:vendor-greeter:1.0.0:jar
~~~

yet the consumer declares:

~~~xml
<dependency>
    <groupId>com.acme</groupId>
    <artifactId>vendor-greeter</artifactId>
    <version>1.0.0</version>
</dependency>
~~~

`com.acme` **differs from** `com.acme.legacy`; Maven looks for a different artifact. This mismatch is not automatically fixed by the filename `vendor-greeter-1.0.0.jar`.

Similarly, if you deploy a classified artifact:

~~~text
com.acme.legacy:vendor-greeter:1.0.0:jar:tests
~~~

the consumer cannot automatically use it as the main library without declaring the matching type/classifier.

**Do not arbitrarily change the artifact group namespace of a vendor that already has official Maven coordinates** without a documented migration reason. If an organization must repackage internally, establish rules for aliases/GAV, versioning, and usage scope; avoid having multiple modules use two coordinates representing the same binary and causing class duplication.

## 17. `system` scope and `systemPath`: why not use them instead of `install-file`?

An anti-pattern:

~~~xml
<dependency>
    <groupId>com.acme.legacy</groupId>
    <artifactId>vendor-greeter</artifactId>
    <version>1.0.0</version>
    <scope>system</scope>
    <systemPath>C:/Users/developer/Downloads/vendor-greeter-1.0.0.jar</systemPath>
</dependency>
~~~

This is an **unrecommended POM snippet**. It works only when the file exists at that exact local path, is hard to reproduce on CI/Linux, and disables standard repository-based transitive dependency resolution in Maven.

Issues:

1. Path depends on user/OS.
2. Files in Downloads can be replaced without changing any Git commit.
3. No standard repository metadata or provenance.
4. No clean way to publish/share the artifact across a team.
5. License/compliance/auditing is difficult.
6. `system` scope is discouraged by Maven.
7. Putting the JAR in the source tree and pointing `systemPath` at it still fails to resolve transitive dependencies.

For a quick local spike, `install-file` is clearer. For team/CI usage, a **managed hosted Maven repository** is better.

## 18. Repository managers and release policies

An internal repository manager may have:

~~~text
thirdparty-releases (hosted, immutable)
thirdparty-snapshots (hosted, controlled)
maven-central-proxy (proxy)
maven-public (group)
~~~

These names are an **organizational model**, not real endpoints. Publishing a third-party JAR requires:

- A hosted repository accepting Maven 2 layout, matching the release/snapshot type.
- Separate upload permissions.
- Separate read permissions for CI/consumers.
- Licensing and security approval.
- POM dependencies and checksums.
- Release immutability, never overwriting GAVs.
- Retention/backup/audit policies.
- Rollback via a **new version** or disabling/quarantining the artifact per policy, rather than mutating bytes of a release already in use.

**Do not publish a third-party JAR into a namespace you are not authorized to use.** Check upstream coordinates and internal namespace policies. A Maven repository manager can store binaries that Maven Central disallows, yet that does not automatically make redistribution legal.

## 19. `-SNAPSHOT` and release versions differ

If a vendor delivers an unstable preview build, setting the version:

~~~text
1.0.0-SNAPSHOT
~~~

causes repositories to handle snapshot metadata/timestamps and retention differently from releases. However, **you should not arbitrarily slap on `-SNAPSHOT` just because a file lacks a POM**. Version should reflect the binary's true identity/release status.

| Type | Example | Common policy |
| --- | --- | --- |
| Release | `1.0.0` | Immutable; no overwrites |
| Snapshot | `1.0.1-SNAPSHOT` | Updatable, unsuitable as an immutable release dependency |
| Clearly identified vendor hotfix | `1.0.0-acme.1` | Only under an official internal versioning/coordinate policy |

If wrong bytes are accidentally published at a release GAV, **do not silently redeploy under the same version** even if the server allows it. Quarantine it, check downstream consumers, and publish a corrected version with clear naming/traceability per policy.

## 20. Supply-chain risk: `install-file`/`deploy-file` do not validate code

These Maven goals **place a file into a repository**; they do not make the file safe.

A pre-publish security checklist:

1. Obtain the file from a verified vendor channel.
2. Record URL/source, hash, release notes, and receipt date.
3. Verify signed checksums/signatures via a trusted channel if available.
4. Scan for malware and vulnerabilities.
5. Verify licenses, export controls, and redistribution rights.
6. Verify Java target version/classfile compatibility.
7. Verify API usage/ABI and runtime dependencies.
8. Inspect JAR manifest, service providers, native libs, and resource conflicts.
9. Verify POM/parent/BOM/repositories come from trustworthy sources.
10. Run isolated integration tests with an actual consuming application.
11. Never run untrusted code under an account holding repository write access/secrets.
12. Have owner sign-off and a rollback/quarantine procedure.
13. Use repository audit logs, checksum policies, and immutability.
14. Never paste tokens into the Maven CLI or commit `settings.xml` with secrets.
15. Record SBOM/provenance for release artifacts if required by policy.

**A matching SHA-256** only confirms byte integrity against a baseline; it does not prove legality or absence of malware.

### 20.1. Avoiding obscuring dependency provenance

A JAR may already exist in Central under official GAVs. If it cannot be found because the enterprise blocks Internet access or a mirror is misconfigured, investigate **repositories/mirrors/credentials** before repackaging the binary under a new GAV.

A cached `404` artifact in the local Maven repo may need an appropriate metadata refresh; do not treat every `Could not find artifact` error as a reason to run `install-file`.

## 21. Verifying publication from a clean machine

The final goal is not “the deploy command returned BUILD SUCCESS,” but that **another consumer actually downloads and uses the artifact**.

Steps:

1. Verify the JAR and POM exist with the right GAV in the destination repository.
2. Verify binary checksum/provenance.
3. Verify the published POM's parent/BOM/transitives are resolvable by the consumer.
4. Configure the read repository (settings/mirror/POM) in a clean consumer.
5. Use an isolated local Maven repository to avoid false greens from caches.
6. Run `mvn clean verify` on the consumer.
7. Read `dependency:tree` to check resolved versions/scopes.
8. Run a smoke test/`exec:java` or application-specific runtime tests.
9. Record test reports and checksums.
10. For releases, confirm immutability/audit logs and never publish to Central without authorization.

In the lab, `AppTest` demonstrates the consumer reading the class and output behavior. In practice, also test error handling, concurrency, input boundaries, binary APIs, and vendor-provided integration components.

## 22. Diagnosing `install-file` errors

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `The specified file ... does not exist` | `-Dfile` wrong path/cwd | `ls`, `Get-ChildItem`, change to right folder |
| `Invalid artifactId/groupId/version` | Wrong or missing coordinates | Check approved GAV; avoid arbitrary naming |
| Install succeeded yet consumer still reports missing | Different consumer GAV or local repo | Compare GAV and `maven.repo.local` |
| Compiler cannot find `VendorGreeter` | JAR lacks class or POM dependency missing | `jar tf`, dependency tree, Java package |
| `NoClassDefFoundError` at runtime | JAR missing transitive runtime dependency | Obtain/review upstream POM, inspect runtime graph |
| Stale artifact still used | Local repo holds same GAV with different bytes | Compare SHA-256 and versioning policy |
| `generatePom=true` yet dependency metadata missing | Generic POM holds minimal fields only | Supply vetted `pomFile` |
| IDE green yet CLI red | IDE manual classpath differs from Maven | Build cleanly via Maven CLI |
| CI red though laptop green | Laptop installed local artifact | Publish to hosted repo and run clean-consumer test |
| JAR runs on JDK 17 yet CI uses JDK 11 | Incompatible classfile version | `java -version`, target compatibility |

**Do not work around errors by copying the vendor JAR into Maven's plugin directory or `JAVA_HOME/lib`.** That is a different classpath and can destabilize the Maven toolchain.

## 23. Diagnosing `deploy-file` errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| HTTP 401 | Missing/incorrect credentials | `repositoryId` ↔ settings server ID, token |
| HTTP 403 | Authenticated yet lacks write permission | Repository ACL/policy |
| HTTP 404 | Wrong endpoint URL or hosted repo lacks that path | Verify URL with repo admin |
| HTTP 409/400 on release | Artifact/version exists, immutability, or metadata policy | Do not overwrite; use a new version per workflow |
| SSL/TLS error | Certificate/proxy/trust configuration | Fix truststore/proxy; do not disable validation |
| Timeout/network error | Repo unavailable, DNS/proxy/firewall | Check network; avoid blind publish retries |
| `UnknownHostException` | Wrong host URL | Check URL, DNS, approved endpoint |
| POM uploaded with wrong version | `pomFile` mismatch or GAV overrides | Compare artifact metadata before deploy |
| Deploy success yet consumer fails | Consumer lacks repo config, permissions, or POM transitives | Clean-resolve from consumer |
| Release mixed into Snapshot | Published to wrong repository type | Choose release/snapshot hosted repo per policy |
| Same GAV with different bytes | Source binary changed or overwritten | Compare checksums, quarantine; do not trust old artifact |
| Sources/Javadoc attachment fails | File missing or classifier/type mismatch | Check paths and optional inputs |
| Credentials leaked in logs | Password passed on CLI or in POM | Revoke token; move secrets to settings/CI vault |

Some remote errors occur **after part of the data has already reached the repository**. Do not blindly retry publishing with the same GAV assuming the first attempt failed completely; check repository metadata, audit/logs, and artifacts before deciding how to proceed.

## 24. `deploy-file` is no substitute for a standard release pipeline

When you own the library's source, a reliable workflow is typically:

~~~text
Git commit/tag
   -> reproducible Maven build
   -> unit tests + integration tests
   -> static analysis/security/license checks
   -> generate POM/sources/javadoc/SBOM/signature
   -> checksum/provenance
   -> staging/approval
   -> mvn deploy to official repository
   -> verify consumer from clean repo
~~~

`deploy-file` is only **the step of publishing an existing binary/POM**. If used repeatedly instead of a pipeline, you must supply all verification steps outside the goal.

If real source code **lacks a POM**, consider building a standard Maven POM and pipeline first rather than manually uploading binaries for years. If a proprietary vendor artifact cannot be modified from source, `deploy-file` can be a reasonable step in a **third-party artifact onboarding process with an owner, approval, and audit**.

## 25. When is each option most appropriate?

Use **`install-file`** when:
- Testing an authorized JAR on a local machine.
- Not yet needing to share the artifact with others.
- Wanting to check API and compiler behavior before authoring metadata/publishing.
- Accepting that this installation does not reproduce automatically on fresh CI.

Use **`deploy-file`** when:
- The artifact has passed onboarding and compliance checks.
- An approved internal hosted Maven repository exists.
- A stable GAV/version policy and appropriate POM metadata exist.
- Team/CI needs to resolve from a repository rather than a developer's local cache.
- Someone is accountable for publishing, auditing, and rollback/quarantine.

Use **`mvn deploy`** when:
- You have a managed Maven project/POM/source.
- CI builds and tests the artifact in a standard release workflow.
- `distributionManagement` and credentials are securely configured.
- You want to publish project artifacts along with POM/attachments/reports per the lifecycle.

## 26. Knowledge check exercises

**Question 1.** Where does `install-file` install the artifact?

**Answer:** The local Maven repository of the active invocation; it does not upload to a team repository.

**Question 2.** Does `deploy-file` automatically compile the vendor's Java source?

**Answer:** No. It takes an existing file and publishes it per declared metadata/endpoint.

**Question 3.** Does GAV `com.acme.legacy:vendor-greeter:1.0.0` automatically derive from the filename `vendor-greeter-1.0.0.jar`?

**Answer:** Not reliably. Specify `groupId`, `artifactId`, `version`/`pomFile` to define exact coordinates.

**Question 4.** Does `generatePom=true` automatically discover all transitive dependencies?

**Answer:** No. It creates a minimal generic POM when no POM is provided; an official/accurate POM is needed for real dependencies.

**Question 5.** If a JAR contains class `com.acme.legacy.VendorGreeter`, what must the consumer declare?

**Answer:** A GAV/type dependency matching the installed/deployed artifact so Maven adds the JAR to the classpath.

**Question 6.** Why might a laptop build pass while clean CI fails?

**Answer:** The JAR may only have been `install-file`d into the laptop's local repository; CI lacks the same artifact/repository.

**Question 7.** What does `-DrepositoryId` do?

**Answer:** Specifies the ID Maven uses to match server credentials in settings during deploy; it does not replace `-Durl`.

**Question 8.** Should a deploy token be placed in `-Dpassword=...` or a POM in Git?

**Answer:** No. Use Maven settings / CI secret management with least-privilege permissions.

**Question 9.** Is `distributionManagement` required when calling `deploy:deploy-file` with an explicit URL?

**Answer:** No. `deploy-file` uses `-Durl`/`-DrepositoryId`; `distributionManagement` is the key mechanism for the `mvn deploy` lifecycle.

**Question 10.** Why test with an isolated local repo when verifying publication?

**Answer:** To avoid accidentally reading an old JAR from your personal cache instead of downloading the artifact from the newly published repository.

**Question 11.** Should a release binary be overwritten under the same GAV after fixing a small bug?

**Answer:** No. Use a new version per policy to preserve artifact identity/immutability.

**Question 12.** How does `pomFile` help?

**Answer:** Supplies exact GAV and dependency metadata for the artifact, instead of a minimal generic POM.

**Question 13.** Does a `systemPath` pointing into Downloads make CI reproducible?

**Answer:** No, because it relies on an unmanaged local file.

**Question 14.** If a JAR's SHA-256 matches a value, is the file guaranteed safe?

**Answer:** No. It only checks bytes against a baseline; the baseline/signature origin, license, malware, and dependencies must still be evaluated.

**Question 15.** Is a file-based Maven repository `file:///tmp/...` a public Maven repository?

**Answer:** No. It is a URL to a directory in Maven repository layout, suitable for labs/certain internal workflows, not an HTTPS repository manager.

**Question 16.** If Deploy Plugin reports HTTP 409 because the release already exists, should you retry 10 times?

**Answer:** No. Check repo immutability/GAV and artifact provenance rather than retrying blindly.

**Question 17.** When should the `sources` classifier be used?

**Answer:** When publishing a sources JAR as a secondary artifact of the same GAV, never for the main runtime JAR.

**Question 18.** If a vendor POM references a missing private parent POM, is deploying JAR+POM enough?

**Answer:** No. Consumers still need to resolve the parent/BOM and required dependencies.

**Question 19.** Why doesn't the consumer's `mvn clean install` produce the vendor JAR?

**Answer:** The consumer builds its own artifact and resolves the vendor dependency. The vendor JAR is provisioned separately via `install-file` or a repository.

**Question 20.** What quality gates should be added before `deploy-file` of a real binary?

**Answer:** Source/signature/hash verification, legal/license checks, security scans, runtime compatibility, accurate POM/dependencies, consumer integration tests, and approval.

## 27. Checklist when onboarding a JAR without a Maven workflow

1. Confirm the library is **genuinely absent** from authorized Maven repositories.
2. Check whether the vendor provides an official POM or corresponding Gradle module metadata.
3. Verify rights to use and internally redistribute the JAR.
4. Download/receive the artifact from a verified source and record provenance.
5. Verify signatures/checksums via a trusted source.
6. Scan for malware/CVEs and verify JDK/platform compatibility.
7. Choose GAVs following namespace/version policy rather than arbitrary names.
8. Run `jar tf` to confirm the main classes actually exist.
9. Inspect vendor dependencies/parent POM/BOM before creating a POM.
10. If the JAR is standalone, a generic POM may suffice for a lab.
11. If the vendor has transitives, prefer a reviewed `pomFile`.
12. For a local spike, use `install:install-file` with complete GAVs.
13. Do not use `systemPath` pointing to Downloads as a substitute.
14. Use tested, fully qualified plugin goals/versions.
15. Create a small Maven consumer to actually compile/test against it.
16. Use JUnit assertions on behavior, not just class loading.
17. When the team needs reuse, request an authorized hosted Maven repository.
18. Test `deploy-file` against a sandbox file-based repository before real publishing.
19. Verify URL/`repositoryId`/credentials/certificates before remote deploy.
20. Never let an untrusted URL receive tokens from Maven settings.
21. Distinguish hosted releases from hosted snapshots.
22. Never overwrite the same release GAV with new bytes.
23. Verify the repo holds both JAR and POM, not just one file.
24. Use an isolated local Maven repo to test remote resolution.
25. Check `dependency:tree` and consumer runtime classpath.
26. Test integration on the target JDK/OS/service environment.
27. Ensure sources/javadoc/classifiers are accurate and cleared for distribution.
28. Record SBOM/audit/change ticket per policy.
29. Whenever possible, establish a standard build/test/deploy pipeline instead of manual uploads.
30. Never publish a production artifact without owner approval.

## Official documentation

- [Apache Maven Install Plugin — install:install-file](https://maven.apache.org/plugins/maven-install-plugin/install-file-mojo.html)
- [Apache Maven Install Plugin — Generating a Generic POM](https://maven.apache.org/plugins/maven-install-plugin/examples/generic-pom-generation.html)
- [Apache Maven Install Plugin — Installing Artifact with Custom POM](https://maven.apache.org/plugins/maven-install-plugin/examples/custom-pom-installation.html)
- [Apache Maven Deploy Plugin — deploy:deploy-file](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-file-mojo.html)
- [Apache Maven Deploy Plugin — File Deployment](https://maven.apache.org/plugins/maven-deploy-plugin/examples/deploying-with-repository-file.html)
- [Apache Maven — Guide to Installing 3rd Party JARs](https://maven.apache.org/guides/mini/guide-3rd-party-jars-local.html)
- [Apache Maven — Guide to Deploying 3rd Party JARs](https://maven.apache.org/guides/mini/guide-3rd-party-jars-remote.html)
- [Apache Maven — Configuring Maven, Security and Deployment](https://maven.apache.org/guides/mini/guide-configuring-maven.html)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — Setting up Multiple Repositories](https://maven.apache.org/guides/mini/guide-multiple-repositories.html)
- [Apache Maven — Introduction to Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven Dependency Plugin — dependency:get](https://maven.apache.org/plugins/maven-dependency-plugin/get-mojo.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
