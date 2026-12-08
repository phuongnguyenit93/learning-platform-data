# `deploy`: Publishing Artifacts for Other Projects, Machines, or Teams

## 1. Problem and goal

A team developing the Java library `greetings-lib` wants another team on a separate computer, Git repository, or CI runner to use this library. Manually copying `target/greetings-lib-1.0.0.jar` is not a reliable Maven release process: it lacks version coordinates, POM dependency metadata, access control, traceability, update mechanisms, and artifact verification.

Maven solves this with **`deploy`**, the final phase of the default build lifecycle: publishing the main artifact, POM, and registered attached artifacts to a **Maven deployment repository**. Consumers use the dependency GAV (`groupId`/`artifactId`/`version`) and repository configuration so Maven downloads the exact version.

In the example, the consumer only needs:

~~~xml
<dependency>
    <groupId>demo.publish</groupId>
    <artifactId>greetings-lib</artifactId>
    <version>1.0.0</version>
</dependency>
~~~

This lesson belongs to the **Install and Deploy** topic. You will learn:

1. How to distinguish `package`, `install`, `deploy`, and runtime application deployment.
2. Local repository, deployment repository, dependency-resolution repository, GAV, Maven layout, and POM metadata.
3. How to configure `distributionManagement`, release/snapshot repositories, and `settings.xml` credentials by repository ID.
4. How to create and publish a Java 17/JUnit 5 library with the Maven Deploy Plugin.
5. How to build an independent consumer that fetches the artifact from a `file:` repository simulating a remote repository, avoiding confusion with local `install`.
6. Timestamped snapshots, release immutability, and the `deploy:deploy` vs. `deploy:deploy-file` plugin goals.
7. How to configure `altDeploymentRepository`, attach sources/Javadocs, and use multi-module `deployAtEnd`.
8. Secure CI/CD practices and diagnosing 401/403/404/409, wrong GAV, missing POM, dependency drift, and cache issues.
9. How to prove deployment using **build logs + repository contents + a consumer with an isolated cache**.

Examples are based on Maven 3.x, JDK 17, Maven Deploy Plugin `3.1.4`, Compiler Plugin `3.13.0`, Surefire Plugin `3.5.4`, Exec Maven Plugin `3.3.0`, and JUnit Jupiter `5.11.4`. These are pinned versions for the exercise, not claims of the latest releases.

## 2. Three key phases: `package`, `install`, and `deploy`

| Command | What does it do? | Artifact scope |
| --- | --- | --- |
| `mvn package` | Compiles, tests per lifecycle, and packages. | `target/*.jar`/WAR/archive inside the project. |
| `mvn install` | Runs through `package` then installs artifact/POM into the local Maven repository. | Default `~/.m2/repository` on the current machine. |
| `mvn deploy` | Runs through `install` then publishes artifact/POM to a deployment repository. | Any consumers with access to that repository. |

Simplified lifecycle for a `packaging=jar` project:

~~~text
validate → compile → test → package → verify → install → deploy
                                 │         │          │
                                 ▼         ▼          ▼
                              target/   ~/.m2/      shared/release
~~~

These are only representative phases, not a complete list. If a unit test fails at `test`, Maven usually stops before publishing. If a plugin is not bound to the lifecycle, `mvn deploy` does not automatically run that goal; build artifacts must be produced by appropriate packaging and executions.

### `deploy` does not start a production application

The name is easy to misunderstand. Maven `deploy` is **publication to an artifact repository**, distinct from:

- Pushing a Docker image to a container registry.
- `kubectl apply`/Helm upgrade to roll out a service.
- Copying a WAR/JAR via SSH and restarting a process.
- Database migrations.
- `mvn site:deploy` to publish a project website.

A pipeline may run runtime rollout steps after Maven publish, but those are separate steps with different permissions and rollback mechanisms.

### Why isn't `mvn install` enough for sharing?

The local repository is a cache on **one specific Maven environment**. Running `install` successfully on laptop A does not make Maven on laptop B or a CI container able to download the JAR. For durable sharing, you need a release repository that other environments can read from.

## 3. Maven coordinates and repository layout

Suppose the producer has:

~~~xml
<groupId>demo.publish</groupId>
<artifactId>greetings-lib</artifactId>
<version>1.0.0</version>
<packaging>jar</packaging>
~~~

The main artifact of this release version in a Maven 2 repository layout will normally be at:

~~~text
demo/publish/greetings-lib/1.0.0/
    greetings-lib-1.0.0.jar
    greetings-lib-1.0.0.pom
~~~

Additional `maven-metadata.xml`, checksum, and signature files may be added depending on the plugin/repository manager. `groupId` converts dots into path segments; `artifactId` and `version` form the remaining levels.

The published POM is as important as the JAR: when a consumer requests a dependency, Maven reads the POM to understand transitive dependencies, scopes, parent POM, `dependencyManagement`, and other information. Simply copying the binary JAR into a directory is not enough to ensure valid repository metadata.

### Main and attached artifacts

If a project has the appropriate plugins, `mvn deploy` can also upload:

