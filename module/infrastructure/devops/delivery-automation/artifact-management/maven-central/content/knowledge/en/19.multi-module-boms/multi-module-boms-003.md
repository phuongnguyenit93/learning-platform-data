# Publishing a Parent POM and Verifying Resolution from a Clean Machine

In a multi-module Maven project, the parent POM typically holds shared rules such as groupId/version, dependencyManagement, pluginManagement, build properties, and project metadata. When a child module is released to external users, Maven must be able to read the parent POM to build the effective model before resolving dependencies. Therefore, if a child POM references an unpublished parent POM, consumers may encounter a Non-resolvable parent POM error even if the library's JAR is already on Maven Central.

A successful build on a developer's machine does not prove the parent has been published: Maven may obtain the parent POM from the checkout directory or the local repository. This lesson presents how to publish a parent POM as an independent artifact, organize parent/aggregator relationships in a multi-module project, and verify from a completely fresh local Maven repository.

## 1. Parent POM and aggregator POM have different roles

The two roles often reside together in a single pom.xml file in the root directory, yet they solve two different problems:

| Role | How declared | Effect |
| --- | --- | --- |
| Parent POM | Child module declares a parent section with groupId, artifactId, and version | Provides inherited configuration and metadata |
| Aggregator POM | Root POM declares a modules section | Groups multiple modules into a single Maven reactor run |

A POM can be both a parent and an aggregator. For example, platform-parent can declare modules platform-api and platform-core, while those modules declare platform-parent in their parent section.

Not every aggregator needs to be published. If modules do not inherit from the aggregator POM and no consumer references it, that POM can serve internal builds only. Conversely, if the POM is the parent of a public artifact, it must be distributed in a repository accessible to consumers.

## 2. Why must a parent POM be published?

Maven needs to resolve the parent POM to construct the effective model of a child module. Commonly inherited parts include:

- groupId and version when the child module does not redeclare them.
- shared properties for dependency versions and build configuration.
- dependencyManagement and dependencies.
- build/plugins, pluginManagement, and plugin executions.
- licenses, developers, SCM, and various other project metadata.

For example, the platform-api module declares its parent as com.acme.platform:platform-parent:2.1.0. When an application downloads platform-api, Maven must read platform-api's POM and then resolve its parent platform-parent before completing the model and dependency graph.

If the parent exists only on the author's machine or in an internal repository unreachable from the consumer environment, Maven Central users will be unable to build the complete model. The JAR may download, yet dependencies still fail at the POM reading step.

### Check the entire parent chain

If platform-parent itself inherits from company-parent, then company-parent must also be resolvable. Publishing a middle link is not enough if its ancestor resides only in a private repository.

Before releasing, trace the parent chain from the child POM up to the root POM and identify where each POM is stored. Every parent required by public consumers must be published or replaced by a self-contained published POM according to project policy.

## 3. A Parent POM is an artifact with pom packaging

A parent POM usually has pom packaging:

~~~xml
<groupId>com.acme.platform</groupId>
<artifactId>platform-parent</artifactId>
<version>2.1.0</version>
<packaging>pom</packaging>
~~~

The GAV coordinates determine the POM's path in a Maven repository:

~~~text
com/acme/platform/platform-parent/2.1.0/platform-parent-2.1.0.pom
~~~

With pom packaging, the main artifact is the POM file itself. There is no need to create a dummy JAR just so the parent POM can be published. The corresponding checksum and signature files still need to be prepared per Central requirements.

### Parent POM and BOM are not the same

- A Parent POM uses an inheritance relationship in the parent section of a child POM.
- A BOM is imported in dependencyManagement to manage dependency versions.

Both usually have pom packaging and are published as standalone POM artifacts. However, consumers use different syntax and Maven applies them for different purposes. Do not turn a parent POM into a BOM merely by renaming the artifact.

## 4. Designing a publicly publishable parent POM

