# Creating a GitLab Release and Linking Verified Artifacts

Once source code has passed testing and quality gates, the team needs to create a traceable release: which version was released, which commit it was built from, which packages it contains, and where users can download the product. A GitLab Release associates release information with a Git tag, a description, and links to artifacts. A reliable release must link to the exact artifact tested in the pipeline, rather than rebuilding a different package at the final step and treating it as the same product.

This lesson belongs to the **Releases and Rollbacks** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module teaches how to design GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also need to know how to manage artifacts, caches, secrets, merge requests, and release environments to automate safe software delivery. This lesson focuses on creating GitLab Releases, publishing packages, and linking the exact verified products.

## Objectives

After this lesson, you will be able to:

- Distinguish between a Git tag, a GitLab Release, a job artifact, and a published package.
- Create a release from a tag using the `release` keyword in `.gitlab-ci.yml`.
- Restrict release pipelines to valid tags and protected tags.
- Generate packages, checksums, and SBOMs from the exact commit that passed testing.
- Upload packages to the GitLab Generic Package Registry or an appropriate registry.
- Link products, checksums, and documentation in Release assets.
- Avoid releasing an artifact different from the one that was tested.
- Handle retries, existing releases, and partial failures during publishing.

## 1. Git Tags, GitLab Releases, and Published Products

Three concepts often appear together but serve different roles:

| Component | Role | Example |
| --- | --- | --- |
| Git tag | Marks a specific commit in Git history | `v2.4.1` |
| GitLab Release | Release record tied to a tag, with a name, description, release date, and assets | Release `v2.4.1` |
| Package/artifact | Actual file downloaded by users or systems | `my-app-2.4.1.tar.gz`, container image |

A Git tag identifies the source revision. A GitLab Release provides release information and links for humans. A package or container image is the deployable or distributable product.

Creating a Git tag does not automatically create a GitLab Release. Conversely, a GitLab Release is always bound to a tag; if the tag does not yet exist, the release creation process must specify which commit the tag will point to. In a typical workflow, the team creates a tag after merging approved changes, the tag pipeline runs, verifies the commit, and creates the Release.

## 2. Choosing a Version and Creating a Release Tag

Use a consistent versioning convention, typically Semantic Versioning:

- `MAJOR`: changes that may break compatibility.
- `MINOR`: backwards-compatible feature additions.
- `PATCH`: backwards-compatible bug fixes.

For example: `v2.4.1`. Tags must adhere to the repository's convention and must not be reused for different content.

You can create an annotated tag from a tested commit:

```sh
git checkout main
git pull --ff-only
git tag -a v2.4.1 -m "Release v2.4.1"
git push origin v2.4.1
```

The commands above assume the current commit on `main` is the commit approved for release. In practice, confirm the commit SHA before creating the tag. If the organization signs tags, you can use signed tags and manage signing keys according to security policy.

### Protecting Release Tags

In GitLab, configure protected tags for release patterns, such as `v*`, and restrict which roles are allowed to create tags. This reduces the risk of unauthorized users creating or moving release tags.

The process should ensure:

- Only commits that have passed merge checks and quality gates are tagged.
- Release tags are not deleted or recreated pointing to a different commit outside an approved process.
- The tag pipeline runs on the exact commit referenced by the tag.
- Secrets used to publish packages are exposed only in protected jobs/tags.

## 3. Detecting Tag Pipelines in `.gitlab-ci.yml`

GitLab provides the `CI_COMMIT_TAG` variable when a pipeline is triggered by a Git tag. `CI_COMMIT_REF_PROTECTED` indicates whether the current ref is protected.

Example running a release job only on protected tags:

```yaml
release_checks:
  stage: test
  script:
    - ./ci/verify-release.sh
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
```

This condition does not match regular branch pipelines. If a project needs to release from an unprotected tag, there must be an explicit alternative policy; do not remove the protection condition accidentally.

Useful variables:

| Variable | Meaning | Application |
| --- | --- | --- |
| `CI_COMMIT_TAG` | Name of the tag being built | Release and package version name |
| `CI_COMMIT_SHA` | Commit SHA of the pipeline | Tracing the built source revision |
| `CI_COMMIT_SHORT_SHA` | Shortened SHA | Human-readable artifact/log names |
| `CI_COMMIT_REF_PROTECTED` | Whether the current ref is protected | Blocking releases from unprotected tags |
| `CI_PROJECT_ID` | Project ID | Package Registry API path |
| `CI_API_V4_URL` | GitLab API v4 base URL | Building upload URLs and package links |
| `CI_JOB_TOKEN` | Short-lived job token | Authenticating package uploads when project/registry settings allow |

