# Publishing a Library with Maven and Consuming It from an Independent Project

This hands-on lab belongs to the **Hands-On Labs** chapter of the `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS` module. The module guides the operation of Sonatype Nexus Repository to manage, distribute, and govern artifacts across the build and release pipeline, covering hosted, proxy, and group repositories, Maven, npm, and Docker formats, retention policies, access control, CI/CD integration, backups, and troubleshooting.

In this lab, you create a small Java library, publish its JAR and POM to a Maven hosted repository on Nexus, and then create an independent Maven project to download and use the library through a group repository. This exercise helps you understand the path an artifact takes from a build machine to a shared repository and how Maven selects repositories when publishing or resolving dependencies.

## Objectives and Flow Diagram

After completing this lab, you will be able to:

- Distinguish repositories used for deploying artifacts from repositories used for downloading dependencies.
- Configure Maven `distributionManagement` and authentication credentials in `settings.xml`.
- Build, deploy, and verify a library version on Nexus.
- Configure an independent project to download dependencies from a group repository and compile code using the library.
- Identify common errors such as mismatched repository IDs, wrong URLs, missing permissions, and release/snapshot policy mismatches.

```mermaid
flowchart LR
    A[Library project] -->|mvn deploy| B[Nexus hosted: maven-releases]
    B --> D[Nexus group: maven-public]
    C[Nexus proxy: maven-central] --> D
    D -->|dependency resolution| E[Independent consumer project]
```

Maven deploy must write to a hosted repository configured for release purposes. Projects consuming the library should read through a group repository, where Nexus merges internal hosted repositories with a proxy to Maven Central. Do not deploy to a group or proxy repository.

## Environment Setup

You will need:

- A Sonatype Nexus Repository instance accessible over HTTP or HTTPS.
- JDK 17 and Apache Maven 3.8 or higher. Verify with `java -version` and `mvn -version`.
- Nexus administrative privileges to create repositories during preparation, or ask an administrator to pre-create the repositories configured below.
- A dedicated publishing account with deploy permissions on the target hosted repository. The account used for reading dependencies only needs read permission on the group repository.

The URLs and repository names in this lab are examples. Replace `nexus.example.com` with your environment's actual hostname and context path. Do not place real passwords, tokens, or credentials into POM files, source code, or Git.

## Part A — Prepare Repositories on Nexus

In the Nexus Repository UI, open the repository administration area and create the following Maven repositories. Menu labels may vary slightly depending on the Nexus version.

| Repository | Recipe | Version policy | Purpose |
|---|---|---|---|
| `maven-releases` | Maven2 (hosted) | Release | Receives stable release versions |
| `maven-snapshots` | Maven2 (hosted) | Snapshot | Receives in-development versions |
| `maven-central` | Maven2 (proxy) | Release | Proxies Maven Central |
| `maven-public` | Maven2 (group) | — | Provides a single read URL for consumers |

For `maven-central`, set Remote storage URL to `https://repo.maven.apache.org/maven2/`. For `maven-public`, add `maven-releases`, `maven-snapshots`, and `maven-central` to the member list. If your organization does not allow consumers to read snapshots, omit `maven-snapshots` from the public group.

For `maven-releases`, choose a deployment policy that prevents overwriting published versions, usually labeled **Disable redeploy**. This guarantees that a release coordinate always represents the same content. For `maven-snapshots`, choose a policy suitable for your team's development workflow; snapshots are deployed by Maven as timestamped versions with corresponding metadata.

Record the repository URLs, for example:

```text
Publish releases:
https://nexus.example.com/repository/maven-releases/

Publish snapshots:
https://nexus.example.com/repository/maven-snapshots/

Consume dependencies:
https://nexus.example.com/repository/maven-public/
```

### Permissions

Create or select a service account dedicated to Maven deployment. Grant the necessary read and deploy permissions on `maven-releases` and `maven-snapshots` according to usage scope. For the consumer account, grant read permission on the group repository only. Avoid using the `admin` account on developer workstations or in CI/CD pipelines.

If repositories require authentication when downloading artifacts, the consumer account also needs separate login credentials. Deploy and read permissions should be managed separately to limit blast radius if a credential is exposed.

## Part B — Create the Maven Library

Create a `shared-greetings` directory with the following structure:

