# Tag-Based Pipelines with Project Versioning Conventions

This lesson belongs to the **Releases and Rollbacks** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module teaches practical GitLab CI/CD pipeline design using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate safe software delivery.

A regular pipeline can run whenever a developer pushes a commit or creates a merge request. A release pipeline usually needs a clearer signal: the project has decided to create a new version and bind that version to a specific commit. A Git tag is commonly used as this signal. When a tag is pushed to GitLab, a tag pipeline can validate the versioning convention, build the exact commit, run tests, publish a package/image, and create release metadata.

The tag convention must be consistent with the version in source code and the package registry. If the tag is `v2.4.1` while the Maven/npm package carries version `2.4.0`, users may download the wrong version or fail to trace the released binary. This lesson explains how to organize stable and prerelease tags, detect tag pipelines, validate versions, protect tag creation permissions, and maintain traceability between source commits, artifacts, and released products.

## 1. Why Use Git Tags to Trigger Release Pipelines?

A branch represents an evolving line of development. A tag represents a specific point in Git history, such as version `v2.4.1`. When a tag is created and pushed, GitLab can run a pipeline on the commit the tag points to.

Typical release flow:

```mermaid
flowchart TD
    A[Merge changes into release branch] --> B[Decide version]
    B --> C[Create Git tag]
    C --> D[Tag pipeline]
    D --> E[Validate tag and version]
    E --> F[Build exact commit]
    F --> G[Test artifact]
    G --> H{Quality gate passed?}
    H -- No --> I[Halt release and fix issues]
    H -- Yes --> J[Publish package or image]
    J --> K[Generate release notes]
    K --> L[Deploy with approval]
```

Tag pipelines offer several advantages:

- Pinpoint the specific commit selected for release.
- Separate release work from pipelines that validate every branch commit.
- Use the tag name as the version for packages, images, and release notes.
- Easily trace a published package back to its source commit.
- Restrict release permissions using protected tags and protected environments.
- Support redeployment or rollback using known versions.

A tag does not contain a binary itself. It is merely a Git reference pointing to a commit. The pipeline must still build, test, and publish the product, then store metadata linking the package to the tag and commit.

## 2. Designing a Project Versioning Convention

Before configuring `.gitlab-ci.yml`, the team needs to agree on how tags are named. A common convention is Semantic Versioning (SemVer):

```text
vMAJOR.MINOR.PATCH
```

For example:

| Component | When to Increment | Example from `v2.4.1` |
| --- | --- | --- |
| MAJOR | Incompatible changes to the public API contract or documented usage | `v3.0.0` |
| MINOR | Backwards-compatible feature additions | `v2.5.0` |
| PATCH | Backwards-compatible bug fixes | `v2.4.2` |

SemVer is a convention for communicating compatibility. It is only useful when the team applies it consistently and clearly defines the scope of the product's public API. Avoid incrementing versions arbitrarily by build count if consumers rely on understanding compatibility guarantees.

### Stable and Prerelease

A version can include a prerelease suffix:

```text
v2.5.0-alpha.1
v2.5.0-beta.2
v2.5.0-rc.1
v2.5.0
```

`alpha`, `beta`, and `rc` represent stages before a stable release. Under SemVer, a prerelease has lower precedence than the corresponding stable version. For example, `2.5.0-rc.1` orders lower than `2.5.0`.

A policy might look like:

- `vX.Y.Z-alpha.N`: internal experimental build.
- `vX.Y.Z-beta.N`: beta build for QA teams or early testers.
- `vX.Y.Z-rc.N`: release candidate, pending completion of quality gates.
- `vX.Y.Z`: stable release intended for production consumers.

Do not publish prereleases into the same stable channel/version if the package manager or consumers cannot distinguish them. You can use package versions with prerelease suffixes, separate registry channels, or dedicated repositories according to project policy.

### Conventions by Product Type

| Product | Example Convention | What to Keep Consistent |
| --- | --- | --- |
| Java/Maven library | Git tag `v2.4.1`, Maven version `2.4.1` | Strip the `v` prefix when inserting into Maven coordinates |
| npm package | Git tag `v2.4.1`, `package.json` version `2.4.1` | Package manager uses the version without `v` |
| Generic package | Package name `my-app`, version `2.4.1` | Files in the registry are tied to the exact tag version |
| Container image | Tag `2.4.1`, optionally also tagged with commit SHA | Record the immutable digest of the published image |
| Multi-module application | Repository tag `v2.4.1` or per-module versions per policy | Clarify whether a tag represents the whole monorepo or a single component |

