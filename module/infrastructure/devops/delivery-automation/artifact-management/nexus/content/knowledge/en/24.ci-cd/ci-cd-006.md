# Integrating Publishing Workflows with GitLab CI or Jenkins

> **Chapter:** CI/CD
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS
> **Scope:** Building pipelines that consume dependencies and publish artifacts to Sonatype Nexus Repository using GitLab CI/CD or Jenkins; managing credentials, build/test/scan, publishing, readback, and promotion.

## 1. Learning Objectives

After this lesson, you will be able to:
1. Distinguish the roles of GitLab/Jenkins and Nexus Repository in the build and release chain.
2. Design a CI flow that pulls dependencies from a Nexus group and publishes to a Nexus hosted repository.
3. Configure Maven repository credentials securely in GitLab CI and Jenkins Pipelines.
4. Organize pipelines into build, test, scan, publish, and verify stages.
5. Pass artifacts between jobs without rebuilding or confusing caches with release artifacts.
6. Separate consumer, publisher, and deployer permissions; use minimally scoped service identities.
7. Apply the same model to npm and Docker.
8. Diagnose authentication, authorization, TLS, repository routing, and version conflict errors.
9. Run end-to-end tests with the exact clients and store evidence for auditing.

**Principle:** CI runners build and test; Nexus hosted repositories store artifacts released by pipelines; Nexus groups provide a unified read endpoint over hosted/proxy repositories. GitLab/Jenkins manages orchestration and job credentials. Each component needs its own responsibilities, identity, and lifecycle.

## 2. Roles of GitLab/Jenkins and Nexus

| Component | Responsibilities | Should Not Be Used For |
| --- | --- | --- |
| GitLab CI/CD or Jenkins | Check out source, build/test, scan, approvals, triggers, and store pipeline evidence | Replacing a repository manager for all long-term dependencies |
| Nexus hosted | Receive internal artifacts/versions, serve releases to consumers | Acting as an upstream proxy endpoint |
| Nexus proxy | Cache dependencies from remote registries/repositories | Receiving publishes like hosted |
| Nexus group | Read endpoint aggregating multiple hosted/proxy repos of the same format | Default publish target |
| CI cache | Speed up jobs with downloaded dependencies | Durable release storage |
| CI job artifacts | Pass outputs between jobs/stages or store reports per CI retention | Replacing a package repository for cross-project dependencies |

GitLab has its own Package Registry. This lesson covers publishing artifacts to **Nexus Repository**; do not confuse GitLab Package Registry URLs/credentials with Nexus. GitLab job artifacts, caches, and package registries have different lifecycles.

### 2.1. Reference Flow

```mermaid
flowchart TD
    SCM[Git source and tag] --> PIPE[GitLab CI or Jenkins]
    PIPE --> RESOLVE[Resolve dependencies from Nexus group]
    RESOLVE --> BUILD[Build once]
    BUILD --> TEST[Unit/integration tests]
    TEST --> SCAN[Security, license, SBOM and policy]
    SCAN --> APPROVE{Release approved?}
    APPROVE -->|No| STOP[Fail and retain evidence]
    APPROVE -->|Yes| PUB[Publish to Nexus hosted]
    PUB --> READ[Read back through Nexus group/hosted]
    READ --> VERIFY[Verify version, checksum and metadata]
    VERIFY --> PROMOTE[Promote or deploy approved release]
```

In this model, dependency resolution reads from the group, while publishing writes to hosted. For promotion through staging/release, use separate repositories or an organization-supported release process. Do not write to a group simply because consumers use the group URL.

### 2.2. Separating Endpoints

Maven example:

```text
Resolve:
https://nexus.example.internal/repository/maven-public/

Publish snapshot:
https://nexus.example.internal/repository/maven-snapshots/

Publish release:
https://nexus.example.internal/repository/maven-releases/
```

Examples are placeholders. Replace them with repository URLs provided by your administrator. Maven group/repository IDs in `settings.xml` must align with project configuration and Nexus permissions.

## 3. Preparing Nexus Before Connecting CI

### 3.1. Repository Topology

For Maven projects, prepare:

| Repository | Type | Use in Pipeline |
| --- | --- | --- |
| `maven-central-proxy` | Proxy | Cache public dependencies from upstream |
| `maven-internal-hosted` | Hosted | Publish internal releases per team/policy |
| `maven-snapshots-hosted` | Hosted | Publish snapshots if required by workflow |
| `maven-public` | Group | Dependency resolution endpoint for developers/CI |

Groups should contain only reviewed members. Member ordering/priority and metadata behavior can affect resolution; check for collisions between internal and public components.

### 3.2. Credentials and Roles

Create a service identity for each purpose:

| Identity | Endpoint | Permissions |
| --- | --- | --- |
| `ci-dependency-reader` | `maven-public` group | Browse/read |
| `ci-snapshot-publisher` | `maven-snapshots-hosted` | Add/publish and read if needed |
| `ci-release-publisher` | `maven-internal-hosted` | Add/publish per release policy |
| `deploy-reader` | approved repository/group | Read |

Do not use admin credentials in pipelines. Do not share the same publisher identity across all projects if the blast radius needs to be isolated by team or workload.

### 3.3. Checking Endpoints and TLS

Before running the pipeline:

1. Verify DNS/hostname/port from the runner network.
2. Verify the certificate SAN and chain are trusted by runners.
3. Test Nexus repository endpoints using the appropriate client.
4. Test login/resolution using the read identity.
5. Test publishing a test artifact using the publisher identity in a lab repository.
6. Read back the artifact using the consumer identity.

Do not disable TLS verification with `-k`, `ignore-certificate`, or insecure registries just to get a pipeline through. Properly install internal CAs into runner images/hosts.

## 4. Maven: Project and settings.xml Configuration

### 4.1. Declare Publish Repositories in pom.xml

Example Maven project publishing snapshots and releases:

```xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.internal/repository/maven-internal-hosted/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.internal/repository/maven-snapshots-hosted/</url>
  </snapshotRepository>
</distributionManagement>
```

Set URLs and repository IDs per organizational policy. `distributionManagement` defines the Maven deploy target; it does not determine where Maven downloads dependencies.

### 4.2. Configure Dependency Resolution

In Maven `settings.xml`, a mirror can route repository requests through the Nexus group:

```xml
<settings>
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

Mirror policies require careful review if there are special repositories, plugin repositories, or sources that must be accessed separately. Maven settings are usually supplied via CI secret/config files; never commit credentials into repository source.

### 4.3. Credentials in settings.xml

Maven matches `<server><id>` against the repository/mirror/server ID in use. Template example:

```xml
<settings>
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

Credentials must be injected from the CI secret store into environment variables or a temporary file with restricted permissions. Maven password encryption can be used where supported by the version; local encryption does not replace a secret manager in pipelines.

### 4.4. Build and Deploy

Example commands:

```bash
mvn -B -s .ci/settings.xml clean verify
mvn -B -s .ci/settings.xml deploy
```

`deploy` typically runs lifecycle phases up to deployment and publishes artifacts per `distributionManagement`. Run it only on approved branches/tags/release conditions. Never run publish on every merge request with release credentials.

## 5. GitLab CI/CD: Sample Maven Pipeline

GitLab defines jobs/stages in `.gitlab-ci.yml`. Jobs execute on Runners; variables, caches, and artifacts are distinct mechanisms. Below is an illustrative Maven pipeline.

### 5.1. CI Variables

In the GitLab project/group, create appropriate protected/masked variables:

| Variable | Meaning | Protection |
| --- | --- | --- |
| `NEXUS_URL` | Nexus hostname | Can be a regular variable |
| `NEXUS_USER` | Publisher service username | Protected; masked if appropriate |
| `NEXUS_PASSWORD` | Publisher credential | Protected/masked/hidden per GitLab version |
| `MAVEN_SETTINGS_XML` | Config file or secret file if supported by runner | Protected secret file |

Do not put secrets into `.gitlab-ci.yml`, Docker build args, commits, or artifacts. Restrict which jobs can use protected variables via protected branches/tags and runner trust.

### 5.2. Sample .gitlab-ci.yml