Minimal parent POM example:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.platform</groupId>
    <artifactId>platform-parent</artifactId>
    <version>2.1.0</version>
    <packaging>pom</packaging>

    <name>Acme Platform Parent</name>
    <description>Shared build and dependency configuration for Acme Platform modules.</description>
    <url>https://example.com/acme-platform</url>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
        </license>
    </licenses>

    <developers>
        <developer>
            <id>acme-platform</id>
            <name>Acme Platform Team</name>
            <email>platform@example.com</email>
        </developer>
    </developers>

    <scm>
        <connection>scm:git:https://example.com/acme/platform.git</connection>
        <developerConnection>scm:git:ssh://git@example.com/acme/platform.git</developerConnection>
        <url>https://example.com/acme/platform</url>
    </scm>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <junit.version>5.11.4</junit.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit</groupId>
                <artifactId>junit-bom</artifactId>
                <version>5.11.4</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.13.0</version>
                    <configuration>
                        <release>17</release>
                    </configuration>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
~~~

The domains, emails, versions, and project details in the example are illustrative only. When publishing for real, replace them with the organization's valid metadata and verified plugin versions.

### What to check before publishing

1. GAV belongs to a namespace the organization is authorized to publish to.
2. Packaging is explicitly set to pom.
3. name, description, project URL, license, developer, and SCM reflect the actual project.
4. Parent version is stable and does not end with -SNAPSHOT when publishing a release.
5. Parent does not reference a private ancestor that public consumers cannot access.
6. Version properties and plugin configurations do not contain placeholders or dynamic versions.
7. POM resolves in an independent test environment.

Central requires POM metadata for published artifacts. With pom packaging, the primary artifact is the POM, so no JAR, sources JAR, or Javadoc JAR is needed just to make the parent POM look like a Java library. Generate checksums and signatures for the POM according to publishing requirements.

## 5. Declaring the parent in child modules

Suppose the project has the structure:

~~~text
platform/
├── pom.xml
├── platform-api/
│   └── pom.xml
└── platform-core/
    └── pom.xml
~~~

Root POM acting as both aggregator and parent:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.acme.platform</groupId>
    <artifactId>platform-parent</artifactId>
    <version>2.1.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>platform-api</module>
        <module>platform-core</module>
    </modules>
</project>
~~~

Child module referencing the parent:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.acme.platform</groupId>
        <artifactId>platform-parent</artifactId>
        <version>2.1.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>platform-api</artifactId>
    <packaging>jar</packaging>
</project>
~~~

In this checkout, relativePath points to the root POM. Maven can use that file during reactor builds, so the parent does not need to be pre-installed in the local repository for development.

### When to use an empty relativePath?

If a module does not have a parent POM at the expected relative location and must fetch the parent from a repository, you can use:

~~~xml
<parent>
    <groupId>com.acme.platform</groupId>
    <artifactId>platform-parent</artifactId>
    <version>2.1.0</version>
    <relativePath/>
</parent>
~~~

An empty relativePath instructs Maven to skip searching for the parent via the default file path and resolve it via repositories. This is useful for an independent consumer fixture. In Maven 3, if a module needs a parent from a file in the same reactor, do not arbitrarily set an empty relativePath and assume the reactor will always find the parent instead; verify the behavior for the Maven version in use. Maven 4 adds the ability to locate the parent among the projects of the build when relativePath is empty.

## 6. Publishing the parent POM with a multi-module reactor

If the parent POM is a module in the same reactor as the child modules, run the deploy lifecycle in the root directory:

~~~bash
./mvnw clean deploy
~~~

The Maven reactor builds projects in dependency order and runs the deploy lifecycle for each project. Pom packaging has a deploy binding to deploy the POM artifact itself. Therefore, the root POM can be published together with child modules in a single run, provided the Central Publishing Maven Plugin configuration and bundle scope include the parent module.

Example publishing plugin in the root POM:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.sonatype.central</groupId>
            <artifactId>central-publishing-maven-plugin</artifactId>
            <version>YOUR_VERIFIED_PLUGIN_VERSION</version>
            <extensions>true</extensions>
            <configuration>
                <publishingServerId>central</publishingServerId>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Replace YOUR_VERIFIED_PLUGIN_VERSION with a specific version verified and pinned by the project. Server ID central must match the server in Maven settings.xml, which supplies the Central Portal user token.

### Confirm the parent is actually in the deployment