If a project already has its own versioning convention, the pipeline must follow that convention. Do not switch to SemVer or add a `v` prefix simply because a CI example uses that naming style.

## 3. Creating and Managing Git Tags

Release tags should be created from commits that have passed code review and quality gates. With an annotated tag, Git stores a tag message, creator, and timestamp; a signed tag can add signature verification if the project has established trusted keys.

Example creating an annotated tag:

```bash
git checkout main
git pull --ff-only origin main
git tag -a v2.4.1 -m "Release v2.4.1"
git push origin v2.4.1
```

The commands above create a tag pointing to the current commit on `main`, then push the tag to GitLab. Before running them, confirm that the current commit is the intended release commit and that the version has not been used yet.

If the project requires signed tags and GPG signing is configured:

```bash
git tag -s v2.4.1 -m "Release v2.4.1"
git verify-tag v2.4.1
git push origin v2.4.1
```

Signed tags are only useful when the system has a process for managing and verifying trusted public keys. Having a signed tag does not itself prove that the code was reviewed or tested.

### Protecting Release Tags

In GitLab, configure protected tags with an appropriate pattern, such as `v*`, to restrict which roles can create tags matching the pattern. Permission to create release tags should belong to maintainers or an authorized release process.

Several principles:

- Only create stable tags from commits that have been merged and approved.
- Restrict who has permission to create protected tags.
- Do not move an already-published tag to a different commit.
- Do not delete and recreate the same tag name to replace a binary without a clear audit process.
- Record the tag, commit SHA, pipeline ID, and package digest.
- If a bug is found after release, create a new patch version instead of modifying the contents of an old tag.

Protected tags restrict who can create or update tags via GitLab permissions; they do not replace package registry immutability policies or release signing/verification processes.

## 4. Detecting Tag Pipelines in GitLab CI

GitLab provides predefined variables to distinguish tag pipelines from branch pipelines:

| Variable | Meaning | Notes |
| --- | --- | --- |
| `CI_COMMIT_TAG` | Name of the tag that triggered the pipeline | Set only in tag pipelines |
| `CI_COMMIT_SHA` | Commit SHA the pipeline is running on | The commit the tag points to |
| `CI_COMMIT_REF_NAME` | Current ref name | Tag name in tag pipelines, branch name in branch pipelines |
| `CI_COMMIT_REF_PROTECTED` | Whether the ref is protected | Can be used to restrict publish/deploy jobs |
| `CI_PIPELINE_SOURCE` | Source that triggered the pipeline | For normal tag pushes, typically `push` |
| `CI_COMMIT_BRANCH` | Branch name in branch pipelines | Not set in tag pipelines; do not use this variable to detect tags |

Common condition to detect a tag:

```yaml
release-job:
  rules:
    - if: '$CI_COMMIT_TAG'
  script:
    - echo "Release tag: $CI_COMMIT_TAG"
    - echo "Commit: $CI_COMMIT_SHA"
```

Use `CI_COMMIT_TAG` to identify tag pipelines. `CI_PIPELINE_SOURCE == "push"` only indicates the pipeline was created by a push event; it does not distinguish branch pushes from tag pushes. In addition, `CI_COMMIT_BRANCH` has no value in tag pipelines, so conditions relying on branch variables may prevent the release job from running.

### Organizing Workflows for Branches, MRs, and Tags

A project may need merge request pipelines, branch pipelines, and tag pipelines. `workflow:rules` decides which pipelines are created; job `rules` decide which jobs appear in that pipeline.

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_TAG'
    - if: '$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_COMMIT_BRANCH'