```yaml
image: maven:3.9-eclipse-temurin-21

stages:
  - verify
  - publish

variables:
  MAVEN_OPTS: "-Dmaven.repo.local=$CI_PROJECT_DIR/.m2/repository"

cache:
  key: "maven-$CI_COMMIT_REF_SLUG"
  paths:
    - .m2/repository/

verify:
  stage: verify
  script:
    - mvn -B -s .ci/settings.xml clean verify
  artifacts:
    when: always
    expire_in: 7 days
    paths:
      - target/surefire-reports/
      - target/failsafe-reports/

publish_release:
  stage: publish
  rules:
    - if: '$CI_COMMIT_TAG'
  script:
    - test -n "$NEXUS_USER"
    - test -n "$NEXUS_PASSWORD"
    - mvn -B -s .ci/settings.xml deploy
  environment:
    name: nexus-release
```

This is a skeleton and needs adaptation:

- `.ci/settings.xml` must be created from a secret file or safe template; it must not contain literal credentials.
- `distributionManagement` in the project must point to the correct hosted release repository.
- If `settings.xml` is supplied via a GitLab file variable, the variable normally holds a file path; pass that path to `-s`.
- Use `rules`/protected tags to restrict the publish job.
- Add tests, SBOM/SCA, policy evaluation, approvals, and readback per release policy.
- Do not use the `latest` image tag in runners if build reproducibility is required; pin image versions or digests per policy.

### 5.3. Secret File Variable Pattern

GitLab can provide file-type CI/CD variables. One approach is storing a credential-free settings template in the repo and generating runtime settings from secret variables:

```bash
set +x
install -d -m 700 "$CI_PROJECT_DIR/.ci-runtime"
umask 077
envsubst < .ci/settings.template.xml > "$CI_PROJECT_DIR/.ci-runtime/settings.xml"
mvn -B -s "$CI_PROJECT_DIR/.ci-runtime/settings.xml" clean verify deploy
rm -f "$CI_PROJECT_DIR/.ci-runtime/settings.xml"
```

Use `envsubst` only if the runner image has it installed and the template does not allow unintended variables to be interpolated. With a secret file variable, use the path provided by GitLab directly. Set `set +x` to prevent shell tracing; ensure cleanup even on job failure using traps/runner isolation.

### 5.4. Job Tokens and Nexus Credentials Are Different

`CI_JOB_TOKEN` is a token generated by GitLab for a job and is used with supported GitLab resources. Do not assume Nexus accepts this token. When publishing to Nexus, use Nexus service credentials or a federation/token mechanism explicitly configured and supported on the Nexus instance itself.

GitLab Job Tokens are scoped to the job runtime, with permissions depending on the triggering user and project allowlists. They are not a direct replacement for Nexus publisher users.

### 5.5. Cache, Artifacts, and Nexus

| Mechanism | Used For | Example |
| --- | --- | --- |
| GitLab cache | Speeding up between pipelines/jobs | Maven local repository `.m2/repository` |
| GitLab job artifacts | Passing outputs/reports between stages or short-term retention | JUnit XML, test reports, build outputs needed by later jobs |
| Nexus hosted | Long-term packages/versions consumed by other projects | Maven releases, npm packages, Docker images |

Caching is strictly an optimization and may be absent in subsequent jobs. Do not treat cache as sole proof that dependencies were downloaded from Nexus; use a clean cache to test endpoints.

## 6. Jenkins: Sample Maven Pipeline

Jenkins uses a `Jenkinsfile` to define pipelines. Credentials are stored in the Jenkins Credentials store and referenced via `credentialsId`; never write usernames/passwords directly into a `Jenkinsfile`.

### 6.1. Preparing Credentials

1. Open Manage Jenkins → Credentials.
2. Select a store/domain scoped appropriately to the folder/job.
3. Create a Username with password credential for the Nexus publisher.
4. Assign a clear ID, e.g., `nexus-maven-publisher`.
5. Restrict which Pipeline items can access the credential.
6. Create a separate read-only credential for dependency resolution if policy requires.

Use global credentials only when truly needed by many jobs; prefer folder/item scoping to limit the blast radius.

### 6.2. Sample Jenkinsfile

