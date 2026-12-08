# The Meaning of SNAPSHOT in the Maven Repository Ecosystem

In Maven, the **SNAPSHOT** suffix marks an in-development version that may continue to change. For example, **2.4-SNAPSHOT** is the development version of library 2.4. A team can deploy the same version multiple times as source code continues to be updated. Maven and the repository use metadata to determine the specific snapshot build to download.

SNAPSHOT allows other modules and projects to consume an in-development version of a library without bumping the version number after every single edit. However, because the same dependency coordinates can point to different contents over time, SNAPSHOT directly impacts build stability and reproducibility. You need to understand how Maven resolves, caches, and updates snapshots to use them properly during development and release.

## 1. What Is a SNAPSHOT Version?

A standard Maven version might look like:

    2.4.0

The corresponding development version is typically represented as:

    2.4.0-SNAPSHOT

The SNAPSHOT suffix must be written in uppercase. It indicates that the version is an in-development build not yet treated as a fixed release. Developers can modify source code, redeploy, and update the content served under the same SNAPSHOT version.

For example, a team developing a shared library might maintain:

    com.example:catalog-api:2.4.0-SNAPSHOT

An application depending on these coordinates can receive a newer build after the library team deploys a new snapshot and Maven checks metadata for updates.

A release version:

    com.example:catalog-api:2.4.0

is used to represent a release build. By Maven convention, a release should be immutable once published. An organization's release repository should prevent overwriting published contents so that the same coordinates always have a stable meaning.

SNAPSHOT does not mean a Git branch, a specific commit, or a single build. It is a versioning convention within the Maven ecosystem.

## 2. Dependency Coordinates Retain the SNAPSHOT Name

Maven identifies an artifact using coordinates, typically consisting of:

- **groupId:** the group or organization owning the artifact.
- **artifactId:** the artifact name.
- **version:** the version.
- **packaging:** the package type, such as jar or pom.
- **classifier:** a suffix distinguishing a variant, if any.

Example dependency:

    <dependency>
        <groupId>com.example</groupId>
        <artifactId>catalog-api</artifactId>
        <version>2.4.0-SNAPSHOT</version>
    </dependency>

In the application's POM, the version is still declared as **2.4.0-SNAPSHOT**. When downloading from a remote repository that supports snapshots, Maven can use metadata to locate a specific timestamped snapshot build. The person declaring the dependency does not manually write timestamps into the POM.

A snapshot is a logical version that can be deployed multiple times. Logical coordinates allow dependent projects to continue referencing that development line, while metadata resolves the actual deployed build.

## 3. Why Do Maven Repositories Use Timestamped Snapshots?

If every deployment directly overwrote the exact same file named catalog-api-2.4.0-SNAPSHOT.jar, users and repositories would have difficulty distinguishing different deployments. Maven supports unique snapshots by attaching a timestamp and build number to the deployed artifact's filename.

For example, the logical coordinates:

    com.example:catalog-api:2.4.0-SNAPSHOT

can be stored in the version directory:

    com/example/catalog-api/2.4.0-SNAPSHOT/

Inside it, a specific deployment might have filenames such as:

    catalog-api-2.4.0-20261113.061500-3.jar
    catalog-api-2.4.0-20261113.061500-3.pom

The timestamp and build number distinguish a specific deployment. Exact names depend on the time and sequence number managed by the deploy process; the example above only illustrates the format.

In the application's POM, the dependency remains **2.4.0-SNAPSHOT**. Maven reads the snapshot version's metadata to determine which timestamped build corresponds to the requested extension and classifier.

Some older repositories or configurations may use non-unique snapshots, meaning the file is stored directly with the SNAPSHOT suffix in its name. Do not assume every repository stores snapshots using the same filename layout. With modern Maven and standard deploy configurations, timestamped snapshots are the common implementation.

## 4. The Role of maven-metadata.xml

Metadata allows Maven to map a logical snapshot version to a specific deployment. In the snapshot version directory, the repository can store a **maven-metadata.xml** file containing the timestamp, build number, and artifact variant information.

Simplified example of metadata structure:

    <metadata>
      <version>2.4.0-SNAPSHOT</version>
      <versioning>
        <snapshot>
          <timestamp>20261113.061500</timestamp>
          <buildNumber>3</buildNumber>
        </snapshot>
        <snapshotVersions>
          <snapshotVersion>
            <extension>jar</extension>
            <value>2.4.0-20261113.061500-3</value>
          </snapshotVersion>
          <snapshotVersion>
            <extension>pom</extension>
            <value>2.4.0-20261113.061500-3</value>
          </snapshotVersion>
        </snapshotVersions>
      </versioning>
    </metadata>

