# `distributionManagement` and Release Repository Addresses in Maven

## 1. Problem: build succeeds, but where should the artifact be sent?

When running `mvn package`, Maven creates a JAR/WAR/POM or other artifact in the build directory. When running `mvn install`, Maven **installs** the artifact into the **local repository** on the build machine. But when running `mvn deploy`, Maven needs to know **which repository receives the published artifact**, how to connect to it, whether the version is a **release or snapshot**, and which credentials to use if required.

In the POM, the central configuration for publishing artifacts is **`<distributionManagement>`**. It describes the distribution destination of **artifacts produced by the project itself**—not the list of repositories for downloading dependencies.

Typical scenario:

~~~text
Project: vn.example:release-target-demo:1.0.0-SNAPSHOT
                  |
                  v
           mvn clean verify
                  |
             JAR + POM
                  |
         Only when authorized:
               mvn deploy
                  |
                  v
  distributionManagement.snapshotRepository
                  |
                  v
  Organization's Maven Snapshots Repository
~~~

When the version becomes `1.0.0` (without the `-SNAPSHOT` suffix), Maven selects the different **release repository** if configured.

**Three core questions of this lesson:**

1. How does Maven distinguish **`install`**, **`deploy`**, `<repositories>`, and `<distributionManagement>`?
2. How does the Maven Deploy Plugin determine the **release/snapshot target URL**, select `<server>` in `settings.xml`, and which files does it upload?
3. How do you **test safely on the filesystem**, and then verify a real repository in CI without leaking credentials or accidentally writing to production?

The lesson includes a runnable **Java 17 + JUnit 5** project; the POM intentionally uses `example.invalid` URLs so it will not accidentally send artifacts over the network. The hands-on exercise uses a **`file:` repository inside the `target` directory**. You do not need a real Nexus/Artifactory server to understand the lifecycle.

## 2. Four concepts that must not be conflated

| Concept | Configuration/location | Purpose | Writes to remote? |
| --- | --- | --- | --- |
| **Build/package** | `mvn package` and build plugins | Creates JAR/WAR/POM and accompanying files. | No. |
| **Local install** | `mvn install`, `maven-install-plugin` | Places artifact into local `.m2/repository` or configured local repo. | Does not write to a remote Maven repository. |
| **Remote deploy** | `mvn deploy`, `maven-deploy-plugin`, and `distributionManagement` | Sends the project's artifact to a **release repository**. | **Can write to remote**; requires approval. |
| **Dependency resolution** | `<repositories>`, `<pluginRepositories>`, settings mirrors | **Downloads** dependencies/plugins from repositories for building. | Normally read/download, not a publish target. |

**`mvn install` is not equivalent to `mvn deploy`.** Seeing a JAR file in `.m2` does not mean teammates or CI can download that artifact from the company repository.

**`<repositories>` is not an upload address.** Even if the POM has:

~~~xml
<repositories>
    <repository>
        <id>company-dependencies</id>
        <url>https://repo.example.invalid/repository/maven-public/</url>
    </repository>
</repositories>
~~~

Maven still needs a **deployment target** in `distributionManagement` or an alternative deploy parameter. The snippet above only **illustrates a download repository** (`.invalid` URLs are non-functional), not a configuration from the runnable project.

## 3. What elements does `distributionManagement` contain?

A POM can declare:

~~~xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <name>Company Maven Releases</name>
        <url>https://repo.example.invalid/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
        <id>company-snapshots</id>
        <name>Company Maven Snapshots</name>
        <url>https://repo.example.invalid/repository/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
~~~

This is an **illustrative configuration snippet**; `example.invalid` is a domain reserved for examples, **not a real repository**. When applying to a real project, replace it with URLs provided and approved by your repository administrator.

Inside `distributionManagement` you may also see:

| Element | Role | Main JAR upload location? |
| --- | --- | --- |
| `<repository>` | **Release repository**; also serves as fallback for snapshots if `snapshotRepository` is not declared. | **Yes**. |
| `<snapshotRepository>` | Dedicated repository for snapshots. | **Yes**, for snapshot versions. |
| `<site>` | Publishing address for the **Maven Site documentation website**. | **No**, that is an HTML site. |
| `<downloadUrl>` | Informational/metadata download/distribution URL for the project. | **No**, does not replace deployment repository. |
| `<relocation>` | Metadata notifying that the artifact moved to another GAV. | **No**. |
| `<status>` | Legacy distribution status metadata in the POM. | Not used as an upload URL. |

**You do not need to declare every element.** Usually, for a project publishing a JAR, configuring `<repository>` and `<snapshotRepository>` is the most important part.

### Why are both `repository` and `snapshotRepository` needed?

Releases and snapshots have different policies: releases are normally **non-overwritable** and require signing/approval/staging; snapshots allow multiple builds of a development version and timestamp metadata mechanisms. Separating repositories enforces policy in the repository manager and reduces the risk of CI pushing a snapshot into an immutable repository.

**If `<snapshotRepository>` is missing**, per the POM reference Maven may use `<repository>` to receive snapshots. This is a **fallback behavior**, not a recommendation to mix both artifact types in production. The repo server can still reject snapshots under its policy.

## 4. How does Maven distinguish releases from snapshots?

Example GAV:

~~~text
groupId    = vn.example
artifactId = release-target-demo
version    = 1.0.0-SNAPSHOT
packaging  = jar
~~~

Maven treats a project version ending in **`-SNAPSHOT`** as a snapshot version. When deploying:

~~~text
1.0.0-SNAPSHOT
   -> distributionManagement.snapshotRepository

1.0.0
   -> distributionManagement.repository
~~~

If `snapshotRepository` is absent, Maven may fall back to the regular `repository`. Distinguish **target selection by Maven** from **upload acceptance policies enforced by the repository manager**: the server can forbid snapshots in a release repo, forbid release redeploys, require dedicated tokens, or protect branches.

**Do not confuse a release with a snapshot that happened to build successfully.** Changing `1.0.0-SNAPSHOT` to `1.0.0` changes the artifact coordinates, deploy destination, and immutability expectations, but does not automatically perform SCM tagging, release approval, signing, or staging/promotion.

### GAV in repository paths

A Maven 2 repository layout usually looks like:

~~~text
vn.example:release-target-demo:1.0.0
    |
    v
vn/example/release-target-demo/1.0.0/
    release-target-demo-1.0.0.jar
    release-target-demo-1.0.0.pom
~~~

For snapshots:

~~~text
vn.example:release-target-demo:1.0.0-SNAPSHOT
    |
    v
vn/example/release-target-demo/1.0.0-SNAPSHOT/
    maven-metadata.xml
    release-target-demo-1.0.0-<timestamp>-<buildnumber>.jar
    release-target-demo-1.0.0-<timestamp>-<buildnumber>.pom
~~~

`<timestamp>` and `<buildnumber>` are **explanatory placeholders**, not literal filenames that must appear. Exact filenames, checksums, and metadata are determined by the Deploy Plugin/repository manager. A timestamped snapshot can keep multiple physical builds under the same logical version directory.

Do not manually create or edit `maven-metadata.xml` when a repository manager manages metadata; doing so can break version resolution for consumers.

## 5. `id`, `name`, and `url` have different roles

In each repository declaration:

~~~xml
<repository>
    <id>company-releases</id>
    <name>Company Maven Releases</name>
    <url>https://repo.example.invalid/repository/maven-releases/</url>
</repository>
~~~

- **`id`**: logical identifier for Maven to coordinate with other configurations, especially **looking up credentials** in `settings.xml`. Remote uploads require an exact server ID match.
- **`name`**: human-readable label for logs and configuration management. Does not substitute for `id`, and is not used as a URL.
- **`url`**: where the repository/transport receives data. With HTTPS, this is typically a **hosted repository URL that supports uploads**; not necessarily the web UI URL for viewing artifacts or a download-only group/proxy URL.

**Typical error:** copying a group repository URL used for downloading dependencies into `<distributionManagement>`, causing `mvn deploy` to fail with HTTP 405/403 because that endpoint does not allow uploads. Many repository managers separate **hosted releases**, **hosted snapshots**, **proxy**, and **group/virtual**; obtain the exact publish URL provided by the admin.

The `id` identifier can differ between release and snapshot to separate secrets/permissions; some setups share an ID if using the same server credential, provided repository policies are respected.

## 6. Credentials do not belong in POMs or source documentation

**POMs should contain URLs and IDs, not passwords/tokens.** Maven usually looks for secrets in `~/.m2/settings.xml` (Linux/macOS) or `%USERPROFILE%\.m2\settings.xml` (Windows), or in a dedicated settings file via `mvn -s`.

**Illustrative** `settings.xml` snippet, used only with CI secret injection:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <servers>
        <server>
            <id>company-releases</id>
            <username>${env.CI_MAVEN_RELEASE_USER}</username>
            <password>${env.CI_MAVEN_RELEASE_TOKEN}</password>
        </server>
        <server>
            <id>company-snapshots</id>
            <username>${env.CI_MAVEN_SNAPSHOT_USER}</username>
            <password>${env.CI_MAVEN_SNAPSHOT_TOKEN}</password>
        </server>
    </servers>
</settings>
~~~

**This is not a settings file to commit to Git**; unset environment variables will cause authentication to fail. Maven settings interpolation supports environment variable references in appropriate cases, though organizations may prefer password encryption, runner-generated settings, workload identity, or safer credential providers.

Key condition:

~~~text
distributionManagement.repository.id = company-releases
                  |
                  v
settings.servers.server.id            = company-releases
                  |
                  v
Maven supplies credentials to the corresponding remote transport
~~~

The ID must **match exactly**; `name` is not used to match credentials. **You do not need to configure a `<server>` with username/password when testing deployment to a local file repository.**

### Principles for keeping secrets safe

- Do not commit `settings.xml` containing real credentials or put passwords into POMs, READMEs, or URLs.
- Use tokens/identities with **restricted deploy permissions**, separating snapshots and releases if required by policy.
- Supply secrets only to approved jobs/branches/tags; never expose deploy tokens to untrusted PR workflows.
- Do not log the entire `settings.xml`, HTTP authorization headers, or `System.getenv()`.
- If a deploy URL can be controlled by PR input or unchecked CI variables, there is a risk of **sending credentials to an unintended host**. Validate **both ID and URL**, not just ID.
- Use valid TLS certificate chains; do not disable TLS verification just to “turn deploy green.”
- Rotate/revoke tokens periodically; if a secret is leaked, run incident response and revoke it.

## 7. A Java 17 example buildable without a release server

The sample project `release-target-demo` includes:

- A complete POM with illustrative `distributionManagement`.
- A Java main class and a JUnit Jupiter test.
- Fixed versions for Maven Compiler Plugin, Surefire, Jar, and Deploy Plugin.
- Two safe learning commands: `mvn clean verify`, `mvn install`.
- A **local deployment exercise** using `-DaltDeploymentRepository` so **artifacts are not sent to `example.invalid` URLs**.

Requirements: **Maven 3.9+**, **JDK 17+**, and access to an authorized Maven repository to download plugins/JUnit. Versions in this lesson are pinned for the example, not claimed to be the latest or organization-approved for every environment.

Structure:

~~~text
release-target-demo/
├── pom.xml
└── src/
    ├── main/java/vn/example/deploy/ReleaseApp.java
    └── test/java/vn/example/deploy/ReleaseAppTest.java
~~~

### 7.1. Complete `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>release-target-demo</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <name>Release Target Demo</name>
    <description>Demo Java 17 về Maven distributionManagement</description>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <distributionManagement>
        <repository>
            <id>company-releases</id>
            <name>Company Maven Releases</name>
            <url>https://repo.example.invalid/repository/maven-releases/</url>
        </repository>
        <snapshotRepository>
            <id>company-snapshots</id>
            <name>Company Maven Snapshots</name>
            <url>https://repo.example.invalid/repository/maven-snapshots/</url>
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
                <version>3.2.5</version>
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

### Why does the POM intentionally use `.invalid`?

The two URLs in `<distributionManagement>` are **illustrative, nonexistent addresses**. Therefore:

- `mvn clean verify` still builds and tests normally; it does not try to write to those URLs.
- `mvn install` installs the artifact into the local repository and needs no credentials for `.invalid`.
- **Do not run bare `mvn deploy`** while `.invalid` URLs remain and expect a successful upload.
- To practice actual deployment, use the **local file repository override** instructed in section 10, then inspect the tree output.
- In an organization's project, replace the URLs with an approved hosted repository—do not copy the demo URLs verbatim.

**Publication configuration does not make `mvn verify` deploy automatically.** Only when the default lifecycle reaches the `deploy` phase or a deploy goal is intentionally invoked does Maven send the artifact to the selected target.

### 7.2. `src/main/java/vn/example/deploy/ReleaseApp.java`

~~~java
package vn.example.deploy;

public final class ReleaseApp {
    private ReleaseApp() {
    }

    public static String status() {
        return "RELEASE DEMO: READY";
    }

    public static void main(String[] args) {
        System.out.println(status());
    }
}
~~~

### 7.3. `src/test/java/vn/example/deploy/ReleaseAppTest.java`

~~~java
package vn.example.deploy;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ReleaseAppTest {
    @Test
    void returnsStableStatus() {
        assertEquals("RELEASE DEMO: READY", ReleaseApp.status());
    }
}
~~~

JUnit has `test` scope and is not included in the runtime dependencies of the project artifact. `ReleaseApp` uses only the JDK, so it can run without copying extra JARs.

## 8. Running build, test, and local install

In the `release-target-demo` root directory:

~~~bash
mvn --version
mvn -B -ntp clean verify
java -cp target/classes vn.example.deploy.ReleaseApp
~~~

In a suitable environment, Surefire runs **one unit test** and Maven generates:

~~~text
target/release-target-demo-1.0.0-SNAPSHOT.jar
target/surefire-reports/...
~~~

The **exact stdout of the final Java command alone**:

~~~text
RELEASE DEMO: READY
~~~

`mvn verify` does not invoke `ReleaseApp.main`; the stdout line above comes from the final `java -cp` command. Maven log lines may vary by environment.

### Local install

If writing to the demo environment's local Maven repository is permitted:

~~~bash
mvn -B -ntp install
~~~

Maven continues the default lifecycle to `install` and saves artifacts into the local repository. The default path on many systems looks like:

~~~text
~/.m2/repository/vn/example/release-target-demo/1.0.0-SNAPSHOT/
~~~

On Windows, the local repository is usually under the user's `.m2\repository` directory; the location can **be overridden in settings**. The path above is a sample, not a guarantee that every machine uses that exact spot.

`install` **does not read** `distributionManagement.repository.url` to upload. Therefore, the `.invalid` URL does not prevent installing the artifact into the local repository as long as dependencies/plugins resolve normally.

## 9. When does Maven use the Deploy Plugin?

`maven-deploy-plugin` provides the **`deploy:deploy`** goal. For standard `jar` packaging, Maven's default binding places this goal in the **`deploy` phase** of the default lifecycle.

Simplified sequence:

~~~text
validate -> compile -> test -> package -> verify -> install -> deploy
                                                        |         |
                                                        v         v
                                                local repo    remote repo
~~~

Running:

~~~bash
mvn -B -ntp deploy
~~~

is **an operation with external side effects** if the repository URL points to a real server and credentials/permissions are valid. It runs through the preceding phases, including test/package/install, unless the POM or flags/profiles alter the lifecycle.

**Do not invoke `mvn deploy:deploy` alone to replace a full release pipeline.** Calling the goal directly may only attempt to upload already-built/available artifacts; it does not substitute for compile/test/package/verify. For releases, use the lifecycle and appropriate gates.

The demo Deploy Plugin version is **`3.1.4`**. This is a Maven 3 plugin; option syntax and features may differ in 2.x/4.x. Always check the plugin version in the effective POM when diagnosing.

### What does Maven upload?

For a project with `jar` packaging like the demo, a normal deployment typically includes:

- **Main artifact**: `release-target-demo-<version>.jar`.
- **POM artifact**: GAV information, dependencies, and related build metadata.
- **Repository metadata** such as `maven-metadata.xml` when needed, especially snapshot/version listings.
- **Attached artifacts** if present, e.g., `-sources.jar`, `-javadoc.jar`, test JAR, or an Assembly ZIP with a classifier attached to the project before deploy.
- **Checksum/signature files** depending on the mechanism, repository manager, and configured plugins/policies.

**Not every file in `target/` gets deployed.** Report logs, arbitrary ZIPs, or files copied into `target` are not automatically Maven project artifacts. To deploy a secondary artifact, it must be attached to the project by an appropriate plugin or handled with a separate deployment workflow.

Nor should the existence of a checksum file be taken as proof that the artifact is digitally signed. **Hash/checksum** and **cryptographic signature** have different meanings.

## 10. Safe practice: deploying only to a local directory

The sample POM has `.invalid` remote URLs to avoid unintended uploads. We **override the deployment target** using **`altDeploymentRepository`** pointing to the filesystem inside the project itself.

**Perform this only in the dedicated demo you created**; do not run this command on an unapproved project repository. From the root:

~~~bash
mvn -B -ntp clean deploy "-DaltDeploymentRepository=local-lab::file:./target/lab-repository"
~~~

With Maven Deploy Plugin **3.x**, the syntax is:

~~~text
-DaltDeploymentRepository=<id>::<url>
~~~

In the demo command:

~~~text
id  = local-lab
url = file:./target/lab-repository
~~~

The `::` delimiter is part of the plugin syntax. **Do not use the legacy plugin 2.x syntax `id::default::url`** in Deploy Plugin 3.x; the `layout` segment was removed from the parameter format.

`file:./target/lab-repository` is a **relative file repository** URL style used in Apache Maven's deployment transport guide. It writes only to the demo workspace filesystem; it does not use credentials from `company-releases` or `company-snapshots` because the override uses a distinct ID `local-lab`.

### Understanding the override clearly

- `altDeploymentRepository` **replaces the target defined in `distributionManagement`** for that invocation.
- When using this local target, **it does not attempt to deploy to `example.invalid`**.
- With an unauthenticated local file repository, no `<server id="local-lab">` with credentials is needed.
- The command **still runs the `deploy` phase**, writing files and metadata into `target/lab-repository` rather than being just a dry-run; this is why it must be restricted to the demo.
- **`mvn clean deploy`** cleans `target` first before building/deploying, so do not use `clean` if `target` contains data you need to keep.
- Relative path locations and file URLs may need adjustment depending on the environment/CI; check the actual output.