~~~text
greetings-lib-1.0.0-sources.jar
greetings-lib-1.0.0-javadoc.jar
greetings-lib-1.0.0-tests.jar
greetings-lib-1.0.0-all.jar
~~~

Files with classifiers `sources`, `javadoc`, `tests`, `all` only become **attached artifacts** when a plugin actually attaches them to the Maven project. A `target/custom-fat.jar` file sitting on disk is not automatically published. A consumer wanting a variant must declare the exact `<classifier>` and `<type>` when needed.

## 4. Three distinct types of repositories

| Repository | Used for | Primarily configured via |
| --- | --- | --- |
| **Local repository** | Caching downloaded artifacts, plugins, and installed artifacts. | `~/.m2/repository`, `settings.xml/localRepository`, `-Dmaven.repo.local`. |
| **Deployment repository** | **Write target** of `mvn deploy`. | `distributionManagement` or `altDeploymentRepository`. |
| **Resolution repository** | **Read source** for dependency consumers. | `<repositories>`, active profiles in `settings.xml`, parent/Super POM. |

`<pluginRepositories>` controls the source of plugin artifacts, not the library's publish target.

**Producer wants to write:**

~~~xml
<distributionManagement>
    <repository>
        <id>team-releases</id>
        <url>https://repo.example.org/repository/releases</url>
    </repository>
</distributionManagement>
~~~

**Consumer wants to read:**

~~~xml
<repositories>
    <repository>
        <id>team-releases</id>
        <url>https://repo.example.org/repository/releases</url>
    </repository>
</repositories>
~~~

`repo.example.org` is an illustrative domain, not a specific system to log into. The two sections have different functions: `distributionManagement` **does not automatically** add a read repository for all consumers; `<repositories>` **does not specify** the default Deploy Plugin target.

In organizations, repository managers like Nexus or Artifactory typically have hosted release, hosted snapshot, and proxy read repositories. Consumers typically use a group/virtual read URL, while publishers use a hosted write URL with separate permissions.

## 5. `distributionManagement`: release/SNAPSHOT publish targets

A POM can configure:

~~~xml
<distributionManagement>
    <repository>
        <id>team-releases</id>
        <name>Hosted Releases</name>
        <url>https://repo.example.org/repository/releases</url>
    </repository>
    <snapshotRepository>
        <id>team-snapshots</id>
        <name>Hosted Snapshots</name>
        <url>https://repo.example.org/repository/snapshots</url>
    </snapshotRepository>
</distributionManagement>
~~~

- `repository`: write target for releases such as `1.0.0`.
- `snapshotRepository`: write target for SNAPSHOTs such as `1.1.0-SNAPSHOT` when declared.
- `id`: repository identifier, used to match `settings.xml` server credentials.
- `url`: actual URI of the repository; HTTPS is common for servers, `file:` is suitable for demos/local use.
- If `snapshotRepository` is absent, the plugin may use the default `repository` to publish SNAPSHOTs, though the server may reject it by policy. Separating them explicitly in production projects is recommended.

A parent POM can provide shared `distributionManagement` for modules. In multi-module releases, verify that the parent is inherited and that the write target configuration is right for each project to be published.

### Do not store credentials in `pom.xml`

POMs are commonly shared/committed and may be published alongside the artifact. Usernames/passwords/tokens do not belong in a Git-tracked POM. Use `settings.xml` or a settings file generated by CI from a secret manager.

## 6. `settings.xml` and repository server ID

If the POM specifies `team-releases` and `team-snapshots`, `~/.m2/settings.xml` or a CI settings file passed via `mvn -s ...` can contain:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0
                              https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <servers>
        <server>
            <id>team-releases</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_TOKEN}</password>
        </server>
        <server>
            <id>team-snapshots</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_TOKEN}</password>
        </server>
    </servers>
</settings>
~~~

**Illustrative template:** environment variables must be populated by CI from a secret store, without empty values or committed secrets. Maven settings support interpolation of environment/system properties depending on the Maven version; in real environments, verify configuration and secret injection.

Common mistake: the POM has repository ID `team-releases` while the settings `server` has ID `team-release` (missing the `s`). Maven may fail to find the matching credentials; the server returns 401/403. Fix this by checking the **ID, permissions, URL, and token scope**, not by putting secrets into the POM.

**Security principles:** HTTPS/TLS, least-privilege deploy permissions, secret rotation, and never printing tokens in Maven debug logs. Some recent Maven versions restrict reusing a credential ID across different origins; do not use a trusted ID with arbitrary hosts via `altDeploymentRepository`.

Consumers only need **read** permission; publishers need **write** permission.

## 7. Safe lab: two Maven projects and a file repository

Instead of publishing to a real repository, we create a Maven repository on the filesystem to simulate the repository layout protocol and test consumer resolution.

Directory tree:

~~~text
maven-deploy-lab/
├── producer/
│   ├── pom.xml
│   └── src/
│       ├── main/java/demo/publish/Greeter.java
│       └── test/java/demo/publish/GreeterTest.java
├── consumer/
│   ├── pom.xml
│   └── src/main/java/demo/client/Main.java
├── repository/                # Created/written by Maven deploy
├── snapshot-repository/       # Used only for SNAPSHOT
└── consumer-local-repo/       # Isolated cache for consumer
~~~

**Prerequisites:** Maven 3.x, JDK 17, connectivity to dependency/plugin repositories on the first run, and write permissions for the lab directories.

**Platform:** The POMs below use `file://${project.basedir}/../repository` to form a convenient absolute file URI on **Linux/macOS** when the two projects sit side by side. On **Windows**, place the lab at `C:\maven-deploy-lab` and replace the URL in **both POMs** with `file:///C:/maven-deploy-lab/repository`. The corresponding snapshot URL is `file:///C:/maven-deploy-lab/snapshot-repository`. Do not use backslashes in URIs.

A `file:` repository on the same machine only tests publication semantics; it does not verify HTTP authentication, networking, or cross-machine access. For production, replace it with a managed hosted repository URL.

## 8. Producer: complete POM for the Java library

Create `producer/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo.publish</groupId>
    <artifactId>greetings-lib</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <distributionManagement>
        <repository>
            <id>demo-releases</id>
            <name>Demo Release File Repository</name>
            <url>file://${project.basedir}/../repository</url>
        </repository>
        <snapshotRepository>
            <id>demo-snapshots</id>
            <name>Demo Snapshot File Repository</name>
            <url>file://${project.basedir}/../snapshot-repository</url>
        </snapshotRepository>
    </distributionManagement>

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
                <version>3.5.4</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-deploy-plugin</artifactId>
                <version>3.1.4</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

What does this configuration do?

- Identifies the artifact `demo.publish:greetings-lib:1.0.0`.
- `maven.compiler.release=17` sets the Java bytecode/API target.
- JUnit Jupiter in `test` scope is for testing, not a runtime dependency of consumers.
- `distributionManagement/repository` points to `maven-deploy-lab/repository` when run on Unix from the described directory tree.
- `snapshotRepository` serves the SNAPSHOT extension section.
- Pins plugin versions to avoid unexpected Maven plugin default changes.
- No need to bind `deploy:deploy` with `<executions>` in a standard JAR project because Deploy Plugin already has a lifecycle binding for the `deploy` phase.

### `producer/src/main/java/demo/publish/Greeter.java`

~~~java
package demo.publish;

import java.util.Objects;

public final class Greeter {
    private Greeter() {
    }

    public static String hello(String name) {
        Objects.requireNonNull(name, "name");
        return "Hello " + name + " from published library";
    }
}
~~~

This is a standalone class using only the Java 17 standard library. The runtime consumer needs no external Java library beyond the producer artifact.

### `producer/src/test/java/demo/publish/GreeterTest.java`

~~~java
package demo.publish;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreeterTest {
    @Test
    void producesGreeting() {
        assertEquals(
                "Hello Maven from published library",
                Greeter.hello("Maven"));
    }

    @Test
    void rejectsNull() {
        assertThrows(
                NullPointerException.class,
                () -> Greeter.hello(null));
    }
}
~~~

There are **two** JUnit 5 test methods. Surefire picks up `*Test` classes and they must PASS before Maven proceeds to the publish phase in the default lifecycle.

## 9. Running the producer: from source to repository

On Linux/macOS, open a terminal in `maven-deploy-lab/producer`:

~~~bash
mvn --version
java -version
mvn -B -ntp clean deploy
~~~

On Windows PowerShell after updating the file URI in the POM:

~~~powershell
Set-Location C:\maven-deploy-lab\producer
mvn -B -ntp clean deploy
~~~

Expected behavior with valid JDK/Maven/repositories:

1. Compiler compiles `Greeter.java`.
2. Surefire runs `GreeterTest` with 2 tests PASSING.
3. JAR Plugin creates `target/greetings-lib-1.0.0.jar`.
4. The `install` phase installs the JAR/POM into Maven's local repository.
5. Deploy Plugin uploads the JAR/POM into the lab's `repository`.
6. Maven prints `BUILD SUCCESS`.

These are **predicted outcomes from the POM/code**, not a claim of having actually run on a specific machine.

The target directory should contain at least:

~~~text
repository/
└── demo/
    └── publish/
        └── greetings-lib/
            ├── maven-metadata.xml
            └── 1.0.0/
                ├── greetings-lib-1.0.0.jar
                └── greetings-lib-1.0.0.pom
~~~

Maven/the repository may create additional checksum and metadata files. This is a simplified tree.

### Distinguishing the locations where the artifact appears

~~~text
producer/target/greetings-lib-1.0.0.jar     # package output
~/.m2/repository/.../greetings-lib-1.0.0.jar # install into local cache
repository/demo/publish/.../greetings-lib-1.0.0.jar # deploy output
~~~

The latter two files belong to repositories with different functions, even though in the lab they sit on the same machine.

### Inspecting the binary after publishing

In `producer` (Linux/macOS):

~~~bash
jar tf ../repository/demo/publish/greetings-lib/1.0.0/greetings-lib-1.0.0.jar
~~~

The listing must show `demo/publish/Greeter.class`. If the JAR exists but the class is missing, the wrong archive may have been published or packaging may be misconfigured.

Do not declare deploy PASSED just by seeing the JAR in `target`. You need the Maven phase log, repository contents, and consumer resolution.

## 10. Consumer: separate project downloading `greetings-lib` from the repo

Create `consumer/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo.client</groupId>
    <artifactId>greetings-client</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <repositories>
        <repository>
            <id>demo-releases</id>
            <url>file://${project.basedir}/../repository</url>
            <releases>
                <enabled>true</enabled>
            </releases>
            <snapshots>
                <enabled>false</enabled>
            </snapshots>
        </repository>
    </repositories>

    <dependencies>
        <dependency>
            <groupId>demo.publish</groupId>
            <artifactId>greetings-lib</artifactId>
            <version>1.0.0</version>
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
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.3.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**No `distributionManagement` in the consumer**: the consumer only wants to **read**, not publish. When testing on Windows, replace `<url>` in the consumer with the same URL used in the producer, e.g., `file:///C:/maven-deploy-lab/repository`.

