# Separating Dependency Resolution from Artifact Publishing

> **Chapter:** CI/CD  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learn to operate Sonatype Nexus Repository to manage, distribute, and control artifacts in the build and release pipeline. Contents include hosted/proxy/group repositories, Maven, npm, Docker registry, retention policies, access control, CI/CD, backup, and troubleshooting.

## Learning Objectives

After this lesson, you will be able to:
1. Explain why pipelines need to separate permissions and flows for dependency resolution from artifact publishing.
2. Design read endpoints via group/proxy and publish endpoints to hosted repositories by format.
3. Configure Maven/Gradle, npm, Docker, and NuGet to use the correct restore sources and publish targets.
4. Separate read-only credentials from publisher credentials; only grant publish secrets to protected jobs.
5. Build a pipeline consisting of resolve, build/test, package, approval, publish, and readback verification.
6. Prevent untrusted pull requests from using publisher secrets or overwriting published releases.
7. Diagnose errors caused by wrong endpoints, missing privileges, dependency caches, and CI configuration.

## 1. Why Separate Dependency Resolution and Publishing?

A software pipeline typically performs two groups of operations with different purposes and risk levels:

- **Resolving/downloading dependencies:** reading packages from organization-approved repositories to compile, test, and package.
- **Publishing artifacts:** writing new packages to a hosted repository for consumption by teams, pipelines, or deployment environments.

Consumers need read permissions. Publishers need write permissions to a specific target. If a single account with read/write permissions is shared across the entire pipeline, any compromised build step can become a path to write malicious artifacts into the release repository.

| Flow | Typical Endpoint | Credential | Permission Level |
| --- | --- | --- | --- |
| Restore dependencies | Managed group or proxy | Read identity | Required browse/read |
| Build/test/package | Usually local workspace/cache operations | No publisher secret needed | No Nexus write permission needed |
| Publish | Target hosted repository | Publisher identity | Add/deploy to the right hosted repository |
| Verify/readback | Group or hosted per policy | Read identity | Browse/read |

**Principle:** build jobs receive dependency read permissions; only protected release jobs receive publish permissions. A successful build is not a reason to grant write permissions to every job.

~~~mermaid
flowchart TD
    A["Source revision / pull request"] --> B["Resolve dependencies: Nexus group"]
    B --> C["Build, test, scan"]
    C --> D["Package artifact + metadata"]
    D --> E{"Release approved?"}
    E -->|No| F["Save build output; no publish secret"]
    E -->|Yes| G["Protected release job"]
    G --> H["Publish to Nexus hosted"]
    H --> I["Readback via hosted/group"]
    I --> J{"Artifact/version/checksum valid?"}
    J -->|No| K["Fail, quarantine, investigate"]
    J -->|Yes| L["Promote/deploy per policy"]
~~~

## 2. Repository Topology: Read via Group, Write to Hosted

In Nexus, a hosted repository stores artifacts published by the organization; a proxy repository accesses upstream and caches content; a group repository provides an aggregated endpoint of repositories of the same format in the way Nexus supports.

Example Maven topology:

~~~text
maven-public (group)       <-- dependency resolution
  ├── maven-releases (hosted)
  ├── maven-snapshots (hosted)
  └── maven-central (proxy)

maven-releases (hosted)    <-- release deployment
maven-snapshots (hosted)   <-- snapshot deployment
~~~

Consumers configure `maven-public` as the mirror/resolution endpoint. Projects declare separate release/snapshot deployment targets in `distributionManagement`. Sonatype documentation describes Maven groups as a way to serve content from hosted/proxy repositories through a single URL and instructs separating the mirror from the deployment target.

Do not deploy to a group or proxy by assuming a read endpoint is also a write endpoint. For each format, check the URL displayed by Nexus and verify which operations the repository recipe supports.

### 2.1. Read/Write Matrix by Format

| Format | Commonly Used Read Endpoint | Commonly Used Publish Endpoint |
| --- | --- | --- |
| Maven | Maven group containing approved hosted/proxy | Maven hosted releases or snapshots |
| npm | npm group/proxy | Internal npm hosted |
| Docker | Docker group/proxy or permitted hosted for pull | Docker hosted registry/repository |
| NuGet | NuGet group/proxy | NuGet hosted |
| PyPI | PyPI group/proxy | PyPI hosted |
| Go | Go group/proxy | Go hosted if supported by Nexus version/deployment |
| Raw | Raw repository/path granted read permission | Assigned Raw hosted/path |