```text
shared-greetings/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── com/
                └── acme/
                    └── platform/
                        └── Greeting.java
```

### 1. Write the library code

Create `src/main/java/com/acme/platform/Greeting.java`:

```java
package com.acme.platform;

public final class Greeting {
    private Greeting() {
    }

    public static String message(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        return "Xin chào, " + name + "!";
    }
}
```

### 2. Declare coordinates and deploy targets

Create `pom.xml` in the root directory:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.platform</groupId>
    <artifactId>shared-greetings</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <name>Shared Greetings</name>
    <description>Example library published to Nexus Repository</description>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <distributionManagement>
        <repository>
            <id>nexus-releases</id>
            <name>Nexus Releases</name>
            <url>https://nexus.example.com/repository/maven-releases/</url>
        </repository>
        <snapshotRepository>
            <id>nexus-snapshots</id>
            <name>Nexus Snapshots</name>
            <url>https://nexus.example.com/repository/maven-snapshots/</url>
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
                <artifactId>maven-deploy-plugin</artifactId>
                <version>3.1.4</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Replace the hostname in both URLs with your actual Nexus address. `groupId`, `artifactId`, and `version` form the library's Maven coordinates:

```text
com.acme.platform:shared-greetings:1.0.0
```

In `distributionManagement`, `repository` is the target for releases; `snapshotRepository` is the target for snapshots. Maven chooses the target based on the `-SNAPSHOT` suffix of the version. The `<id>` values serve as keys linking to credentials in Maven `settings.xml`.

## Part C — Configure Credentials for Maven Deploy

Maven reads user configuration from `settings.xml`, typically located at:

- Linux/macOS: `~/.m2/settings.xml`
- Windows: `%USERPROFILE%\.m2\settings.xml`

Create or merge the following content into that file. If the file already has a `settings` element, add the `<server>` entries into the existing `<servers>` section rather than creating a second root element.

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0
          https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <servers>
        <server>
            <id>nexus-releases</id>
            <username>${env.NEXUS_USER}</username>
            <password>${env.NEXUS_PASSWORD}</password>
        </server>
        <server>
            <id>nexus-snapshots</id>
            <username>${env.NEXUS_USER}</username>
            <password>${env.NEXUS_PASSWORD}</password>
        </server>
    </servers>
</settings>
```

Maven substitutes `${env.NEXUS_USER}` and `${env.NEXUS_PASSWORD}` with environment variables at runtime. In PowerShell, set the variables for the current terminal session:

```powershell
$env:NEXUS_USER = "maven-publisher"
$env:NEXUS_PASSWORD = "<credential-from-your-secret-store>"
```

In Bash:

```bash
export NEXUS_USER='maven-publisher'
export NEXUS_PASSWORD='<credential-from-your-secret-store>'
```

Replace the sample values with credentials issued through your environment's secret manager or security mechanism. Do not commit a `settings.xml` containing credentials to a source code repository. In CI/CD, store credentials as secrets and expose them as environment variables to the deploy job.

**Matching requirement:** `<server><id>` in `settings.xml` must match the `<id>` of the corresponding repository in `distributionManagement` exactly. If the IDs differ, Maven may send requests without using the intended credentials.

## Part D — Build and Publish the Library

Open a terminal in the `shared-greetings` directory.

### 1. Pre-deploy checks

```bash
mvn -version
mvn clean verify
```

The first command confirms Maven is using the expected JDK. `clean verify` compiles and validates the project through the phases prior to deploy. If the build fails, resolve compilation or environment errors before publishing.

### 2. Deploy to Nexus

```bash
mvn -B clean deploy
```

Maven runs lifecycle phases through `deploy`, produces the JAR and POM, and uploads them to the repository selected in `distributionManagement`. With version `1.0.0`, the target must be `maven-releases`.

Upon successful deployment, Maven output typically reports uploading the `.pom`, `.jar`, and checksum files. Keep the job log and published version for auditing and traceability.

### 3. Verify on Nexus

Open the Nexus UI, go to Browse, and select `maven-releases`. Locate the path matching the coordinates:

```text
com/acme/platform/shared-greetings/1.0.0/
```

Verify at minimum that the POM and JAR for `shared-greetings-1.0.0` are present. Cross-check the upload timestamp and version against the Maven log. If the repository displays checksums, you can use them to verify the integrity of downloaded files.

If the artifact does not appear, inspect the deploy log before retrying. Release repositories usually block overwriting the same version; when you need to publish new content, increment the version, such as `1.0.1`, then rebuild and deploy again.

## Part E — Create an Independent Project to Use the Library

Create a new directory `greeting-consumer` outside `shared-greetings`:

```text
greeting-consumer/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── com/
                └── acme/
                    └── demo/
                        └── App.java
