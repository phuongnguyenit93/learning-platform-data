# Publishing a Java Library to a Maven Repository with Granted Permissions

This lesson belongs to the **Packaging and Publishing** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module guides GitLab CI/CD pipeline design using `.gitlab-ci.yml`, covering jobs, stages, rules, and runners through to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate a safe software delivery workflow.

Once compiled and tested, a Java library needs to be pushed to a Maven repository so other applications or libraries can declare it as a dependency and download it. Maven performs this through the `deploy` phase of its default lifecycle. In GitLab CI/CD, the publish job must configure the right target repository, authenticate with credentials that have package write permissions, protect those credentials, and run only from refs permitted to release.

This lesson covers configuring `distributionManagement`, distinguishing releases from snapshots, using the GitLab Maven Package Registry, granting permissions via CI job tokens or deploy tokens, and setting up a controlled publishing pipeline.

## 1. Distinguishing Build Artifacts, GitLab Job Artifacts, and Maven Repositories

Three concepts are often confused:

| Component | Purpose | Examples |
| --- | --- | --- |
| Maven artifact | A software unit identified by groupId, artifactId, version, and packaging | `com.example:payment-client:1.4.0` |
| GitLab job artifact | Output file saved by GitLab from a job for download or passing to another job within a pipeline | `target/payment-client-1.4.0.jar` |
| Maven repository | Storage for Maven artifacts along with POMs, metadata, and related files for consumers to resolve dependencies | GitLab Maven Package Registry, Nexus, or Artifactory |

A job can save a JAR as a GitLab job artifact for another job in the same pipeline to use. However, for other projects to declare a Maven dependency and download the library by Maven coordinates, the JAR and POM must be published to a Maven repository.

Publishing a library also differs from deploying an application. Maven `deploy` uploads the package to a repository; it does not install an application onto a server or Kubernetes. Application deployment is typically a separate job or process that consumes the published artifact.

## 2. Identifying a Library by Maven Coordinates

Maven identifies an artifact using these primary components:

- `groupId`: the organization's group or namespace, commonly a reversed domain name such as `com.example.platform`.
- `artifactId`: the library name, e.g., `payment-client`.
- `version`: the version, e.g., `1.4.0` or `1.5.0-SNAPSHOT`.
- `packaging`: the package type, usually `jar` for Java libraries.

Example in `pom.xml`:

```xml
<groupId>com.example.platform</groupId>
<artifactId>payment-client</artifactId>
<version>1.4.0</version>
<packaging>jar</packaging>
```

With these coordinates, Maven produces a JAR typically named `payment-client-1.4.0.jar` and the corresponding POM. When published, the repository stores the files in a directory layout derived from `groupId`, `artifactId`, and `version`.

Coordinates must be stable and not collide with other libraries in the same repository. When releasing a new version, increment the version according to the project's versioning policy. Never reuse the same release version for two different binary contents, as consumers will struggle to determine which exact code is in use.

## 3. Configuring the Publish Target with `distributionManagement`

In `pom.xml`, the `distributionManagement` section declares the target Maven repository for `mvn deploy`:

```xml
<distributionManagement>
    <repository>
        <id>gitlab-maven</id>
        <name>GitLab Maven Package Registry</name>
        <url>https://gitlab.example.com/api/v4/projects/1234/packages/maven</url>
    </repository>
    <snapshotRepository>
        <id>gitlab-maven</id>
        <name>GitLab Maven Snapshot Registry</name>
        <url>https://gitlab.example.com/api/v4/projects/1234/packages/maven</url>
    </snapshotRepository>
</distributionManagement>
```

Replace `gitlab.example.com` with your organization's GitLab hostname and `1234` with the actual project ID. For GitLab.com, use hostname `gitlab.com`. The URL above is the project-level Maven Package Registry endpoint.

The two sections serve distinct roles:

- `repository` is the target for release versions, i.e., versions not ending in `-SNAPSHOT`.
- `snapshotRepository` is the target for snapshot versions, i.e., versions ending in `-SNAPSHOT`.
- `id` is the repository identifier in the Maven configuration. This value must match `<server><id>` in `settings.xml` so Maven picks up the right credentials.
- `url` is the endpoint Maven uses to upload the package.