### Checking results on Linux/macOS

~~~bash
find target/lab-repository -type f
~~~

On Windows PowerShell:

~~~powershell
Get-ChildItem -Recurse -File target\lab-repository
~~~

With project version `1.0.0-SNAPSHOT`, look for the logical path:

~~~text
target/lab-repository/
└── vn/example/release-target-demo/1.0.0-SNAPSHOT/
    ├── maven-metadata.xml
    ├── release-target-demo-1.0.0-<timestamp>-<buildnumber>.jar
    └── release-target-demo-1.0.0-<timestamp>-<buildnumber>.pom
~~~

This is an **illustrative simplified tree**; exact build numbers/timestamps, metadata names, and checksum files are determined by Maven/Wagon/repository. Do not hard-compare exact timestamps or build numbers.

To inspect the newly deployed JAR in the file repository, locate the actual `.jar` file and run `jar tf <path-to-jar>`; do not claim it has reached the company's remote repository.

### Practicing a similar release

In a **separate copy of the demo project**, change only `<project><version>` to `1.0.0` (without SNAPSHOT), build and deploy **still using the local override**, and observe the path `.../1.0.0/release-target-demo-1.0.0.jar`.

**Do not repeatedly deploy the same `1.0.0` to a real hosted release repository.** Many repositories are configured as immutable and reject release redeploys; if a post-release fix is needed, create a new version per your organization's workflow.

## 11. Two separate override parameters for release and snapshot

Deploy Plugin 3.x also provides:

~~~text
-DaltReleaseDeploymentRepository=id::url
-DaltSnapshotDeploymentRepository=id::url
~~~

- **`altReleaseDeploymentRepository`** applies to projects with a **release version**.
- **`altSnapshotDeploymentRepository`** applies to projects with a **snapshot version**.
- **`altDeploymentRepository`** is the general override for the deployment target.

An **illustrative example strictly for a local file repository**; run it only if you want separate local release/snapshot directories:

~~~bash
mvn -B -ntp deploy "-DaltSnapshotDeploymentRepository=local-snaps::file:./target/demo-snapshots"
~~~

Because the demo POM currently has version **`1.0.0-SNAPSHOT`**, the snapshot parameter takes effect for testing. If you switch the project to version `1.0.0`, use `altReleaseDeploymentRepository` accordingly.

**Do not use override parameters to bypass repository manager security rules.** An override can send artifacts to a different host; accept only endpoints with explicit ownership and authorization. In CI with deploy credentials, use URL allowlists and protected environment variables.

### Security pitfall of `id::url`

The ID is used to look up credentials in `settings.xml`, while the URL is the destination endpoint. If a CLI line or build variable points to an **untrusted URL** while reusing an **ID that has credentials**, the token may be sent to the wrong place. Newer plugin versions add extra checks in some cases, but **they do not replace code/config review**.

Therefore: when overriding, **do not only ask “is the ID right?”—ask “is the URL the approved repository?”**. Do not use production tokens for local exercises.

## 12. Why not put the release upload URL under `<repositories>`?

Compare the two configurations:

**Where Maven searches for and downloads dependencies:**

~~~xml
<repositories>
    <repository>
        <id>company-read</id>
        <url>https://repo.example.invalid/repository/maven-public/</url>
    </repository>
</repositories>
~~~

**Where Maven sends the project's own artifact:**

~~~xml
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
~~~

Download repo configurations can reside in the POM, active settings profiles, or settings mirrors. A repository manager may provide a **group URL for reading** and **hosted URLs for writing**. They may differ in domain, path, or protocol.

**Maven does not infer `distributionManagement` from `<repositories>`.** When running `deploy` without an upload target and without an alternative target, the plugin may report a missing deployment repository.

### Maven Central and uploads

Maven Central is normally a source for downloading dependencies. Publishing to a public release ecosystem is not simply putting Maven Central's download URL into `distributionManagement`; it requires a publisher workflow, namespace ownership, signing/staging/validation according to the service provider.

Do not use `https://repo.maven.apache.org/maven2/` as an upload URL just because Maven downloads artifacts from it.

## 13. `settings.xml` mirrors are not upload targets either

A common settings mirror snippet:

~~~xml
<mirrors>
    <mirror>
        <id>company-mirror</id>
        <mirrorOf>*</mirrorOf>
        <url>https://repo.example.invalid/repository/maven-public/</url>
    </mirror>
</mirrors>
~~~

**This is an illustrative download mirror snippet**, not a complete `settings.xml` configuration. Mirrors help Maven redirect **resolution** requests to a designated repository, typically to cache/control dependencies.

**Do not assume `mirrorOf=*` makes `mvn deploy` upload to `company-mirror`.** Uploads select from `distributionManagement` or Deploy Plugin overrides; credentials are read using the matching server ID.

An organization may require all dependency downloads to pass through an approved mirror and artifact uploads to go to hosted releases/snapshots on the same management system; those remain **two different roles**.

## 14. Hosted, proxy, and group repositories

A repository manager such as Nexus or Artifactory typically provides functional repository types:

| Repository type | Concept | Suitable for `distributionManagement`? |
| --- | --- | --- |
| **Hosted releases** | Stores releases published by the organization. | **Yes**, if uploads are enabled and the account has permission. |
| **Hosted snapshots** | Stores development snapshots. | **Yes**, when configured for snapshots. |
| **Proxy** | Caches artifacts from Maven Central/external sources. | Usually **not** a place to upload internal artifacts. |
| **Group/virtual** | Aggregates multiple repositories for download. | Normally a read endpoint; write only if the repository manager/documentation confirms support. |
| **Local file repository** | Filesystem directory following Maven layout. | Suitable for demos/controlled staging, not inherently a remote collaboration repo. |

Exact repository type names and upload capabilities vary across repository managers. **Do not guess endpoints from the web UI**: obtain the deployment URL, release/snapshot policy, and credentials from the system's documentation/admin.

When a server rejects a release redeploy, **do not try to delete the artifact and redeploy** without a formal recovery procedure; doing so breaks immutability and can affect consumers that already cached it.