```

The first rule allows MR pipelines. The second rule allows tag pipelines. The third rule prevents duplicate branch pipelines when the branch already has an open MR; the final rule allows regular branch pipelines. Adjust the order and conditions according to project policy, especially when scheduled, web, or trigger pipelines exist.

Do not confuse `workflow:rules` with `job rules`: workflow rules can prevent an entire pipeline from being created, whereas job rules only decide whether a job is included in an already-permitted pipeline.

## 5. Validating Tag Names Against Project Conventions

If the project uses stable tags in the `vMAJOR.MINOR.PATCH` format, you can use a regular expression in `rules`:

```yaml
publish-stable:
  stage: publish
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/publish-stable.sh
```

The job appears only when the tag name matches the stable format and the ref is protected. GitLab evaluates regular expressions using RE2 syntax; patterns should be tested on your GitLab instance with real tag examples.

To accept prereleases like `v2.5.0-rc.1`:

```yaml
publish-prerelease:
  stage: publish
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+-(alpha|beta|rc)\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/publish-prerelease.sh
```

Stable and prerelease builds can have different testing policies, permissions, and distribution channels. If the project allows other suffixes or build metadata, update the regex and validator to accurately reflect the agreed convention.

### Beyond Regex Checks

A regex validates the shape of a tag, but does not verify whether the version incremented properly or was already used. For example, `v2.4.1` matches the regex even if package `2.4.1` already exists or the commit is not authorized for release.

The validation job should also check:

- The ref is a protected tag.
- The tag points to the intended release commit.
- The version has not already been used or is handled per duplicate policy.
- The version in the manifest/build file matches the tag.
- The commit has passed required quality gates.
- Changelog/release notes contain appropriate content if required by the project.

## 6. Synchronizing Tags with Project Versions

A tag is the release name in Git; package managers typically have their own version field. The pipeline needs to choose a canonical source of truth for the version and verify that the remaining values match.

For example, if the tag is `v2.4.1`:

```text
Git tag:          v2.4.1
Maven version:    2.4.1
npm version:      2.4.1
Generic package:  my-app / 2.4.1
Container tag:    2.4.1
```

### Checking Maven Version

For a Maven project with a fixed version in the POM:

```bash
TAG_VERSION="${CI_COMMIT_TAG#v}"
PROJECT_VERSION="$(./mvnw -q -DforceStdout help:evaluate -Dexpression=project.version)"

test "$PROJECT_VERSION" = "$TAG_VERSION"
```

The command above strips the `v` prefix from the Git tag and compares it against the effective Maven version. If the project uses `${revision}`, profiles, or a version inherited from a parent POM, make sure Maven evaluates the final effective value and runs in the right module to be released.

### Checking npm Version

```bash
TAG_VERSION="${CI_COMMIT_TAG#v}"
PACKAGE_VERSION="$(node -p "require('./package.json').version")"

test "$PACKAGE_VERSION" = "$TAG_VERSION"
```

In a monorepo with multiple `package.json` files, determine which package is being released and check the corresponding file. If package versions are independent, a single repository tag may not represent all of them; document the component/version mapping explicitly.

### A Single Source of Truth for Version

You can choose the tag as the version source and verify the manifest matches, or choose the manifest as the source and create the matching tag. What matters is not letting two places increment versions independently.

If a pipeline automatically updates a version file and commits it back, avoid creating pipeline loops or tags pointing to untested commits. For many projects, a clearer workflow is updating the version in a merge request, merging it, and then creating the matching tag on the approved commit.

## 7. Deriving the Version from a Tag in the Pipeline

Downstream jobs may need the version without the `v` prefix. You can generate a dotenv variable in the validation job and pass it to subsequent jobs:

```yaml
validate-release-tag:
  stage: validate
  rules:
    - if: '$CI_COMMIT_TAG'
  script:
    - test "$CI_COMMIT_REF_PROTECTED" = "true"
    - printf '%s\n' "$CI_COMMIT_TAG" | grep -Eq '^v[0-9]+\.[0-9]+\.[0-9]+(-((alpha|beta|rc)\.[0-9]+))?$'
    - RELEASE_VERSION="${CI_COMMIT_TAG#v}"
    - printf 'RELEASE_VERSION=%s\n' "$RELEASE_VERSION" > release.env
    - printf 'SOURCE_COMMIT=%s\n' "$CI_COMMIT_SHA" >> release.env
  artifacts:
    reports:
      dotenv: release.env
```

The job only runs for tag pipelines, confirms the tag is on a protected ref, and matches the illustrative stable/prerelease convention. It then exports `RELEASE_VERSION` and `SOURCE_COMMIT` via a dotenv report. Downstream jobs must declare the dependency to receive this report.

Example:

```yaml
build-release:
  stage: build
  needs:
    - job: validate-release-tag
      artifacts: true
  script:
    - echo "Building version $RELEASE_VERSION from $SOURCE_COMMIT"
    - ./mvnw -B -ntp clean verify
