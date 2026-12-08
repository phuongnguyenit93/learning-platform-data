# Separating Dependency Read Permissions from Publish Permissions

In the Java build and release lifecycle, there are two distinct repository access activities:

- **Reading dependencies:** downloading JARs, POMs, module metadata, plugins, and artifacts a project needs to compile, test, or run builds.
- **Publishing artifacts:** uploading JARs/WARs, POMs, metadata, checksums, or signatures produced by the pipeline to a repository for other modules or users to consume.

Both activities often use the same artifact management system, yet carry different risks and purposes. A developer who needs read access to dependencies to build a project does not necessarily need write access to release repositories. A pull request test job may need to download internal libraries, yet should never have the capability to replace released artifacts.

The design principle is **task-based least privilege**: the identity used to resolve dependencies holds read-only permission on the required repositories; the identity used to publish holds write permission strictly to the right repository, within the right scope, and during the right pipeline stage.

~~~text
                 Source + build scripts
                          |
                          v
                    Resolve inputs
                          |
              Read-only repository identity
                          |
                          v
                 Compile + test + package
                          |
                          v
                   Release approval
                          |
                          v
                 Publish release artifact
                          |
              Publish-only CI identity
                          |
                          v
                Release repository
~~~

Separating permissions limits damage if a token leaks, prevents routine builds from accidentally overwriting artifacts, and clarifies accountability between consuming dependencies and releasing products.

## 1. Reading Dependencies and Publishing Artifacts Are Two Different Permissions

A repository manager normally provides APIs for clients to download artifacts and APIs for clients to upload/deploy artifacts. A single account can be granted both permissions, but that does not mean every client or pipeline needs both.

For example, the `orders-service` project needs the library `company:payment-core:2.3.0` to compile. The build needs read permission for:

- The JAR artifact of `payment-core`.
- The POM or Gradle module metadata describing transitive dependencies.
- Checksums or signatures if verification workflows use them.
- Plugins and build extensions from corresponding repositories.

After building, the release pipeline may need to publish `orders-service:1.8.0`. This requires write permission:

- Uploading JAR or WAR.
- Uploading POM/module metadata.
- Uploading checksums, signatures, or supplementary files.
- Writing metadata/versions per repository rules.

A token with write permissions typically carries much greater blast radius than a read-only token. If a publish token leaks, an attacker can push forged artifacts, alter downloadable versions, or poison the software supply chain.

### Comparison Table

| Activity | Required Permission | Example User/Job |
|---|---|---|
| Resolve public dependencies | Read public repositories | Local developer builds, CI |
| Resolve internal dependencies | Read appropriate internal repository group | CI compile/test |
| Download build plugins | Read plugin repositories | Gradle/Maven builds |
| Publish snapshots | Write to snapshot repository | CI on development branches |
| Publish releases | Write to designated release repository | Release pipeline after approval gates |
| Promote artifacts | Policy-controlled promote/copy permission | Release automation |
| Delete or modify artifacts | Privileged admin permission | Repository administrator, controlled operational tasks |

A standard build job should need only read access. Publish permissions should appear strictly in jobs tasked with releasing under proper safeguards.

## 2. Repositories Can Partition Permissions Across Multiple Layers

Access rights are not determined solely by username/password. Repository managers can typically enforce permissions by:

- Repository or repository group.
- Path/`groupId`/`artifactId`.
- Repository type: proxy, hosted, snapshot, release.
- Action: browse, read, deploy, overwrite, delete, administer.
- User groups, service accounts, or tokens.
- Environments or pipelines authorized to use that identity.

Exact permission names depend on the artifact management product. Map organizational policy onto the repository manager's actual permission model.

### What Does Read Permission Typically Require?

A Maven/Gradle client may need to download metadata before downloading artifact files. Allowing JAR reads while blocking POMs or module metadata can cause dependency resolution to fail.

Read permissions normally must cover requests needed for:

- Artifact coordinates and version metadata.
- POM or Gradle module metadata.
- JAR, WAR, ZIP, or classifier artifacts.
- Snapshot metadata if the project uses snapshots.
- Checksums/signatures if required by clients or policy.
- Plugins, parent POMs, BOMs, and build extensions.
- Transitive dependencies from configured repositories.

If a project uses a repository group, verify the group exposes the right source repositories. If a dependency comes from another repository, the identity needs read access to that repository as well.

### How Should Publish Permissions Be Restricted?

A publish identity should only have permission to:

- Write to the designated target repository.
- Publish to the exact artifact group or namespace the project owns.
- Create versions per release/snapshot rules.
- Upload required metadata and checksums.
- Never delete or overwrite published releases if policy mandates immutability.

Do not grant repository admin privileges to a pipeline just to upload a JAR. Deleting artifacts, altering permissions, creating repositories, or modifying proxy configurations belong to a separate administrative role.

## 3. Per-Task Identity Model

An easy-to-audit implementation creates distinct identities:

| Identity | Purpose | Recommended Permissions |
|---|---|---|
| Developer-read | Local builds | Read required dependencies |
| CI-read | Compile, test, package | Read dependencies and plugin repositories |
| Snapshot-publisher | Publish snapshots from dev branches | Read dependencies + write snapshot repository |
| Release-publisher | Publish approved releases | Read dependencies + write designated release repository |
| Repository-admin | Administer repositories and permissions | Role-based admin rights; never used for routine builds |

In practice, read and publish identities can be separated completely, or a release job can receive two separately scoped credentials. If one job both downloads dependencies and publishes, use distinct read and write credentials to simplify revocation, auditing, and least-privilege scoping.

### Avoid Personal Accounts for Pipelines

Pipelines must not use a developer's personal account. When employees change teams or leave, builds can lose access. Personal accounts also make audit logs ambiguous between human actions and automated actions.

Use dedicated service accounts or workload identities provisioned specifically for automation. Identity names should reflect their task, such as `ci-dependency-reader` or `release-publisher-orders`.

### Isolate Identities by Project or Artifact Group

If all projects share a single publish token, an incident in one repository can affect many products. Restricting identities per project/namespace limits blast radius.

For example, the token for `orders-service` can publish only `com.company.orders:*` to the orders team's release repository. It must not be able to write artifacts for `payments-service` or shared build plugins.

## 4. Dependency Read Access in Gradle

Gradle declares repositories for resolving dependencies in the `repositories` block. Repositories used for project dependencies are separate from repositories used to publish artifacts in the `publishing` configuration.

Example internal read repository configuration:

~~~groovy
repositories {
    maven {
        name = 'companyRead'
        url = uri('https://repo.example.com/maven-public')
        credentials {
            username = providers.environmentVariable('REPO_READ_USER').orNull
            password = providers.environmentVariable('REPO_READ_TOKEN').orNull
        }
    }
    mavenCentral()
}
~~~

The build reads username/token from the environment. Never put credential values directly into `build.gradle` or commit them to Git.

If a repository permits anonymous reads, credentials may not be needed for public dependencies. Provide credentials only when accessing private repositories or when policy requires authentication.

### Not Every Repository Is a Dependency Repository

Gradle has multiple places to declare repositories:

- `pluginManagement.repositories` in `settings.gradle` locates Gradle plugins.
- `buildscript.repositories` serves legacy build-script classpaths.
- Project `repositories` resolves dependencies for source code.
- `publishing.repositories` sends published artifacts.

A token granted read access only to project dependencies may not suffice to download plugins if plugins reside in another repository. Conversely, read access to a plugin repository does not grant permission to publish artifacts.

Example `settings.gradle`:

~~~groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
        maven {
            name = 'companyPlugins'
            url = uri('https://repo.example.com/gradle-plugins')
            credentials {
                username = providers.environmentVariable('PLUGIN_READ_USER').orNull
                password = providers.environmentVariable('PLUGIN_READ_TOKEN').orNull
            }
        }
    }
}
~~~

If the plugin repository is public or internally mirrored, configure the exact source used by the organization. Never use a credential with publish rights merely to download plugins.

### Verifying Dependency Resolution

You can inspect the dependency graph:

~~~shell
./gradlew dependencies --configuration runtimeClasspath
~~~

Or trace a specific dependency:

~~~shell
./gradlew dependencyInsight --dependency payment-core --configuration runtimeClasspath
~~~

These tasks confirm from which graph/configuration dependencies resolve. To verify read permissions, run with a fresh cache or on a clean runner. Write permissions are never needed to run these inspection commands.

## 5. Artifact Publish Access in Gradle

The Gradle Maven Publish Plugin uses `publishing.repositories` to define publish destinations. This is separate from dependency-resolution repositories.

Example:

~~~groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.company.orders'
version = providers.gradleProperty('releaseVersion').orElse('1.0.0-SNAPSHOT').get()

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
        }
    }

    repositories {
        maven {
            name = 'companyReleases'
            url = uri('https://repo.example.com/maven-releases')
            credentials {
                username = providers.environmentVariable('PUBLISH_USER').orNull
                password = providers.environmentVariable('PUBLISH_TOKEN').orNull
            }
        }
    }
}
~~~

This example illustrates where publish credentials are configured. In real projects, version and repository URL must be managed per release policy. Publish tokens should not exist in every job merely because the `publishing` block is declared in the build script.

### Credentials Needed Only in Publish Jobs

Pipelines can inject `PUBLISH_USER`/`PUBLISH_TOKEN` variables strictly into release jobs. Pull request and unit test jobs do not receive those variables. When publish tasks are not invoked, builds typically do not require publish credentials.

Verify how plugins read credentials and how CI injects environment variables. Avoid resolving or logging secrets during the configuration phase unnecessarily. Do not enable debug logging that could print authentication details.

### Publish Tasks Are Not Routine Build Tasks

For a publication named `mavenJava` and repository `companyReleases`, Gradle usually creates a task named:

~~~shell
./gradlew publishMavenJavaPublicationToCompanyReleasesRepository
~~~

The task name depends on the publication and repository names. Check the task list to confirm. The aggregate `publish` task may invoke multiple publication/repository tasks, so know exactly which command the pipeline executes and which targets it writes to.

Do not run a broad aggregate `publish` task if the build defines multiple repositories and you intend to publish only to one specific target.

## 6. Separating Read and Write Repositories in Gradle

A build can read dependencies from a repository group while publishing to a hosted release repository.

Example:

~~~groovy
repositories {
    maven {
        name = 'companyRead'
        url = uri('https://repo.example.com/maven-public')
        credentials {
            username = providers.environmentVariable('REPO_READ_USER').orNull
            password = providers.environmentVariable('REPO_READ_TOKEN').orNull
        }
    }
}

publishing {
    repositories {
        maven {
            name = 'companyReleaseWrite'
            url = uri('https://repo.example.com/maven-releases')
            credentials {
                username = providers.environmentVariable('RELEASE_USER').orNull
                password = providers.environmentVariable('RELEASE_TOKEN').orNull
            }
        }
    }
}
~~~

In this model:

- `REPO_READ_TOKEN` has read permission solely on the required repository group.
- `RELEASE_TOKEN` has publish permission solely on the designated release repository.
- The two tokens are issued by separate identities or separate policies.
- Local developer builds never need to know the release token.
- CI test jobs never receive the release token.
- Only release jobs receive write credentials after release criteria are met.

Do not assign the same token to both variables merely for simpler configuration. If a repository manager requires one identity to hold both read and write, ask administrators whether separate tokens can be minted by scope or repository permission.

## 7. Dependency Read Access in Maven

Maven uses `<repositories>` in POMs or settings profiles to download dependencies. Repositories used to download dependencies differ from publishing targets declared in `distributionManagement`.

Example read repository:

~~~xml
<repositories>
    <repository>
        <id>company-read</id>
        <url>https://repo.example.com/maven-public</url>
    </repository>
</repositories>
~~~

Maven pulls corresponding credentials from `settings.xml`, matched by a `<server>` whose `id` equals the repository `id`.

Example `settings.xml`:

~~~xml
<settings>
    <servers>
        <server>
            <id>company-read</id>
            <username>...</username>
            <password>...</password>
        </server>
    </servers>
</settings>
~~~

The ellipses are placeholders. In CI, settings can be generated from a secret store or provided via a secure config file. Never commit real passwords to a repository.

### Plugin Repositories

Maven may require plugins from plugin repositories. `<pluginRepositories>` or repository mirrors in settings can determine where plugins are fetched from.

If a project downloads dependencies fine yet fails to download plugins, check plugin repositories, mirrors, and server IDs. Never grant application artifact publish permissions to fix plugin read errors.

### Mirrors in `settings.xml`

Organizations may configure Maven mirrors so all dependency requests route through an internal repository manager. In that case, the server `id` must match the mirror `id` applied after mirror resolution.

What matters is identifying the final repository Maven actually contacts, not just reading URLs in the POM. `help:effective-settings` and appropriate Maven logging levels help inspect applied settings without printing credentials.

## 8. Publish Access in Maven

Maven publish/deploy normally uses `distributionManagement` to specify where artifacts are uploaded.

Example:

~~~xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.com/maven-releases</url>
    </repository>
    <snapshotRepository>
        <id>company-snapshots</id>
        <url>https://repo.example.com/maven-snapshots</url>
    </snapshotRepository>
</distributionManagement>
~~~

`repository` is the release target; `snapshotRepository` is the snapshot target. The `id` looks up credentials in Maven `settings.xml`.

Example publish settings:

~~~xml
<settings>
    <servers>
        <server>
            <id>company-releases</id>
            <username>...</username>
            <password>...</password>
        </server>
        <server>
            <id>company-snapshots</id>
            <username>...</username>
            <password>...</password>
        </server>
    </servers>
</settings>
~~~

You can supply snapshot credentials to development-branch CI and supply release credentials exclusively to the release pipeline. If repository policy allows, use two distinct tokens so snapshot jobs cannot write to releases.

### Running Deploy

The Maven `deploy` phase uploads built artifacts to the configured repository:

~~~shell
./mvnw --batch-mode clean deploy
~~~

Do not run this command in ordinary pull request jobs if the job is not meant to publish. `deploy` is part of the Maven lifecycle and will execute upload after earlier phases.

If you only want to build and test without publishing, use an appropriate lifecycle target such as:

~~~shell
./mvnw --batch-mode clean verify
~~~

`verify` runs checks bound to the lifecycle without by default deploying artifacts to a remote repository.

## 9. Separating Read and Write Credentials in Maven Settings

Maven uses `server.id` to map credentials to repositories or mirrors. Two separate IDs can be configured:

~~~xml
<repositories>
    <repository>
        <id>company-read</id>
        <url>https://repo.example.com/maven-public</url>
    </repository>
</repositories>

<distributionManagement>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.com/maven-releases</url>
    </repository>
</distributionManagement>
~~~

In `settings.xml`, read and publish identities are configured separately under their respective IDs. A CI job that only builds/tests can receive only the `company-read` server credential. The release job additionally receives `company-releases`.

Remember that Maven settings often contain multiple server credentials. If a job receives a full settings file holding both read and publish tokens, that job can use both. To truly separate permissions, generate minimal per-job settings files or inject credentials via mechanisms that expose only the required secrets.

### Do Not Confuse Repository ID with Username

`id` is the key Maven uses to find server configuration, not the username. If the `id` in `distributionManagement` does not match the server `id` in `settings.xml`, Maven cannot find credentials and receives HTTP 401/403 on deploy.

When troubleshooting deploy failures, check both URL and `id`. Never print passwords to logs to verify them.

## 10. Snapshot and Release Repositories

Many repository managers separate snapshots and releases into distinct repositories because versioning policies and immutability rules differ.

| Characteristic | Snapshot repository | Release repository |
|---|---|---|
| Purpose | Unstable development builds | Officially tagged releases |
| Example version | `2.4.0-SNAPSHOT` | `2.4.0` |
| Can the same version be updated? | Usually permitted per policy | Usually overwrites are disallowed |
| Publisher | Development CI or integration branch | Controlled release pipeline |
| Write permission | Snapshot publisher | Release publisher |
| Consumption | Integration testing, experimentation | Downstream builds and official deployments |

Not all repository managers enforce identical rules. Verify the actual policies of your repository.

### Why Must Releases Be Immutable?

If `com.company:orders:1.8.0` is published today and overwritten tomorrow, two downstream builds declaring the exact same version may download different contents. This breaks traceability and reproducibility.

Release repositories should reject redeployment of existing coordinates/versions, or allow corrective actions only under an audited administrative workflow. When a bug fix needs releasing, create a new version instead of silently swapping contents of an old version.

### Snapshots Should Not Be Used as Releases

Snapshots suit active development where contents evolve. Do not use snapshots as dependencies of released products when immutable artifacts are required. Switch to explicit release versions and lock dependencies per policy.

## 11. Separating Permissions Across CI Stages

A pipeline can be divided into jobs with distinct permissions:

~~~text
Pull request
    |
    v
Compile + Unit test
    |
    | Read-only dependency token
    v
Package + reports
    |
    v
Merge to protected branch
    |
    v
Publish snapshot (if needed)
    |
    | Snapshot write token
    v
Release tag + approval
    |
    v
Publish release
    |
    | Release write token
    v
Verify repository artifact + record digest
~~~

### Pull Request Job

A pull request job typically requires:

- Source checkout.
- JDK and build wrapper.
- Read permission for internal dependencies if needed by the project.
- Running compile/test/lint.
- Storing test reports.

