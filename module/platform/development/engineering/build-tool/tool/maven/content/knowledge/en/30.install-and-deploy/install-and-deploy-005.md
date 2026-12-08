# Linking Repository IDs to Servers in `settings.xml` for Maven Install and Deploy

## 1. Problem: Maven knows the repository URL but not which account to use

A Java project runs `mvn clean package` successfully, and even `mvn install` succeeds, yet when running `mvn deploy` to Nexus, Artifactory, or an internal Maven repository, it fails with `401 Unauthorized`, `403 Forbidden`, or a missing-credentials error. A common cause is that **the remote deployment repository ID in the POM does not match the `server` configuration ID in `settings.xml`**.

Essential rule:

**The ID is the lookup key; the URL is the network address.** The Maven Deploy Plugin retrieves the upload repository from `distributionManagement` (or an alternate deploy option), then looks up authentication settings in `settings.xml` by ID. In traditional Maven, the two `<id>` values must **match exactly**. The repository URL is not used as a password, and Maven does not automatically select credentials by matching `<url>` against a username.

Example of a matching pair:

~~~xml
<!-- pom.xml: deploy destination -->
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.invalid/repository/maven-releases/</url>
    </repository>
</distributionManagement>
~~~

~~~xml
<!-- settings.xml: authentication configuration on the build machine -->
<servers>
    <server>
        <id>company-releases</id>
        <username>${env.MAVEN_REPO_USER}</username>
        <password>${env.MAVEN_REPO_TOKEN}</password>
    </server>
</servers>
~~~

`company-releases` is a **logical ID**; it does not have to be a hostname, a username, or an `artifactId`. `https://repo.example.invalid/...` throughout this lesson is an **intentionally non-functional illustrative address** (the `.invalid` domain) that must be replaced with a real repository before actually deploying. Do not test with production credentials without authorization.

### What you will learn

1. Distinguish `mvn install` from `mvn deploy` and the role of a repository manager.
2. Understand `distributionManagement.repository.id`, `snapshotRepository.id`, and `settings.servers.server.id`.
3. Know how Maven selects release vs. SNAPSHOT destinations and matches the corresponding server.
4. Distinguish **deployment repository**, **dependency repository**, and **mirror**.
5. Use user/global `settings.xml`, `-s`, and `-gs` safely and properly.
6. Use environment variables or a secrets manager instead of committing passwords to `pom.xml`.
7. Know how `deploy:deploy`, `deploy:deploy-file`, and `altDeploymentRepository` resolve server IDs.
8. Understand `repositoryOrigins` and `credentialScope` security enhancements in Maven 3.10+/Maven 4.
9. Run a Java 17 lab with a standard POM, sample settings, and an ID checker program that **never reads or prints passwords**.
10. Diagnose 401, 403, 404, wrong URL, version policy, SSL/proxy, and mirror ID issues.
11. Build a CI deploy workflow with least-privilege scope and no token leaks.
12. Distinguish deploy authentication from credentials for downloading dependencies.

## 2. Four concepts often confused

| Concept | Definition | Typically configured in |
| --- | --- | --- |
| Local repository | Cache and storage of installed artifacts on the developer/CI machine | `${user.home}/.m2/repository` or `settings.localRepository` |
| Remote repository for **downloading** dependencies | Where Maven resolves dependency/plugin artifacts | `repositories`, `pluginRepositories`, active settings profiles; may be mirrored |
| Remote repository for **deploying** | Write target for artifacts created by a producer | `pom.xml` → `distributionManagement.repository` / `snapshotRepository` |
| Server credentials | Username/password/token/private key used when connecting to a repository/server ID | `settings.xml` → `servers/server` |

Relationship during a normal deploy:

~~~text
Project pom.xml
  groupId/artifactId/version
             |
             v
   distributionManagement
      repository id = company-releases
      repository url = https://repo.example.invalid/.../maven-releases/
             |
             | id used for lookup
             v
   ~/.m2/settings.xml
      servers/server/id = company-releases
      username/password (or token)
             |
             v
 Maven Deploy Plugin / Resolver
             |
             v
  HTTP(S) PUT / upload artifact + POM + metadata
~~~

Dependency download path:

~~~text
<repositories> or <pluginRepositories>
             |
             v
       mirror selection (if any)
             |
             v
       effective repository ID
             |
             v
       matching <server><id>
             |
             v
       GET dependency/plugin
~~~

**Both flows use the same `server.id` concept, yet do not necessarily use the same repository ID or URL.** In common setups, a group/proxy repository is used for reading, while hosted releases/snapshots repositories are used for deploying.

## 3. `mvn install` differs from `mvn deploy`

`mvn install` writes the artifact to the **local Maven repository**, typically `~/.m2/repository`. For a JAR project:

~~~bash
mvn -B -ntp clean install
~~~

the result may be:

~~~text
~/.m2/repository/dev/example/deploy-id-demo/1.0.0-SNAPSHOT/
    deploy-id-demo-1.0.0-SNAPSHOT.jar
    deploy-id-demo-1.0.0-SNAPSHOT.pom
    ...
~~~

`install` normally **needs no remote repository credentials to write the local artifact**, although Maven may still require network/authentication to download dependencies and plugins during the build.

`mvn deploy` runs the lifecycle through the `deploy` phase, using the Deploy Plugin to upload the artifact/POM and metadata to the remote destination:

~~~bash
mvn -B -ntp clean deploy
~~~

If the POM configures no target, has no valid `altDeploymentRepository`, or lacks permissions, Maven may fail at deploy. **Success of `install` does not prove `deploy` has write permission.**

### 3.1. Repository URLs must not be chosen arbitrarily

In Nexus/Artifactory, there are typically:

- Hosted releases repo: only for immutable release versions, e.g., `1.0.0`.
- Hosted snapshots repo: accepts `1.0.0-SNAPSHOT` versions and snapshot metadata.
- Proxy/cache: used to download artifacts from Maven Central or upstream.
- Group/virtual repo: aggregates multiple repos for **downloading**, usually not an upload destination.

Therefore, use a hosted URL **authorized by the admin for deployment**, not a group/proxy URL just because `mvn dependency:resolve` succeeds against it. `repo.example.invalid` in the examples is an illustrative placeholder and will not connect.

## 4. Where does the POM specify repository IDs?

For the Maven Deploy Plugin, `distributionManagement` is where remote deploy targets are declared:

~~~xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <name>Company Hosted Releases</name>
        <url>https://repo.example.invalid/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
        <id>company-snapshots</id>
        <name>Company Hosted Snapshots</name>
        <url>https://repo.example.invalid/repository/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
~~~

When the project version is:

- `1.0.0` → Maven selects `distributionManagement.repository`, i.e., ID `company-releases`.
- `1.0.0-SNAPSHOT` → Maven selects `snapshotRepository` when declared, i.e., ID `company-snapshots`.
- If `snapshotRepository` is not declared, Maven may use `repository` for snapshots too depending on plugin mechanics and target policy. Do not rely on that fallback if the organization manages snapshots and releases separately.

`<id>` is a logical string; `<url>` is just the endpoint. Two different `id/url` pairs may point to the same host with different repository paths. Maven does not guess a server ID from a URL.

**Note:** choosing snapshot vs. release depends on **the version of the artifact being deployed**, not on a dev/prod environment or Git branch that Maven has no knowledge of.

### 4.1. Why does one POM have two IDs?

To separate permissions and policies: CI may be allowed to deploy snapshots automatically while releases are deployed only after approval. If settings contain credentials for `company-snapshots` but not `company-releases`, `mvn deploy` for `1.0.0-SNAPSHOT` may succeed while `1.0.0` fails. That can be an intentional configuration, not necessarily a bug.

### 4.2. `distributionManagement` differs from `repositories`

~~~xml
<repositories>
    <repository>
        <id>company-read</id>
        <url>https://repo.example.invalid/repository/maven-public/</url>
    </repository>
</repositories>
~~~

`repositories` is used by Maven to **resolve/download dependencies**. It does **not** replace `distributionManagement` for deploying the current project. Also do not confuse `pluginRepositories` (where Maven plugins are downloaded) with the deploy target.

A repository ID appearing in `repositories` may have server credentials in settings for downloading private libraries. An ID in `distributionManagement` may have different credentials for uploading. Avoid granting write tokens to workflows that only need read access.

## 5. `settings.xml` locations and `server.id` matching rules

Standard locations:

~~~text
Global Maven settings:
  ${maven.home}/conf/settings.xml

User Maven settings:
  ${user.home}/.m2/settings.xml
~~~

On Linux/macOS, user settings are typically `~/.m2/settings.xml`; on Windows, `%USERPROFILE%\.m2\settings.xml` (depending on profile/environment). When both exist, Maven merges settings and user-specific settings normally take higher precedence for overlapping entries.

You can specify another file with:

~~~bash
mvn -s path/to/settings.xml -B -ntp clean package
~~~

`-s` or `--settings` overrides the user settings file Maven uses. If a separate global settings path is needed, use `-gs` or `--global-settings` per the CLI. In CI, use a file path securely provisioned by the pipeline rather than guessing a user home directory.

### 5.1. Standard settings structure

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0
                              https://maven.apache.org/xsd/settings-1.2.0.xsd">

    <servers>
        <server>
            <id>company-releases</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_TOKEN}</password>
        </server>
        <server>
            <id>company-snapshots</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_TOKEN}</password>
        </server>
    </servers>

</settings>
~~~

The Maven Settings Reference permits interpolating system properties and environment variables (as `${env.NAME}`), **but does not allow properties defined in settings profiles to interpolate the settings file itself**. `MAVEN_REPO_USER` and `MAVEN_REPO_TOKEN` must be supplied by the machine/CI; this example does not provision tokens automatically.

Do not commit a settings file containing real passwords/tokens to Git. `settings.xml` is **user/machine/CI** configuration, not part of a public POM. If you pass settings from CI, create a temporary file with restricted permissions and delete it securely per policy after the job.

### 5.2. ID matching must be exact

| POM deployment ID | settings server ID | Lookup result |
| --- | --- | --- |
| `company-releases` | `company-releases` | Match |
| `company-releases` | `company-release` | No match |
| `company-releases` | `Company-Releases` | Do not assume case-insensitivity |
| `company-snapshots` | `company-releases` | No match |
| `company-releases` | `https://repo.example.invalid/...` | No match; URL is not an ID |

Each ID acts as a key to access a server configuration. If using two repositories with two IDs, declare two separate `server` entries or use an aliases mechanism supported by **your Maven version**. Do not “quick-fix” by giving all repositories one broad-privilege write credential.

### 5.3. `servers` does not live inside `profile`

The Maven Settings Model places `servers` as a direct child of `settings`. Settings profiles typically contain activation, repositories, pluginRepositories, and properties; do not put:

~~~xml
<profiles>
    <profile>
        <id>publish</id>
        <servers>...</servers>
    </profile>
</profiles>
~~~

and expect Maven to read those server credentials. That is not a valid `settings.xml` layout for `servers`.

### 5.4. Server ID is not Maven coordinates

The ID `company-releases` does not need to match `groupId=dev.example`, `artifactId=deploy-id-demo`, `distributionManagement.name`, hostname, or server username. Pick short, consistent, documented IDs that clearly separate permissions.

## 6. Runnable lab: Java 17 + Maven Deploy Plugin + settings IDs

The lab creates **a Java 17 JAR** buildable directly on your machine (with Maven/JDK and a repository for downloading plugins). Then it runs a Java program checking **whether the snapshot/release ID in the POM appears in settings**, without needing real tokens. Remote upload is only performed when you have a real repository and authorization.