### `consumer/src/main/java/demo/client/Main.java`

~~~java
package demo.client;

import demo.publish.Greeter;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeter.hello("Maven"));
    }
}
~~~

The consumer imports from the JAR resolved via dependency GAV; it is **not** in the same Maven Reactor as the producer.

### Running with a separate local repository

Linux/macOS from `maven-deploy-lab/consumer`:

~~~bash
mvn -q -Dmaven.repo.local=../consumer-local-repo compile exec:java -Dexec.mainClass=demo.client.Main
~~~

Windows PowerShell:

~~~powershell
mvn -q "-Dmaven.repo.local=../consumer-local-repo" compile exec:java "-Dexec.mainClass=demo.client.Main"
~~~

**Exact application stdout on success:**

~~~text
Hello Maven from published library
~~~

The `-q` flag reduces Maven INFO logs; network/warnings may still appear, so this is the stdout of the **Java program**, not the entire fixed terminal output.

### Why separate the local cache for the consumer?

`mvn deploy` includes `install`, so the producer has already installed the library into the default local cache. If the consumer runs with **the same cache**, it could PASS even when the deployment repository is missing the artifact. `-Dmaven.repo.local=../consumer-local-repo` forces Maven to resolve the producer dependency into a separate cache. Maven still needs its plugins and external artifacts, so a new cache can make the first run slower and require network access.

For stronger verification, run the consumer on another CI runner/machine and read from an authorized remote repository manager. A file repository on the same machine only proves publication and resolution mechanics, not TCP/HTTPS/TLS/auth.

## 11. Why publish both the POM and dependency metadata?

Suppose the `greetings-lib` library later uses:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
</dependency>
~~~

This is an **illustrative dependency snippet, not in the runnable POM in section 8**. When published, the consumer normally receives the POM declaring `commons-lang3`, and Maven resolver downloads the transitive dependency in the right scope.

If you copy the JAR without publishing a valid POM, consumers easily hit `ClassNotFoundException`/`NoClassDefFoundError` or must manage JARs manually. Maven coordinates, dependency scopes, and POM metadata are the difference between Maven-native publishing and manual binary file sharing.

Notes:

- `scope=test` does not normally propagate transitively to consumer runtime.
- `optional=true`/`provided` and exclusions have their own rules.
- Referenced parent POMs/BOMs must also be resolvable outside the source checkout.
- A POM containing repository credentials or absolute local filesystem paths may be unsuitable for publishing.
- If artifact signing or license/SCM metadata is required, configure them per the target repository's policy.

## 12. How does a Release differ from a SNAPSHOT?

| Version | Type | Properties |
| --- | --- | --- |
| `1.0.0` | Release | Should be immutable; tied to an approved commit/tag/tests. |
| `1.0.1-SNAPSHOT` | Snapshot | Publishes multiple development builds; metadata can point to the latest timestamp/build. |

In the demo producer POM, `<version>1.0.0</version>` makes Maven choose the release `<repository>`. If changed to:

~~~xml
<version>1.0.1-SNAPSHOT</version>
~~~

and you run:

~~~bash
mvn -B -ntp clean deploy
~~~

Maven uses the declared `snapshotRepository`.

The snapshot repository may contain:

~~~text
snapshot-repository/demo/publish/greetings-lib/1.0.1-SNAPSHOT/
    greetings-lib-1.0.1-20261110.123456-1.jar
    greetings-lib-1.0.1-20261110.123456-1.pom
    maven-metadata.xml
~~~

**The timestamp `20261110.123456-1` is only an example to understand filename formatting**, not the value you will get on a real machine. Consumers still declare `<version>1.0.1-SNAPSHOT</version>`, never typing the timestamp into the GAV. Maven resolver uses snapshot metadata and update policies to locate the appropriate version.

### Consumer reading SNAPSHOTs

A `<repositories>` snippet for SNAPSHOTs:

~~~xml
<repositories>
    <repository>
        <id>demo-snapshots</id>
        <url>file://${project.basedir}/../snapshot-repository</url>
        <releases>
            <enabled>false</enabled>
        </releases>
        <snapshots>
            <enabled>true</enabled>
            <updatePolicy>always</updatePolicy>
        </snapshots>
    </repository>
</repositories>
~~~

This is a **replacement configuration snippet** for the release repository in the consumer when you switch the dependency to SNAPSHOT, not a second complete POM. If both are needed, place two `<repository>` entries under **one** `<repositories>`.

`updatePolicy=always` suits a lab wanting to check new snapshots frequently; CI environments need to consider reproducibility/caching. `mvn -U` can force checking for updates per Maven mechanics; it does not fix version mismatches, permission errors, or missing metadata on the server.

**Release immutability:** a local file repo may allow overwriting `1.0.0`, but production repository managers typically block redeploying the same release coordinate. Do not rely on a file repo accepting overwrites as a release publishing process.

## 13. Specifying another destination with `altDeploymentRepository`

Maven Deploy Plugin 3.x allows passing:

~~~bash
mvn -B -ntp deploy -DaltDeploymentRepository=demo-override::file:///tmp/maven-demo-override
~~~

Syntax `id::url`:

- `demo-override` is the repository ID.
- `file:///tmp/maven-demo-override` is a test destination file URI on Unix.
- If the URL requires authentication, `id` must have a matching `server` configuration in settings.

**Do not use the old Deploy Plugin 2.x syntax `id::layout::url`** for plugin 3.x. There are also `altReleaseDeploymentRepository` and `altSnapshotDeploymentRepository` parameters to override separately by version type.

On Windows you can use the file URI `file:///C:/maven-deploy-lab/override-repository` if the appropriate directory has been prepared.

### Override risks

Someone could use the same repository ID while changing the URL to another server. This is very risky if the environment automatically assigns credentials by ID. In CI:

- The list of publish targets must be approved.
- Restrict publish tokens by host/repository/path.
- Do not take URLs from untrusted environment variables.
- Log the publish target and GAV, not the token.
- Use credential/origin controls supported by Maven/runtime as appropriate.

Overrides are useful for staging/labs, not a reason to bypass the release process.

## 14. `deploy:deploy` vs. `deploy:deploy-file`

The Deploy Plugin has two groups of use cases:

| Goal | Artifact source | Use case |
| --- | --- | --- |
| `deploy:deploy` | Main/attached artifacts and POM of the current Maven project. | `mvn deploy` command in a producer that already has a POM. |
| `deploy:deploy-file` | An existing binary outside the Maven lifecycle. | Publishing an artifact provided by a vendor or built with another tool, when authorized. |

For your own project, normally choose `mvn deploy`. There is no need to use `deploy-file` to retype the GAV that the POM already contains.

Illustrative syntax example for a vendor file authorized to publish to a **test repo**:

~~~bash
mvn org.apache.maven.plugins:maven-deploy-plugin:3.1.4:deploy-file -Dfile=vendor-tool-1.0.jar -DgroupId=demo.vendor -DartifactId=vendor-tool -Dversion=1.0 -Dpackaging=jar -DrepositoryId=demo-override -Durl=file:///tmp/maven-demo-override -DgeneratePom=true
~~~

This command only works if `vendor-tool-1.0.jar` actually exists and you have distribution rights. `generatePom=true` creates minimal metadata; if the vendor provides an official POM with dependencies/licensing, look at `-DpomFile` rather than generating incomplete metadata.

### Publishing attached files

Artifacts such as `-sources.jar` and `-javadoc.jar` are normally created by Maven Source/Javadoc plugins and **attached before deploy**. The Deploy Plugin does not produce sources or Javadoc on its own. Do not just look in `target` and assume every JAR gets published.

## 15. Parent POM and multi-module Reactor

In a project with:

~~~text
parent/
├── pom.xml                # packaging=pom
├── api/pom.xml             # packaging=jar
└── service/pom.xml         # depends on api
~~~

`mvn clean deploy` from the root can publish:

- The parent `pom.xml` as a POM artifact.
- Main JAR/POM of `api`.
- Main JAR/POM of `service`.
- Any attached artifacts actually present in those modules.

Publishing the parent is crucial if the POM of `api`/`service` references a parent POM that only exists on the producer's machine: a consumer on machine B will not be able to resolve the POM chain.

### `-pl` and `-am` expand the publish scope

~~~bash
mvn -pl :service -am clean deploy
~~~

`-pl` selects the `service` module, and `-am` pulls required upstream reactor projects into the same build. **The command above may also deploy prerequisites**, not just `service`. Before a real release, inspect the Reactor Build Order, parent relationships, and selected modules.

If you only need to verify the build, use `mvn -pl :service -am clean verify` to avoid writing to the repository.

### `deployAtEnd` is not an atomic transaction

Configuration example:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-deploy-plugin</artifactId>
    <version>3.1.4</version>
    <configuration>
        <deployAtEnd>true</deployAtEnd>
    </configuration>