This job does not need release publish permissions. For pull requests from forks, secrets may be withheld; design test jobs to run with public dependencies or a safely exposed read-only mirror.

### Main Branch or Snapshot Job

After merging into a protected branch, CI can publish snapshots if required by the project's workflow. The identity holds write permission solely for the snapshot repository and has no rights to modify releases.

### Release Job

A release job should enforce conditions:

- Triggered from a verified tag or commit.
- Build/tests succeeded.
- Valid release version.
- Approved if required by policy.
- Write access to the release repository.
- Records logs, checksums, signatures, and metadata.
- Untrusted pull requests are barred from accessing release tokens.

Do not expose release tokens to jobs running on arbitrary branches or arbitrary commits.

## 12. Environment-Scoped Credentials

Credentials should be supplied only when needed and with minimal scope.

An example breakdown:

| Job | Read token | Snapshot token | Release token |
|---|---:|---:|---:|
| Pull request validation | Yes | No | No |
| Main branch tests | Yes | No | No |
| Snapshot publish | Yes | Yes | No |
| Release verification | Yes | No | Not yet needed |
| Release publish | Yes | No | Yes |
| Staging deploy | Not needed if image exists | No | No |
| Production deploy | Not needed if image exists | No | No |

Application deployment jobs typically only need to pull an image from a container registry or fetch a promoted artifact. They do not need Maven artifact publish permissions unless they perform that function.

### Short-Lived Credentials

Where supported by the platform, prefer short-lived tokens or workload identities over long-lived tokens. Short-lived tokens limit the window of abuse if exposed. Credentials can be scoped per job, audience, and repository scope.

If long-lived tokens must be used:

- Store in a secret store.
- Restrict permissions and scope.
- Maintain a rotation schedule.
- Revoke when no longer used.
- Do not share across unrelated projects.
- Monitor audit logs.

### Secret Masking Is Not Absolute Protection

CI may mask certain secret values in logs, yet you must not rely on masking as permission to print secrets. Secrets can be transformed, encoded, split, or surfaced in stack traces in ways masking fails to catch.

Never echo credentials, never pass them on command lines unnecessarily, and never write them into artifacts.

## 13. Repository Groups and Least-Privilege Read Access

A repository manager may provide a repository group aggregating multiple repositories. This is convenient for consumers since they only configure a single read URL.

Example:

~~~text
maven-public
  ├── maven-central-proxy
  ├── company-releases
  └── company-snapshots
~~~

If all dependencies are read through the `maven-public` group, the CI-read identity may only need read access to that group instead of admin or write access on individual repositories.

However, a group can expose snapshots or internal repositories that a project does not need. Scope group contents per policy. If a project needs only release dependencies, it does not necessarily need read access to snapshot repositories.

### Read Permission Is Not Always Browse Permission

Some repository managers distinguish permission to browse artifact listings from permission to download directly. Client builds typically need to download metadata and files by coordinates, not browse the entire repository. Grant the exact permissions Maven/Gradle clients need, and test with a cold build.

### Do Not Use Admin Tokens to Debug

If dependency resolution fails, never test with an admin credential and conclude the build configuration is fine. Admin tokens bypass permission errors and mask missing permissions on the real identity. Always test using the exact read-only identity the pipeline will use.

## 14. Publishing Strictly to the Right Repository and Namespace

A build script may declare multiple publishing repositories. A configuration mistake or an overly broad publish task can send artifacts to more targets than intended.

Give repositories clear names and create specific tasks/commands. For example, Gradle can define `companySnapshots` and `companyReleases` repositories with distinct publication tasks. CI should invoke the task matching the version/pipeline.

In Maven, separate `repository` and `snapshotRepository` in `distributionManagement`. Check whether the version carries a `SNAPSHOT` suffix and which target repository is selected.

### Namespaces and Coordinates

Restrict write permissions by `groupId` or namespace if the repository manager supports it. For instance, one team's identity can write `com.company.orders` but cannot write `com.company.platform`.

This prevents a compromised pipeline or leaked token from overwriting another team's artifacts.

### Do Not Grant Delete Permission When Only Upload Is Needed

Upload/publish and delete are normally distinct permissions. Release pipelines generally do not need to delete artifacts. If snapshot cleanup is required, use a separate cleanup job whose delete permission is scoped to the repository and retention policy.

## 15. Verifying Permissions with Two Separate Tests

After configuring, test read and publish separately with their respective identities.