## 15. Maven Site deployment is a separate target

`distributionManagement` also has:

~~~xml
<distributionManagement>
    <site>
        <id>company-docs</id>
        <url>scp://docs.example.invalid/var/www/project</url>
    </site>
</distributionManagement>
~~~

This is an **illustrative URL for a static website**, not a JAR repository URL. The Maven Site Plugin uses the site target via the site lifecycle (such as `mvn site-deploy` or the site deploy goal), whereas the Maven Deploy Plugin uses `repository` or `snapshotRepository`.

| Command | Main content | Destination |
| --- | --- | --- |
| `mvn deploy` | Project's JAR/WAR/POM and attached artifacts. | Distribution repository. |
| `mvn site` | Generates documentation website under `target/site`. | Local files. |
| `mvn site-deploy` | Generates/pushes HTML site per the site lifecycle. | `distributionManagement.site` if properly configured. |

**Do not add `<site>` to fix JAR upload errors**, and do not replace `<repository>` with a website address. The two systems may require different secrets, with different server IDs and protocols.

## 16. POM inheritance: where to place `distributionManagement` in multi-module builds

In a multi-module reactor, there is typically:

~~~text
company-parent/                 packaging pom
├── pom.xml                      parent + aggregator
├── api/
│   └── pom.xml                  packaging jar
└── service/
    └── pom.xml                  packaging jar
~~~

If both `api` and `service` publish to the company repository under the same policy, **the parent can declare `distributionManagement`**, and children inherit the configuration via POM inheritance. However:

- **Aggregation `<modules>` differs from inheritance `<parent>`.** A child only inherits when it has an actual parent relationship.
- Modules **not meant to be deployed** (demos, test fixtures, internal-only) need an appropriate module skip/deploy policy.
- If the parent POM is published as an artifact, the parent itself may also deploy its POM.
- A module can override `distributionManagement` if policy gives a specific reason; inspect the effective POM of each module.
- Do not copy identical URLs/credentials into every module when parent inheritance suffices and the organization wants centralized management.
- With multiple independent projects sharing a version, know which module is the main artifact, which is the aggregator, and whether attached files could be missed.

### Why doesn't `<modules>` determine where to deploy?

`<modules>` only tells the Maven Reactor **which projects participate in the build**. Each project has its own GAV, effective POM model, and artifacts. `distributionManagement` determines **each project's deploy target** (after inheritance/overrides), rather than simply “taking a URL from the root and uploading once for the whole repository.”

## 17. `deployAtEnd` and multi-module consistency

The Deploy Plugin has the parameter:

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

This is an **illustrative plugin configuration snippet**, not a standalone POM. Purpose: defer sending reactor artifacts until **the end of the entire multi-module build** instead of deploying immediately after each module. This reduces cases where early modules are published while the last module fails during compile/test.

**Important warning from Deploy Plugin documentation:** `deployAtEnd` **does not make the whole batch an atomic transaction**. If an upload fails partway through, the repository may already have received **a subset** of artifacts. Maven does not automatically roll back files published before the error.

A stronger strategy for critical releases is a **staging repository** on the repository manager: upload into a staging area, test/verify artifacts, then **promote/close/release** according to the system's capabilities and policies. That mechanism lies outside a plain `mvn deploy`.

### With a parallel reactor

`mvn -T ... deploy` can process modules concurrently when the graph allows; avoid letting multiple modules mutate shared external files/metadata under unsafe assumptions. The reactor still respects true dependency relationships, but the repository manager/transport and build plugins must be evaluated for concurrency.

Monitor per-module results, the final artifact set, staged repository, and file counts; do not treat a single successful upload log line as proof that **the entire reactor** was published completely.

## 18. Credentials, permissions, and release policy in CI

A secure pipeline usually separates **build/test** and **deploy**:

~~~text
Pull request / regular branch
    |
    v
mvn -B -ntp clean verify
    |
    v
Reports + artifacts for review
    |
    +--- Do not issue deploy tokens to untrusted PRs

Approved protected tag / release branch
    |
    v
Re-verify source/commit and dependency lock/policy
    |
    v
Supply least-privilege scoped credentials
    |
    v
mvn -B -ntp deploy
    |
    v
Verify repository received exact POM/JAR/GAV/hash
    |
    v
Promotion/release announcement if appropriate
~~~

Deploy conditions should rely on **CI permissions/approvals**, not merely on whether a version ends in `-SNAPSHOT` or a boolean flag easily altered from a PR.

### Risks from a PR's POM

A POM can contain deployment URLs, plugin executions, or profiles. If an untrusted PR is allowed to alter the POM and run a job that has deploy credentials, an attacker could **change the URL/ID or scripts** to exfiltrate secrets. Therefore:

1. Only run deploy on reviewed protected branches/tags.
2. Never provide deploy secrets to PR builds from forks or unvetted content.
3. Keep repo URLs and IDs in a managed allowlist; restrict overrides via CI inputs.
4. Use CI environments with restricted write permissions and redacted logs.
5. Use short-lived tokens, separating releases and snapshots.
6. Match commit/GAV/hash before and after upload.

**Do not use a personal developer token in CI** if the organization has dedicated service identities.

## 19. Environment profiles: use with good reason, not as a hidden target

Some teams need separate staging/prod repositories. A POM can use profiles or CI variables to adjust `distributionManagement`, but must ensure the **effective model** is clear and PRs cannot arbitrarily change destinations.

For example, a project has an **approved profile** named `publish-staging` defining a staging deployment URL, while the release environment selects a different configuration. What matters is not the profile name, but:

- Which profiles are currently active?
- Which URL actually appears in the **effective POM**?
- Which server ID will be used to look up credentials?
- Which release/snapshot version do the artifacts belong to?
- Does the CI job have permission to publish to that target?
- Is there a confirmation/promotion gate?

To observe profiles:

~~~bash
mvn -B -ntp help:active-profiles
~~~

To inspect the effective POM **without writing anything remotely**:

~~~bash
mvn -B -ntp help:effective-pom -Doutput=effective-pom.xml
~~~

Look for:

~~~text
project/version
project/distributionManagement/repository/id
project/distributionManagement/repository/url
project/distributionManagement/snapshotRepository/id
project/distributionManagement/snapshotRepository/url
build/plugins/plugin[maven-deploy-plugin]
~~~

This is an **XML location outline**, not runnable XPath. The `effective-pom.xml` file is an **inspection output**; there is no need to commit it to source control.

**Do not run `mvn -X` and post the raw log publicly** when the build contains secrets; debug logs may expose internal URLs and sensitive details. Redact and restrict viewing permissions.

## 20. Snapshot metadata and why consumers see new builds

When deploying a snapshot, Maven/the repository stores metadata so consumers know which timestamped snapshot corresponds to the logical version, for instance:

~~~text
1.0.0-SNAPSHOT
   |
   +-- timestamped build A
   +-- timestamped build B
   +-- maven-metadata.xml guiding resolution
~~~

Snapshots can be uploaded multiple times, depending on repository policy. If a consumer still sees old code, causes may include:

- The dependency repository **only enables releases** without snapshot resolution enabled.
- Maven local cache/update policy has not rechecked metadata yet.
- A mirror/CI repository group is pointing to a different hosted repo.
- The snapshot upload is incomplete or metadata is corrupted.
- The consumer uses a different version (`1.0.0` instead of `1.0.0-SNAPSHOT`).
- CI uses a different local `.m2` cache than the developer's machine.

Repositories **for downloading** snapshots are configured separately under `<repositories>` or settings profiles/mirrors; a successful publisher upload **does not automatically update consumer POMs** to use that snapshot.

If you need to refresh snapshot metadata during analysis (and organization policy allows), Maven has the option:

~~~bash
mvn -U -B -ntp dependency:tree
~~~

`-U` forces checking for updated snapshots/missing releases per Maven semantics, but **does not fix wrong GAVs, credentials, or repository policies**. For build reproducibility, consider locking release versions instead of relying on long-term snapshots.

## 21. Immutable release repositories and the redeploy problem

A release GAV such as `vn.example:release-target-demo:1.0.0` is expected to represent **a single unique set of bytes**. Many repository managers block overwriting release artifacts.

**If `1.0.0` has already been published and a bug is discovered:**

- Do not alter the JAR contents and try to re-upload under the same GAV when policy forbids redeploys.
- Publish a **new version** (`1.0.1` or a version fitting release policy) and link the changelog.
- For critical security flaws, use the repository manager's deprecate/quarantine/revoke artifact procedures and notify consumers.
- If the repository manager supports promotion/staging, verify whether the artifact is truly released or still in staging before acting.
- Ensure tags/commits/build provenance identify the source of each release.

Snapshots should not be treated as immutable releases; releases should not be used like snapshots rewritten multiple times.

## 22. How to verify the repository received the right artifact

After an **authorized and confirmed successful** deploy, check:

1. **Right GAV**: `groupId`/`artifactId`/`version`/`classifier`/`packaging` match the release record.
2. **Right destination**: hosted releases or hosted snapshots, not read-only proxy/group.
3. **Complete files**: main JAR/WAR, POM, attached sources/javadoc/distribution if applicable; consistent repository metadata.
4. **Exact bytes**: compare SHA-256 checksums of the local file and the re-downloaded artifact (when supported by backend), or use pipeline digest/provenance.
5. **Test download as a consumer**: from an authorized environment, resolve the artifact by GAV and organization-configured repository; avoid relying on old files in `.m2` to verify.
6. **Access permissions**: authorized consumer groups can read the artifact; the upload account does not have overly broad delete/overwrite permissions.
7. **Policy**: release signing, license/SBOM, vulnerabilities, retention, and audit logs per organization requirements.

### Computing checksums

**Linux/macOS:**

~~~bash
shasum -a 256 target/release-target-demo-1.0.0-SNAPSHOT.jar
~~~

**Windows PowerShell:**

~~~powershell
Get-FileHash target\release-target-demo-1.0.0-SNAPSHOT.jar -Algorithm SHA256
~~~

The actual hash **cannot be predicted from an article**: it depends on the bytes of the artifact produced in each environment. Some builds include non-reproducible timestamps or metadata. Do not assume two different SHAs represent the same artifact just because the GAV name matches.

**Re-download verification** must use the proper authorized repository/credentials and avoid letting an existing local cache hide errors. A strong technique is using a temporary local Maven repository in a consumer smoke test to ensure the artifact comes from remote.

## 23. Distinguishing missing config, missing permissions, and wrong endpoints

| Symptom | Possible cause | Verification action |
| --- | --- | --- |
| Maven reports missing deployment repository | No valid `distributionManagement` or `altDeploymentRepository`. | Check effective POM and deploy plugin config. |
| HTTP `401 Unauthorized` | Missing token, wrong server ID, or invalid credentials. | Compare `<id>` and settings `<server><id>`, secret injection, token validity. |
| HTTP `403 Forbidden` | Account lacks upload permission or server policy rejects it. | Check role/permissions in the repository manager. |
| HTTP `404 Not Found` | Wrong repository path; server lacks requested endpoint. | Verify hosted repo URL with admin. |
| HTTP `405 Method Not Allowed` | Endpoint does not support upload, often confused with read/group/proxy URL. | Use the exact deploy URL; do not alter HTTP methods manually. |
| HTTP `409 Conflict` | Release version already exists, snapshot/release policy, or metadata conflict. | Check immutable release rules and target version. |
| HTTP `413 Payload Too Large` | Proxy/server upload limit exceeded. | Check max upload limits, artifact size, network policy. |
| `PKIX path building failed` | Certificate chain/truststore issue. | Verify CA/truststore; do not disable TLS verification. |
| `Connection refused` / timeout | Wrong host/port/network/proxy/VPN or outage. | Check DNS/TLS/network between CI runner and repository. |
| `No connector available` | Protocol lacks a compatible Wagon/provider. | Check URL scheme and plugin/transport configuration. |
| Snapshot sent to releases | Wrong version/override or repository config. | Inspect project version and both deployment URLs. |
| Local `install` OK but `deploy` fails | Local `.m2` differs from remote target and requires auth/policy. | Do not use `install` as proof of remote deploy. |
| Artifact deployed yet consumer cannot download | Different consumer repo config, credentials, or metadata/cache. | Check download repo and GAV from a clean consumer. |
| Some modules missing | Partial multi-module deploy or failed attachment packaging. | Check each module, `deployAtEnd`/staging, and logs. |