Do not use `CI_COMMIT_BRANCH` to detect tag pipelines; this variable is not set in tag pipelines. Check the actual pipeline source and ref when distinguishing push, tag, schedule, or trigger pipelines.

## 4. How Is a GitLab Release Created from CI/CD?

GitLab supports the `release` keyword in a job. When the job completes successfully, GitLab creates a Release bound to the specified tag. The job must include a `script` and run in a pipeline with an appropriate tag.

Minimal example:

```yaml
create_release:
  stage: release
  image: registry.gitlab.com/gitlab-org/release-cli:latest
  script:
    - echo "Creating release for $CI_COMMIT_TAG"
  release:
    tag_name: "$CI_COMMIT_TAG"
    name: "Release $CI_COMMIT_TAG"
    description: "Verified release for commit $CI_COMMIT_SHA. See the project changelog for details."
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
```

In the example:

- `tag_name` is the tag to which the Release is attached.
- `name` is the display name of the Release.
- `description` describes the release contents and can reference the changelog.
- `script` must succeed before GitLab creates the Release.
- `rules` creates the job only in protected tag pipelines.

The `release` keyword uses GitLab's release tool in the job environment; the image must have a tool compatible with the organization's GitLab/Runner version. The example uses the `latest` tag for readability; in a real pipeline, pin a tested image version and upgrade intentionally. If using a custom CLI or API workflow to create releases, pin the tool version as well.

A Release attaches to an existing tag in a tag pipeline. If the tag does not yet exist, the release configuration can specify `ref` as the target commit/branch for GitLab to create the tag. With a tag pipeline workflow, the tag is typically created beforehand; verify that it points to the expected `CI_COMMIT_SHA`.

## 5. Distinguishing Release Assets from File Uploads

`release:assets:links` creates links displayed in the GitLab Release. It does not automatically upload files from the job workspace to durable storage.

Sources of files that can be linked:

- GitLab Generic Package Registry.
- Container Registry or a Package Registry suited to the product type.
- Object storage or an internal distribution system with appropriate access controls.
- Release documentation, changelogs, or installation guides.

Job artifacts can hand off files between jobs within a pipeline. However, artifacts typically expire according to `expire_in` and are subject to retention policies. Do not use temporary artifact URLs as the primary product link for a long-lived release if retention policies may delete those files.

A reliable workflow typically looks like:

1. Build the product once from the commit/tag.
2. Run tests and checks on that exact built file.
3. Generate checksums, an SBOM, and signatures if required by policy.
4. Upload the exact verified files to a durable registry.
5. Create the GitLab Release and link to the uploaded packages.

## 6. Generating Products and Checksums in the Pipeline

Example build job creating an archive and checksum:

```yaml
stages:
  - verify
  - build
  - package_check
  - publish
  - release

verify_source:
  stage: verify
  script:
    - test "$(git rev-parse "${CI_COMMIT_TAG}^{commit}")" = "$CI_COMMIT_SHA"
    - ./ci/test.sh
    - ./ci/check-quality.sh
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'

build_release:
  stage: build
  needs:
    - verify_source
  script:
    - ./ci/build-release.sh
    - test -s dist/my-app.tar.gz
    - (cd dist && sha256sum my-app.tar.gz > SHA256SUMS)
  artifacts:
    paths:
      - dist/my-app.tar.gz
      - dist/SHA256SUMS
      - dist/sbom.cdx.json
    expire_in: 1 week
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
```

`build-release.sh` is a repository script responsible for producing the product and SBOM. If the project does not yet generate an SBOM, omit that path or add the SBOM generation tool before declaring it; do not let the pipeline assume a file exists.

A SHA-256 checksum lets downloaders verify whether a file was altered after publication. A checksum does not prove origin or file safety if both the package and checksum are replaced; for stronger provenance verification, digital signatures or provenance/attestation from a trusted build process are needed.

### Verifying the Exact Artifact

The verification job should read back the checksum and run tests/package validation on the exact artifact that was built:

```yaml
verify_package:
  stage: package_check
  needs:
    - job: build_release
      artifacts: true
  script:
    - cd dist
    - sha256sum -c SHA256SUMS
    - tar -tzf my-app.tar.gz
    - ../ci/test-package.sh my-app.tar.gz
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
```

For a clean pipeline structure, you can separate building and package verification into distinct stages before publishing. The key point is that the publish job receives the verified artifacts from `build_release` rather than rebuilding another copy.