### 6.1. Structure

~~~text
deploy-id-lab/
├── pom.xml
├── settings-example.xml
├── tools/
│   └── RepoIdCheck.java
└── src/
    ├── main/java/dev/example/deploy/HelloPublisher.java
    └── test/java/dev/example/deploy/HelloPublisherTest.java
~~~

Prerequisites:

- Java 17+; Maven 3.9.x for the basic lab (or a compatible newer Maven version).
- Maven Central/mirror to download plugins on the first run.
- No Nexus, Artifactory, tokens, or real server required to run `package` and `RepoIdCheck`.
- The `repo.example.invalid` URLs are intentionally non-functional; `deploy` commands are guidelines once replaced with real URLs and authorization.
- Do not run `mvn deploy` against an unknown endpoint just to see authentication errors; test against an authorized staging environment.

### 6.2. Complete POM

Create `deploy-id-lab/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>deploy-id-demo</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>
    <name>Deploy ID Demo</name>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <distributionManagement>
        <repository>
            <id>company-releases</id>
            <url>https://repo.example.invalid/repository/maven-releases/</url>
        </repository>
        <snapshotRepository>
            <id>company-snapshots</id>
            <url>https://repo.example.invalid/repository/maven-snapshots/</url>
        </snapshotRepository>
    </distributionManagement>

    <dependencies>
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
                <version>3.14.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-deploy-plugin</artifactId>
                <version>3.1.4</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.4.1</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

`distributionManagement` separates releases and snapshots. `maven-deploy-plugin:3.1.4` will be invoked by the Maven lifecycle at `deploy` (since the project uses `jar` packaging), while `mvn package` only builds the JAR. There are no credentials in the POM. `<url>` points to `.invalid` so it cannot be used for real uploads.

### 6.3. Java main

Create `src/main/java/dev/example/deploy/HelloPublisher.java`:

~~~java
package dev.example.deploy;

public final class HelloPublisher {
    private HelloPublisher() {
    }

    public static String message() {
        return "DEPLOY ID LAB OK";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

This class needs no external runtime dependencies, only JDK 17. It verifies JAR/Java code building independently of any remote deployment.

### 6.4. JUnit 5 test

Create `src/test/java/dev/example/deploy/HelloPublisherTest.java`:

~~~java
package dev.example.deploy;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class HelloPublisherTest {
    @Test
    void printsExpectedMessage() {
        assertEquals("DEPLOY ID LAB OK", HelloPublisher.message());
    }
}
~~~

The test checks Java behavior without touching the network or repository authentication.

### 6.5. `settings-example.xml`

Create `settings-example.xml` at the project root (containing only env var references, **no real credentials**):

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0
                              https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <servers>
        <server>
            <id>company-releases</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_TOKEN}</password>
        </server>
        <server>
            <id>company-snapshots</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_TOKEN}</password>
        </server>
    </servers>
</settings>
~~~

This file is used in the static ID verification step. **You do not need to set env vars to run the checker**, because the checker only compares `<id>` and does not read passwords. When using it for real deployment with `mvn -s settings-example.xml`, both env vars must hold real values provisioned securely; otherwise, authentication will fail.

### 6.6. Building and running Java

In `deploy-id-lab`:

~~~bash
java -version
mvn -version
mvn -B -ntp clean package
~~~

When Maven is working and dependencies can be downloaded, look for expected log lines:

~~~text
Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

These are only expected indicators in the Maven log, **not actual stdout executed here**. Artifact:

~~~text
target/deploy-id-demo-1.0.0-SNAPSHOT.jar
~~~

Run the compiled Java main from `target/classes`:

~~~bash
java -cp target/classes dev.example.deploy.HelloPublisher
~~~

**Exact program stdout:**

~~~text
DEPLOY ID LAB OK
~~~

This approach requires no `Main-Class` in the JAR manifest. If you want `java -jar`, you must add `Main-Class` via Maven JAR Plugin or a framework launcher; this lesson focuses on deploy credentials, so no out-of-scope configuration is added.

### 6.7. Switching release/snapshot

With the current POM version `1.0.0-SNAPSHOT`, deploy selects `snapshotRepository.id = company-snapshots`. If changed to `1.0.0`, deploy selects `repository.id = company-releases`. Both IDs have server entries in the sample settings.

**Do not perform an upload just to verify ID selection.** We can read the configuration or use the safe Java program in section 7.

## 7. Java 17 checker: matching IDs without exposing passwords

A Maven command can fail on network or credentials; before deploying, we want to verify basic configuration **offline**. A Java 17 command-line tool can parse `pom.xml` and `settings-example.xml`, check whether the POM version is snapshot/release, select the corresponding repository ID, and see whether that ID exists in `servers`.

**The checker only proves ID matching.** It does not verify that username/password/token are valid, secrets were interpolated, ACLs, hostnames, HTTPS, origin policies, or connectivity. Do not treat `Matching settings server: YES` as verified deploy authorization.

### 7.1. Complete `RepoIdCheck.java` code

Create `tools/RepoIdCheck.java`:

~~~java
import java.io.File;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.Node;
import org.w3c.dom.NodeList;

public final class RepoIdCheck {
    private RepoIdCheck() {
    }

    private static Document readXml(String path) throws Exception {
        DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(true);
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl",
                true);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        return factory.newDocumentBuilder().parse(new File(path));
    }

    private static Element child(Element parent, String name) {
        for (Node n = parent.getFirstChild();
             n != null;
             n = n.getNextSibling()) {
            if (n instanceof Element e
                    && name.equals(e.getLocalName())) {
                return e;
            }
        }
        throw new IllegalArgumentException(
                "Missing XML element: " + name);
    }

    private static String content(Element e) {
        return e.getTextContent().trim();
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            System.err.println(
                    "Usage: RepoIdCheck pom.xml settings.xml");
            System.exit(2);
        }

        Document pom = readXml(args[0]);
        Document settings = readXml(args[1]);

        Element project = pom.getDocumentElement();
        String version = content(child(project, "version"));
        boolean snapshot = version.endsWith("-SNAPSHOT");
        Element dm = child(project, "distributionManagement");
        String repoName = snapshot
                ? "snapshotRepository" : "repository";
        Element repository = child(dm, repoName);
        String repositoryId = content(child(repository, "id"));

        NodeList servers =
                settings.getElementsByTagNameNS("*", "server");
        boolean found = false;
        for (int i = 0; i < servers.getLength(); i++) {
            if (servers.item(i) instanceof Element server) {
                String id = content(child(server, "id"));
                if (repositoryId.equals(id)) {
                    found = true;
                    break;
                }
            }
        }

        System.out.println("Artifact version: " + version);
        System.out.println(
                "Deployment repository id: " + repositoryId);
        System.out.println("Matching settings server: "
                + (found ? "YES" : "NO"));
        System.out.println(
                "Credential values: not inspected");

        if (!found) {
            System.exit(3);
        }
    }
}
~~~

Explanation:

- `DocumentBuilderFactory` has namespace awareness to read POM/Settings XML files with default namespaces.
- `FEATURE_SECURE_PROCESSING`, disabling DOCTYPE, and disabling external DTD/schema prevent the XML parser from accidentally accessing external entities when reading untrusted XML.
- `child` selects a direct child instead of accidentally grabbing `<version>` or `<id>` from a deeper dependency element.
- The checker selects `snapshotRepository` when the version ends strictly with `-SNAPSHOT`; this simple example does not handle Maven expressions like `${revision}` or remote deployment overrides.
- It only reads `<server><id>`, never `username`/`password`, and never prints secrets.
- If the ID is missing or XML is malformed, Java throws an exception and exits with failure; that signals a structural check error, not remote authentication.

**Limitation:** For POMs using parents, profiles, CI-friendly versions, `altDeploymentRepository`, or complex effective models, this XML-source checker **does not replace Maven's effective POM / Deploy Plugin**. It matches the lab presented here precisely.

### 7.2. Compile and run

In `deploy-id-lab` after `mvn package` has created `target/`:

~~~bash
javac -d target/id-check tools/RepoIdCheck.java
java -cp target/id-check RepoIdCheck pom.xml settings-example.xml
~~~

**Exact stdout for the example POM/settings:**

~~~text
Artifact version: 1.0.0-SNAPSHOT
Deployment repository id: company-snapshots
Matching settings server: YES
Credential values: not inspected
~~~

When changing the version in `pom.xml` from `1.0.0-SNAPSHOT` to `1.0.0` while keeping settings:

~~~text
Artifact version: 1.0.0
Deployment repository id: company-releases
Matching settings server: YES
Credential values: not inspected
~~~

If you remove the `company-snapshots` `server` ID in the test settings file, the checker prints `NO` and exits with code `3`. **Do not modify production settings just to reproduce the demo error.**

### 7.3. Why is this check useful yet insufficient?

It catches typos like `company-snapshot` vs. `company-snapshots` or `Company-Releases` vs. `company-releases` before CI attempts an upload. However, credentials may still be unset, expired, lack write access, hit origin restrictions, or have a bad URL; only a **real deploy in an authorized environment** verifies all of those conditions.

## 8. How Maven selects a server when downloading dependencies

A project may declare a dependency repo:

~~~xml
<repositories>
    <repository>
        <id>public-internal</id>
        <url>https://repo.example.invalid/repository/maven-public/</url>
    </repository>
</repositories>
~~~

If the repository requires read authentication and no mirror applies, Maven looks up `settings.servers.server.id=public-internal` to connect. This is a **download repository**, not the `distributionManagement` target of `mvn deploy`.

### 8.1. A mirror has its own ID

A mirror configuration for Maven Central in `settings.xml`:

~~~xml
<mirrors>
    <mirror>
        <id>company-read-mirror</id>
        <mirrorOf>central</mirrorOf>
        <url>https://repo.example.invalid/repository/maven-public/</url>
    </mirror>
</mirrors>

<servers>
    <server>
        <id>company-read-mirror</id>
        <username>${env.MAVEN_READ_USER}</username>
        <password>${env.MAVEN_READ_TOKEN}</password>
    </server>
</servers>
~~~

**When Maven uses a mirror**, credentials are looked up by the **mirror ID** (`company-read-mirror`), not the original repository's default `central`. `mirrorOf=central` specifies **which repository is replaced**, not the server credentials name. The mirror `id` should also not match `mirrorOf`.

`mirrorOf=*` or `external:*` can affect many dependency repositories; misconfiguration can prevent builds from downloading plugins/dependencies. Maven selects **at most one matching mirror** per repository and does not merge multiple mirrors into an aggregate repo. To combine multiple upstreams, use a repository manager.

### 8.2. Deploy and mirrors do not serve the same purpose

Using a read mirror `company-read-mirror` **does not make the Deploy Plugin automatically upload to the mirror URL**. `distributionManagement`/deploy overrides still choose the upload destination. Do not use a download token for uploading; least privilege is a critical principle.

### 8.3. Can one server ID be used for multiple repositories?

Technically, multiple repository definitions can share the same `id`, but that configuration easily causes confusion or leaks credentials to the wrong place. In Maven 3.10+ and Maven 4, server credentials also have origin binding (section 11). Use **a distinct, explicit ID per permission/target**, or configure the newer aliases mechanism if credentials must genuinely be shared per policy.

## 9. `deploy:deploy-file` and alternate deployment repository

### 9.1. `deploy:deploy-file`

When you already have a JAR outside a Maven project, the Maven Deploy Plugin supports:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-deploy-plugin:3.2.0:deploy-file -Dfile=vendor-lib-1.0.0.jar -DgroupId=dev.example.vendor -DartifactId=vendor-lib -Dversion=1.0.0 -Dpackaging=jar -DrepositoryId=company-releases -Durl=https://repo.example.invalid/repository/maven-releases/
~~~

This is **illustrative syntax** and will not run if the JAR file does not exist, the URL remains `.invalid`, or credentials are missing. Key point: `-DrepositoryId=company-releases` must match `settings.servers.server.id`; `-Durl` is the standalone upload endpoint. If a full POM exists for the artifact, `-DpomFile=...` publishes accurate dependency metadata instead of a minimal auto-generated POM.

**Never pass username/password on the command line.** CLI args can leak via shell history, process listings, or CI logs.

### 9.2. `altDeploymentRepository` with Maven Deploy Plugin 3.x

You can override the upload destination for a project:

~~~bash
mvn -B -ntp clean deploy -DaltDeploymentRepository=company-staging::https://repo.example.invalid/repository/staging/
~~~

In Deploy Plugin **3.x**, the format is:

~~~text
id::url
~~~

Here `company-staging` is the repository ID for Maven to look up `server.id` in settings; the URL is the staging target. You must add `<server><id>company-staging</id>...` with valid credentials if staging requires authentication.

In older Deploy Plugin **2.x**, syntax was typically `id::layout::url` (e.g., `id::default::url`); starting in 3.0 the layout segment was removed because only the Maven 2 repository layout remains. **Do not mix the two syntaxes.**

There are two related overrides:

~~~text
-DaltReleaseDeploymentRepository=id::url
-DaltSnapshotDeploymentRepository=id::url
~~~

They can separately replace release/snapshot destinations. With these overrides, the ID actually used to look up credentials is the ID **after override**, not necessarily the ID in `distributionManagement`. That is why reading the POM alone may be insufficient when CI passes `-DaltDeploymentRepository`.

### 9.3. Security warnings when overriding URLs

Someone could configure an alternate repository using an ID that already has credentials while changing the URL. This carries the risk of sending tokens to an unintended host. Newer Maven/Deploy Plugin versions include safeguards restricting credential reuse across origins. **Do not disable security protections using override flags just to make a command pass**; see section 11 and verify the URL points to an authorized repository.

## 10. Credential management: avoid putting secrets in source or logs

### 10.1. Supplying credentials to Maven settings

The Settings Reference allows two groups:

- HTTP(S) username/password or token in `username`/`password` according to the repository manager's rules.
- SSH/private key/passphrase when appropriate for the transport; when using a private key, do not configure a password in a way that causes Maven to ignore the key.

Not every system uses the same field/token syntax. Some repository managers accept a token as the password alongside a real username or service account; follow the vendor's documentation. Do not assume the username is `token` in every system.

### 10.2. Environment variable interpolation

Example:

~~~xml
<server>
    <id>company-snapshots</id>
    <username>${env.MAVEN_REPO_USER}</username>
    <password>${env.MAVEN_REPO_TOKEN}</password>
</server>
~~~

Maven can interpolate env vars when reading settings. In CI, the pipeline must inject the token at runtime. If an env var is missing, an unresolved string or empty value can lead to authentication failures; **do not treat valid settings XML as proof that the secret was injected**.

Environment variables are a convenient way to pass secrets, yet are not inherently completely safe: anyone able to read process/environment data or misconfigured debug logs can extract them. Restrict access to CI jobs, use masked/protected secret variables, short-lived tokens, rotation, and separate read/write scopes.

### 10.3. Maven 3 password encryption

Maven 3 has a `settings.xml` password encryption mechanism using `settings-security.xml` and a master password. Official documentation acknowledges this is **obfuscation-grade** and does not replace a secret manager; anyone with access to the relevant files can decrypt it. In Maven 4, the encryption system changes and uses the `mvnenc` tool; do not apply Maven 3 instructions verbatim to Maven 4.

Never record literal tokens, encrypted master passwords, or secrets in READMEs, bug reports, screenshots, or Git. Keep user settings file permissions restricted, e.g., `chmod 600 ~/.m2/settings.xml` on POSIX when appropriate.

### 10.4. Permission separation

- **Read token** for downloading dependencies/building.
- **Snapshot deploy token** allowed to write to hosted snapshots.
- **Release deploy token** used only in approved release workflows.
- CI tokens should not have repository manager admin rights.
- Server credentials are provided by `settings.xml`; repository URLs and IDs are configured openly per policy, **never embedding secrets in URLs/query strings**.

### 10.5. Safe logging and debugging

`mvn -X` and `help:effective-settings` can produce sensitive output or at least expose repository/settings structure. When debugging:

1. Use standard logs first; check `repositoryId` and the **authorized** URL.
2. If `effective-settings` is needed, run only in a secure environment and **do not publish raw output**.
3. Never place tokens in `-Dpassword=...`, `curl -u ...`, or logged CLI args.
4. When sharing logs is necessary, redact usernames, tokens, internal hosts, and proxy details.
5. If a token is accidentally leaked, revoke/rotate it per procedure and assess access scope.

## 11. Maven 3.10+/Maven 4: credentials are also restricted by origin

An important security detail when upgrading Maven: per current Maven Settings documentation, **starting in Maven 3.10.0 and Maven 4.0.0**, server credentials used by Maven Resolver can be bound to the repository's **origin**, meaning `scheme://host[:port]`.