</plugin>
~~~

This is a **plugin config snippet** for multi-module builds. When enabled, the plugin defers publishing eligible modules until a later stage, reducing cases where module A is already published while module B fails before reaching deploy.

However, it **does not guarantee all-or-nothing**: if the third upload fails, the first two artifacts may already exist in the repository, or a module using `deployAtEnd=false` still publishes early. Releases requiring high consistency should consider staging/promote repository managers and verify components before promotion.

## 16. CI/CD: controlled publishing, not just a single command

A reliable pipeline:

~~~text
Checkout commit/tag
       │
       ▼
JDK/Maven versions + build inputs
       │
       ▼
Unit/integration tests + quality gates
       │
       ▼
Validate version, POM dependencies, artifact contents
       │
       ▼
Credentialed publish job
       │
       ▼
mvn -B -ntp clean deploy
       │
       ▼
Repository integrity + consumer check
       │
       ▼
Release/promotion/audit/notification
~~~

`mvn deploy` usually runs the preceding phases, but can be altered by profiles, `skipTests`, `maven.deploy.skip`, or plugin configuration. CI must verify that quality gates **actually ran**, not just read a `BUILD SUCCESS` line.

### Least privilege

Consumers need read; publish bots need write to the exact hosted repository. Do not give PRs from untrusted sources access to release tokens. The CI secret store should issue tokens only to approved release jobs, never print them via command lines/logs, and never put them into POMs or artifacts.

### Provenance and immutable releases

A release artifact should have:

- Unambiguous GAV.
- Source commit/tag and run ID.
- Key compiler/JDK/OS/runtime inputs recorded.
- Unit/integration test reports.
- Checksums/signatures if required by policy.
- Sources/Javadocs/license/SCM if required by the target repository.
- Consumer smoke test.
- A retraction/remediation plan when a defect is discovered after publishing.

**`mvn deploy` does not automatically create a Git release tag, sign JARs, run security scans, or roll out a service.** Those steps belong to other tools/pipelines.

### Maven Release Plugin differs from Maven Deploy Plugin

`release:prepare` can change versions and commit/tag in SCM; `release:perform` typically builds from the release tag and performs deploy per the release process. Do not run release goals on a real repository just to test an example because they can affect Git/SCM. `mvn deploy` only publishes project artifacts from the current build/lifecycle to the configured repository.

## 17. Reading publish results: three verification tiers

A deployment is well verified when you have:

**Tier 1 — build log:** exact `maven-deploy-plugin:deploy` goal, version, and target repository, not skipped, successful Maven exit code.

**Tier 2 — repository:** JAR/POM and metadata/checksums as applicable exist under the right GAV path, JAR contents match expected classes/resources, and attached classifiers actually have corresponding files.

**Tier 3 — consumer:** a project **outside the Reactor** resolves the artifact from the repository using an isolated local Maven cache or another runner, compiles, and runs properly.

For the demo, run the consumer:

~~~bash
mvn -q -Dmaven.repo.local=../consumer-local-repo compile exec:java -Dexec.mainClass=demo.client.Main
~~~

**Program output:**

~~~text
Hello Maven from published library
~~~

This is stronger than just looking at `producer/target`, but to verify **cross-machine** sharing, you must run the consumer on another machine/runner pointing to a real HTTPS/shared repo.

## 18. Common `mvn deploy` errors and how to handle them

| Symptom | Common cause | Verification approach |
| --- | --- | --- |
| Missing deployment repository. | POM lacks `distributionManagement` and has no alternative URL. | Check effective POM, select a valid target. |
| HTTP `401 Unauthorized`. | Credentials not sent or token wrong/expired. | Compare `repository/id` and `settings.xml/server/id`, secret injection. |
| HTTP `403 Forbidden`. | Account lacks write permission or repository policy rejects it. | Check role and server audit logs. |
| HTTP `404 Not Found`. | Target URL has wrong endpoint/path. | Check exact hosted Maven repository URL. |
| HTTP `409 Conflict`. | Artifact/version already exists or release immutable policy. | Do not overwrite; use a new release version per process. |
| Timeout/5xx. | Network or repository manager error; publish may be partial. | Check server state/logs before retrying. |
| `mvn package` PASSES but no artifact in shared repo. | Only ran `package` or `install`. | Run `deploy` with a valid target. |
| `BUILD FAILURE` in test phase. | Test/quality gate failed before deploy. | Fix the error; do not arbitrarily skip tests. |
| JAR exists without POM. | Manual upload or `deploy-file` wrong metadata. | Publish with the accurate project POM. |
| Consumer reports missing dependency. | Wrong GAV, repo URL, version, or incomplete POM. | Check repository layout, dependency tree, parent/BOM. |
| Consumer gets stale artifact. | Local repository cache/metadata. | Use an isolated cache, check SNAPSHOT policy or `-U`. |
| SNAPSHOT rejected by releases repo. | Wrong `snapshotRepository`/server policy. | Separate the snapshot repo properly. |
| Release rejected by snapshots repo. | Repo policy does not accept releases. | Select the right `repository`. |
| Consumer `NoClassDefFoundError`. | Missing transitive dependency metadata or improper scope. | Inspect published POM and runtime classpath. |
| `Non-resolvable parent POM`. | Parent POM not published or unreadable. | Publish parent/BOM and check repository. |
| `-DaltDeploymentRepository` ignored/wrong. | Wrong 2.x/3.x syntax, override priority, or config. | For plugin 3.x use `id::url`. |
| Windows file repository error. | URI uses `C:\...` instead of `file:///C:/...`. | Switch to a valid URI in both POMs. |
| CI uses file repo on machine A, team B cannot access. | `file:` is not network-shared. | Use an HTTPS repository manager/shared storage. |
| Source/Javadoc JAR not published. | Plugin did not attach or execution did not run. | Check plugin goals and repository contents. |
| `deployAtEnd` still publishes partially. | Not an atomic transaction. | Use staging/promotion when needed. |
| Maven says success yet repo unchanged. | Deploy skipped via `maven.deploy.skip` or wrong target. | Inspect active profiles, goal logs, and actual URL. |