Do not rely solely on the BUILD SUCCESS line. Inspect the bundle or deployment contents on the Portal to confirm the coordinates are present:

~~~text
com.acme.platform:platform-parent:2.1.0:pom
com.acme.platform:platform-api:2.1.0:jar
com.acme.platform:platform-core:2.1.0:jar
~~~

If plugin configuration excludes artifacts or modules, the parent POM may not be included in the bundle as expected. Inspect the PURL, file list, and actual POM before publishing.

### If publishing parent and child in two separate deployments

When parent and child are not in the same bundle, publish the parent first. Wait until the parent POM appears and is downloadable from Maven Central before publishing the child. This ensures consumers can resolve the parent when the child's POM is read.

## 7. What needs to be in a parent POM's bundle

A parent component with pom packaging typically has the files:

~~~text
com/acme/platform/platform-parent/2.1.0/
├── platform-parent-2.1.0.pom
├── platform-parent-2.1.0.pom.asc
├── platform-parent-2.1.0.pom.md5
├── platform-parent-2.1.0.pom.sha1
├── platform-parent-2.1.0.pom.sha256
└── platform-parent-2.1.0.pom.sha512
~~~

Exact checksum names depend on the publishing tool configuration. The Central Publishing Maven Plugin can generate checksums automatically according to configuration; OpenPGP signatures must be generated by the project's signing workflow. Do not create an empty JAR for the parent POM.

If the parent POM is released together with child modules, each component has its own version directory by GAV. Do not place the parent POM inside a child module's directory and do not rename the artifact to make Maven find it.

## 8. Distinguishing reactor success from repository resolution

A build command at the root may succeed because Maven already has the parent file available:

~~~text
Checkout project
    |
    v
platform/pom.xml
    |
    +----> platform-api/pom.xml
    |
    +----> platform-core/pom.xml
~~~

That only proves the modules in the checkout can use the parent given the current file structure. It does not prove the parent POM has been deployed.

Similarly, if a developer's machine previously ran install or built another project using the same parent, the local repository may contain the parent POM. In that case, a consumer build still runs even if Central does not have the parent yet.

To properly test repository resolution, you need to:

1. Use an independent consumer directory, not located beneath a checkout containing the parent POM.
2. Use a fresh local Maven repository without the parent or child artifacts.
3. Declare the exact published parent GAV or child dependency.
4. Run Maven in online mode so it fetches the POM from the remote repository.
5. Confirm the parent POM is downloaded and the effective model/dependency graph builds successfully.

## 9. Creating a consumer fixture to verify the parent from Central

Create a separate directory, for example parent-resolution-check, with a POM:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.acme.platform</groupId>
        <artifactId>platform-parent</artifactId>
        <version>2.1.0</version>
        <relativePath/>
    </parent>

    <groupId>com.acme.platform.verification</groupId>
    <artifactId>parent-resolution-check</artifactId>
    <version>1.0.0</version>
</project>
~~~

This POM intentionally leaves relativePath empty to force Maven to search for the parent in local/remote repositories. It must reside outside any project directory that has a ../pom.xml matching the parent coordinates.

To tell that the parent was fetched from the repository, set a distinctive property in the parent POM, for example:

~~~xml
<properties>
    <platform.parent.release>platform-parent-2.1.0</platform.parent.release>
</properties>
~~~

After publishing the parent, run the check with a fresh local repository.

### Linux/macOS

~~~bash
rm -rf /tmp/m2-parent-resolution-check
./mvnw -f parent-resolution-check/pom.xml \
  -Dmaven.repo.local=/tmp/m2-parent-resolution-check \
  help:evaluate \
  -Dexpression=platform.parent.release \
  -q -DforceStdout
~~~

### Windows PowerShell

~~~powershell
$repo = Join-Path $env:TEMP "m2-parent-resolution-check"
Remove-Item -LiteralPath $repo -Recurse -Force -ErrorAction SilentlyContinue
.\mvnw.cmd -f .\parent-resolution-check\pom.xml "-Dmaven.repo.local=$repo" help:evaluate -Dexpression=platform.parent.release -q -DforceStdout
~~~

The expected output is the value:

~~~text
platform-parent-2.1.0
~~~