In earlier versions, credential lookup relied primarily on ID matching. That carried the risk of an untrusted POM declaring a repository ID matching a server with a token while pointing the URL to another host. The new mechanism helps mitigate that risk.

### 11.1. `repositoryOrigins` in settings model 1.3.0

For **Maven 3.10.0+ or compatible Maven 4**, user settings can explicitly declare allowed origins:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.3.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.3.0
                              https://maven.apache.org/xsd/settings-1.3.0.xsd">
    <servers>
        <server>
            <id>company-releases</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_TOKEN}</password>
            <repositoryOrigins>
                <repositoryOrigin>https://repo.example.invalid</repositoryOrigin>
            </repositoryOrigins>
        </server>
    </servers>
</settings>
~~~

This is a **dedicated example for Maven versions supporting schema 1.3.0**; do not copy it into the 1.2.0 settings of the Maven 3.9.x lab. `repositoryOrigin` is an **origin**, not a full URL: only scheme, host, and port if needed; do not include `/repository/maven-releases/`, query, or fragment.

Maven documentation states that `repositoryOrigins` are added to the origins Maven knows from active settings profile repositories/mirrors, rather than replacing them. Maven 3.9.16 and older may not recognize this tag (reporting an unrecognized tag) and keep the older ID-matching behavior.