### Investigation sequence

1. Confirm whether Maven reached the **deploy phase** or stopped at an earlier phase.
2. Extract GAV/version/packaging and plugin version from the failing build.
3. Determine the deployment target from `distributionManagement` or overrides.
4. Check repository ID and auth credentials in CI.
5. Read HTTP status / server audit logs.
6. Check whether the repository already received JAR/POM/metadata before blindly retrying the upload.
7. Create a consumer with an isolated local cache and resolve the GAV.
8. Record conclusions: build status, publish status, and consumer status are three separate facts.

**Do not blindly repeat uploads for an already-existing release or an error of unknown state.** Some repository managers disallow redeploys and some may have partially succeeded.

## 19. Special cases

### `packaging=pom`

A parent/aggregator that produces no JAR can still publish a **POM artifact**. Consumers need the parent POM to resolve inherited metadata. Conversely, a `packaging=jar` project with no main artifact—only classified attachments—may hit `allowIncompleteProjects` enforcement; do not enable skip flags if the project design is wrong, and consider `packaging=pom` when there is genuinely no main binary.

### `maven.deploy.skip`

Deploy Plugin 3.x supports skip values such as `true`, `releases`, `snapshots`. A build can run up to the deploy phase without publishing. If a release pipeline requires publication, check skip values and artifact state; **BUILD SUCCESS alone does not prove publication**.

### Source and Javadoc

Maven Source/Javadoc plugins must generate and attach JARs to the build. The Deploy Plugin publishes artifacts registered with the Maven project; it does not automatically generate sources/Javadoc just because a repository policy requires them.

### Mirrors and proxies

Maven `settings.xml/mirrors` primarily affect **dependency/plugin resolution**, not where `deploy` uploads. You may use a repository manager for both reading and writing, but the read group URL and hosted write URL usually differ. When debugging, distinguish read repository IDs from the deployment target.

### Offline environments

Uploading to a `file:` repo needs no network, yet Maven may still need to download compiler/Surefire/JUnit/plugins if the local cache lacks them. `mvn -o` can fail early due to missing artifacts in the cache; that does not prove the file deployment itself is wrong.

## 20. Checklist for publishing to other teams

- [ ] Know the exact GAV, version, packaging, and classifiers intended for publication.
- [ ] Release has no unintended `-SNAPSHOT` suffix.
- [ ] Tests, integration tests, and quality gates actually ran and passed.
- [ ] POM has complete dependency, parent, and BOM metadata; no machine-specific URLs/secrets.
- [ ] Main/attached JAR contents are accurate; sources/Javadoc/signatures included if required by the repo.
- [ ] `distributionManagement` or alternative URL is valid and matches snapshot/release.
- [ ] `settings.xml/server/id` matches repository ID and token has least privilege.
- [ ] Credentials are not printed in logs/POM/CI artifacts.
- [ ] Repository manager has appropriate immutability, staging/retention policies.
- [ ] Observed `deploy:deploy` goal execution without being skipped.
- [ ] Verified JAR/POM and metadata under the exact repository layout.
- [ ] Tested an independent consumer with an isolated local repo reading from the published repository.
- [ ] Recorded commit/tag/run ID/checksum and QA results.
- [ ] Have a post-publish failure remediation procedure (do not assume automatic rollback).
- [ ] Do not run deploy to production just to practice a lesson.

## 21. Practice exercises

### Exercise A — choosing the right phase

Given the scenarios:

1. Only create a JAR to run locally.
2. Use the library from the Maven local cache on the same machine.
3. Let another team on a separate machine fetch the library by GAV.
4. Restart an application running on Kubernetes.

Choose the corresponding tool. **Answers:** (1) `package`, (2) `install`, (3) `deploy`, (4) a runtime deployment tool other than Maven Deploy Plugin.

### Exercise B — producer/consumer