### Read Test

- Use the CI-read identity.
- Run a build from a cold cache or clean runner.
- Resolve internal dependencies.
- Confirm POM/module metadata and artifacts download.
- Confirm write access is absent if repository policy supports deny testing.

### Publish Test

- Use the publish identity in a test repository or test namespace.
- Publish a test coordinate/version per policy.
- Confirm artifacts and metadata appear.
- Test that the identity cannot write to out-of-scope repositories/namespaces.
- Clean up or revoke the test artifact via administrative procedure.

Never test write permissions by attempting to overwrite a production release. Use a sandbox repository or approved test coordinates.

### Common HTTP Status Codes

| Code | Common Meaning | Where to Check |
|---|---|---|
| 401 Unauthorized | Missing or invalid authentication | Are credentials supplied, with the right server ID/username? |
| 403 Forbidden | Authenticated but insufficient permissions | Does the identity have the right read/deploy permissions? |
| 404 Not Found | URL or coordinates do not exist; some systems hide unauthorized resources | Repository URL, group, version, and read permissions |
| 409 Conflict | Version/artifact already exists or repository state conflict | Release immutability, redeploy policy |
| 5xx | Repository server or proxy error | Server health, request ID, bounded retry |

Not every system returns the exact same code for the same root cause. Read response bodies and server audit logs within granted access, without logging tokens.

## 16. Separating Permissions When Consuming Upstream Pipeline Artifacts

In multi-project or multi-repository organizations, one pipeline may publish an internal library and another pipeline downloads it.

~~~text
library pipeline
    |
    v
Build + test payment-core
    |
    v
Publish payment-core:2.3.0
    |
    v
Repository manager
    |
    v
orders-service pipeline
    |
    v
Read payment-core:2.3.0
    |
    v
Build + test orders-service
~~~

The `payment-core` pipeline needs publish permission for the library's namespace. The `orders-service` pipeline needs only read permission to download the dependency.

Never grant `orders-service` write access to `payment-core`'s repository merely because it consumes the artifact.

### Ordered Builds and Artifact Promotion

If an upstream artifact is not yet published, downstream builds can use composite builds or orchestration to produce the dependency first. Once the artifact is released, downstream builds should consume the explicit version from the repository.

If an organization promotes artifacts from a staging repository to a release repository, promote permissions can be separated from initial upload permissions. This enables inspecting artifacts before they become official releases.

## 17. Artifact Signing and Publish Permissions

Some organizations require signing artifacts or metadata with dedicated keys. Signing and publishing are two separate operations:

- **Signing identity:** permitted to generate signatures for artifacts per policy.
- **Publish identity:** permitted to upload artifacts to the repository.
- **Read identity:** permitted to download artifacts/signatures for verification.

Do not place private signing keys inside repositories or images. Release pipelines can request keys from an HSM, signing service, or secret manager. Ordinary build/test jobs never need signing keys.

If the pipeline signs artifacts prior to upload, verify that checksums of signed files match the published files. If the repository manager itself signs or generates metadata, understand the identity and audit trail of that operation.

### Verifying Signatures When Reading

Consumers can download artifacts along with signatures and verify them using managed public keys/trust configuration. The read identity needs permission only to download files and signatures; it needs neither signing nor publish permissions.

## 18. Auditing, Rotating, and Revoking Tokens

Separated permissions remain effective only when identities are managed across their full lifecycle.

Necessary operations:

- Track which job or project owns each token/service account.
- Monitor when tokens are used and which repositories are accessed.
- Rotate credentials per policy.
- Revoke tokens when projects/jobs are retired.
- Investigate anomalous uploads or unexpected versions.
- Retain audit logs of publish/promote/delete actions.
- Confirm old tokens are no longer referenced by pipelines after rotation.

### When a Token Leaks

Typical incident response workflow:

1. Revoke or disable the exposed token.
2. Identify the repository, namespace, and time window during which the token may have been used.
3. Inspect audit logs for uploads, overwrites, deletes, or permission changes.
4. Determine whether artifacts were altered using checksums/digests and provenance.
5. Provision new credentials with least privilege.
6. Update secret stores/pipelines.
7. Re-run builds and verify permissions.
8. Document the incident and remediation actions.

If the token held read-only permissions, the impact scope is typically far smaller than a publish/admin token. That is a compelling reason to separate credentials from the start.