The GitLab Maven Package Registry uses the same project endpoint for both releases and snapshots; Maven selects the appropriate configuration based on the version suffix. With other Maven repositories, URLs or release/snapshot policies may differ depending on the system.

Do not place usernames, passwords, access tokens, or job tokens directly in `pom.xml`. The POM is typically committed to the repository and readable by anyone with source code access. Credentials must be supplied separately via Maven settings or the CI secret store.

## 4. Releases and Snapshots

Maven distinguishes releases from snapshots by the `-SNAPSHOT` suffix in the version:

| Type | Example | Selected Repository | Characteristics |
| --- | --- | --- | --- |
| Snapshot | `1.5.0-SNAPSHOT` | `snapshotRepository` | Development build that can be updated; the repository manages metadata so consumers receive the latest snapshot |
| Release | `1.4.0` | `repository` | Released version; should remain immutable after publishing |

Snapshots are suited for continuous integration when teams want other projects to test in-development builds. Releases are suited for tested and approved versions intended for stable consumption.

A typical workflow:

1. The development branch maintains version `1.5.0-SNAPSHOT` and publishes snapshots after required checks pass.
2. When preparing a release, the team updates the version to `1.5.0`, reviews the changelog, and creates a protected tag `v1.5.0`.
3. The pipeline triggered by the protected tag runs tests and `mvn deploy` to publish the release.
4. After release, do not overwrite the contents of version `1.5.0`; subsequent fixes use a new version such as `1.5.1`.

Do not repeatedly publish a release version with different contents. Some repositories block redeploying releases, while others allow overwriting depending on configuration; in either case, changing the binary under the same version coordinates degrades reproducibility and traceability.

## 5. Authenticating When Publishing to the GitLab Maven Package Registry

Maven requires credentials to upload packages. In GitLab CI/CD, you can use `CI_JOB_TOKEN` or a deploy token with appropriate scopes.

### Using `CI_JOB_TOKEN`

`CI_JOB_TOKEN` is a short-lived token issued by GitLab for a job. For the GitLab Maven Package Registry, the common Maven authentication method uses username `gitlab-ci-token` and password set to the job's `CI_JOB_TOKEN` value.

Example Maven `settings.xml` file:

```xml
<settings>
    <servers>
        <server>
            <id>gitlab-maven</id>
            <username>gitlab-ci-token</username>
            <password>${env.CI_JOB_TOKEN}</password>
        </server>
    </servers>
</settings>
```

Maven binds credentials to repositories by `id`. Therefore, `gitlab-maven` in `settings.xml` must match the `id` declared in `distributionManagement`. The expression `${env.CI_JOB_TOKEN}` references the environment variable at the time Maven reads the settings; the settings file contains no hardcoded token.

Job tokens are appropriate when the pipeline publishes within the project that owns the package and the pipeline triggerer has the required permissions. If accessing another project, check the job token allowlist policy and package access permissions of the target project. A job token does not bypass GitLab's authorization policies.

### Using a Deploy Token

A deploy token is appropriate when dedicated package registry credentials are needed—for example, an external CI system or a consumer project that needs to read packages from another project. When creating the token, grant only the necessary scopes:

- `write_package_registry` to publish packages.
- `read_package_registry` to download packages.

GitLab displays the username and token upon creation. Store them in CI/CD variables or a secret manager; do not commit them to the POM, a static `settings.xml`, or scripts. For GitLab variables, enable Masked and Hidden if supported by your version, restrict to Protected when used only on protected refs, and select the appropriate environment scope.

Do not grant write scope to jobs that only read dependencies. Do not use a broadly scoped personal access token when a job token or deploy token suffices.

## 6. Creating Maven Settings Safely in a Job

You can generate `settings.xml` in the Runner's home directory at job runtime. Example using `CI_JOB_TOKEN`:

```yaml
publish_library:
  stage: publish
  image: maven:3.9-eclipse-temurin-21
  script:
    - mkdir -p "$HOME/.m2"
    - |
      cat > "$HOME/.m2/settings.xml" <<'EOF'
      <settings>
        <servers>
          <server>
            <id>gitlab-maven</id>
            <username>gitlab-ci-token</username>
            <password>${env.CI_JOB_TOKEN}</password>
          </server>
        </servers>
      </settings>
      EOF
    - mvn --settings "$HOME/.m2/settings.xml" --batch-mode --no-transfer-progress clean deploy
```

The here-document uses a quoted delimiter (`'EOF'`), so the shell writes `${env.CI_JOB_TOKEN}` verbatim into the file. Maven resolves the environment variable when loading the settings. The token is not interpolated into a string during the `cat` command and never needs to be echoed to logs.

The settings file is created inside the job container's home directory and disappears when the container is destroyed per the Runner lifecycle. Do not upload `$HOME/.m2` as an artifact or cache if the settings file contains actual credentials. If using a Deploy Token, replace the username/password in settings with the corresponding CI variables, such as `${env.MAVEN_DEPLOY_USER}` and `${env.MAVEN_DEPLOY_TOKEN}`.

## 7. Publishing a Library with `mvn deploy`

Maven `deploy` is the final phase of the default lifecycle. When running:

```bash
./mvnw --batch-mode --no-transfer-progress clean deploy
```

Maven executes the phases preceding `deploy`—including compilation, testing, packaging, and any configured verification steps—and then uploads the artifact along with its POM to the repository declared in `distributionManagement`.

Prefer the Maven Wrapper (`mvnw`) to pin the Maven version in the project. If the project lacks a Wrapper, pin Maven in the CI image and manage upgrades deliberately.

Before publishing, verify:

- Build and tests succeed.
- `groupId`, `artifactId`, `version`, and `packaging` are correct.
- Release versions do not have a `-SNAPSHOT` suffix.
- The repository ID in the POM matches the server ID in settings.
- The endpoint URL points to the right project or target repository.
- Credentials are valid and have package write permissions.
- The job runs only on branches/tags permitted to publish.

## 8. GitLab CI Example: Publishing a Release from a Protected Tag

Assume the POM has been updated to version `1.4.0`, `distributionManagement` points to the GitLab Maven Package Registry, and the release branch/tag is protected. The following job runs only when the pipeline is triggered from a protected tag:

```yaml
stages:
  - verify
  - publish

maven_verify:
  stage: verify
  image: maven:3.9-eclipse-temurin-21
  script:
    - chmod +x mvnw
    - ./mvnw --batch-mode --no-transfer-progress clean verify

publish_release:
  stage: publish
  image: maven:3.9-eclipse-temurin-21
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - chmod +x mvnw
    - mkdir -p "$HOME/.m2"
    - |
      cat > "$HOME/.m2/settings.xml" <<'EOF'
      <settings>
        <servers>
          <server>
            <id>gitlab-maven</id>
            <username>gitlab-ci-token</username>
            <password>${env.CI_JOB_TOKEN}</password>
          </server>
        </servers>
      </settings>
      EOF
    - ./mvnw --settings "$HOME/.m2/settings.xml" --batch-mode --no-transfer-progress clean deploy
  environment:
    name: package-registry
```

This pipeline has two stages:

1. `maven_verify` runs `clean verify` to compile, test, package, and execute configured verification steps.
2. `publish_release` appears only on protected tags. `clean deploy` runs the required lifecycle and uploads the release package.

In real projects, ensure the POM version matches the tag—for example, tag `v1.4.0` corresponds to POM version `1.4.0`. You can add a version-check step before publishing to prevent mismatches between tags and packages. If you do not want to repeat build/test in the publish stage, you can design the pipeline to pass the generated Maven artifacts forward, but make sure the POM, metadata, and all required files are published together—do not upload the JAR alone.

Here, `environment` simply helps GitLab track the job under a managed environment; it does not replace package registry write permissions. If your organization requires release approval, you can use a protected environment and `when: manual` to restrict who can trigger the job.

## 9. Publishing Snapshots from a Development Branch

