# Creating a Complete Maven Release, Snapshot, Proxy, and Group Set

In this hands-on lab, you will build a complete Maven repository set on Sonatype Nexus Repository: two hosted repositories separating releases and snapshots, a proxy repository fetching dependencies from Maven Central, and a group repository providing a single unified URL for build machines. You will then configure Apache Maven to resolve dependencies through the group, deploy snapshot and release builds to the appropriate hosted repositories, and verify that artifacts can be downloaded back through the group.

The repository set uses dedicated names with a `lab` suffix for easy identification and to avoid accidentally writing to shared repositories. Replace `https://nexus.example.com` with the Nexus URL of your lab environment. If the instance already has equivalent repositories, check names and settings carefully before creating new repositories.

## 1. Expected Outcomes

After completing this lab, you will be able to demonstrate the following:

- Maven versions ending in `-SNAPSHOT` are deployed to `maven-lab-snapshots`.
- Maven release versions such as `1.0.0` are deployed to `maven-lab-releases`.
- Public dependencies are fetched from Maven Central via `maven-lab-central` and cached in Nexus.
- `maven-lab-public` aggregates both hosted repositories and the proxy repository so Maven consumers only need a single URL to resolve dependencies.
- The group repository serves both internal and external artifacts; member ordering determines where Nexus searches first.
- Read permissions, deploy permissions, and redeploy policies can be verified independently.

Target architecture:

```mermaid
flowchart TD
    DEV[Developer / CI Maven] -->|resolve dependency| GROUP[maven-lab-public]
    GROUP --> RELEASE[maven-lab-releases<br/>Hosted / Release]
    GROUP --> SNAPSHOT[maven-lab-snapshots<br/>Hosted / Snapshot]
    GROUP --> PROXY[maven-lab-central<br/>Proxy / Release]
    PROXY --> CENTRAL[Maven Central]
    DEV -->|deploy version 1.0-SNAPSHOT| SNAPSHOT
    DEV -->|deploy version 1.0.0| RELEASE
```

## 2. Environment Setup

You need:

1. A Nexus Repository instance accessible over HTTPS and a repository administrator account to create configurations.
2. Apache Maven 3.8 or higher and a JDK compatible with the Maven/project version in use. The examples below use Java 17.
3. An account with read access to the group repository and an account with deploy access to the hosted repositories. In shared environments, separate snapshot and release permissions for better control.
4. Network connectivity from Nexus to `https://repo1.maven.org/maven2/` so the proxy can fetch dependencies.

Verify Maven and Java:

```bash
mvn -version
java -version
```

Note down the Nexus URL, for example:

```text
https://nexus.example.com
```

The repository URLs will have the following format:

| Repository | URL |
|---|---|
| `maven-lab-releases` | `https://nexus.example.com/repository/maven-lab-releases/` |
| `maven-lab-snapshots` | `https://nexus.example.com/repository/maven-lab-snapshots/` |
| `maven-lab-central` | `https://nexus.example.com/repository/maven-lab-central/` |
| `maven-lab-public` | `https://nexus.example.com/repository/maven-lab-public/` |

The examples use HTTPS. If your environment uses an internal CA certificate, install the CA into the trust store of the machine running Maven and configure Nexus trust for outbound connections to upstream when needed. Do not disable TLS verification to bypass certificate errors.

## 3. Create the Hosted Repository for Releases

In the Nexus UI, open **Settings → Repositories → Create Repository**. Choose the **maven2 (hosted)** recipe and configure:

| Field | Value |
|---|---|
| Name | `maven-lab-releases` |
| Version Policy | `Release` |
| Layout Policy | `Strict` |
| Blob Store | Default blob store or a blob store allocated for the lab |
| Deployment Policy | `Disable redeploy` |
| Online | Enabled |

`Release` only accepts versions without the `-SNAPSHOT` suffix. `Strict` requires Maven to follow the standard Maven repository layout. `Disable redeploy` is the appropriate choice for published releases: the same GAV coordinates cannot be re-uploaded to alter content once published.

Click **Create repository** and verify that the repository appears in the list with an Online status.

## 4. Create the Hosted Repository for Snapshots

Create a second repository using the **maven2 (hosted)** recipe:

| Field | Value |
|---|---|
| Name | `maven-lab-snapshots` |
| Version Policy | `Snapshot` |
| Layout Policy | `Strict` |
| Blob Store | Same default blob store or lab-dedicated blob store |
| Deployment Policy | `Allow redeploy` for updatable snapshot workflows |
| Online | Enabled |

Snapshots are in-development versions and are typically published repeatedly. The version in `pom.xml` must end with `-SNAPSHOT`, such as `1.0-SNAPSHOT`. Maven and Nexus manage metadata to map this version to snapshot files with timestamps and build numbers. `Allow redeploy` in the lab permits updating a snapshot if a client resubmits the same asset; enable this policy only for snapshot repositories governed by an appropriate workflow.

Click **Create repository**. Do not configure this hosted repository as `Release` or `Mixed`: the goal of this exercise is to cleanly separate development and release streams.

## 5. Create the Proxy Repository for Maven Central

Create a repository using the **maven2 (proxy)** recipe:

| Field | Value |
|---|---|
| Name | `maven-lab-central` |
| Remote Storage | `https://repo1.maven.org/maven2/` |
| Version Policy | `Release` |
| Layout Policy | `Strict` |
| Blob Store | Default blob store or a blob store allocated for the lab |
| Online | Enabled |

Maven Central distributes release components, so this proxy uses `Release`. If proxying an upstream containing both releases and snapshots, select `Mixed` to match the actual upstream content. Do not point a proxy at another group repository if you can proxy the required upstream members directly; proxying a group can reduce caching efficiency and add processing overhead.

Keep the default cache settings for this initial lab. After creation, open the proxy URL in a browser or use Maven in a later step to confirm Nexus can reach upstream. The first request normally causes Nexus to download the component into the cache; subsequent requests can be served from cache.

## 6. Create the Group Repository to Aggregate All Three Sources

Create a repository using the **maven2 (group)** recipe:

| Field | Value |
|---|---|
| Name | `maven-lab-public` |
| Blob Store | Default blob store or a blob store allocated for the lab |
| Member Repositories | `maven-lab-releases`, `maven-lab-snapshots`, `maven-lab-central` |
| Online | Enabled |

Order the members as follows:

1. `maven-lab-releases`
2. `maven-lab-snapshots`
3. `maven-lab-central`

Nexus searches members in list order and returns the first match. Placing hosted repositories before the proxy ensures internal artifacts are found first and avoids checking upstream when the artifact already exists in a hosted repository. When multiple repositories contain the same GAV, member order also determines which content is returned.

Click **Create repository**. The group URL for clients to resolve dependencies is:

```text
https://nexus.example.com/repository/maven-lab-public/
```

The group is the aggregated access point for consumers in this lab. Deployment still targets the hosted release or snapshot URL directly to keep the write destination and corresponding permissions explicit.

## 7. Configure Permissions for the Maven Client

Do not use an admin account in Maven or CI/CD. Create or ask an administrator to grant the following minimum permissions:

| Account/group | Repository | Required permissions |
|---|---|---|
| Maven consumer | `maven-lab-public` | `read`; add `browse` if inspecting content via the UI is needed |
| Snapshot publisher | `maven-lab-snapshots` | `add`, `edit` |
| Release publisher | `maven-lab-releases` | `add`, `edit` |
| Repository administrator | Repository configuration | Appropriate repository administration permissions |

If sharing a single service account for the lab, that account needs read access on the group and deploy access on both hosted repositories. In production, separating snapshot and release service accounts reduces privilege scope and improves traceability. Permissions on a group apply to requests routed through the group; they do not automatically grant permission to call individual member repositories directly.

## 8. Configure Maven `settings.xml`

Maven uses `settings.xml` to declare mirrors, profiles, and credentials. Create or update `~/.m2/settings.xml` on the lab machine. Keep your other existing configurations intact.