## 19. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Permission to download dependencies means permission to publish | Read and deploy/write are separate permissions. |
| Local builds need a publish token | Normal build/compile/test needs only dependency read permission. |
| Using one token across all pipelines is simpler | Broad tokens expand blast radius if leaked or misused. |
| Maven `repositories` and `distributionManagement` are the same config | `repositories` reads dependencies; `distributionManagement` sets the deploy target. |
| Gradle `repositories` and `publishing.repositories` are the same list | One resolves dependencies, the other publishes publications. |
| Reading a repository group requires admin permission | Consumers normally need read permission for metadata and artifacts via the group. |
| Release publishers need artifact delete permission | Publishing does not require deleting; releases should generally be immutable. |
| Pull request jobs can receive release tokens if secrets are masked | Masking does not make a secret safe to expose to untrusted code. |
| A publish token can target any namespace | Permissions can and should be restricted by repository/`groupId`/project. |
| 401 and 403 have the same cause | 401 usually relates to authentication; 403 usually relates to authorization, though specific servers may vary. |
| Testing builds with an admin token verifies permissions | Admin tokens can mask missing permissions on the real identity. |
| Snapshots and releases can share the same policy | Snapshots typically permit updates; releases typically require immutable versions. |
| Application deployment jobs need Maven publish rights | Once images/artifacts are published, deployment jobs usually need only pull/read and environment deploy permissions. |

## 20. Permission Design Workflow for a Project

When setting up repository access for a Java project:

1. List every repository used to download dependencies, plugins, parent POMs, and BOMs.
2. Identify the repository groups or namespaces the project must read.
3. Create a read identity permitted only to download required metadata and artifacts.
4. Configure Gradle/Maven to pull read credentials from a secret store.
5. Run a cold build using the read-only identity.
6. Identify the artifact repository and namespace the project will publish to.
7. Create separate snapshot/release publishers as needed.
8. Restrict write permissions strictly to the assigned repository and `groupId`/project.
9. Inject publish credentials only into jobs tasked with publishing.
10. Enforce checks on release version, branch/tag, approvals, and pipeline gates.
11. Test publishing to a sandbox repository or test namespace.
12. Confirm read jobs cannot write and publish jobs cannot write out of scope.
13. Retain audit trails, checksums/signatures, and release metadata.
14. Establish a credential rotation and revocation schedule.

Every identity needs a clear owner and purpose. If no one remembers which job uses a token, safe rotation and revocation become difficult.

## 21. Example Permission Matrix for a Pipeline

Suppose the `orders-service` project has an internal dependency `payment-core`, needs to publish its own release, and deploys a container image.

| Pipeline/Job | Dependency repository | Maven release repository | Container registry | Deployment platform |
|---|---|---|---|---|
| Pull request checks | Read | No | No | No |
| Main branch tests | Read | No | No | No |
| Snapshot publish | Read | Write snapshot only | No | No |
| Release build/test | Read | Not at test step | No | No |
| Release publish | Read | Write `orders-service` release | Write image if stage builds/pushes image | No |
| Staging deploy | Not needed if artifact exists | No | Pull image | Deploy staging |
| Production deploy | Not needed if artifact exists | No | Pull image | Deploy production |

This serves as a template for discussion with repository/platform teams. Some organizations use a repository manager to promote artifacts rather than republishing; some split image push and deployment into separate identities. What matters is that each job holds only the permissions it actually uses.

## 22. Gradle and Maven Verification Examples

### Gradle: Build Reads Dependencies, Publishes Only When Token Is Supplied

In `build.gradle`, you can declare two independent repository blocks. Ordinary builds need only `REPO_READ_USER` and `REPO_READ_TOKEN`. `RELEASE_PUBLISH_USER` and `RELEASE_PUBLISH_TOKEN` are supplied only inside the release job.

~~~groovy
repositories {
    maven {
        name = 'companyRead'
        url = uri('https://repo.example.com/maven-public')
        credentials {
            username = providers.environmentVariable('REPO_READ_USER').orNull
            password = providers.environmentVariable('REPO_READ_TOKEN').orNull
        }
    }
}

publishing {
    repositories {
        maven {
            name = 'companyRelease'
            url = uri('https://repo.example.com/maven-releases')
            credentials {
                username = providers.environmentVariable('RELEASE_PUBLISH_USER').orNull
                password = providers.environmentVariable('RELEASE_PUBLISH_TOKEN').orNull
            }
        }
    }
}
~~~

The release job runs the chosen publish task. PR jobs do not receive release variables and do not invoke publish tasks.