```

Dotenv reports are only available after the validation job completes. Do not use variables produced by dotenv to evaluate `rules` for jobs in the same pipeline, because rules are evaluated when GitLab creates the pipeline before any job runs.

## 8. Building a Tag Pipeline Following Build-Test-Publish

A release tag pipeline should use the exact same binary that was built and tested. Do not rebuild in the publish job if the goal is to release the exact verified artifact.

Example Maven pipeline publishing a Generic Package:

```yaml
stages:
  - validate
  - build
  - test
  - publish

validate-release-tag:
  stage: validate
  rules:
    - if: '$CI_COMMIT_TAG'
  script:
    - test "$CI_COMMIT_REF_PROTECTED" = "true"
    - printf '%s\n' "$CI_COMMIT_TAG" | grep -Eq '^v[0-9]+\.[0-9]+\.[0-9]+$'
    - RELEASE_VERSION="${CI_COMMIT_TAG#v}"
    - printf 'RELEASE_VERSION=%s\n' "$RELEASE_VERSION" > release.env
  artifacts:
    reports:
      dotenv: release.env

build-release:
  stage: build
  needs:
    - job: validate-release-tag
      artifacts: true
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - PROJECT_VERSION="$(./mvnw -q -DforceStdout help:evaluate -Dexpression=project.version)"
    - test "$PROJECT_VERSION" = "$RELEASE_VERSION"
    - ./mvnw -B -ntp clean verify
    - mkdir -p dist
    - cp target/app.jar dist/app.jar
    - sha256sum dist/app.jar > dist/app.jar.sha256
    - printf 'tag=%s\ncommit=%s\npipeline=%s\nversion=%s\n' "$CI_COMMIT_TAG" "$CI_COMMIT_SHA" "$CI_PIPELINE_ID" "$RELEASE_VERSION" > dist/build-info.txt
  artifacts:
    paths:
      - dist/
    expire_in: 7 days

test-release-artifact:
  stage: test
  needs:
    - job: build-release
      artifacts: true
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - sha256sum -c dist/app.jar.sha256
    - ./scripts/smoke-test-package.sh dist/app.jar

publish-release:
  stage: publish
  needs:
    - job: validate-release-tag
      artifacts: true
    - job: build-release
      artifacts: true
    - job: test-release-artifact
      artifacts: false
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - curl --fail --show-error --header "JOB-TOKEN: $CI_JOB_TOKEN" --upload-file dist/app.jar "$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-app/$RELEASE_VERSION/app.jar"
    - curl --fail --show-error --header "JOB-TOKEN: $CI_JOB_TOKEN" --upload-file dist/app.jar.sha256 "$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-app/$RELEASE_VERSION/app.jar.sha256"
    - curl --fail --show-error --header "JOB-TOKEN: $CI_JOB_TOKEN" --upload-file dist/build-info.txt "$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-app/$RELEASE_VERSION/build-info.txt"
```

The example assumes the POM version equals the tag version after stripping `v`, the Maven artifact is at `target/app.jar`, the project allows `CI_JOB_TOKEN` access to the Generic Package Registry, and the smoke test script exists. Adjust paths and settings for your actual project.

Key points:

- `validate-release-tag` validates the tag and produces a normalized version for downstream jobs.
- `build-release` runs on the commit pointed to by the tag, verifies the version, and builds the JAR once.
- Artifacts contain the JAR, checksum, and metadata for testing and publishing.
- `test-release-artifact` verifies the exact file that was built.
- `publish-release` runs only after tests pass and uploads the exact artifact from the build job.
- The package version is derived from the validated tag, not from a branch name.

## 9. Using Separate Jobs for Stable Releases and Prereleases

Stable releases and prereleases often follow different policies. You can share build/test jobs while separating publish channels or conditions:

```yaml
publish-prerelease:
  stage: publish
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+-(alpha|beta|rc)\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/publish-package.sh "$RELEASE_VERSION" prerelease