## 7. Uploading Packages to the GitLab Generic Package Registry

The Generic Package Registry is suitable for storing release files such as `.tar.gz`, `.zip`, binaries, and checksums. The upload URL typically has the form:

```text
${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/<package-name>/<package-version>/<file-name>
```

Example publish job:

```yaml
publish_package:
  stage: publish
  image:
    name: curlimages/curl:8.12.1
    entrypoint: [""]
  needs:
    - job: build_release
      artifacts: true
    - job: verify_package
      artifacts: false
  script:
    - >-
      curl --fail --show-error --silent
      --header "JOB-TOKEN: $CI_JOB_TOKEN"
      --upload-file dist/my-app.tar.gz
      "${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/my-app/${CI_COMMIT_TAG}/my-app.tar.gz"
    - >-
      curl --fail --show-error --silent
      --header "JOB-TOKEN: $CI_JOB_TOKEN"
      --upload-file dist/SHA256SUMS
      "${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/my-app/${CI_COMMIT_TAG}/SHA256SUMS"
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
```

The example assumes the project allows `CI_JOB_TOKEN` to upload packages and that the package/version path has been agreed upon. Package Registry write permissions and job token permissions may depend on project, group, or instance configuration. Check upload logs and confirm the package appears in the registry before creating the Release.

Do not use `latest` as the sole version identifier for an immutable release. Use a specific tag/version, such as `2.4.1`, so package URLs do not change meaning over time.

## 8. Linking Packages in a GitLab Release

After the package is uploaded, declare `assets:links` in the Release job:

```yaml
create_release:
  stage: release
  image: registry.gitlab.com/gitlab-org/release-cli:latest
  needs:
    - publish_package
  script:
    - echo "Publishing GitLab Release $CI_COMMIT_TAG"
  release:
    tag_name: "$CI_COMMIT_TAG"
    name: "Release $CI_COMMIT_TAG"
    description: "Verified package built from commit $CI_COMMIT_SHA."
    assets:
      links:
        - name: "Application archive"
          url: "${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/my-app/${CI_COMMIT_TAG}/my-app.tar.gz"
          link_type: package
        - name: "SHA256 checksums"
          url: "${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/my-app/${CI_COMMIT_TAG}/SHA256SUMS"
          link_type: other
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
```

These links point to files in the Generic Package Registry. `link_type` categorizes links in Release assets; choose a type appropriate for the product and supported by your GitLab instance.

You can also add links to:

- SBOM in SPDX or CycloneDX format.
- Signatures or attestations.
- Release notes/changelog.
- Upgrade and rollback guides.
- Container image digest in the Container Registry.

Before releasing, verify that URLs are accessible to the intended audience. Private packages require downloaders to have registry read permissions; seeing a Release does not mean everyone can download every private asset.

## 9. Linking Verified Container Images

For container-packaged applications, the release product is typically an image in the GitLab Container Registry. Attach a version tag and record the digest to identify immutable content.

Example:

```text
registry.gitlab.com/group/project/my-app:v2.4.1
registry.gitlab.com/group/project/my-app@sha256:<image-digest>
```

Image tags help humans recognize the version. The digest identifies the exact image content and does not change if a tag is moved. In release notes or asset links, you can include both the tag and the digest so deployers know the exact image that was verified.

Do not build the image a second time in the release job if it was already built and tested earlier. Publish the exact tested image digest, then link the registry URL/digest in the GitLab Release.

## 10. Attaching Provenance Metadata and Verification Evidence

A verified product needs enough information to answer: where it was built from, with which tools, what checks it passed, and whether the file was modified afterward.

Useful metadata includes:

| Evidence | Purpose |
| --- | --- |
| Git tag and commit SHA | Identify the source revision |
| Build pipeline/job URL | Trace the build run that produced the product |
| SHA-256 checksum | Verify file integrity |
| SBOM | List components/dependencies in the product |
| Digital signature | Verify the product was signed by a trusted identity |
| Provenance/attestation | Record build origin, process, and inputs |
| Test/security report | Evidence of quality and security checks |

Not every project requires every type of evidence. Choose based on risk level, compliance requirements, and how the product is distributed. For production products, store checksums and build metadata; for products with software supply chain requirements, consider SBOMs, signatures, and provenance.

## 11. Release Notes and Descriptions

Release notes tell users what changed and what they need to do when upgrading. Content should be prepared from a reviewed changelog or release process.

Helpful release notes might include:

```markdown
# Release v2.4.1

## Highlights
- Added bounded retries for sync requests.

## Fixed
- Fixed timeout handling on reconnect.

## Compatibility
- No public API changes.

## Verified artifacts
- Application archive: my-app.tar.gz
- SHA-256: see SHA256SUMS file.
- Source commit: <commit-sha>

## Upgrade notes
- Deploy following the project's upgrade guide.
```

Do not put unreplaced placeholders like `<commit-sha>` into real releases. You can generate release notes from a reviewed changelog file or create a content file in the pipeline and pass it to the release mechanism.

## 12. Complete Pipeline from Verification to Release

The example below illustrates a tag pipeline flow: verify source, build product, verify package, upload to registry, and create a GitLab Release. Scripts under `./ci/` are repository scripts and must be implemented accordingly.

```yaml
stages:
  - verify
  - build
  - package_check
  - publish
  - release

verify_source:
  stage: verify
  script:
    - test "$(git rev-parse "${CI_COMMIT_TAG}^{commit}")" = "$CI_COMMIT_SHA"
    - ./ci/test.sh
    - ./ci/check-quality.sh
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'

build_release:
  stage: build
  image: alpine:3.21
  needs:
    - verify_source
  script:
    - apk add --no-cache tar coreutils
    - ./ci/build-release.sh
    - test -s dist/my-app.tar.gz
    - (cd dist && sha256sum my-app.tar.gz > SHA256SUMS)
  artifacts:
    paths:
      - dist/my-app.tar.gz
      - dist/SHA256SUMS
      - dist/sbom.cdx.json
    expire_in: 1 week
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'

verify_package:
  stage: package_check
  image: alpine:3.21
  needs:
    - job: build_release
      artifacts: true
  script:
    - apk add --no-cache tar coreutils
    - cd dist
    - sha256sum -c SHA256SUMS
    - tar -tzf my-app.tar.gz
    - ../ci/test-package.sh my-app.tar.gz
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'

publish_package:
  stage: publish
  image:
    name: curlimages/curl:8.12.1
    entrypoint: [""]
  needs:
    - job: build_release
      artifacts: true
    - job: verify_package
      artifacts: false
  script:
    - >-
      curl --fail --show-error --silent
      --header "JOB-TOKEN: $CI_JOB_TOKEN"
      --upload-file dist/my-app.tar.gz
      "${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/my-app/${CI_COMMIT_TAG}/my-app.tar.gz"
    - >-
      curl --fail --show-error --silent
      --header "JOB-TOKEN: $CI_JOB_TOKEN"
      --upload-file dist/SHA256SUMS
      "${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/my-app/${CI_COMMIT_TAG}/SHA256SUMS"
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'

create_release:
  stage: release
  image: registry.gitlab.com/gitlab-org/release-cli:latest
  needs:
    - publish_package
  script:
    - echo "Creating release $CI_COMMIT_TAG from $CI_COMMIT_SHA"
  release:
    tag_name: "$CI_COMMIT_TAG"
    name: "Release $CI_COMMIT_TAG"
    description: "Verified package built from commit $CI_COMMIT_SHA. See the project changelog for details."
    assets:
      links:
        - name: "Application archive"
          url: "${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/my-app/${CI_COMMIT_TAG}/my-app.tar.gz"
          link_type: package
        - name: "SHA256 checksums"
          url: "${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/my-app/${CI_COMMIT_TAG}/SHA256SUMS"
          link_type: other
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
```

This is a skeleton to adapt to your project. Note:

- The `alpine` image in the example is sufficient only after installing utilities; `build-release.sh` must install or invoke the actual build toolchain.
- If `dist/sbom.cdx.json` is not generated yet, remove that artifact path or add an SBOM generation step.
- `verify_package` receives the exact file from `build_release` via artifacts.
- `publish_package` uploads the verified package without rebuilding.
- `create_release` runs only after publishing and links to the package registry.
- Upload permissions via `CI_JOB_TOKEN` must be enabled for the project and the corresponding registry type.

## 13. Handling Retries and Existing Releases

Builds, uploads, and Release creation can fail at different points. You must determine the current state before retrying to avoid creating duplicate products or broken links.

| Situation | How to Handle |
| --- | --- |
| Tests failed | Fix the root cause; do not retry just to get a green pipeline |
| Runner failed before upload | Retry the job if inputs/artifacts are still valid |
| Package upload timed out | Check the registry to see whether the file was already uploaded before re-uploading |
| Package already exists for the same version | Compare checksums; do not overwrite different content into the same version |
| Release was created but job errored afterward | Open the Release to inspect tag, description, and assets; update in a controlled manner instead of creating another release |
| Asset link is wrong | Fix the link to point to the right package; verify download permissions |
| Tag points to wrong commit | Halt the release and follow the tag correction process; do not silently move protected tags |