### 11.2. `credentialScope`

Maven provides the `maven.repository.credentialScope` property:

| Value | Meaning |
| --- | --- |
| `origin` (new default) | Only uses credentials at known origins; servers without a determined origin may warn and fall back to compatible behavior |
| `strict` | Never uses credentials when a valid origin cannot be determined |
| `id` | Reverts to legacy ID-based matching, reducing protection |

Setting `-Dmaven.repository.credentialScope=id` just to “fix 401” is discouraged; that **downgrades credential protection**. Instead, verify the server ID, right target URL, update Maven/settings model, and declare `repositoryOrigins` for the authorized origin if needed.

### 11.3. Why can `distributionManagement` in a POM trigger a warning?

Maven initializes the session before fully reading all POMs. Origins from repositories in active `settings.xml` profiles and mirrors are known early; `distributionManagement` URLs in a source POM are not necessarily available at that time. In `strict` mode, credentials for a repository without a trusted origin yet may be rejected. `repositoryOrigins` in user settings declares trusted hosts **without modifying the POM**.

Note that this mechanism applies to **Maven Resolver credentials**, not necessarily to any plugin that reads `settings.xml` directly and performs custom authentication (e.g., certain SCM credential cases). Read the relevant plugin's documentation.

## 12. CI/CD: supplying settings properly without committing passwords