Example configuration:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
  <servers>
    <!-- Credentials to read the group; can be omitted if the group allows anonymous read. -->
    <server>
      <id>nexus-mirror</id>
      <username>LAB_READ_USERNAME</username>
      <password>LAB_READ_PASSWORD</password>
    </server>

    <!-- IDs must match distributionManagement in pom.xml. -->
    <server>
      <id>nexus-releases</id>
      <username>LAB_RELEASE_USERNAME</username>
      <password>LAB_RELEASE_PASSWORD</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>LAB_SNAPSHOT_USERNAME</username>
      <password>LAB_SNAPSHOT_PASSWORD</password>
    </server>
  </servers>

  <mirrors>
    <mirror>
      <id>nexus-mirror</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.com/repository/maven-lab-public/</url>
    </mirror>
  </mirrors>

  <profiles>
    <profile>
      <id>nexus-lab</id>
      <repositories>
        <repository>
          <id>central</id>
          <url>https://repo1.maven.org/maven2/</url>
          <releases><enabled>true</enabled></releases>
          <snapshots><enabled>true</enabled></snapshots>
        </repository>
      </repositories>
      <pluginRepositories>
        <pluginRepository>
          <id>central</id>
          <url>https://repo1.maven.org/maven2/</url>
          <releases><enabled>true</enabled></releases>
          <snapshots><enabled>true</enabled></snapshots>
        </pluginRepository>
      </pluginRepositories>
    </profile>
  </profiles>

  <activeProfiles>
    <activeProfile>nexus-lab</activeProfile>
  </activeProfiles>
</settings>
```

Replace the hostname and `LAB_*` values with your environment's details. Do not commit `settings.xml` containing passwords/tokens to Git. In real environments, use Maven password encryption or CI secret management to protect credentials. The `nexus-mirror` ID must match the mirror ID if the group requires authentication; `nexus-releases` and `nexus-snapshots` must match the deploy IDs in the POM.

Setting `mirrorOf` to `*` routes Maven repository requests, including dependency and plugin repositories, through the Nexus group. The profile enables snapshot resolution for the mirrored Maven repository; if this snapshot configuration is omitted, Maven may fail to resolve snapshots even though `maven-lab-snapshots` is in the group.

## 9. Create a Sample Maven Project

Create the project directory and `pom.xml`:

```text
nexus-maven-lab/
  pom.xml
  src/
    main/
      java/
        vn/acme/lab/Message.java
```

Contents of `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>vn.acme.lab</groupId>
  <artifactId>nexus-maven-lab</artifactId>
  <version>1.0-SNAPSHOT</version>
  <packaging>jar</packaging>

  <name>Nexus Maven Repository Lab</name>

  <properties>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <maven.compiler.release>17</maven.compiler.release>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.apache.commons</groupId>
      <artifactId>commons-lang3</artifactId>
      <version>3.17.0</version>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
    </plugins>
  </build>

  <distributionManagement>
    <repository>
      <id>nexus-releases</id>
      <name>Nexus Lab Releases</name>
      <url>https://nexus.example.com/repository/maven-lab-releases/</url>
    </repository>
    <snapshotRepository>
      <id>nexus-snapshots</id>
      <name>Nexus Lab Snapshots</name>
      <url>https://nexus.example.com/repository/maven-lab-snapshots/</url>
    </snapshotRepository>
  </distributionManagement>
</project>
```

Create `src/main/java/vn/acme/lab/Message.java`:

```java
package vn.acme.lab;

import org.apache.commons.lang3.StringUtils;

public final class Message {
    private Message() {}

    public static String greet(String name) {
        return "Xin chao " + StringUtils.defaultIfBlank(name, "ban");
    }
}
```

The POM declares two deploy targets. Maven automatically selects `snapshotRepository` when the version ends with `-SNAPSHOT`; release versions use `repository`. The `<id>` values in `distributionManagement` must match the IDs in the `servers` section of `settings.xml` exactly.

## 10. Test Proxy and Group Before Deploying

From the project directory, instruct Maven to download a dependency from Maven Central through Nexus:

```bash
mvn -s ~/.m2/settings.xml -U dependency:get \
  -Dartifact=org.apache.commons:commons-lang3:3.17.0 \
  -Dtransitive=false