Maven must download the parent POM from the repository because the local repository is fresh and relativePath is empty. If the command reports Non-resolvable parent POM, check the GAV, publish status, repository URL, access permissions, and ancestor chain.

## 10. Verifying the child artifact's POM from a clean machine

The direct parent check above is useful, yet real consumers typically add a dependency to an application. Create another independent POM that does not declare a parent:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.acme.consumer</groupId>
    <artifactId>platform-consumer-check</artifactId>
    <version>1.0.0</version>

    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>platform-api</artifactId>
            <version>2.1.0</version>
        </dependency>
    </dependencies>
</project>
~~~

Run dependency tree in a fresh local repository:

~~~bash
./mvnw -f consumer-check/pom.xml \
  -Dmaven.repo.local=/tmp/m2-parent-resolution-check \
  dependency:tree
~~~

On Windows, use the corresponding fresh repository path in PowerShell. This command forces Maven to download platform-api's POM, resolve its parent, and then read the dependency metadata. If the child's JAR and POM are on Central but the parent POM is missing or has the wrong version, model resolution will fail.

If you want complete isolation, use a different local repository directory for the consumer dependency test. Do not run install beforehand in that same fresh repository directory, as that would defeat the test.

## 11. Checking the POM path directly on Maven Central

With GAV:

~~~text
com.acme.platform:platform-parent:2.1.0
~~~

Corresponding POM URL:

~~~text
https://repo.maven.apache.org/maven2/com/acme/platform/platform-parent/2.1.0/platform-parent-2.1.0.pom
~~~

You can open the URL or use curl:

~~~bash
curl --fail --show-error --location \
  https://repo.maven.apache.org/maven2/com/acme/platform/platform-parent/2.1.0/platform-parent-2.1.0.pom
~~~

Inspect the returned contents:

- GAV in the POM matches the path.
- Packaging is pom.
- License/developer/SCM metadata is present and accurate.
- The parent section of the parent itself (if any) can also be resolved.
- Necessary dependencyManagement and properties are preserved.

The URL returning HTTP 200 proves the file is downloadable at that path, but you still need to run a consumer fixture to test actual Maven model resolution.

## 12. Common errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Non-resolvable parent POM | Parent not published, wrong version/GAV, or repository unreachable | Check the parent POM at the Maven Central URL and compare against the child's parent section |
| Reactor build succeeds but consumer fails | Parent was taken only from ../pom.xml or local repository | Test in a separate consumer directory with a fresh local repository |
| Child POM points to wrong parent | GroupId/artifactId/version does not match the published parent artifact | Align coordinates and publish the right parent version |
| relativePath picks the wrong POM | There is a ../pom.xml with the wrong GAV or pointing to another parent | Specify the right path in the reactor or use an empty relativePath when repository lookup is needed |
| Parent POM is missing from bundle | Parent module was excluded or not in the deploy reactor | Inspect the deployment file list/PURL and publishing configuration |
| Parent has a private parent | Ancestor resides only in an internal repository | Publish the appropriate ancestor or remove private dependencies from the public POM |
| Parent POM has default jar packaging | Missing pom packaging declaration | Set pom packaging and re-release an appropriate version before children depend on it |
| Parent published after child in separate deployments | Consumer reads child before parent is present | Publish parent first, verify downloadability, and then publish child |
| Developer machine still builds after parent is missing on Central | ~/.m2 already has the parent from an earlier build/install | Use -Dmaven.repo.local pointing to a fresh directory and retest |
| POM downloads but consumer still fails resolution | POM has a missing parent chain or dependency metadata | Read the entire parent chain and run dependency:tree in a clean local repository |

## 13. Checklist before publishing a parent POM

- [ ] Parent has a stable GAV and verified namespace.
- [ ] Packaging is declared as pom.
- [ ] POM has appropriate name, description, URL, license, developers, and SCM.
- [ ] Properties/dependencyManagement/pluginManagement are reviewed as public configuration API.
- [ ] Parent chain does not depend on private repositories that consumers cannot access.
- [ ] Child modules reference the exact parent GAV.
- [ ] relativePath accurately reflects how development works in the reactor.
- [ ] Parent POM is included in the bundle/deployment.
- [ ] POM has checksums and signatures per Central requirements.
- [ ] Deployment passed validation and published successfully.
- [ ] POM is downloadable from the Maven Central URL derived from its GAV.
- [ ] Consumer fixture runs with a fresh local Maven repository.
- [ ] Dependency tree of the child artifact resolves successfully from the public repository.