A secure pipeline typically follows this sequence:

1. Check out source and determine whether the version is a release or SNAPSHOT.
2. Configure pinned JDK/Maven; prefer Maven Wrapper when present in the repo.
3. Secrets manager supplies read/deploy tokens scoped to the job/branch/environment.
4. CI creates/supplies `settings.xml` outside the repository with `server.id` matching the real deploy target. The file uses env interpolation or runner-managed secrets and must not be packaged into artifacts.
5. Run `mvn -B -ntp -s <path> clean verify` first, without bypassing tests.
6. Verify effective POM/version/repository ID and project permissions before deploy.
7. Run `mvn -B -ntp -s <path> deploy` in an approved job.
8. Verify the repository manager shows the right GAV, POM, checksums, metadata, and version policy.
9. Logs contain no tokens; archive logs/artifacts per retention policy, and rotate/revoke secrets if leaked.
10. For immutable release versions, never reuse the GAV for different bytecode.

CLI example illustrating only a CI-managed settings path:

~~~bash
mvn -B -ntp -s ./ci-settings.xml clean verify
mvn -B -ntp -s ./ci-settings.xml deploy
~~~

`ci-settings.xml` in the example is a **pipeline-supplied file**, not necessarily committed with source. Replace it with the real path and only run deploy after verifying URL/ACL. Do not create an empty `ci-settings.xml` and expect it to carry credentials.

### 12.1. Repositories requiring auth for downloads/private plugins

If Maven must download plugins/dependencies from a private repo before running `deploy`, settings also need authentication for the download repository IDs or mirror IDs. Failures occurring **before the deploy phase** may be unrelated to the upload destination's credentials, even within the same `mvn deploy` command.

## 13. Diagnosing errors by symptom

### 13.1. 401 Unauthorized

Possibilities:

- Wrong `server.id` or settings not loaded.
- Wrong/expired username/token or not injected by CI.
- Token format/header differs from what the repository manager expects.
- Origin restriction in newer Maven prevented sending credentials.
- Proxy/auth gateway altered the request.

Action: determine the actual upload repository ID after overrides; verify user/global settings or `-s` path, confirm env var presence (without printing values), allowed host, and repo auth policy. Do not immediately ask an admin for full admin rights.

### 13.2. 403 Forbidden

Authentication may have succeeded, yet the account lacks permission to deploy to that repo/path, or a repository policy blocked the action. For example, a snapshots token can write to snapshots but not releases. Check ACLs/roles, hosted repo, and version policies with the admin.

401 and 403 **are not absolute rules** distinguishing missing credentials from missing permissions, because proxies/repository managers may return different codes.

### 13.3. 404 Not Found

Wrong repository URL path, endpoint is a UI page instead of a Maven deploy endpoint, misrouted reverse proxy, or renamed repo. A download URL `/repository/maven-public/` may exist yet not be the upload URL `/repository/maven-releases/`.

### 13.4. 405 Method Not Allowed or 409 Conflict

May be sending PUT to an endpoint that does not support deploy, read-only repo, version policy, or immutable artifact already exists. Do not use infinite retries or “delete the old release” unless policy explicitly permits it.

### 13.5. 400 Bad Request

The repository manager may reject due to snapshot/release mismatch, invalid metadata/POM, mismatched artifact coordinates/filename, or validation rules. Inspect the redacted response details and server logs.

### 13.6. SSL/TLS or proxy error

`PKIX path building failed`, certificate truststore issues, hostname mismatch, proxy authentication, or DNS timeouts cannot be fixed by arbitrarily changing `server.id`. Check the HTTPS certificate chain, truststore/JDK, VPN/proxy settings, server hostname, and network policy. **Never disable SSL verification as a “temporary test” on CI/prod.**

### 13.7. Missing `distributionManagement`