```

In PowerShell, you can write the same command on a single line:

```powershell
mvn -s "$HOME/.m2/settings.xml" -U dependency:get -Dartifact=org.apache.commons:commons-lang3:3.17.0 -Dtransitive=false
```

Verify in Nexus:

1. `maven-lab-central` has cached the component `org.apache.commons:commons-lang3:3.17.0`.
2. `maven-lab-public` serves that component via the group URL.
3. The Maven build does not call Maven Central directly outside Nexus while the `*` mirror is active.

If the first download fails, check that the proxy repository is Online, the Remote Storage URL is correct, outbound DNS/TLS works, and inspect the Nexus logs. Do not switch the proxy version policy to `Mixed` unless the upstream actually contains snapshots.

## 11. Deploy a Snapshot for the First Time

In the project, run:

```bash
mvn -s ~/.m2/settings.xml clean verify
mvn -s ~/.m2/settings.xml deploy
```

Because the POM uses `1.0-SNAPSHOT`, Maven will deploy to:

```text
https://nexus.example.com/repository/maven-lab-snapshots/
```

Open **Browse → maven-lab-snapshots** and find the component by its GAV:

```text
vn.acme.lab:nexus-maven-lab:1.0-SNAPSHOT
```

You will see the POM, JAR, and snapshot metadata. Physical files typically carry a timestamped version, such as `1.0-20261130.041500-1`, while consumers still request the logical version `1.0-SNAPSHOT`. Nexus and Maven use metadata to map the logical version to the specific snapshot build.

### Publish a second snapshot

Modify one line in `Message.java`, then run again:

```bash
mvn -s ~/.m2/settings.xml clean deploy
```

Verify that `maven-metadata.xml` in the snapshot repository is updated and a new timestamp/build number is created. This is the expected behavior for snapshots: the logical version remains `1.0-SNAPSHOT`, while each publish creates a specific build artifact.

## 12. Deploy a Release

Change the version in `pom.xml`:

```xml
<version>1.0.0</version>
```

Run:

```bash
mvn -s ~/.m2/settings.xml clean verify
mvn -s ~/.m2/settings.xml deploy
```

Because the version does not end with `-SNAPSHOT`, Maven will deploy to:

```text
https://nexus.example.com/repository/maven-lab-releases/
```

In Browse, confirm that the component `vn.acme.lab:nexus-maven-lab:1.0.0` is in `maven-lab-releases`. Verify that the repository does not accept snapshot versions. With `Disable redeploy`, the same release version cannot be re-uploaded to alter its content. If you want to publish a bug fix, increment to a new version, such as `1.0.1`, rather than overwriting `1.0.0`.

You can test the policy in the lab environment by changing content and deploying the same `1.0.0` again; Nexus must reject the redeploy operation. Run this test only on an isolated lab repository.

## 13. Resolve Release, Snapshot, and External Dependencies via the Group

Create a separate consumer project or use the Maven Dependency Plugin to download each coordinate through the mirror configuration:

```bash
mvn -s ~/.m2/settings.xml -U dependency:get \
  -Dartifact=vn.acme.lab:nexus-maven-lab:1.0.0 \
  -Dtransitive=false

mvn -s ~/.m2/settings.xml -U dependency:get \
  -Dartifact=vn.acme.lab:nexus-maven-lab:1.0-SNAPSHOT \
  -Dtransitive=false