This is a simplified example illustrating the key fields; real metadata may additionally contain groupId, artifactId, lastUpdated timestamps, and classifiers.

When Maven needs to download **2.4.0-SNAPSHOT**, the resolver reads metadata from the selected repository, determines the specific snapshot version matching the file type and classifier, and downloads the corresponding artifact. When a new deployment occurs, metadata can be updated to point to the newer timestamped build.

Metadata is a critical part of the snapshot mechanism. If metadata in the local cache or on the repository manager is stale, Maven may continue using an earlier snapshot even though a new build has already been deployed.

## 5. Local Repository and Remote Repository

Maven typically works with at least two types of repositories:

### Local repository

The local repository resides on the developer's machine. Its default location is usually:

    ~/.m2/repository

On Windows, the path is typically inside the user's home directory, for example:

    C:\Users\your-user\.m2\repository

The local repository stores downloaded or locally installed artifacts, metadata, and resolution tracking information. Once Maven has downloaded a snapshot, it can reuse the build stored in the local repository until the update policy requires checking again.

The local repository path can be changed in settings.xml via the localRepository element. Therefore, not every project uses the exact default directory.

### Remote repository

A remote repository is a server-hosted repository, typically provided by Maven Central, an organization, or an internal repository manager. A project can download dependencies from one or more remote repositories.

For SNAPSHOTs, the remote repository must allow storing and serving snapshots. A release-only repository may reject snapshots or lack the necessary snapshot metadata.

An organization typically separates snapshot and release repositories to apply different policies:

| Repository Type | Contents | Typical Policy |
| --- | --- | --- |
| Snapshot repository | Development versions like 2.4.0-SNAPSHOT | Allows repeated deployments and metadata updates |
| Release repository | Release versions like 2.4.0 | Restricts or forbids overwriting published versions |

Maven can use a repository manager as a unified access point, managing proxies, caches, access permissions, and storage policies from there.

## 6. Configuring Repositories to Download Snapshots

In a POM, the **repositories** section declares which repositories Maven can use for dependency resolution. For example:

    <repositories>
        <repository>
            <id>company-artifacts</id>
            <url>https://repo.example.com/maven-public/</url>
            <releases>
                <enabled>true</enabled>
            </releases>
            <snapshots>
                <enabled>true</enabled>
                <updatePolicy>interval:30</updatePolicy>
            </snapshots>
        </repository>
    </repositories>

In this example:

- **id** is the repository identifier, used in configuration and logs.
- **url** is the repository address.
- **releases** enables or disables resolving releases from that repository.
- **snapshots** enables or disables resolving snapshots.
- **updatePolicy** specifies when Maven checks for updated metadata or artifacts.

If snapshots is set to **enabled=false**, Maven will not use that repository to resolve snapshots under this configuration. When a dependency exists only in a snapshot repository, the build may fail because the artifact cannot be found.

Repositories can be declared in the POM or in settings.xml. Settings are suited for environment-specific configurations, mirrors, and user access details. Avoid placing passwords or tokens directly in a committed POM.

## 7. Configuring Deployment Targets for Snapshots and Releases

The **distributionManagement** section in a POM specifies where Maven deploys the project's own artifacts when running the deploy lifecycle. It differs from **repositories**, which are used to locate dependencies.

For example:

    <distributionManagement>
        <repository>
            <id>company-releases</id>
            <url>https://repo.example.com/releases/</url>
        </repository>
        <snapshotRepository>
            <id>company-snapshots</id>
            <url>https://repo.example.com/snapshots/</url>
        </snapshotRepository>
    </distributionManagement>

When the project version ends with SNAPSHOT, the Maven deploy plugin typically selects **snapshotRepository**. For release versions, it uses **repository**. The repository manager and deploy plugin handle storing the artifact along with corresponding metadata.

Credentials are typically placed in settings.xml, with the server id matching the id in distributionManagement:

    <settings>
        <servers>
            <server>
                <id>company-snapshots</id>
                <username>build-user</username>
                <password>token-from-secure-source</password>
            </server>
        </servers>
    </settings>