If the POM currently has version `1.5.0-SNAPSHOT`, Maven selects `snapshotRepository` when running `deploy`. You can create a snapshot publish job on the default branch:

```yaml
publish_snapshot:
  stage: publish
  image: maven:3.9-eclipse-temurin-21
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - chmod +x mvnw
    - mkdir -p "$HOME/.m2"
    - |
      cat > "$HOME/.m2/settings.xml" <<'EOF'
      <settings>
        <servers>
          <server>
            <id>gitlab-maven</id>
            <username>gitlab-ci-token</username>
            <password>${env.CI_JOB_TOKEN}</password>
          </server>
        </servers>
      </settings>
      EOF
    - ./mvnw --settings "$HOME/.m2/settings.xml" --batch-mode --no-transfer-progress clean deploy
```

This job assumes the POM on the default branch carries a version ending in `-SNAPSHOT`. If the POM has a release version, Maven selects `repository` instead of `snapshotRepository`. Manage versions in source control or via a tested versioning workflow; do not arbitrarily rewrite versions in CI without ensuring the published POM and consumer coordinates remain valid.

Snapshots can be updated repeatedly, so consumers should use snapshots only when accepting in-development changes. For production environments, prefer immutable release versions that have been tested and approved.

## 10. Publish Permissions and Package Read Permissions

Having credentials in a job does not automatically mean the job is allowed to upload. Check token identity, pipeline triggerer permissions, project scope, and package registry policies.

| Authentication Method | Used For | What to Check |
| --- | --- | --- |
| `CI_JOB_TOKEN` | Publishing from a project's pipeline and accessing packages with job permissions | Pipeline triggerer has required permissions; project/token policy permits the action; cross-project access is on the allowlist if needed |
| Project/group Deploy Token | Publishing or downloading packages with dedicated credentials | Token has `write_package_registry` or `read_package_registry` scope as needed; token is not expired and remains enabled |
| Personal Access Token | Special cases requiring user-bound permissions | Scopes may be broad; use only when more specific token types do not suffice, and enforce strict lifecycle/revocation |

Practical guidelines:

- Separate read-only tokens from write tokens. Test jobs or consumers only need `read_package_registry`.
- `CI_JOB_TOKEN` is issued per job by GitLab, so it also exists in other jobs; effective permissions are bounded by job token policies and the pipeline triggerer's role. Perform publishing operations only in the release job. If you need a write credential restricted strictly to that job, use a Deploy Token stored in a protected CI/CD variable scoped to the `package-registry` environment, and declare that environment only on the publish job.
- If a pipeline originates from a fork or untrusted source, do not provide publishing credentials.
- For cross-project job token access, configure the job token allowlist on the target project and verify user permissions.
- Revoke tokens immediately if exposure is suspected or when no longer needed; enforce expiration dates and rotation processes.
- Never print tokens with `echo`, enable debug tracing when handling secrets, or store settings containing credentials in artifacts/caches.

## 11. Consumers Downloading the Library from the Maven Repository

After publishing succeeds, other projects can declare the repository and dependency in `pom.xml`:

```xml
<repositories>
    <repository>
        <id>gitlab-maven</id>
        <url>https://gitlab.example.com/api/v4/projects/1234/packages/maven</url>
    </repository>
</repositories>

<dependencies>
    <dependency>
        <groupId>com.example.platform</groupId>
        <artifactId>payment-client</artifactId>
        <version>1.4.0</version>
    </dependency>
</dependencies>
```

Consumers require package read permissions. In CI, you can configure a Maven server with the same ID `gitlab-maven` using `CI_JOB_TOKEN` if the job token is permitted to access the owning project, or use a Deploy Token with `read_package_registry`. For cross-project access, check the allowlist and cross-project permissions before diagnosing the issue as a Maven error.

If Maven returns `401 Unauthorized` or `403 Forbidden`, inspect the URL, server ID, username/password, token scopes, project permissions, and job token allowlist. If it returns `404 Not Found`, verify the artifact coordinates, version, project ID, and whether the package was published to the right registry.

## 12. Verifying the Package After Publishing