```

Both requests are sent through `maven-lab-public`. Inspect the Maven logs and the local repository directory (`~/.m2/repository`) to confirm both the release and snapshot were downloaded successfully. Snapshot resolution must be enabled in the Maven profile in `settings.xml`.

Recheck all three cases:

| Coordinate to resolve | Expected source in group | Expected result |
|---|---|---|
| `vn.acme.lab:nexus-maven-lab:1.0.0` | `maven-lab-releases` | Downloads internal release |
| `vn.acme.lab:nexus-maven-lab:1.0-SNAPSHOT` | `maven-lab-snapshots` | Downloads latest timestamped snapshot |
| `org.apache.commons:commons-lang3:3.17.0` | `maven-lab-central` | Downloads proxied/cached public dependency |

The group URL allows clients to configure a single repository to read both internal content and public dependencies. When a new member repository is added to the group, clients using the group URL can access that content without changing their URL configuration.

## 14. Test Permissions and Deploy Boundaries

Run the following tests using accounts assigned the appropriate roles:

1. A consumer with only read access to the group can resolve releases, snapshots, and public dependencies.
2. The snapshot publisher can deploy to `maven-lab-snapshots`.
3. The release publisher can deploy to `maven-lab-releases`.
4. The snapshot publisher cannot deploy releases unless granted the release role.
5. A read-only consumer cannot deploy artifacts.
6. The same release GAV cannot be redeployed when the policy is `Disable redeploy`.

If you use a single account for the entire lab, explicitly note that this is only a test setup. When deploying for teams or CI/CD, separate roles by repository and version type to prevent snapshot pipelines from having permission to alter published releases.

## 15. Common Error Matrix

| Symptom | Possible cause | What to check |
|---|---|---|
| Maven cannot resolve dependencies | Mirror mismatch, group missing proxy member, proxy Offline, or wrong Remote Storage | Check `mirrorOf`, group URL, proxy status, and outbound logs |
| Maven downloads directly from Central | Missing mirror or profile/settings not active | Run Maven with the right `-s`; check mirror ID and `mirrorOf` |
| Snapshot rejected at release repository | POM version ends with `-SNAPSHOT` but target URL is release | Check `distributionManagement` and version policy |
| Release rejected at snapshot repository | Version lacks `-SNAPSHOT` suffix but target is snapshot | Check deploy URL and POM version |
| `401` or `403` on deploy | Invalid credentials, missing privilege, or `servers` ID does not match POM ID | Match `nexus-releases`/`nexus-snapshots`, user, and `add/edit` privileges |
| `400`/redeploy error when republishing release | `Disable redeploy` is blocking GAV overwrite | Increment release version; do not enable redeploy just to bypass the error |
| Snapshot does not pick up latest build | Snapshot metadata not updated, Maven using cache, or snapshot resolution disabled | Check `maven-metadata.xml`, enable snapshots in profile, and try `-U` |
| Proxy cannot download artifacts | Wrong upstream URL, Nexus lacks outbound network, or TLS trust failure | Check Remote Storage, DNS, outbound proxy, and certificates |
| Group returns component from unexpected member | Improper member order or same GAV exists in multiple members | Place hosted before proxy and audit duplicate coordinates |
| Deploy succeeds but consumer cannot download | Deployed to wrong hosted repository not in group or group is not Online | Check group member list and request via group URL |

When verbose logs are needed, you can use `mvn -X` in the lab environment. Before sharing logs, remove usernames, passwords, tokens, URLs containing sensitive information, and secret environment variables.

## 16. Lab Completion Checklist

- [ ] Created `maven-lab-releases` with Version Policy `Release` and Disable redeploy.
- [ ] Created `maven-lab-snapshots` with Version Policy `Snapshot`.
- [ ] Created `maven-lab-central` proxy to Maven Central with Version Policy `Release`.
- [ ] Created `maven-lab-public` group and added all three members ordered hosted before proxy.
- [ ] Granted group read permissions and appropriate deploy permissions for hosted repositories.
- [ ] Configured mirror, active profile, and credentials in `settings.xml`.
- [ ] Resolved dependency `commons-lang3` through the group and confirmed proxy caching.
- [ ] Deployed `1.0-SNAPSHOT` twice and observed snapshot timestamps/metadata.
- [ ] Deployed release `1.0.0` and confirmed the artifact resides in the release repository.
- [ ] Resolved release, snapshot, and public dependencies through the group URL.
- [ ] Confirmed release redeploy is blocked and admin credentials are not used in CI.
- [ ] Saved screenshots of repository configs, Maven output, and verified GAVs; did not save credentials.

## 17. Handover and Lab Data Cleanup

Record the four repository names, URLs, version policies, deployment policies, member order, accounts/roles used, and the results of the three resolution tests. If the environment will continue to be used, keep the repositories and artifacts as a sample set for subsequent labs.

If cleanup is needed, delete only components/repositories with the `lab` suffix after confirming no projects or pipelines depend on them. Do not delete default repositories such as `maven-central`, `maven-releases`, `maven-snapshots`, or `maven-public` when cleaning up the lab.

## References

- [Sonatype: Maven Repositories](https://help.sonatype.com/en/maven-repositories.html) — version policy, Maven hosted/proxy/group repositories, mirrors, `distributionManagement`, and Maven client configuration.
- [Sonatype: Repository Types](https://help.sonatype.com/en/repository-types.html) — differences between hosted, proxy, and group repositories and member repository ordering.
- [Sonatype: Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — deployment policy, remote storage, version policy, layout policy, and group configuration.
- [Sonatype: Repository Management](https://help.sonatype.com/en/repository-management.html) — creating and managing repositories.
- [Sonatype: Repository Manager Concepts](https://help.sonatype.com/en/repository-manager-concepts.html) — role of proxy repositories in dependency cache management.