This is a structural example; real credentials should be provided securely via machine configuration or CI secrets. Never commit passwords, tokens, or access keys to a source code repository.

Common deployment command:

    mvn deploy

This command executes the Maven lifecycle phases prior to deploy, packages the artifact, and deploys it to the configured repository. With a SNAPSHOT version, the snapshot repository is the appropriate target.

## 8. Snapshot Update Policies

Maven does not necessarily check remote repositories on every execution. Each repository can declare an **updatePolicy** for snapshots and releases.

Common updatePolicy values:

| Value | Meaning |
| --- | --- |
| **always** | Checks for updates every time Maven needs to resolve an artifact from that repository. |
| **daily** | Checks at most once per day; this is the common default value. |
| **interval:X** | Checks at intervals of X minutes. For example, interval:30. |
| **never** | Does not automatically check for updates under normal policy. |

For example:

    <snapshots>
        <enabled>true</enabled>
        <updatePolicy>always</updatePolicy>
    </snapshots>

If using **daily**, a newly deployed snapshot on the remote repository might not be downloaded immediately if the local repository already checked earlier that day. Maven may continue using the locally stored build until the next check interval.

If using **never**, users may continue using the cached build indefinitely unless local data is removed or an appropriate force-update mechanism is used. This configuration is unsuitable if the team expects builds to regularly pick up the latest snapshot.

Update policies can be configured separately for releases and snapshots. The policy should match the repository's role: snapshots generally require more frequent checks than releases.

## 9. Forcing Maven to Check for New Snapshots

When you need to check immediately whether the remote repository has a newer snapshot, run:

    mvn -U clean verify

The **-U** option instructs Maven to check for missing releases and updated snapshots on remote repositories. It is useful when a teammate has just deployed a new snapshot while another machine is still using a stale cached result.

Example workflow:

1. The library team deploys a new **2.4.0-SNAPSHOT** build.
2. The application depends on **2.4.0-SNAPSHOT**.
3. A developer runs Maven normally, but the local cache has not yet reached the next check interval.
4. The developer runs **mvn -U clean verify** to force checking for updated snapshots.

This option does not modify dependency versions in the POM and does not deploy a new artifact itself. It only tells Maven to check for updates during resolution.

If Maven runs in offline mode:

    mvn -o verify

Maven does not access remote repositories. In that mode, only artifacts already present in the local repository can be used. Offline mode is useful without network access, but cannot fetch newly deployed remote snapshots.

## 10. Why Does SNAPSHOT Reduce Build Reproducibility?

Suppose two builds of an application both use the dependency:

    com.example:catalog-api:2.4.0-SNAPSHOT

In the first build, Maven resolves timestamped snapshot A. Later, the library team deploys timestamped snapshot B. Another machine or subsequent build may resolve B, while the first machine continues using A due to caching or update policies.

Thus, the exact same commit of the application can be built with different dependency contents at two points in time. This can cause test results, application behavior, or final artifacts to differ.

Factors commonly involved:

- When Maven checks metadata.
- The updatePolicy configuration.
- Which snapshot the repository manager currently serves.
- Which version the machine's local repository has cached.
- Offline mode or active mirrors.
- Whether the repository allows overwriting snapshots or preserves timestamped snapshots.

Therefore, builds relying on SNAPSHOTs offer high flexibility for development but are not ideal for releases requiring reproducibility. For releases, use immutable release versions and record dependency, artifact, and build environment information.

## 11. Does SNAPSHOT Mean the Latest Version?

Do not confuse SNAPSHOT with a generic keyword meaning "get the latest version."

**2.4.0-SNAPSHOT** is a specific development version under Maven conventions. Maven locates the corresponding deployed build of that version via metadata. It does not mean fetching whatever version of the artifact is newest overall.

For example:

- **2.4.0-SNAPSHOT** requests the 2.4.0-SNAPSHOT development line.
- **2.3.1** requests the 2.3.1 release.
- **2.4.0** requests the 2.4.0 release.

Each version represents distinct coordinates. If a project needs to upgrade from 2.3.1 to 2.4.0-SNAPSHOT, the dependency version must be changed or managed via a corresponding property or BOM.

## 12. SNAPSHOTs in Transitive Dependencies

A project may not declare a snapshot directly yet still receive one via a transitive dependency.

For example:

    application
       |
       +----> reporting-client:1.5
                    |
                    +----> catalog-api:2.4.0-SNAPSHOT