This is a reference topology. Actual endpoint names, push mechanisms, and permissions depend on the format, Nexus version/edition, and deployment method (connector, reverse proxy, token realm).

## 3. Separating Stages and Identities in CI

A clear implementation approach is to split the pipeline into stages/jobs with separate credentials:

| Stage/job | Responsibility | Allowed Credential | Run Condition |
| --- | --- | --- | --- |
| Validate/PR | Lint, unit tests, source checks | No publish secret; read credential if needed | Pull request or commit |
| Resolve/build | Download dependencies and build | Read-only Nexus identity | Source checked out |
| Test/scan | Tests, SCA, secret scan, quality gate | Usually no Nexus write credential needed | Build output created |
| Release approval | Confirm version, tag, policy, and approver | No publisher secret needed at approval wait step | Protected branch/tag |
| Publish | Upload artifact to hosted | Repository-scoped publisher identity | Approval and quality gate passed |
| Verify/promote | Re-download, compare checksum/metadata, record release | Read-only identity or separate promote mechanism | Publish succeeded |

Each row does not necessarily have to be a separate job if the CI platform does not support it or the project is small. What matters is that the publisher secret appears only in the narrowest possible scope and only after the required gates.

### 3.1. Why Not Grant a Publisher Token to Pull Requests?

Pull requests can run contributor-supplied code: build scripts, plugins, tests, dependency hooks, or shell commands. If that job receives a publisher token, executed code can read and exfiltrate the token or use it to publish packages.

Safer design:
- PRs from forks run without publisher secrets.
- Read credentials, if needed, only have permissions on approved dependency groups and may use anonymous read if policy allows.
- Release jobs run only on protected branches/tags or approved workflows.
- Publisher secrets are injected after approval, only into the publish job.
- Do not print the environment, settings files, or HTTP Authorization headers to logs.

## 4. Configuring Maven: mirror for Reading, distributionManagement for Writing

Maven uses two different configuration groups:

- `mirrors` in `settings.xml` routes repository resolution to the Nexus group.
- `distributionManagement` in `pom.xml` specifies where to deploy the project's artifacts.
- `servers` in `settings.xml` provides credentials whose `id` matches the repository ID requiring authentication.

Example `settings.xml` for a consumer:

~~~xml
<settings>
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.com/repository/maven-public/</url>
    </mirror>
  </mirrors>
  <servers>
    <server>
      <id>nexus-public</id>
      <username>${env.NEXUS_READ_USER}</username>
      <password>${env.NEXUS_READ_PASSWORD}</password>
    </server>
  </servers>
</settings>
~~~

In practice, `server` credentials are used when a repository or mirror with the corresponding ID requires authentication. In this example, the mirror has ID `nexus-public`, so the read server credential must also have ID `nexus-public`. Separate the build and release settings files: build settings contain only the read identity; release settings are generated in the protected job and add a `nexus-releases` server entry containing the publisher credential. Do not include publisher entries in settings used for regular PR/build jobs.

Example `distributionManagement` in `pom.xml`:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.com/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.com/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

The release job runs `mvn deploy` with settings containing the publisher identity granted for the corresponding hosted repository. The ID in `distributionManagement` must match `server/id` so Maven finds the right credential. Do not put passwords into `pom.xml` or commit settings containing secrets.

### 4.1. One Maven Command Can Both Download and Deploy

`mvn deploy` is a lifecycle command: before deploying, Maven can resolve plugins/dependencies, compile, test, package, and then upload artifacts. Having a single CLI command execute multiple phases does not mean permissions have to be shared.

In CI, you can:
1. Run build/test using settings with only read credentials.
2. Save the built artifact as an internal CI pipeline artifact.
3. After approval, run the publish job that only deploys the verified output or performs a controlled rebuild.
4. Use separate publisher settings for the deploy step.