```

### 1. Declare the group repository and dependency

Create `greeting-consumer/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.demo</groupId>
    <artifactId>greeting-consumer</artifactId>
    <version>1.0.0</version>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <repositories>
        <repository>
            <id>nexus-public</id>
            <url>https://nexus.example.com/repository/maven-public/</url>
            <releases><enabled>true</enabled></releases>
            <snapshots><enabled>false</enabled></snapshots>
        </repository>
    </repositories>

    <pluginRepositories>
        <pluginRepository>
            <id>nexus-public-plugins</id>
            <url>https://nexus.example.com/repository/maven-public/</url>
        </pluginRepository>
    </pluginRepositories>

    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>shared-greetings</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</project>
```

Replace the URL with your Nexus group URL. The consumer only declares the dependency coordinates; Maven reads the POM and JAR from the group repository. The group repository can locate internal artifacts in hosted members and download external artifacts through proxy members.

If Nexus requires authentication to read the group repository, add a server with ID `nexus-public` under `<servers>` in `settings.xml` and supply read credentials. The ID in settings must match the repository ID in the POM. If plugin repositories are protected separately, add a corresponding server with ID `nexus-public-plugins`. In internal environments, administrators may also configure a mirror in `settings.xml` to route repository requests to a centralized group URL; in that case, ensure the mirror and server IDs are consistent.

### 2. Write code using the library

Create `src/main/java/com/acme/demo/App.java`:

```java
package com.acme.demo;

import com.acme.platform.Greeting;