An error like “repository element was not specified” appears when `deploy` has no destination. Declare `distributionManagement` in the POM (or intentionally configure an alternate deployment repository); do not add `<repositories>` expecting it to be used for uploads.

### 13.8. Alternate repository configured, but server ID mismatches

Command:

~~~bash
mvn deploy -DaltDeploymentRepository=staging-repo::https://repo.example.invalid/repository/staging/
~~~

uses ID `staging-repo`, **not** `company-releases` from the POM. If settings only define `company-releases`, Maven does not transfer credentials automatically. Add the proper server ID/credentials per granted permissions or adjust the override to match a valid target.

### 13.9. SNAPSHOT to releases or release to snapshots

Check `project.version` and `distributionManagement`; the repository manager may reject a `-SNAPSHOT` in hosted releases or an immutable release in snapshots. Never edit a JAR's version after build and only swap `<url>`; GAV, POM, artifact contents, and metadata must match.

### 13.10. Parent POM, profiles, and property overrides

`distributionManagement` may be inherited from a parent, or other config may alter deploy parameters. If a child POM does not declare a repo, inspect the **effective POM** and active profiles. Remember `help:effective-pom` is build info; never print `effective-settings` containing secrets in public logs.

### 13.11. Build succeeds on laptop yet fails on CI

CI may use a different user home, lack the developer's `~/.m2/settings.xml`, pass a different `-s` path, lack injected env vars, run on a branch without access to protected secrets, use a different Maven/JDK version, or hit network firewalls. Focus on verifying the **CI runtime identity** and selected repository ID.

### 13.12. `servers` config is right yet upload still fails

A matching ID is only a configuration prerequisite, not confirmation of authorization. Examine endpoint URL, permissions, repo type, certificates, network, token scope, snapshot/release policy, origin restrictions, transport, and deploy plugin version.

### 13.13. `mirrorOf` points to `central` yet download still returns 401

If the mirror ID is `company-read-mirror`, settings server must declare that ID; having only a `central` server is not always used. Check `mirrors` merged from user/global settings and active profiles; avoid setting a mirror ID equal to the original repo ID.

### 13.14. Server credentials at the wrong XML level

`servers` must be a child of `settings`. If placed inside a `profile`, the Maven settings parser may ignore it or report invalid/unrecognized tags. Check the XML schema and structure instead of trying different passwords.

### 13.15. `settings.xml` loaded yet env var missing

XML like `<password>${env.MAVEN_REPO_TOKEN}</password>` can parse cleanly while the token does not actually exist in the job. Verify the **existence** of the env var via safe CI mechanisms without echoing its value, and check branch/PR restrictions. Never log usernames/tokens to “see if they interpolated.”

## 14. Tools for checking Maven config without leaking secrets

You can use the Help Plugin to inspect the **deploy repository ID** in the effective project model:

~~~bash
mvn -q -DforceStdout help:evaluate -Dexpression=project.version
mvn -q -DforceStdout help:evaluate -Dexpression=project.distributionManagement.repository.id
mvn -q -DforceStdout help:evaluate -Dexpression=project.distributionManagement.snapshotRepository.id
~~~

These commands are helpful with a caveat: `help:evaluate` reflects the model/profiles rather than the final selection after alternate-deploy overrides, and Maven may still print warnings or download logs. Never print raw settings passwords.

To check whether a setting ID actually exists, the lab's `RepoIdCheck` program is a minimal tool **reading XML across two source files**. With settings merged from multiple sources, new aliases, profiles, and Maven 4, it does not replace `effective-settings` or the Resolver itself.

`help:effective-settings` aids in troubleshooting Maven configuration, but in environments with secrets, use it only internally, keep logs private, and never paste full output into an issue tracker. Some versions/plugins apply masking; **do not rely on masking as absolute**.

## 15. Multi-module, inherited deploy URLs, and per-module permissions

In a multi-module Maven reactor:

~~~text
workspace/
├── pom.xml             (parent/aggregator)
├── core/pom.xml        (packaging=jar)
└── api/pom.xml         (packaging=jar)
~~~

The parent can define `distributionManagement`. Child modules can inherit it and deploy each artifact to the same repo after the reactor build. Notes:

- All deployed modules must have versions/GAVs compliant with repository policy.
- Can one module be a snapshot and another a release? In a normal reactor policy should be uniform, though Maven evaluates each module's actual POM/version.
- `maven-deploy-plugin` provides `deployAtEnd` to coordinate deploying at the end of the reactor; misconfiguration will not fix credential errors.
- If a child overrides `distributionManagement` or the build passes `-DaltDeploymentRepository`, verify the **actual repository ID** selected by the plugin.
- Do not put server credentials in the parent POM expecting Maven to use them: they belong in `settings.xml`.
- A CI agent building modules with only snapshots permission may compile/test fine and fail at release deploy; that is intentional security policy, not a Maven bug.

## 16. Scenario exercises with answers

**1.** `distributionManagement.repository.id=corp-release`, `settings.server.id=corp-releases`. Why can deploy return 401?

**Answer:** The IDs differ; Maven does not fuzzy-match or compare URLs to retrieve credentials. The exact declared and authorized ID must match.

**2.** POM uses `1.2.0-SNAPSHOT`, declaring release ID `corp-release` and snapshot ID `corp-snapshot`. Which server does Maven use?

**Answer:** `corp-snapshot` if `snapshotRepository` is declared and no override is present; a settings server with that same ID must exist.

**3.** `mvn clean install` succeeds, `mvn clean deploy` fails. Is the JAR necessarily broken?

**Answer:** No. `install` writes to the local repository; `deploy` requires a remote destination and authorization. Check the actual phase/error.

**4.** POM has `<repositories>` pointing to Nexus. Will `mvn deploy` automatically use it?

**Answer:** No. Deploy uses `distributionManagement` or a Deploy Plugin override.