```groovy
pipeline {
  agent { label 'linux-maven' }

  options {
    timestamps()
    disableConcurrentBuilds()
  }

  stages {
    stage('Verify') {
      steps {
        withCredentials([usernamePassword(
          credentialsId: 'nexus-maven-reader',
          usernameVariable: 'NEXUS_READ_USER',
          passwordVariable: 'NEXUS_READ_PASSWORD'
        )]) {
          sh '''
            set +x
            mvn -B -s .ci/settings.xml clean verify
          '''
        }
      }
    }

    stage('Publish') {
      when { buildingTag() }
      steps {
        withCredentials([usernamePassword(
          credentialsId: 'nexus-maven-publisher',
          usernameVariable: 'NEXUS_PUBLISH_USER',
          passwordVariable: 'NEXUS_PUBLISH_PASSWORD'
        )]) {
          sh '''
            set +x
            mvn -B -s .ci/settings.xml deploy
          '''
        }
      }
    }
  }

  post {
    always {
      junit allowEmptyResults: true, testResults: 'target/surefire-reports/*.xml'
      archiveArtifacts allowEmptyArchive: true, artifacts: 'target/*.jar'
    }
  }
}
```

This `Jenkinsfile` is a structural example. `.ci/settings.xml` must pick up credentials in runtime scope; the example only illustrates bound variables without auto-generating Maven settings. Generate temporary files from a template via shell inside `withCredentials`, set `umask 077`, delete after the job, and never echo contents.

### 6.3. Why Use Single-Quoted Shell Scripts?

Jenkins recommends using single-quoted Groovy strings for `sh` so the shell expands environment variables. Using Groovy GStrings to interpolate secrets before invoking the shell can expose secrets in process arguments or logs/debug output.

Credential masking is only a risk-mitigation layer; it does not replace restricted permissions and runner isolation. Someone with permission to edit a pipeline can intentionally read credentials. Do not run untrusted pull request jobs on agents authorized to use publisher secrets.

### 6.4. Pipeline Maven Plugin and Sonatype Platform Plugin

Jenkins has plugins related to Maven and Sonatype. The Pipeline Maven Integration Plugin provides `withMaven` and can manage Maven settings via Config File Provider. The Sonatype Platform Plugin for Jenkins lets you configure Nexus servers/credentials and connect from pipelines per plugin documentation.

Choose plugins based on use case and compatibility with Jenkins/Nexus versions:

- For standard Maven deploys, Maven `distributionManagement` and `settings.xml` are usually sufficient.
- For release orchestration or Sonatype Lifecycle evaluation, check supported Sonatype plugins/CI integrations.
- For uploading artifacts not following Maven layout, use an appropriate uploader/API; verify plugin version, repository format, and maintenance status.

Do not install a plugin just because its name contains "Nexus"; third-party plugins have their own maintenance, permissions, and credential behaviors.

## 7. Sonatype Lifecycle in GitLab/Jenkins Pipelines

Publishing to Nexus and policy evaluation with Lifecycle are two separate steps:

- Nexus Repository receives and distributes artifacts.
- Lifecycle evaluates dependencies/applications at the integrated CI stage.
- Repository Firewall controls new components entering through proxy repositories if entitlement/configuration is present.

Sonatype provides dedicated integrations for GitLab CI and Jenkins. GitLab integration has Docker images/pipeline components per current documentation; Jenkins has the Sonatype Platform Plugin. Verify license, plugin/image version, supported platforms, application ID, and IQ Server compatibility before adding gates.

Example GitLab Sonatype pipeline image (illustrative; pin version per compatibility matrix):

```yaml
evaluate:
  stage: verify
  image: sonatype/gitlab-nexus-iq-pipeline:<version-pinned>
  script:
    - echo "Run Sonatype policy evaluation using the documented component inputs"
```

This is only a structural placeholder, not a complete integration configuration. Use the current GitLab CI Component or Sonatype setup guide to pass the application ID, server URL, token, and build artifacts properly. Do not invent undocumented variables/flags.

### 7.1. Gates and Exceptions

Pipelines need clear definitions for:

1. Which stage runs evaluation: merge request, main branch, tag/release, or schedule.
2. Which policies fail the build and which thresholds only warn.
3. Who is authorized to approve waivers/exceptions?
4. Do waivers have scope, rationale, and expiry?
5. Which build/commit are reports/evaluation IDs stored with?
6. Which components were quarantined by Firewall prior to build?

Do not use `allow_failure` or `|| true` to bypass security gates without an approved exception.

## 8. Integrating npm and Docker

### 8.1. npm

Consumers use the npm group registry:

```text
https://nexus.example.internal/repository/npm-group/
```

Publishers use the npm hosted registry:

```text
https://nexus.example.internal/repository/npm-internal/
```

CI configures `.npmrc` with the registry URL and auth token from a secret variable/file. Do not commit `_authToken` to the repository. Package scopes like `@acme` can be mapped separately if required by policy.

Runtime configuration example:

```bash
npm config set registry "$NEXUS_NPM_GROUP_URL"
npm ci
npm publish --registry "$NEXUS_NPM_HOSTED_URL"
```

This is a command skeleton; authentication must be configured beforehand using a temporary `.npmrc` and a token format supported by Nexus. `npm ci` uses the lockfile and fits CI; `npm publish` runs only in release jobs with protected credentials.

### 8.2. Docker

Consumers pull from a Docker group; publishers push to a Docker hosted repository. The registry endpoint may be a hostname/port connector or reverse-proxy routing depending on Nexus setup.

```bash
printf '%s' "$NEXUS_DOCKER_TOKEN" | docker login "$NEXUS_DOCKER_HOST" \
  --username "$NEXUS_DOCKER_USER" --password-stdin

docker build -t "$NEXUS_DOCKER_HOST/platform/service:$RELEASE_VERSION" .
docker push "$NEXUS_DOCKER_HOST/platform/service:$RELEASE_VERSION"
docker logout "$NEXUS_DOCKER_HOST"
```

Tokens must come from a secret manager and have push permission only on the specific hosted repository. Pin base images by digest if reproducibility is required; store the manifest digest returned by the registry and deploy by approved digest.

### 8.3. Do Not Mix Credentials Across Ecosystems

Maven, npm, and Docker have different client configs and auth semantics. Separate credentials/roles by repository format or workload. A Docker token cannot automatically be used for npm; Maven read permission does not prove Docker pull works.

## 9. Release Pipelines and the Build-Once Principle

### 9.1. Build Once

Build/test/scan a single candidate artifact. After scanning and approval, publish that exact tested output. If rebuilding is unavoidable, require reproducible builds and verify digests/metadata to prove the output has not changed.

Do not let a build job create a JAR, a scan job scan different sources, and a publish job run `mvn deploy` to rebuild uncontrollably.

### 9.2. Versioning

Choose versions per release convention:

- Snapshot/dev versions for development branches;
- Immutable release versions per policy;
- RC/candidate versions for staging;
- Commit/build IDs for traceability;
- Digests/checksums to identify bytes.

Do not reuse release versions if repository policy treats releases as immutable. Git tags, Maven versions, and Docker tags must map back to the same release record.

### 9.3. Promotion

Possible implementations:

- Separate snapshot and release hosted repositories;
- Use staging repositories/release workflows if available in your organization;
- Use repository-specific roles so publishers write only to the appropriate staging or release repo;
- Deploy approved digests/versions;
- Do not manually copy artifacts and alter metadata without preserving checksums/provenance.

Specific Nexus editions/plugins and promotion workflows may vary; use only features present in your deployment.

### 9.4. Readback and Verification

After publishing:

1. Verify the artifact appears in the correct hosted repository.
2. Re-download using a read-only identity from the hosted/group endpoint.
3. Verify version, POM/package metadata, checksums, or Docker digest.
4. Run smoke/integration tests with the re-downloaded artifact if release risk requires it.
5. Record the Nexus repository, component coordinates, digest, CI run, commit, and approver.

HTTP upload success alone is not enough to conclude a release is usable.

## 10. Credential and Runner Security

### 10.1. GitLab