publish-stable:
  stage: publish
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/publish-package.sh "$RELEASE_VERSION" stable
```

Both jobs can share artifacts from the build/test stages. Ensure `RELEASE_VERSION` is passed from the validation job and that publish jobs declare explicit dependencies. If prereleases require extended testing or deployment to a beta environment, add dedicated jobs according to policy.

Do not let prereleases and stable releases share the same version string. For example, `2.5.0-rc.1` and `2.5.0` are two distinct versions; the package registry and consumers must be able to recognize that status.

## 10. Publishing Container Images by Tag and Digest

For containerized applications, a tag pipeline can build an image tagged with both the version tag and the commit SHA tag:

```yaml
publish-container:
  stage: publish
  image: docker:27-cli
  services:
    - name: docker:27-dind
      alias: docker
  variables:
    DOCKER_HOST: tcp://docker:2375
    DOCKER_TLS_CERTDIR: ""
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - VERSION="${CI_COMMIT_TAG#v}"
    - echo "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" -u "$CI_REGISTRY_USER" --password-stdin
    - docker build -t "$CI_REGISTRY_IMAGE:$VERSION" -t "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHORT_SHA" .
    - docker push "$CI_REGISTRY_IMAGE:$VERSION"
    - docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHORT_SHA"
    - docker inspect --format='{{index .RepoDigests 0}}' "$CI_REGISTRY_IMAGE:$VERSION"
```

The example requires Docker-in-Docker and an appropriately configured runner. Do not enable privileged mode without a security assessment; alternative builders may be used depending on your organization's runner architecture. The `docker inspect` command illustrates reading the digest after pushing; in some builder/registry workflows, the digest should be captured from the push command output or the registry API.

The version tag helps users locate the image by release; the commit tag helps trace the build. When deploying to production, record and deploy using the `sha256` digest to pin the exact image content. Tags can be updated depending on registry settings, whereas a digest identifies a specific manifest.

## 11. Creating a GitLab Release from a Tag

A Git tag and a GitLab Release are closely related, but they are not the same object:

- A Git tag is a ref in Git pointing to a commit.
- A GitLab Release is a release page bound to a tag that can hold a description, release notes, and asset links.
- A package registry stores packages by format and version for consumers to download or install.

A workflow can publish the package first and then create the GitLab Release with release notes and links to the package. If an asset link points to a job artifact, that artifact is still subject to job retention; for long-lived products, link to a package registry or release repository with an appropriate retention policy.

Release notes should state the version, major changes, breaking changes, bug fixes, upgrade instructions, and links to necessary documentation. Do not include secrets, sensitive internal details, or user data in the release description.

## 12. Ensuring Immutability and Traceability of Releases

A published tag should be treated as immutable under project procedures. If a tag is moved to a different commit, the version name no longer uniquely identifies a single source state. If a package of the same version is overwritten, consumers may receive different binaries despite declaring the same dependency version.

Record the following information in package metadata or the release system:

- Git tag and commit SHA.
- Project path, pipeline ID, and job ID.
- Package name/version or container image digest.
- JDK/build tool/image digest and dependency lockfile.
- Checksums of released files.
- Test/quality gate results and environments that received the release.

Example metadata:

```text
release_tag=v2.4.1
release_version=2.4.1
source_commit=0123456789abcdef0123456789abcdef01234567
pipeline_id=4812
package=my-app/2.4.1
sha256=...
```

Metadata identifies where a package came from. A checksum detects if a file was altered in transit; it does not prove a trustworthy origin if both the package and checksum come from the same unverified source. For higher assurance requirements, sign packages/images and verify signatures before deployment.

### Do Not Overwrite Published Versions

Configure the workflow so publishing the same package version a second time is rejected or requires an audited and approved operation. Specific duplicate handling depends on the registry type and GitLab configuration. If a bug fix is needed, create a new patch version such as `v2.4.2` instead of uploading a different binary under version `2.4.1`.

## 13. Deploying and Rolling Back by Version

Once a package is published, the deploy job should take the verified version or digest. Do not rebuild from the tag in each environment if the goal is to promote the exact same product.

Example version-based deploy:

```yaml
deploy-staging:
  stage: deploy
  needs:
    - job: publish-release
      artifacts: false
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  environment:
    name: staging
  resource_group: staging
  script:
    - ./scripts/deploy-package.sh "${CI_COMMIT_TAG#v}" staging

deploy-production:
  stage: deploy
  needs:
    - job: deploy-staging
      artifacts: false
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
  allow_failure: false
  environment:
    name: production
  resource_group: production
  script:
    - ./scripts/deploy-package.sh "${CI_COMMIT_TAG#v}" production