In real projects, plugin repositories may also need configuration in `settings.gradle`. Ensure every repository used in the build has appropriate read permissions.

### Maven: Different Settings Per Job

A clean approach uses minimal settings files per job:

- `settings-read.xml`: contains only server credentials for read repositories.
- `settings-release.xml`: contains read credentials plus server credentials for the release repository.
- Both files are generated/supplied on the runner from a secret store, never committing credentials to Git.

Build/test:

~~~shell
./mvnw --settings settings-read.xml --batch-mode clean verify
~~~

Release publish:

~~~shell
./mvnw --settings settings-release.xml --batch-mode clean deploy
~~~

These filenames are examples. If settings files are created in the workspace, set restrictive file permissions and delete them when the job completes. Never upload settings files containing secrets as artifacts.

## 23. Pre-Release Permission Checklist

### Read Permissions

- [ ] All dependency and plugin repositories are listed.
- [ ] Read identity can download POM/module metadata and artifacts.
- [ ] Cold build succeeds with the read identity.
- [ ] Publish permission is not required to compile/test.
- [ ] Repository groups do not expose unintended sources.

### Write Permissions

- [ ] Snapshot and release repositories have separate policies if needed.
- [ ] Publish identity writes solely to assigned repositories/namespaces.
- [ ] Delete/admin rights are not granted unless needed by the pipeline.
- [ ] Release repository protects published versions.
- [ ] Publish tasks/goals are invoked explicitly.

### CI and Secrets

- [ ] Pull request jobs do not receive release tokens.
- [ ] Secrets are fetched from CI secret stores or short-lived identities.
- [ ] Tokens do not appear in source, logs, images, or reports.
- [ ] Credentials are supplied only to jobs that need them.
- [ ] Rotation and revocation workflows exist.

### Release and Audit

- [ ] Release source revision/version is verified.
- [ ] Artifacts passed tests and approval gates.
- [ ] Checksums/signatures/provenance are stored as required by policy.
- [ ] Publish target matches the intended repository and namespace.
- [ ] Audit logs trace which identity performed the upload.
- [ ] Procedures exist for erroneous publishes or leaked tokens.

## 24. Hands-On Exercise

Practice in a test repository or sandbox namespace:

1. Create a sample internal dependency and publish an initial version using a tightly scoped publisher identity.
2. Create a read-only identity with permission solely to download dependencies from the repository holding that artifact.
3. Configure Gradle or Maven to resolve the dependency using the read-only identity.
4. Run a cold-cache build and confirm the dependency downloads successfully.
5. Attempt to use the read-only identity to publish to the sandbox; confirm the server rejects the write operation.
6. Create a snapshot publisher permitted to write only to the snapshot repository.
7. Create a release publisher permitted to write only to the project's release repository.
8. Configure Gradle `repositories` and `publishing.repositories` with distinct credentials, or Maven `repositories` and `distributionManagement` with matching server IDs.
9. Run a pull request/test job without supplying publish tokens and confirm the build succeeds.
10. Run a test release job with a publish token, publish a sandbox version, and inspect artifacts/metadata.
11. Attempt to publish to an out-of-scope namespace using the sandbox identity; confirm permission is denied.
12. Inspect logs, settings files, and artifacts to confirm no credentials leaked.
13. Document identities, repositories, permissions, owners, and token rotation workflows.

After the exercise, you should be able to explain why read and publish permissions must be separated, where Maven/Gradle configure both repository types, how CI supplies per-job credentials, and how to verify permissions using both allowed and denied operations.

## 25. Completion Criteria for Repository Permission Design

A design can be considered complete when:

1. Dependency read paths are clearly defined for source dependencies and build plugins.
2. Read identities have permission solely to download required repositories.
3. Build/test jobs operate without needing publish credentials.
4. Publish identities are separated by snapshot/release or appropriate release scope.
5. Publishing writes strictly to assigned repositories and namespaces.
6. Release artifacts are protected against out-of-process overwrites.
7. CI injects credentials strictly into jobs that use them.
8. Secrets never leak in source, logs, artifacts, or images.
9. Permissions are tested in a test repository.
10. Auditing, ownership, rotation, and revocation are defined.

Separating dependency read permissions from publish permissions keeps routine builds less privileged, keeps releases controlled, and shrinks the blast radius of credential incidents. When designing repository access, start by asking what action each job needs to perform, then grant strictly the permissions required for that action.