**5.** A mirror has `id=corp-proxy` and `mirrorOf=central`. Will credentials in settings under `central` definitely be used?

**Answer:** No. When a mirror is selected, credentials are normally looked up by the mirror ID `corp-proxy`.

**6.** Does `-DaltDeploymentRepository=stage::https://...` use the credentials of `company-releases` in the POM?

**Answer:** Not under that ID. You need `settings.server.id=stage` (or a valid configured aliases mechanism) and an authorized URL.

**7.** Why does Maven Deploy Plugin 3.x use `id::url`?

**Answer:** Starting in 3.0, the old layout segment of `id::layout::url` was dropped because Maven 3 uses the modern repository layout.

**8.** Should `-Dpassword=mytoken` be passed on the CI command line to fix 401?

**Answer:** No. It easily leaks via shell history/logs/process listings; use settings and a secret manager.

**9.** `server.id` is right, yet Maven 3.10+ with `credentialScope=strict` still refuses to send the token. What should you do?

**Answer:** Check the allowed origin and `repositoryOrigins` in user settings model 1.3.0; do not unconditionally downgrade to `id`.

**10.** Why does `repositoryOrigin` specify only `https://repo.example.invalid`, not `/repository/releases/`?

**Answer:** An origin consists of scheme, host, and port—not URL path, query, or fragment.

**11.** Why can `RepoIdCheck` report YES while an actual deploy still fails with 403?

**Answer:** The checker only checks IDs in XML; the token may lack upload permission or a repository policy may block it.

**12.** Can `settings.xml` use `${env.MAVEN_REPO_TOKEN}`?

**Answer:** Yes, per the Maven Settings Reference; the env var must actually be injected, and literal tokens should never be stored in the POM.

**13.** If the repository URL is `repo.example.invalid`, can a real token be used to verify ID matching?

**Answer:** Neither necessary nor advisable. The `.invalid` domain is intentionally non-functional; use the offline checker first, then switch to an authorized endpoint.

**14.** When using `deploy-file` outside a project, which parameter selects settings credentials?

**Answer:** `-DrepositoryId`, while `-Durl` is the upload destination.

**15.** In Maven 3, does encrypting passwords in `settings.xml` replace a secret manager?

**Answer:** No; Maven documentation describes the legacy encryption as obfuscation-grade. Use file permissions, a CI secret manager, and rotation.

## 17. Checklist before enabling a deploy job

- [ ] Distinguished local `install` from remote `deploy`.
- [ ] `distributionManagement.repository.id` is right for releases.
- [ ] `distributionManagement.snapshotRepository.id` is right for SNAPSHOTs.
- [ ] Repository URLs point to hosted upload endpoints authorized by the admin.
- [ ] `settings.servers.server.id` matches the selected ID exactly.
- [ ] With CLI overrides, the ID in `altDeploymentRepository` or `repositoryId` is what is actually used.
- [ ] `settings.xml` is loaded from the proper user/global path or `-s` in CI.
- [ ] `servers` is at the right XML level, not nested inside a settings profile.
- [ ] Env vars/tokens are injected via a secret manager without echoing values.
- [ ] No credentials in `pom.xml`, Git, CLI flags, or URLs.
- [ ] Read/write permissions are separated and scoped per environment.
- [ ] Download mirrors use the proper mirror ID, not confused with deploy ID.
- [ ] Java/Maven/plugin versions and profiles are controlled.
- [ ] If using Maven 3.10+/4, checked credential origin/strict settings.
- [ ] HTTPS, certificate chains, and network/proxy work securely.
- [ ] Artifact version matches release/snapshot policies and immutable release rules.
- [ ] POM/artifact metadata and checksums are received properly by the repo.
- [ ] Do not rely on `package` PASSING to conclude deploy credentials are valid.
- [ ] Logs/settings containing sensitive info are never shared publicly.
- [ ] CI has a process to rotate/revoke tokens when expired or leaked.
- [ ] After deploy, verify the artifact/POM can be downloaded by an authorized consumer.

## 18. Official references

1. [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): `servers`, `server.id`, user/global settings, mirrors, env interpolation, password encryption, aliases, and `repositoryOrigins`.
2. [Apache Maven — Security and Deployment Settings](https://maven.apache.org/guides/mini/guide-deployment-security-settings.html): repository IDs in `distributionManagement` must match server credential IDs.
3. [Apache Maven — Deploying over HTTP, FTP and SSH](https://maven.apache.org/guides/mini/guide-deployment-transports.html): declaring deployment destinations and server authentication.
4. [Maven Deploy Plugin 3.1.4 — deploy:deploy](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-mojo.html): `altDeploymentRepository`, snapshot/release alternatives, `deployAtEnd`.
5. [Maven Deploy Plugin — deploy:deploy-file](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-file-mojo.html): `repositoryId`, `url`, `file`, and `pomFile`.
6. [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings): `mirror.id`, `mirrorOf`, and selection logic.
7. [Apache Maven — Password Encryption](https://maven.apache.org/guides/mini/guide-encryption.html): Maven 3 password handling and obfuscation limits.
8. [Apache Maven 3.10 Settings Model](https://maven.apache.org/ref/3.10.0/maven-settings/settings.html): schema `1.3.0`, `repositoryOrigins`, and server aliases.
9. [Apache Maven — What's New in Maven 4](https://maven.apache.org/whatsnewinmaven4.html): new encryption mechanism and Maven 4 differences.
10. [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): `install`/`deploy` phases.
11. [Maven Help Plugin — help:evaluate](https://maven.apache.org/plugins/maven-help-plugin/evaluate-mojo.html): reading `project.version` and effective model properties.
12. [Maven Deploy Plugin — Troubleshooting Network Issues](https://maven.apache.org/plugins/maven-deploy-plugin/examples/deploy-network-issues.html): distinguishing network errors from deploy configuration issues.