In this case, the application depends on a release version of reporting-client, but reporting-client's POM references a catalog-api snapshot. The application's build outcome can still change whenever the transitive snapshot is updated.

You can inspect the dependency tree with:

    mvn dependency:tree

Or filter for a specific artifact:

    mvn dependency:tree -Dincludes=com.example:catalog-api

When investigating unexpected build changes, check both direct and transitive dependencies. Simply searching for the string SNAPSHOT in the root POM can miss a dependency originating from another library's POM.

## 13. Common Development and Release Workflow

A typical Maven workflow uses SNAPSHOTs during the development phase:

1. The library team develops on a version such as **2.4.0-SNAPSHOT**.
2. Whenever shareable changes are ready, CI or a developer deploys a snapshot to the snapshot repository.
3. Dependent projects use the SNAPSHOT version and update per the update policy or with **-U** when needed.
4. When ready to release, the team switches to a release version such as **2.4.0**.
5. The release artifact is deployed to the release repository under a non-overwrite policy.
6. After release, the project moves to the next development version, such as **2.4.1-SNAPSHOT**.

The Maven Release Plugin can assist with preparing releases, creating tags, and advancing development versions. Exact configuration depends on the SCM, plugins, and organizational conventions.

Separating snapshot and release repositories reduces the risk of accidentally modifying already published artifacts. It also enables applying distinct write permissions and cleanup policies to each repository type.

## 14. Best Practices When Using SNAPSHOTs

- Use SNAPSHOTs for cross-module integration development when changes must be shared frequently.
- Do not use uncontrolled SNAPSHOT dependencies in final released artifacts.
- Deploy snapshots to repositories designed to store development versions.
- Configure updatePolicy to balance freshness needs against repository load.
- Use **-U** when needing to force a check for new snapshots rather than deleting the entire local repository.
- Do not assume every teammate's machine is using the same snapshot simply because their POM lists the same version.
- Record the exact timestamped version or checksum/artifact when needing to reproduce a build.
- Avoid allowing release overwrites; use a new version for each release.
- Inspect transitive dependencies to uncover hidden snapshots.
- Keep credentials in settings.xml or a secret store rather than committing them into the POM.

When build reproducibility is required, replace SNAPSHOTs with immutable release versions, manage dependency versions centrally via BOMs or properties, and record resolved artifacts alongside build metadata. Pinning release versions still requires a non-overwrite repository policy to ensure release coordinates remain truly immutable.

## 15. Diagnosing Why Maven Does Not Download a New Snapshot

When a new snapshot has been deployed yet the application still uses an older build, check in order:

1. **Version in POM:** Does the dependency have the exact SNAPSHOT suffix and correct groupId/artifactId?
2. **Source repository:** Does the configured repository have snapshots enabled?
3. **Repository manager:** Did the new snapshot deploy successfully and did metadata update?
4. **Update policy:** Is the local repository using daily or never policy?
5. **Local cache:** Is Maven using stale metadata or a stale artifact in the local repository?
6. **Mirrors and settings:** Is settings.xml redirecting requests to a different repository?
7. **Offline mode:** Is the command using the -o flag or offline configuration?
8. **Transitive dependencies:** Is the snapshot coming from an intermediate library?

Some useful commands:

    mvn -U dependency:resolve
    mvn -U clean verify
    mvn dependency:tree
    mvn help:effective-pom

The first command forces checking and resolving dependencies; the second runs a build while checking for updates; dependency:tree displays the dependency tree; effective-pom shows the POM configuration after parent inheritance and profile application.

If stale local metadata is still suspected, inspect the specific artifact directory in the local repository, typically structured as groupId/artifactId/version. Delete only the specific SNAPSHOT version directory once you have identified the exact artifact needing re-download. There is no need to delete the entire ~/.m2/repository, as doing so forces Maven to re-download unrelated dependencies and discards useful caches.

## 16. Summary

SNAPSHOT is a Maven convention for an in-development version that can be deployed multiple times under the same logical version. Metadata and timestamped snapshots let Maven identify a specific deployment in a repository, while update policies and local caches govern when a developer's machine receives newer builds.

SNAPSHOTs are well suited for integration and testing during development. However, because the same SNAPSHOT coordinates can resolve to different contents over time, they reduce build reproducibility. For releases, use immutable release versions, separate snapshot and release repositories, and record the exact artifacts used.