If the publish job must rebuild, ensure the source commit, toolchain, dependency lock, and build inputs match the approved run; record the output digest for comparison.

## 5. Configuring Gradle: Repository Resolution and Publishing

Gradle can declare repositories for dependency resolution and target repositories in `publishing` separately. Illustrative Kotlin DSL example:

~~~kotlin
repositories {
    maven {
        url = uri("https://nexus.example.com/repository/maven-public/")
        credentials {
            username = providers.environmentVariable("NEXUS_READ_USER").orNull
            password = providers.environmentVariable("NEXUS_READ_PASSWORD").orNull
        }
    }
}

publishing {
    repositories {
        maven {
            name = "nexusReleases"
            url = uri("https://nexus.example.com/repository/maven-releases/")
            credentials {
                username = providers.environmentVariable("NEXUS_PUBLISH_USER").orNull
                password = providers.environmentVariable("NEXUS_PUBLISH_PASSWORD").orNull
            }
        }
    }
}
~~~

The example above illustrates the two purposes and uses environment providers; task/publishing plugin names and syntax may need adjustment for the project. Do not set publisher variables in regular build jobs. Avoid writing credentials into committed `build.gradle` or `gradle.properties`.

## 6. npm: Install from Group, Publish to Hosted

Consumers can configure the group registry:

~~~ini
registry=https://nexus.example.com/repository/npm-all/
~~~

For private scopes, a scoped registry can be configured if required by the organization:

~~~ini
@acme:registry=https://nexus.example.com/repository/npm-all/
~~~

Publishing uses the hosted registry, for example via `publishConfig` or a publish command with an explicit registry:

~~~json
{
  "name": "@acme/ui-kit",
  "version": "1.4.0",
  "publishConfig": {
    "registry": "https://nexus.example.com/repository/npm-internal/"
  }
}
~~~

npm tokens/credentials must be bound to the correct registry host/path in `.npmrc` or provided by the CI secret mechanism. Read tokens are used for the group; publish tokens are used for hosted. Do not use an `.npmrc` containing a publish token in PR jobs. Test both install and publish because clients may send metadata requests and tarball requests to different URLs.

## 7. Docker: Pull and Push

Docker/OCI registries typically separate endpoints or repository permissions for pull and push. Consumers pull from an allowed group/proxy or hosted endpoint; release jobs push to the designated Docker hosted registry.

Illustrative workflow example:

~~~bash
# Build/test job: authenticate only with an identity that has pull permission
printf '%s' "$DOCKER_READ_PASSWORD" | docker login docker.example.com \\
  --username "$DOCKER_READ_USER" --password-stdin
docker pull docker.example.com/team/base-image:1.2.0

# Protected release job: different credential, with push permission
printf '%s' "$DOCKER_PUBLISH_PASSWORD" | docker login docker.example.com \
  --username "$DOCKER_PUBLISH_USER" --password-stdin
docker push docker.example.com/team/service:2.8.1
~~~

In the example, the registry host is a placeholder and group/hosted routing depends on connectors/ports or reverse proxies. Do not grant publisher credentials to build jobs that only need base images. Prefer recording the image digest after push; tags can be mutable and are not proof of immutable content.

## 8. NuGet, PyPI, Go, and Raw

The same principle applies to other ecosystems:

| Format | Read Configuration | Publish Configuration | Notes |
| --- | --- | --- | --- |
| NuGet | `NuGet.Config` package source pointing to group | `dotnet nuget push`/`nuget push` pointing to hosted | v3 source/service index is not necessarily the upload URL |
| PyPI | `pip index-url` pointing to group | Twine upload endpoint of hosted | Simple API URL differs from upload endpoint |
| Go | `GOPROXY` pointing to group/proxy | REST upload to Go hosted if supported | Go hosted depends on Nexus version/deployment |
| Raw | Repository path URL granted read permission | Upload to assigned Raw hosted/path | Organization must manage versions/manifests/integrity |

Do not copy endpoints across formats. Restore/install and upload/publish are separate client operations; check the URLs provided by Nexus and test with the exact CLI used in the pipeline.

## 9. Managing Credentials and Secrets in the Pipeline

Design credentials according to these principles:

- **One identity per purpose:** dependency read does not share the publisher identity.
- **Narrow scope:** the publisher only writes to the required hosted repository; no delete/admin permissions unless required.
- **Short-lived:** use expiring tokens or per-job secret injection if supported by the platform.
- **Absent from source/logs:** do not commit passwords, do not echo settings, do not enable HTTP tracing with Authorization headers.
- **Rotation/revocation:** have an owner, rotation schedule, and revocation procedure when a pipeline is retired or suspected of compromise.
- **Environment separation:** dev/staging/prod have appropriate repositories and credentials; avoid reusing production publisher tokens in sandboxes.

Shell example providing secrets via environment variables and `--password-stdin` to avoid passing Docker passwords directly in arguments:

~~~bash
set -eu
: "${NEXUS_PUBLISH_USER:?missing publisher user}"
: "${NEXUS_PUBLISH_PASSWORD:?missing publisher password}"

# Run only in the protected publish job.
# Do not print variables or credential files to logs.
~~~

For Maven/Gradle/npm/NuGet, use a secret store or generate temporary configuration files with appropriate permissions, then delete them after the job. Ensure debug/logs do not print file contents. When possible, use credential providers/token mechanisms supported by the tool.

## 10. Immutable Publishing, Versioning, and Promotion

Release artifacts need stable identifiers:

1. Release versions are created from tags/release policy.
2. Snapshots may change per snapshot policy; release versions should be kept immutable.
3. The pipeline checks that the coordinate/version does not yet exist or complies with the repository's redeploy rules.
4. Save checksums and build metadata before or during publishing.
5. After publishing, read back the artifact and compare its digest against the approved output.
6. Only promote/deploy after verification and approval pass.

Do not enable redeploy or grant broad edit/delete permissions merely to make pipeline retries convenient. If an upload partially fails, check component state before re-running; some assets may already have been written. Retries must be idempotent or include a reconciliation step.

### 10.1. Staging and Promotion

In environments with a staging workflow, the pipeline can publish to a staging repository, verify, and then promote/release according to the appropriate Nexus process. The Nexus Repository Maven Plugin supports deploying, moving, and deleting packages within the staging functionality of the documented editions/deployments; plugin and staging capabilities have specific edition/version requirements.

For pipelines not using a staging plugin, separate hosted repositories can be used for candidates and releases along with a clear verification/approval process. Do not treat copying files between two URLs as safe promotion without verifying semantics, metadata, and checksums.

## 11. Post-Publish Verification

An HTTP success response from upload is only one step. The release job needs to verify that the artifact can be consumed from the expected endpoint:

- The component/package/version appears in the expected repository.
- All expected assets have been published, with no missing POM/metadata/signature or package manifest.
- The download URL via hosted/group returns the correct content.
- The digest of the downloaded content matches the verified output.
- A consumer client has read access and can resolve the package.
- The release record stores the repository, coordinates, version, digest, source commit, and CI run.