- Use protected variables for release secrets and protected tags/branches;
- Use masked/hidden or external secrets per GitLab version/policy;
- Restrict who can edit pipelines running on protected runners;
- Do not let untrusted merge request jobs access publisher credentials;
- Separate read and publish credentials;
- Use ephemeral runners or clean workspaces/credential files;
- Do not place secrets in caches or job artifacts.

GitLab `CI_JOB_TOKEN` is scoped to specific GitLab resources; do not assume it works as a Nexus credential. When using GitLab tokens to access other GitLab resources, check allowlists and fine-grained permissions.

### 10.2. Jenkins

- Store secrets in the Jenkins Credentials store;
- Restrict credentials by folder/item scope;
- Use `withCredentials` and single-quoted shell steps;
- Turn off shell tracing (`set +x`) around secret operations;
- Do not run trusted credentials on nodes shared with untrusted jobs;
- Do not print environments or debug output containing secrets;
- Delete temporary files and keep workspaces/agents clean;
- Review who can configure Jenkinsfiles/jobs and who can read credentials.

Masking is not a security boundary. Users authorized to run arbitrary Pipelines on an agent can generally use any credential bound into the job scope.

### 10.3. Nexus Side

- Do not grant repository admin to CI publishers;
- Do not use admin accounts to run builds;
- Separate publishers by team/repository;
- Rotate and revoke credentials when pipelines/runners change;
- Monitor upload/delete events;
- Restrict runner network access to required repository endpoints;
- Verify TLS CAs on runners.

## 11. CI Cache, Dependency Cache, and Artifact Retention

### 11.1. Dependency Caching

Maven local repositories, npm caches, or Docker layer caches can speed up builds. Caches should be keyed by lockfile/build tool/branch where needed and never treated as the sole trusted artifact source.

Stale caches can prevent builds from contacting Nexus; when investigating mirrors/proxies or permissions, run with a clean cache to confirm actual request paths.

### 11.2. Job Artifacts

GitLab job artifacts are normally used to pass files/reports to downstream stage jobs and have expirations. Jenkins `archiveArtifacts` saves files attached to builds per Jenkins retention policy. They are suited for logs, test reports, SBOMs, temporary build outputs, or run evidence.

### 11.3. Nexus Retention

Nexus retains packages/versions for many pipelines and consumers. Cleanup policies should be based on repository type, snapshot age, release immutability, usage, retention/rollback needs, and legal holds. Do not delete releases just because CI job artifacts expired.

### 11.4. Data to Retain for Releases

- Component coordinates/version;
- Repository name and URL;
- SHA-256/SHA-512 or manifest digest;
- Git commit/tag and CI build/run ID;
- Build/test/scan reports;
- SBOM/provenance/attestation if applicable;
- Approver/waiver/change record;
- Runtime configuration or toolchain versions needed for reproduction.

## 12. Troubleshooting GitLab/Jenkins ↔ Nexus

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Maven 401 | Wrong credentials, settings server ID mismatch | Check secrets, `<server><id>`, auth realm |
| Maven 403 | Missing add/publish privilege or wrong hosted repo | Check Nexus role and `distributionManagement` URL |
| Maven 401/403 only on release tag | Protected variable not granted to ref or job runs as another identity | Check protected tags/branches and runner context |
| Maven resolves from Internet | Mirror not applied or direct endpoint used | Check settings mirror, plugin repositories, and logs |
| Upload succeeds but artifact missing | Published to another hosted repo or different version/path | Read pipeline URL, Nexus component search |
| Release version rejected | Redeploy policy / immutable release | Create a new version; do not overwrite release |
| npm 401/403 | Wrong `.npmrc` scope/token/path or missing publish role | Check registry URL and auth path |
| Docker login succeeds, push denied | Read-only role or wrong hosted connector | Check namespace, endpoint, and publisher privileges |
| Docker x509 error | Runner does not trust CA or hostname mismatch | Install CA and verify SAN |
| Jenkins secret appears in logs | Groovy interpolation or shell tracing | Use single-quoted `sh`, `set +x`, rotate if exposed |
| GitLab secret missing in job | Ref not protected or wrong variable scope/environment | Check protected refs and variable scope |
| CI uses stale dependency cache | Overly broad or stale cache key | Clean cache, key by lockfile/toolchain |
| 502/504/413 on upload | Reverse proxy timeout/body limit | Proxy/Nexus logs, request size, timeout |
| CI succeeds but CD cannot pull | Deployer uses different endpoint/identity or artifact unpromoted | Test readback with deploy identity |
| Jenkins plugin cannot find repository | Wrong server config/ID/credentials or plugin compatibility | Test connection, plugin version, and server ID |