1. Create the full producer `pom.xml`, `Greeter.java`, and `GreeterTest.java` per section 8.
2. Run `mvn -B -ntp clean deploy`; 2 JUnit tests must PASS.
3. Open `repository/demo/publish/greetings-lib/1.0.0` and verify the JAR/POM.
4. Use `jar tf` to check for `demo/publish/Greeter.class`.
5. Create the consumer POM and `Main.java` from section 10.
6. Run the consumer with `-Dmaven.repo.local=../consumer-local-repo`.
7. Verify stdout `Hello Maven from published library`.
8. Try changing the dependency version to a nonexistent `1.0.2` to observe 404/resolution failure, then restore `1.0.0`.
9. Explain why a consumer using the default local cache is weak proof of deployment.
10. State why a shared repository manager is needed for other machines to download.

### Exercise C — SNAPSHOT

1. Change producer `version` to `1.0.1-SNAPSHOT`.
2. Deploy to the lab's `snapshot-repository`.
3. Inspect the timestamped JAR/POM and `maven-metadata.xml`.
4. Change the consumer dependency to `1.0.1-SNAPSHOT`.
5. Use `<repository><snapshots><enabled>true</enabled>` and the right URL.
6. Run with an isolated cache; observe SNAPSHOT metadata resolution.
7. Explain why the dependency still uses the base `-SNAPSHOT` rather than the timestamped filename.
8. List risks of using snapshots for stable production releases.

### Exercise D — handling authentication errors

Producer POM has:

~~~xml
<distributionManagement>
    <repository>
        <id>team-releases</id>
        <url>https://repo.example.org/repository/releases</url>
    </repository>
</distributionManagement>
~~~

CI settings only has:

~~~xml
<server>
    <id>team-snapshots</id>
    <username>ci-bot</username>
</server>
~~~

Questions: Do the IDs match? How does 401 differ from 403 across repository managers? Should the token be hardcoded into the POM? How should roles, URL, secret injection, and policies be checked? If 409 occurs because the version already exists, what should you do?

**Hint:** The IDs do not match; fix settings mapping and permissions rather than exposing secrets. Do not conclude a single cause from the status code alone; inspect server audit logs. Do not overwrite a release—use a new version with provenance.

### Exercise E — multi-module

Reactor: `parent → api → service`. Run `mvn -pl :service -am deploy`.

Explain:

- Which modules may be selected and published?
- Why might the parent POM need publishing?
- What happens if an `api` test FAILS?
- Can partial publication occur if a later module fails?
- What does `deployAtEnd` help with, and what are its limits?
- When should staging/promotion be used instead of direct upload?

## 22. Summary

**`mvn deploy` publishes Maven artifacts so other projects/machines/teams can resolve them by GAV**—it is neither just saving files on the producer machine nor rolling out a runtime application.

~~~text
Producer source + pom.xml
        │
        ▼
mvn clean deploy
        │
        ├── compile + test + package
        ├── install (local Maven repository)
        └── deploy (JAR + POM + attached artifacts)
                         │
                         ▼
                Deployment repository
                         │
                         ▼
                Consumer POM + repositories
                         │
                         ▼
                   Maven resolves JAR
                         │
                         ▼
                 Compile/run consumer
~~~

Key rules:

- `package` creates build outputs, `install` places them into the local Maven repo, `deploy` sends them to the selected deployment repository.
- `distributionManagement` is the **write target**; `repositories` is the **read source**.
- `settings.xml` manages secrets by repository server ID; never put passwords in the POM.
- SNAPSHOTs and releases have different version policies and metadata.
- The Deploy Plugin does not automatically create attachments or publish arbitrary files in `target`.
- `altDeploymentRepository` is useful for testing, but URLs/credentials must be controlled.
- `deployAtEnd` can reduce partial publishing in multi-module builds, but **does not guarantee an atomic transaction**.
- After deploying, verify Maven logs, repository contents, and an **independent consumer**; if any of the three is missing, the publication conclusion lacks sufficient evidence.

## Official documentation

- Apache Maven — Introduction to the Build Lifecycle: https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html
- Apache Maven — Maven Deploy Plugin Usage: https://maven.apache.org/plugins/maven-deploy-plugin/usage.html
- Apache Maven — `deploy:deploy`: https://maven.apache.org/plugins/maven-deploy-plugin/deploy-mojo.html
- Apache Maven — `deploy:deploy-file`: https://maven.apache.org/plugins/maven-deploy-plugin/deploy-file-mojo.html
- Apache Maven — POM Reference, Distribution Management: https://maven.apache.org/pom.html#Distribution_Management
- Apache Maven — Security and Deployment Settings: https://maven.apache.org/guides/mini/guide-deployment-security-settings.html
- Apache Maven — Settings Reference: https://maven.apache.org/settings.html
- Apache Maven — Multiple Repositories: https://maven.apache.org/guides/mini/guide-multiple-repositories.html
- Apache Maven — Deploying via HTTP(S): https://maven.apache.org/guides/mini/guide-deployment-transports.html
- Apache Maven — Maven Install Plugin: https://maven.apache.org/plugins/maven-install-plugin/
- Apache Maven — Introduction to Dependency Mechanism: https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html