Example using the Search API to verify a Maven component by repository and coordinates (query parameters may vary by format/Nexus version; check the instance's OpenAPI):

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_READ_USER:$NEXUS_READ_PASSWORD" \
  --get "https://nexus.example.com/service/rest/v1/search" \
  --data-urlencode "repository=maven-releases" \
  --data-urlencode "group=org.example" \
  --data-urlencode "name=payment-api" \
  --data-urlencode "version=2.8.1"
~~~

The Search API verifies component presence; to verify file bytes, download the asset and compute its hash. For repository indexes/caches, bounded retries may be needed if metadata is not immediately ready after publishing.

## 12. End-to-End Pipeline Example

The pipeline below is CI-platform-agnostic pseudocode:

~~~yaml
stages:
  - validate
  - build
  - test
  - approve
  - publish
  - verify

validate:
  script:
    - run-lint-and-static-checks
  secrets: []

build:
  needs: [validate]
  variables:
    NEXUS_READ_USER: $NEXUS_READ_USER
    NEXUS_READ_PASSWORD: $NEXUS_READ_PASSWORD
  script:
    - configure-package-client-to-use-nexus-group
    - build-and-package
    - calculate-artifact-digest
    - save-artifact-and-build-metadata

test:
  needs: [build]
  script:
    - run-unit-integration-and-security-tests

approve:
  needs: [test]
  when: protected-tag-or-manual-approval

publish:
  needs: [approve]
  environment: protected-release
  secrets:
    - NEXUS_PUBLISH_USER
    - NEXUS_PUBLISH_PASSWORD
  script:
    - configure-hosted-deployment-target
    - publish-approved-artifact

verify:
  needs: [publish]
  secrets:
    - NEXUS_READ_USER
    - NEXUS_READ_PASSWORD
  script:
    - search-component-and-assets
    - download-published-artifact
    - compare-digest-with-build-output
~~~

This is not YAML that can run verbatim on GitHub Actions, GitLab CI, Jenkins, or Azure DevOps; each platform has its own syntax for stages, protected environments, secret masking, and artifact passing. Translate the steps into your CI's syntax and verify that the publish job cannot be triggered by untrusted PRs.

### 12.1. Artifact Transfer Between Jobs

Do not build once for testing and build different content for publishing without a verification link. Common models:

- CI artifact store: the build job uploads outputs; the release job downloads the exact pipeline artifact for the same build ID.
- Controlled rebuild: the release job rebuilds from the locked commit/tag/toolchain/dependencies and compares the digest against the approved artifact.
- Promotion from staging: publish the candidate, verify, and promote the same component using a supported mechanism.

Regardless of the model chosen, the release record must link the source commit, build run, artifact version, and digest. Do not rely on matching filenames alone.

## 13. Troubleshooting and Failure Handling

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Build cannot download dependencies | Wrong group URL, proxy/upstream error, missing read privilege | Check mirror/source, repository health, 401/403, and TLS |
| Build succeeds but publish returns 401 | Publisher credential missing/wrong/expired | Check secret injection, server ID, and auth flow |
| Publish returns 403 | Valid identity but missing add/deploy privilege | Verify role and hosted repository target |
| Publish returns 404 | Wrong URL, repository name, or context path | Get publish URL from Nexus UI/API and check reverse proxy |
| Publish to group/proxy rejected | Wrong endpoint selected | Use the hosted repository designated for publishing |
| Maven deploy does not use credentials | `distributionManagement` ID does not match `settings.xml` server ID | Match IDs exactly |
| npm install works, publish fails | Read token used instead of publisher token or wrong registry | Separate `.npmrc`/token and hosted target |
| Docker pull works, push fails | Only pull/read privilege or wrong push endpoint | Check hosted registry, bearer flow, and publisher role |
| CI read token can publish | Excessive role/group permissions or wrong secret used | Revoke/rotate token, audit group membership and pipeline scope |
| Publish succeeds but consumer cannot resolve | Missing metadata/asset, group does not include hosted, or client cache | Check component/assets and restore via group |
| Retry creates duplicate version or overwrites | Non-idempotent pipeline / repository allows redeploy | Check state before retry; keep releases immutable |
| Publish job cannot find output | Artifact not transferred between jobs or different path | Use CI artifact transfer and verify digest |

### 13.1. Resolution Procedure

1. Record the CI run ID, commit, package coordinate/version, and repository URL.
2. Identify whether the failure occurred during resolve, build, upload, or readback.
3. Verify the actual identity of each job; do not share tokens in logs.
4. Check whether read and write endpoints were mixed up.
5. Check privileges by hosted/group, format, and action.
6. Before retrying publish, search for partially written components/assets.
7. After fixing, run the build with the read identity and publish with the separate publisher identity.
8. Verify readback and checksum before allowing deploy/promote.

Do not fix 403 errors by granting admin permissions or wildcards. Do not put publisher secrets into a PR for a "quick test".

## 14. Lab Exercise: Separating Dependency Restore and Release Publish

**Scenario:** Project `payment-api` uses Maven. Nexus has the `maven-public` group, `maven-releases` hosted, and `maven-snapshots` hosted. CI currently uses a single account with both read and write permissions for all repositories.

### Task A — Redesign Permissions
1. Create service account `ci-dependency-reader` with only browse/read on `maven-public`.
2. Create `ci-release-publisher` with only deploy permission to `maven-releases`.
3. If there is a snapshot pipeline, create a separate identity/role for `maven-snapshots`.
4. Verify build/test jobs do not receive publisher secrets.
5. Verify pull requests from forks cannot access release secrets.

### Task B — Configure Maven
1. Configure the `maven-public` mirror in the settings used by the build job.
2. Declare `distributionManagement` with hosted releases/snapshots URLs.
3. Check that server IDs match repository IDs in Maven settings.
4. Generate temporary publisher settings in the protected release job.
5. Do not commit credentials or print settings to logs.

### Task C — Run the Pipeline and Verify
1. Run PR/build with the read identity; confirm dependency resolution succeeds.
2. Attempt to publish with the read identity and confirm it is denied.
3. Run a release tag through the protected job with the publisher identity.
4. Search for the component/version on `maven-releases`.
5. Re-download the JAR/POM and compare SHA-256 against the build output.
6. Use `maven-public` to perform a clean consumer resolve.
7. Record the build ID, commit SHA, GAV, digest, and approval result in the release record.

### Task D — Failure Testing
- Change the repository ID in settings to observe a credential mapping error.
- Use the publisher identity against an out-of-scope hosted repository and confirm it is denied.
- Simulate a missing POM artifact or failed output transfer between jobs.
- Perform a retry after a partial upload and verify the release is not overwritten.
- Confirm logs do not contain passwords, tokens, or Authorization headers.

### Acceptance Record

| Field | Value to Record |
| --- | --- |
| Nexus topology | Group, proxy, and hosted repositories |
| Read identity | Owner, role, repository scope |
| Publisher identity | Owner, hosted target, expiry/rotation |
| Client config | Maven mirror, distributionManagement, server ID |
| CI stages | Resolve, build, test, approve, publish, verify |
| Secret scope | Jobs/environments permitted to receive publisher secret |
| Positive tests | Dependency resolve, valid publish, readback |
| Negative tests | Read-only publish denied; wrong hosted publish denied |
| Artifact evidence | Coordinate/version, asset list, SHA-256 |
| Traceability | Commit, pipeline ID, approval, and release record |

### Self-Assessment Questions
1. Why do dependency resolution and artifact publication need different identities?
2. What roles do hosted, proxy, and group repositories play in a pipeline?
3. Why should Maven artifacts not be deployed to a group endpoint?
4. Which two problems do `mirrors` and `distributionManagement` solve?
5. Why must Maven `server/id` match the repository ID?
6. Which phases can `mvn deploy` execute before uploading?
7. Why must untrusted pull requests not receive publisher secrets?
8. Which endpoints should npm read tokens and publish tokens be bound to?
9. Why does a successful Docker pull not prove push is permitted?
10. How do you ensure the tested artifact is the exact artifact published?
11. What must readback verification check beyond HTTP success?
12. How must publish retries protect immutable releases?

## 15. Key Takeaways

- **Downloading dependencies is a read permission; publishing is a write permission.** Separate endpoints, identities, and stages to reduce the blast radius if a build job is compromised.
- Consumers normally resolve via group/proxy; publishers deploy to an assigned hosted repository. Do not treat a read endpoint as a write endpoint.
- For Maven, mirrors in settings serve resolution; `distributionManagement` specifies the deploy target; server IDs must match to pick up the right credentials.
- Separate read-only credentials from publisher secrets. PRs/forks and jobs running untrusted code must not receive publish credentials.
- Tests, scans, and approvals must complete before the protected publish job; inject publisher secrets only within the required job scope.
- After publishing, search for components/assets, re-download artifacts, and compare digests; HTTP upload success alone is not proof of a valid release.
- Keep releases immutable, handle retries with reconciliation, and store commit/build ID/version/digest and audit records for traceability.
- Depending on format, restore/pull and upload/push URLs differ; verify endpoints, privileges, and client flows on the actual Nexus instance.

## References

- [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html)
- [Sonatype — Nexus Repository Maven Plugin](https://help.sonatype.com/en/nexus-repository-maven-plugin.html)
- [Sonatype — Automation and REST API](https://help.sonatype.com/en/automation.html)
- [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Docker — Protect access to your registry](https://docs.docker.com/registry/deploying/)