After `mvn deploy`, do not rely solely on the job exit code. Verify that consumers can actually download and use the package:

1. Check Maven logs confirming that the JAR and POM uploaded successfully.
2. Open the project's GitLab Package Registry and locate the exact `groupId`, `artifactId`, and `version`.
3. Run a small consumer job or project with read permissions to resolve the dependency.
4. Inspect the JAR and POM contents, including dependency metadata and version.
5. Record the commit, tag, and pipeline ID that produced the package for traceability.
6. If the repository requires signatures, checksums, or staging/release promotion, follow repository policies.

For widely used libraries, maintain a release process covering API change reviews, version updates, changelogs, compatibility testing, and consumer notifications. CI can automate the upload, but release decisions must still adhere to organizational governance policies.

## 13. Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Check / Fix |
| --- | --- | --- |
| `401 Unauthorized` on deploy | Missing credentials, wrong username/password, or expired token | Check Maven `settings.xml`, CI variables, and token validity; do not print secrets to logs |
| `403 Forbidden` on deploy | Token authenticates but lacks write permission or job token is restricted | Check role, `write_package_registry` scope, protected ref, and allowlist |
| Maven ignores configured credentials | `<server><id>` does not match `distributionManagement` repository ID | Synchronize IDs in POM and settings |
| Uploaded to wrong repository | Wrong project ID, hostname, or endpoint | Verify Maven registry URL and package-owning project |
| Snapshot sent as release | Version does not end with `-SNAPSHOT` | Check version in POM; Maven chooses the repository by version suffix |
| Release rejected or overwritten | Version already exists and repository disallows redeploy | Increment version and release a new build; do not reuse release versions for different binaries |
| Consumer cannot download dependency | Wrong coordinates, missing read permission, or target project not allowlisted | Check repository URL, dependency coordinates, `read_package_registry`, and job token allowlist |
| Token appears in logs or artifacts | Script echoed secret, debug trace enabled, or settings uploaded | Rotate/revoke token, purge exposed data per procedure, and move secrets to CI variables/secret manager |

## 14. Self-Check Scenarios

**Scenario 1:** The POM declares `<version>1.5.0-SNAPSHOT</version>`. When running `mvn deploy`, which section in `distributionManagement` does Maven use?

**Answer:** Maven uses `snapshotRepository`, because the version ends with `-SNAPSHOT`.

**Scenario 2:** `distributionManagement` declares repository ID `gitlab-maven`, while settings uses server ID `maven-gitlab`. Why might the upload fail to authenticate?

**Answer:** Maven matches credentials to repositories by ID. Because the two IDs do not match, Maven cannot find the corresponding server credentials. Use the same ID in both the POM and settings.

**Scenario 3:** A job has `CI_JOB_TOKEN` but the upload returns `403 Forbidden`. What should be checked?

**Answer:** Check the pipeline triggerer's permissions, package registry policies, target project, and job token allowlist for cross-project access. Having a token does not mean it has permission to write to every project.

**Scenario 4:** A consumer job only downloads a library from the Maven registry. Which token scope is needed?

**Answer:** A Deploy Token only needs the `read_package_registry` scope. Do not grant `write_package_registry` if the job does not publish packages.

**Scenario 5:** A team published a JAR as a GitLab job artifact, yet another project cannot declare a Maven dependency to download it. Why?

**Answer:** A GitLab job artifact is only a pipeline output file. For consumers to use Maven coordinates, the JAR and POM must be published to a Maven repository via `mvn deploy` or an equivalent publishing mechanism.

## Conclusion

Publishing a Java library requires proper configuration of Maven coordinates, `distributionManagement`, and credentials with write access to the repository. Maven `deploy` executes the preceding phases and uploads the package; `-SNAPSHOT` versions go to `snapshotRepository`, while release versions go to `repository`. In GitLab CI/CD, prefer `CI_JOB_TOKEN` or a Deploy Token with least-privilege scopes, store credentials in runtime-generated Maven settings, and restrict publish jobs to protected refs. After uploading, inspect the package in the registry and verify that a consumer with read access can actually resolve the dependency.