## 14. Practice exercises

### Exercise 1: Does a Parent POM need a JAR?

A project publishes platform-parent with pom packaging. The build team does not produce a platform-parent-2.1.0.jar file.

**Question:** Is this a publishing error?

**Answer:** No. With pom packaging, the main artifact is the POM. No dummy JAR needs to be created. Check the POM, checksums, and signature per publication requirements.

### Exercise 2: Green reactor but red consumer

A Maven build in the root directory succeeds. A consumer downloads platform-api from Central but reports Non-resolvable parent POM.

**Question:** What is the most likely cause?

**Answer:** The reactor used the parent POM from the checkout or local repository, yet the parent artifact has not been published or the child POM references the wrong GAV. Check the parent URL on Central and test with a fresh local repository.

### Exercise 3: Choosing relativePath

platform-api sits in a subdirectory of a reactor and the parent POM sits in the root directory. The team wants Maven to use the root POM during development.

**Question:** How should relativePath be declared?

**Answer:** ../pom.xml or the default can be used if the structure matches. When testing repository resolution, create a separate consumer fixture and set an empty relativePath to force fetching the parent from the repository.

### Exercise 4: Parent of the parent is not on Central

platform-parent has been published, yet it declares company-parent:5.0.0, which exists only in an internal Nexus.

**Question:** Can users who only configure Maven Central resolve platform-api?

**Answer:** No if Maven cannot access company-parent. The ancestor chain must also be resolvable. An appropriate parent must be published, or the public POM must be designed without depending on a private parent.

### Exercise 5: Splitting deployments

A team publishes platform-api and platform-parent in two separate deployments. The child deployment is PUBLISHED while the parent is VALIDATED.

**Question:** Can you conclude that consumers can already resolve platform-api?

**Answer:** Not yet. Because the parent has not been published yet, the child POM may fail to resolve. Publish the parent first, wait until the POM is downloadable from Central, and then rerun the consumer fixture.

### Exercise 6: Local repository already has the parent

The dependency:tree command succeeds on a developer's machine, yet the team does not know whether the parent POM is on Central.

**Question:** What needs to change in the test?

**Answer:** Use -Dmaven.repo.local pointing to a fresh directory, do not run install beforehand, and create the consumer fixture outside the checkout. When Maven needs the parent, it must download it from the remote repository.

### Exercise 7: Checking the artifact after publishing

The Portal reports the deployment as PUBLISHED and the child POM is downloadable. The team still has not confirmed the parent can be resolved.

**Question:** What should the final verification step be?

**Answer:** Download the parent POM URL directly, then run the consumer fixture or dependency:tree with a fresh local repository. Check both the parent chain and the GAV in the actual POM.

A parent POM is only truly ready for consumers when **the POM artifact has been published at the right GAV, every ancestor is resolvable, and an independent consumer can build the effective model from a clean repository**. A successful reactor build checks the project structure; the fresh local repository test proves external users do not depend on files or caches on the publishing team's machines.

## Official references

- [Apache Maven: POM Reference](https://maven.apache.org/pom.html) — parent relationship, relativePath, and inherited POM elements.
- [Apache Maven: Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html) — how Maven locates parent POMs from relative paths and repositories.
- [Apache Maven: Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html) — lifecycle bindings of pom packaging, install, and deploy.
- [Apache Maven Deploy Plugin](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html) — deploying artifacts to a remote repository.
- [Sonatype: Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — creating bundles and publishing via the Central Publisher Portal.
- [Sonatype: Publishing Requirements](https://central.sonatype.org/publish/requirements/) — mandatory GAV and POM metadata.

Documentation verified against Apache Maven and Sonatype documentation on 30/11/2026. Recheck the documentation for the Maven version in use, especially when adopting Maven 4 and changes to parent inference rules.