### 12.1. Isolation Procedure

1. Identify job, stage, runner/agent, identity, and endpoint.
2. Check DNS/TLS/TCP from the runner itself.
3. Distinguish 401 authentication from 403 authorization.
4. Identify the target repository: hosted, proxy, or group.
5. Check client configuration (`settings.xml`, `.npmrc`, Docker auth).
6. Use a clean cache to test resolve/read.
7. Verify component/version/digest in Nexus.
8. Correlate Nexus audit logs with CI job ID and timestamp.
9. Rotate credentials if exposure is suspected; never copy secrets into tickets.

## 13. Lab Exercise: Publishing Maven Artifacts from GitLab CI and Jenkins

### Lab Prerequisites

- Lab Nexus with a Maven hosted release and group read endpoint;
- GitLab project or Jenkins folder/pipeline;
- Small Maven project with unit tests;
- Separate CI reader and CI publisher identities;
- HTTPS endpoint with a CA trusted by runners;
- Test artifact version that does not yet exist.

Do not use production publisher credentials or real release coordinates in the lab.

### Step A — Prepare Nexus

1. Create/obtain `maven-releases-lab` hosted and `maven-public-lab` group.
2. Create `ci-reader-lab` with browse/read on the group.
3. Create `ci-publisher-lab` with publish permission to hosted.
4. Verify the consumer cannot publish and the publisher cannot delete/admin.

### Step B — Prepare Maven Project

1. Declare a unique version, e.g., `1.0.0-ci.1` per team version rules.
2. Declare `distributionManagement` pointing to lab hosted.
3. Prepare a settings template with matching IDs.
4. Run `mvn clean verify` locally using the group endpoint.

### Step C — GitLab

1. Create protected variables/file secrets per project policy.
2. Add a verify job running on a trusted runner.
3. Add a publish job running only on protected tags.
4. Publish the artifact to lab hosted.
5. Check reports, logs, and absence of secrets.

### Step D — Jenkins

1. Create Jenkins Credential IDs for reader and publisher.
2. Scope credentials to the pipeline folder.
3. Create a `Jenkinsfile` with verify and publish stages.
4. Bind credentials with `withCredentials` and run shell without echoing.
5. Publish the same test version to lab hosted.

Do not run both publishers concurrently with the same version if Nexus release policy forbids redeploys.

### Step E — Readback

1. Use a clean consumer identity to download the artifact from the lab group.
2. Verify Maven coordinates, version, and checksum.
3. Run a smoke test or install the package in a consumer project.
4. Record the GitLab pipeline ID/Jenkins build number, commit, and Nexus component reference.

### Step F — Negative Tests

| Test | Expected |
| --- | --- |
| Reader deploys artifact | Denied |
| Publisher publishes to out-of-scope hosted | Denied |
| Publisher deletes component | Denied by default |
| Unprotected branch publishes release | Job does not run or credential not granted |
| Invalid TLS CA | Client refuses connection |

### Results Sheet

| Item | GitLab | Jenkins | Evidence |
| --- | --- | --- | --- |
| Dependency resolve via group | PASS/FAIL | PASS/FAIL | Job/build log |
| Unit tests | PASS/FAIL | PASS/FAIL | JUnit report |
| Publish to hosted | PASS/FAIL | PASS/FAIL | Nexus component |
| Readback as consumer | PASS/FAIL | PASS/FAIL | Maven resolve |
| No credential exposure | PASS/FAIL | PASS/FAIL | Log review |
| Negative permission tests | PASS/FAIL | PASS/FAIL | HTTP/Nexus audit |
| Digest/checksum match | PASS/FAIL | PASS/FAIL | Hash/release record |

**Passing criteria:** both GitLab and Jenkins resolve via group, test, and publish to hosted with separate credentials; consumer readback succeeds; releases run only from protected refs; no secrets appear in logs; negative tests are denied.