public class App {
    public static void main(String[] args) {
        System.out.println(Greeting.message("Nexus"));
    }
}
```

This is an independent Maven project: it does not reference the source path of `shared-greetings`, only the published dependency coordinates.

### 3. Download the dependency and compile the consumer

Inside `greeting-consumer`, use a dedicated local repository placed next to `pom.xml`. The `.m2-lab` directory sits outside `target`, so it is not deleted when Maven runs the `clean` phase.

```bash
mvn -U "-Dmaven.repo.local=$PWD/.m2-lab" clean package
```

In PowerShell, use the equivalent command:

```powershell
$labRepo = Join-Path (Get-Location) ".m2-lab"
mvn -U "-Dmaven.repo.local=$labRepo" clean package
```

A dedicated local repository lets you observe the artifact download without being masked by previously cached results. `-U` forces Maven to check for updated metadata and snapshots. The first build may also download plugins and plugin dependencies through the group repository.

To run the application using the Exec Maven Plugin, execute:

```bash
mvn "-Dmaven.repo.local=$PWD/.m2-lab" org.codehaus.mojo:exec-maven-plugin:3.5.0:java -Dexec.mainClass=com.acme.demo.App
```

In PowerShell, reuse the `$labRepo` variable created during the build step:

```powershell
mvn "-Dmaven.repo.local=$labRepo" org.codehaus.mojo:exec-maven-plugin:3.5.0:java -Dexec.mainClass=com.acme.demo.App
```

Expected output:

```text
Xin chào, Nexus!
```

If the run command needs to download the plugin and is rejected, check `pluginRepositories`, group read permissions, and the server ID in `settings.xml`. You can inspect the dependency tree using:

```bash
mvn dependency:tree -Dincludes=com.acme.platform:shared-greetings
```

The output should list `com.acme.platform:shared-greetings:jar:1.0.0` in the dependency tree. In the Nexus UI, you can check requests or Browse `maven-public` to confirm the consumer is using the group repository.

## Part F — Experiment with Snapshots

Snapshots are used for in-development versions and can be updated repeatedly. To test the snapshot workflow:

1. Change the version in the library POM to `1.1.0-SNAPSHOT`.
2. Run `mvn -B clean deploy` from the library directory.
3. Verify the artifact appears in `maven-snapshots` with the corresponding snapshot metadata.
4. In the consumer POM, change the dependency version to `1.1.0-SNAPSHOT` and enable snapshots for the `nexus-public` repository.
5. Rerun the consumer build with `-U` so Maven checks the new snapshot metadata.

Maven typically deploys snapshots with timestamped filenames and build numbers; metadata helps Maven identify the latest snapshot. Do not use snapshots as stable release versions for production environments. When the content is ready for release, switch to a release version without the `-SNAPSHOT` suffix.

## Lab Verification Checklist

| Item | Result to confirm |
|---|---|
| Repository setup | Hosted release, hosted snapshot, Central proxy, and group repository exist |
| Deploy credentials | Maven uses server IDs matching `distributionManagement` |
| Library build | `mvn clean verify` succeeds |
| Publish release | `mvn deploy` uploads JAR and POM to `maven-releases` |
| Nexus check | Coordinates `com.acme.platform:shared-greetings:1.0.0` found in hosted repository |
| Independent consumer | POM declares group URL and dependency with exact coordinates |
| Resolve and compile | `mvn -U ... clean package` succeeds from a fresh lab local repository |
| Library usage | Application prints `Xin chào, Nexus!` |

## Common Troubleshooting

| Symptom | Causes to check | Resolution |
|---|---|---|
| `401 Unauthorized` when deploying or downloading dependencies | Missing credentials, wrong username/password, or Maven not using the right server ID | Verify `<server><id>` matches repository ID; confirm environment variables are set in the right terminal/job |
| `403 Forbidden` | Account authenticated but lacks repository permissions | Ask an administrator to grant proper deploy or read permissions on the corresponding repository |
| `404 Not Found` on deploy | Wrong URL, wrong context path, or accidentally using a group/proxy URL | Use the URL of the proper Maven2 hosted repository in `distributionManagement` |
| `400 Bad Request` or version policy error | Pushing a release to a snapshot repository or vice versa | Match the `-SNAPSHOT` suffix against version policy and the correct `repository`/`snapshotRepository` block |
| Cannot overwrite a release | Deployment policy blocks redeploying the same version | Increment the version and publish a new release; do not enable overwrite just to fix a published release |
| Deploy succeeds but consumer cannot find artifact | Hosted repository not a member of the group, consumer using wrong URL, or wrong version | Check `maven-public` members, dependency coordinates, and Browse path |
| Consumer still uses old artifact | Maven local cache contains old artifact or metadata | Use a separate local repository for the lab; for snapshots, pass `-U` to check new metadata |
| TLS or connection error | Untrusted certificate, DNS, proxy, or firewall | Check URL, JDK truststore, and connectivity to Nexus; do not disable TLS verification to bypass errors |

When diagnosing, preserve the Maven logs including repository URL, HTTP status, and artifact coordinates. Redact usernames, passwords, tokens, and authorization headers before sending logs to support personnel.

## Operational Principles for CI/CD Integration

- Only trusted release pipelines should receive deploy credentials; regular build jobs only need read permissions for dependencies.
- Store credentials in the CI/CD secret store and pass them into jobs as environment variables. Never store passwords in POMs or source code repositories.
- Use unique release versions and do not overwrite published artifacts. Tie versions to source code tags or releases for traceability.
- Use snapshots for development branches or test environments; manage snapshot cleanup policies according to an appropriate lifecycle.
- Have consumers access the group repository for a stable configuration endpoint, allowing administrators to modify underlying members without editing individual projects.
- Record deploy outcomes, artifact coordinates, build numbers, and source commits in pipeline logs.

## Extension Exercises

1. Create a `1.0.1` release with a different Greeting message and verify that the consumer can switch the dependency from `1.0.0` to `1.0.1`.
2. Create a `1.1.0-SNAPSHOT` snapshot, deploy twice after code changes, and observe the metadata and timestamped filenames in Nexus.
3. Temporarily mismatch a server ID in `settings.xml`, run deploy in a test environment, and recognize the authentication error. Restore the correct ID when done.
4. Remove `maven-releases` from the group members in the lab environment, observe that the consumer can no longer resolve the internal artifact, then re-add the member and verify the build succeeds again.

Upon completion, you have executed the full basic lifecycle of a Maven library: identifying it by coordinates, publishing it to a hosted repository, distributing it through a group repository, and consuming it from an independent project. This forms the foundation for integrating Nexus into your team's build and release pipelines.