**401 differs from 403; 404 is not always a missing artifact; 409 is not always a network error.** Inspect the HTTP response and the specific repository manager's policy before retrying.

**Do not unconditionally retry** on a `409` release conflict or an ambiguous deploy timeout: the artifact **may already have been written** even though the client did not receive a response. Verify remote state before deciding whether to deploy again, especially with immutable releases.

## 24. `deploy:deploy-file` as a special case

Normally `mvn deploy` publishes artifacts of the **current project** built by Maven. Occasionally, however, you need to publish a third-party JAR or a file created by another tool. The Deploy Plugin provides the **`deploy:deploy-file`** goal for that case, e.g., when **authorized** and the artifact is properly vetted:

~~~bash
mvn org.apache.maven.plugins:maven-deploy-plugin:3.1.4:deploy-file \
    -Dfile=path/to/example.jar \
    -DgroupId=vn.example.external \
    -DartifactId=example \
    -Dversion=1.0.0 \
    -Dpackaging=jar \
    -DrepositoryId=approved-repo \
    -Durl=https://repo.example.invalid/repository/maven-releases/
~~~

**This is an illustrative command**, and cannot run without a real JAR and with an `.invalid` URL; use only in authorized environments. Bash shell syntax uses `\` for line continuation; on PowerShell, write the command on **a single line** or use PowerShell's own line-continuation syntax.

Differences:

- `deploy:deploy-file` takes the file path/GAV and `repositoryId`/`url` via separate parameters; it is not the standard way to release a project that has a full POM and attached artifacts.
- You can pass `-DpomFile` if a verified POM exists, or generate a POM depending on goal options; ensure dependency metadata is accurate.
- Do not upload an arbitrary JAR as an internal artifact if its license/provenance/authorization is unclear.
- Do not use `deploy-file` to “patch over” a project build missing its main artifact/classifier due to misconfiguration; fix the build packaging first.

For a normal Maven project, **prefer `mvn deploy` in a tested lifecycle**.

## 25. `maven.deploy.skip`: what does skipping upload mean?

Deploy Plugin 3.x has the **`maven.deploy.skip`** parameter, accepting values depending on version such as `true`, `releases`, `snapshots`, or `false`.

For instance, if the goal is only to verify the default lifecycle up to the `deploy` phase while **intentionally not uploading**:

~~~bash
mvn -B -ntp deploy -Dmaven.deploy.skip=true
~~~

The command can run multiple phases such as compile/test/package/install, **but the deploy goal skips uploading**; therefore, **it does not prove the remote repository received the artifact**.

In this lesson, `mvn clean verify` is even clearer when you do not want to publish. Never enable skip in a release CI job and treat `BUILD SUCCESS` as a successful deploy.

If a parent/profile sets skip, inspect the effective POM and logs—a green build might mean the deploy goal was skipped.

## 26. Not all artifacts are published as a single JAR

Maven distinguishes **main artifacts** and **attached artifacts**. A project may produce:

~~~text
product-2.0.0.jar
product-2.0.0.pom
product-2.0.0-sources.jar
product-2.0.0-javadoc.jar
product-2.0.0-all.jar
product-2.0.0-dist.zip
~~~

Depending on plugin settings, not every file in `target/` is **attached to the project**. For the Deploy Plugin to send all of them properly:

- Maven Source Plugin can attach the sources JAR.
- Maven Javadoc Plugin can attach the Javadoc JAR.
- Maven Shade Plugin can attach a shaded JAR under a classifier such as `all`.
- Maven Assembly Plugin can attach a distribution artifact under a classifier such as `dist`.
- Those outputs must be created before the `deploy` phase, and classifier/type verified in the repository.

**Distinguish** `product-2.0.0.jar` (main artifact) from `product-2.0.0-all.jar` (attached shaded variant) and the ZIP (distribution). If CI simply scans/uploads `target/*.jar` via shell, it may mix in JARs not managed by Maven metadata or omit POM/attached artifacts.

A proper release publishes the **exact GAV, classifier, and type** that consumers need, not just any JAR file.

## 27. What data should not go into a repository?

Uploading an artifact is a **long-term sharing** action, even when the repository is “internal”:

- Never embed `.env`, API keys, private keys, database passwords, personal data, or credentials in a JAR/ZIP.
- Do not publish test fixtures containing sensitive data or CI logs/dumps.
- Inspect `src/main/resources`, resource filtering, and assembly descriptors before release.
- Run secret scanning, license/SBOM, and vulnerability checks per policy before deploy.
- Avoid publishing artifacts whose manifests contain temporary tokens/URLs unnecessarily.
- Use reproducible build settings when required by the organization; verify checksums/provenance after deploy.
- For artifacts used by multiple teams, maintain changelogs, release notes, and compatibility constraints.

**Do not use a repository like an arbitrary backup directory.** Repository managers handle metadata, access control, retention, and version policies; copying files directly into the storage backend bypassing the repository manager's API can corrupt metadata.

## 28. When is staging/promotion better than direct deploy?

For critical projects, `mvn deploy` directly to an immutable release repository may be premature. A professional workflow is typically:

~~~text
1. Build from a protected tag/commit
2. Verify/test on locked source
3. Scan, sign, attach sources/Javadoc/SBOM if needed
4. Upload to a staging repository or release candidate area
5. Reconcile all artifacts and POM metadata
6. Approve/close the stage per repository manager
7. Promote/release so consumers see the official version
8. Verify download, checksum, and audit trail
~~~

**Staging/promoting is a capability of the repository manager or release tooling**, not automatically provided by `<distributionManagement>` or `deployAtEnd=true` alone. Choose the API/workflow appropriate to the vendor and control rollbacks.

If staging is unavailable, you can use a hosted release repository restricted to publishing via protected CI jobs, yet **pre-deploy checks** remain essential because many release repositories disallow overwriting afterward.

## 29. Testing configuration before having real deploy permissions

Many errors can be caught **without credentials and without writing remotely**.

### Checking the POM model

~~~bash
mvn -B -ntp validate
mvn -B -ntp help:effective-pom -Doutput=effective-pom.xml
~~~

Read `project.version`, `distributionManagement.repository`, and `snapshotRepository`. If using a parent/profile, inspect the effective configuration rather than only a single root POM file.

### Checking the build and artifact

~~~bash
mvn -B -ntp clean verify
jar tf target/release-target-demo-1.0.0-SNAPSHOT.jar
~~~

`jar tf` only inspects archive entries; it does not replace a runtime smoke test. For the demo:

~~~bash
java -cp target/classes vn.example.deploy.ReleaseApp
~~~

Stdout:

~~~text
RELEASE DEMO: READY
~~~

### Testing upload without touching the network

Use the **local override** described in section 10, then inspect the `target/lab-repository` tree. That verifies the Deploy Plugin can build a Maven repository layout and metadata via file transport in the demo environment.

**A local test does not prove a real server will accept the artifact.** Authentication, TLS, permissions, content policy, quota, staging, and proxy routing still need testing in an authorized release environment.

## 30. Checking version and destination to avoid accidental releases

Checklist before running remote `mvn deploy`:

1. **`mvn --version`** shows the right Maven/JDK.
2. `git status --short` shows no unapproved changes.
3. GAV and project version match the tag/release plan.
4. Version is intentionally release or snapshot.
5. `distributionManagement.repository` and `snapshotRepository` have accurate IDs/URLs.
6. The target is a **hosted write repository**, not a read-only group/proxy.
7. `settings.xml` server IDs match and the token has least privilege.
8. No secrets in POM, CLI URL, or source.
9. Any `altDeploymentRepository`, `altReleaseDeploymentRepository`, `altSnapshotDeploymentRepository` flags (if used) point to approved targets.
10. CI does not issue secrets to untrusted PRs.
11. `mvn clean verify` passed on the same source/commit.
12. Main artifact and required attachments to publish have been produced.
13. Applicable license/SBOM/secret/security checks passed.
14. Release repository policy allows this GAV (no collision with an immutable release).
15. Multi-module publication has evaluated partial failure; if using `deployAtEnd`, understand it is **not atomic**.
16. Audit trail, file hash comparison capability, and rollback/quarantine procedures are in place.
17. On upload timeout, know how to inspect remote state before retrying.
18. Only run remote deploy after official authorization/approval.

## 31. Self-practice exercises

**Exercise 1 — Distinguishing lifecycle phases.** Run `mvn clean verify` and `mvn install` on the demo. Explain which files are in `target`, which are in the local repo, and why no remote publication occurred.

**Exercise 2 — Snapshot target.** Read the root POM and point out the `company-snapshots` ID/URL. While the version remains `1.0.0-SNAPSHOT`, which entry will Maven choose when no override is present?

**Exercise 3 — Local deploy.** Execute `-DaltDeploymentRepository=local-lab::file:./target/lab-repository` on the demo project. List files in the local repository and locate the GAV path.

**Exercise 4 — Release path.** In a copy of the demo, change the project version from `1.0.0-SNAPSHOT` to `1.0.0`, and deploy again to the local file repository. Compare paths and filenames; why do releases normally not use snapshot-style timestamps?

**Exercise 5 — ID and credentials.** On paper, write a `settings.xml` with `<server><id>company-snapshots</id>...` receiving credentials from the environment. Explain why `name` does not match auth and why passwords should not be committed.

**Exercise 6 — Read vs. write.** Compare a URL under `<repositories>` with `<distributionManagement>`. Why doesn't a download mirror automatically determine the deploy destination?

**Exercise 7 — Site vs. artifact.** Design an addition of `<distributionManagement><site>` without running `site-deploy`. Explain why it does not fix a JAR's `mvn deploy` error.

**Exercise 8 — CI protection.** Outline a pipeline: PRs only run `verify`; release tags require approval before receiving a deploy token. State the risk if a PR is allowed to modify the `distributionManagement` URL while running with that token.

**Exercise 9 — Multi-module.** Design a parent and two JAR modules inheriting `distributionManagement`. If `deployAtEnd` is enabled, describe a scenario where uploading the first module succeeds while uploading a later module fails; how do staging/promotion mitigate this risk?

**Exercise 10 — Troubleshooting.** Use the error table in section 23 to classify `401`, `403`, `405`, `409`, TLS error, missing URL, and stale snapshot. Propose safe diagnostic steps for each error, avoiding blind overwrite retries.

### Summary

**`distributionManagement` is Maven's configuration specifying where artifacts produced by a project are distributed.** `<repository>` normally receives releases and `<snapshotRepository>` receives snapshots; if `snapshotRepository` is absent, Maven may fall back to `repository`. `id` serves identification and credential lookup in `settings.xml`, `url` specifies where to upload, and `name` is a label. This is **not** `<repositories>` or settings mirrors used for **downloading dependencies**.

`mvn install` only saves artifacts to the local repository; `mvn deploy` progresses through the default lifecycle to a step that can **write to the configured repository**. Maven Deploy Plugin 3.x supports alternative targets of the form **`id::url`** to test a local file repository or target an authorized environment. For real releases, verify GAV, repo type, credentials, checksums, attachments, policies, and CI protections; `deployAtEnd` does not turn multi-module deploy into an atomic transaction.

### Official documentation

- [Apache Maven — POM Reference: Distribution Management](https://maven.apache.org/pom.html#distribution-management)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — Deploy Plugin](https://maven.apache.org/plugins/maven-deploy-plugin/)
- [Apache Maven — Deploy Plugin 3.1.4 deploy:deploy Parameters](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-mojo.html)
- [Apache Maven — Deploy Plugin project deployment](https://maven.apache.org/plugins/maven-deploy-plugin/examples/deploy-network-issues.html)
- [Apache Maven — Deploy over HTTP, FTP and SSH](https://maven.apache.org/guides/mini/guide-deployment-transports.html)
- [Apache Maven — Maven Deploy Plugin deploy:deploy-file](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-file-mojo.html)
- [Apache Maven — Repository Metadata](https://maven.apache.org/repositories/metadata.html)
- [Apache Maven — Maven Repositories and Mirrors](https://maven.apache.org/guides/mini/guide-mirror-settings.html)