## 14. Production Checklist

- [ ] Nexus hosted/proxy/group repositories are configured and confirmed by owners.
- [ ] Resolve endpoints and publish endpoints are separated.
- [ ] CI reader and publisher identities are separated with least privilege.
- [ ] GitLab protected refs/variables or Jenkins credential scopes are configured.
- [ ] Untrusted jobs cannot use publisher secrets.
- [ ] TLS CAs/hostnames are trusted by runners.
- [ ] Maven settings IDs match POM repository IDs.
- [ ] Publish runs only after tests/security gates/approval.
- [ ] Build once and publish the exact tested candidate.
- [ ] Release versions are not overwritten outside policy.
- [ ] npm/Docker use the right endpoints, auth, and repository formats.
- [ ] GitLab cache/artifacts are distinguished from Nexus release artifacts.
- [ ] Cache-miss test confirms actual requests reach Nexus.
- [ ] Readback with deploy/consumer identity after publishing.
- [ ] Digests/checksums/SBOM/provenance are stored with release evidence.
- [ ] Logs mask secrets; no credentials stored in workspaces/artifacts.
- [ ] Cleanup/retention retains artifacts needed for releases/rollbacks.
- [ ] Nexus audits correlate with CI run/build IDs.
- [ ] Rollback, credential rotation, and incident runbooks are in place.

## 15. References

Cross-check against your running GitLab/Jenkins/Nexus and plugin versions:

1. [GitLab — CI/CD Jobs](https://docs.gitlab.com/ci/jobs/): job/stage structure and job execution.
2. [GitLab — CI/CD Job Token](https://docs.gitlab.com/ci/jobs/ci_job_token/): scope, lifetime, and permissions of `CI_JOB_TOKEN`.
3. [GitLab — Caching](https://docs.gitlab.com/ci/caching/): dependency caching and differences from job artifacts.
4. [GitLab — Job Artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/): passing artifacts between jobs/stages and retention.
5. [Sonatype — CI/CD Pipelines for GitLab CI](https://help.sonatype.com/en/ci-cd-pipelines---sonatype-for-gitlab-ci.html): Sonatype policy evaluation in GitLab.
6. [Sonatype — Sonatype for GitLab CI](https://help.sonatype.com/en/sonatype-for-gitlab-ci.html): CI components and integration setup.
7. [Jenkins — Using Credentials](https://www.jenkins.io/doc/book/using/using-credentials/): storing credentials and scopes.
8. [Jenkins — Credentials Binding](https://www.jenkins.io/doc/pipeline/steps/credentials-binding/): `withCredentials` and secret expansion.
9. [Jenkins — Using a Jenkinsfile](https://www.jenkins.io/doc/book/pipeline/jenkinsfile/): Pipelines and credential usage.
10. [Jenkins — Pipeline Maven Integration](https://www.jenkins.io/doc/pipeline/steps/pipeline-maven/): `withMaven` and Maven settings.
11. [Sonatype — Nexus Platform Plugin for Jenkins](https://help.sonatype.com/en/nexus-platform-plugin-for-jenkins.html): connecting Jenkins to Nexus Repository.
12. [Sonatype — Nexus Repository Help](https://help.sonatype.com/en/): repository configuration, Maven clients, and deployment policies.

## 16. Summary

GitLab CI/CD and Jenkins can implement the same release flow: fetch source, resolve dependencies via a Nexus group, build/test/scan, publish artifacts to Nexus hosted, and re-download with a consumer identity for verification. The orchestrator provides jobs, secret bindings, and evidence; Nexus provides versioned artifact endpoints, policies, and independent lifecycles.

A secure pipeline separates read/publish identities, locks publishing to protected tags/release approvals, keeps secrets out of source/logs, builds one tested candidate, and verifies readback/digests. GitLab caches/job artifacts do not replace a Nexus package repository; GitLab Job Tokens are also not Nexus credentials by default. When applied to Maven, npm, or Docker, the right client configs, endpoints, and permissions must be used. A PoC succeeds only when both GitLab and Jenkins can resolve, test, publish, and read back with proper identities without exposing secrets.