```

This illustrates deploying the same version from a tag. Production has a manual gate; protected environments and deployment approvals can add controls over who is allowed to execute it. The deploy script should fetch the package from the registry and verify its checksum/digest before modifying the environment.

### Rollback Means Redeploying a Known Version

A rollback usually means redeploying a previously verified package/image version, not moving the current release tag back to an old commit. For example, if production is running `2.4.2` and needs to revert to `2.4.1`, the rollback job must download the exact `2.4.1` package or stored image digest and deploy it through an audited process.

```yaml
rollback-production:
  stage: deploy
  when: manual
  allow_failure: false
  variables:
    ROLLBACK_VERSION: "2.4.1"
  environment:
    name: production
  resource_group: production
  script:
    - ./scripts/verify-package.sh "$ROLLBACK_VERSION"
    - ./scripts/deploy-package.sh "$ROLLBACK_VERSION" production
```

The rollback version in the example is an illustrative value; in practice, it should be supplied via a controlled pipeline variable or retrieved from an approved release record. Do not allow arbitrary input to download an unverified package. Application rollbacks also require checking database migrations and data compatibility; not every migration can be reversed simply by deploying an older binary.

## 14. Diagnosing When a Tag Pipeline Does Not Run or Releases the Wrong Version

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Tag pushed but no pipeline runs | `workflow:rules` blocks tags or tag was not pushed to remote | Check the tag on GitLab, workflow rules, and pipeline source |
| Tag pipeline exists but release job is missing | Job rule only checks branches or regex does not match | Check `CI_COMMIT_TAG`, regex, and `CI_COMMIT_REF_PROTECTED` |
| `CI_COMMIT_BRANCH` is empty | Normal behavior in tag pipelines | Use `CI_COMMIT_TAG` and `CI_COMMIT_REF_NAME` appropriately |
| Protected check fails | Tag does not match protected pattern or creator lacks permission | Check protected tag settings and `CI_COMMIT_REF_PROTECTED` |
| Package version differs from tag | Manifest was not synced or pipeline parsed the version incorrectly | Compare tag, Maven/npm version, and package metadata |
| Package upload reports duplicate | Version/file already exists or registry enforces a duplicate policy | Check the package registry; create a new version if a fix is needed |
| Published artifact comes from wrong commit | Publish job rebuilt or downloaded artifacts from another pipeline | Use `needs` from the build job in the same tag pipeline and check commit metadata |
| Container tag points to a different image | Image tag was updated or deploy only used a mutable tag | Record and deploy by digest |
| Rollback cannot find package | Package was cleaned up or version was not retained | Check retention and keep release versions needed for rollback |
| Release pipeline runs on non-standard tag | Only checked `CI_COMMIT_TAG` without validating format | Add a SemVer validator and protected tag rule |

Investigation steps:

1. Verify whether the tag exists on GitLab and which commit SHA it points to.
2. Check whether the tag is protected.
3. Open the pipeline and confirm `CI_COMMIT_TAG`, `CI_COMMIT_SHA`, and `CI_PIPELINE_SOURCE`.
4. Inspect `workflow:rules` and job `rules` in order.
5. Compare the tag version with the version in the build manifest.
6. Confirm the publish job uses artifacts from the build job in the same pipeline.
7. Re-download the package/image and verify the checksum/digest and source metadata.
8. Check retention if the package is needed for deployment or rollback.

## 15. Tag Pipeline Design Checklist

- Stable and prerelease tag conventions are documented, e.g., `vMAJOR.MINOR.PATCH`.
- The version in the tag matches the package or image version via a clear mapping.
- Tags are created from commits that passed code review and quality gates.
- Protected tags restrict who has permission to create release tags.
- Pipelines detect tags using `CI_COMMIT_TAG`, not `CI_COMMIT_BRANCH`.
- `workflow:rules` allows tag pipelines without creating unintended duplicate branch/MR pipelines.
- A validation job checks format, protected status, and version consistency.
- Build once, test that artifact, and publish that exact tested artifact.
- Stable package versions are not silently overwritten; duplicates are handled according to policy.
- Metadata records the tag, commit SHA, pipeline ID, package version, and checksum/digest.
- Deployments use a verified package version or image digest.
- Rollbacks redeploy a known previous version, with migration and data compatibility checks.
- Temporary artifacts and published packages have separate retention policies suited to their lifecycles.

Tag pipelines turn release decisions into a repeatable process: the tag identifies the commit, the versioning convention identifies the product name, the build/test/publish pipeline creates the package, and metadata and digests preserve traceability. When tags are protected and versions stay synchronized from source to registry, teams can release, deploy, and roll back to the exact verified product.