Release creation should not be treated as an unconditionally repeatable operation. If a Release already exists for the tag, a creation job may fail or need to update the Release via the API/CLI. Design scripts/APIs to be idempotent: inspect existing tags/releases/packages, compare content, and update metadata only when permitted.

Do not reuse the same package version for a different file. If changed content must be re-released, create a new version/tag or follow a correction workflow with a clear audit trail.

## 14. Access Permissions and Protecting Release Credentials

Release jobs may require write permissions to the Package Registry, Container Registry, or GitLab API. Grant only the necessary permissions:

- Use `CI_JOB_TOKEN` when supported by the endpoint and allowed by project permissions.
- Do not put Personal Access Tokens in YAML or the repository.
- If a project/deploy token is required, store it as a masked/protected CI/CD variable and limit its scope.
- Provide publish credentials only to protected tag pipelines or controlled jobs.
- Do not grant publish tokens to pipelines from forks or untrusted branches.
- Do not print `JOB-TOKEN` headers, access tokens, or the entire environment to logs.
- Restrict who can create protected tags and who can modify the release pipeline.

Release assets can point to private packages. Confirm whether release consumers have permission to read the package registry; a URL displayed in a Release does not automatically grant access.

## 15. Verifying a Release After Creation

After the release job succeeds, verify the following details:

1. The Release is bound to the right tag.
2. The tag points to the verified commit SHA.
3. The version name and description match the changelog.
4. Asset links point to the right package/version.
5. The package can be downloaded by the expected accounts/roles.
6. Checksums match the downloaded files.
7. SBOM, signatures, or provenance are present if required by policy.
8. The release pipeline and build job are traceable from the tag/commit.
9. No other package with different content uses the same version.

A simple verification after downloading files:

```sh
sha256sum -c SHA256SUMS
```

Run the command in the directory containing the package and checksum file. If the checksum does not match, do not deploy that package; investigate the file source, upload, and asset path.

## 16. Common Errors

| Symptom | Possible Cause | How to Resolve |
| --- | --- | --- |
| Release job does not appear | Rule does not match tag or tag is not protected | Check `CI_COMMIT_TAG`, `CI_COMMIT_REF_PROTECTED`, and workflow rules |
| Release created on wrong tag | Used a branch variable or hard-coded version name | Use `CI_COMMIT_TAG` and verify the SHA |
| Release created but no downloadable file | Only release links were declared or file was not uploaded | Publish the package first, then add asset links |
| Asset link returns 404 | Wrong package name/version/path or upload incomplete | Check the Package Registry and API URL |
| Users see the Release but cannot download assets | Package is private or registry permissions are insufficient | Grant appropriate read permissions and check project visibility |
| Checksum mismatch | File was altered, rebuilt differently, or linked to wrong package | Halt the release, compare checksums, and check provenance |
| Retry produces a different package for the same version | Package version was overwritten or rebuild is non-deterministic | Use immutable versions and compare checksums before uploading |
| Release already exists | Release creation job was re-run | Inspect the existing Release and update through an audited process |
| Tag pipeline lacks upload permissions | `CI_JOB_TOKEN` is not allowed to write packages or ref is not protected | Check job token permissions and protected variables |

## Completion Checklist

- [ ] Distinguish Git tags, GitLab Releases, and packages/artifacts.
- [ ] Choose a version and create a tag from an approved commit.
- [ ] Protect release tags and run release jobs only in appropriate tag pipelines.
- [ ] Use the `release` keyword to create a Release tied to `CI_COMMIT_TAG`.
- [ ] Build once and verify the exact artifact before publishing.
- [ ] Generate checksums and SBOM/signatures when required by policy.
- [ ] Upload packages to a durable registry.
- [ ] Link packages, checksums, and documentation via `release:assets:links`.
- [ ] Do not use expiring temporary artifacts as long-term release sources without suitable retention.
- [ ] Verify tag SHA, asset URLs, download permissions, and checksums after creating the Release.
- [ ] Handle retries and existing releases in a traceable way.
- [ ] Protect publish tokens and restrict permissions on release jobs.

When a Release is bound to an immutable tag and linked to the exact verified package, users can look up the version, download the product, and verify its integrity. Operations teams also have clear evidence to deploy or roll back to a specific version.
