# Tagging by Commit or Version and Recording the Digest After Push

When a pipeline packages an application into a container image, the image needs a reference so users and deployment systems can locate it in the registry. Tagging by commit traces the image back to the exact source revision; tagging by version such as `v1.4.0` identifies a release. However, tags are mutable references that can be updated. To identify the exact pushed content, the pipeline must record the image **digest** after the registry accepts the image.

In a GitLab CI/CD workflow, build the image once, push it with the commit tag—and the version tag on releases—and then capture the digest returned by the build tool. Deployment jobs receive an image reference formatted as `registry/path@sha256:...` and deploy that exact digest to staging or production. This preserves the link between source, release, and actual content in the registry.

## 1. Distinguishing Image Name, Tag, and Digest

A container image is typically referenced as:

```text
registry.example.com/group/project/image:tag
registry.example.com/group/project/image@sha256:<digest>
```

Components:

- **Registry**: where images are stored, such as GitLab Container Registry.
- **Repository/image name**: group and project path containing the image.
- **Tag**: human-readable name such as `a1b2c3...`, `v1.4.0`, or `stable`.
- **Digest**: content hash of the manifest following the OCI/Docker standard, typically formatted as `sha256:` followed by 64 hexadecimal characters.

| Component | Example | Meaning |
|---|---|---|
| Image repository | `registry.gitlab.com/acme/storefront` | Repository address in the registry. |
| Commit tag | `registry.gitlab.com/acme/storefront:8f3a...` | Associates the image with a specific commit. |
| Version tag | `registry.gitlab.com/acme/storefront:v1.4.0` | Human-readable release name. |
| Digest reference | `registry.gitlab.com/acme/storefront@sha256:abc...` | Identifies the image content by digest. |

Tags make images easy to locate. Digests identify the pushed manifest content. Even if a tag is moved to another image, a digest reference continues pointing to the original content as long as the registry retains that manifest.

## 2. Choosing a Tagging Strategy by Commit and Version

A pipeline commonly uses two types of tags for different purposes.

### Commit Tags

`CI_COMMIT_SHA` is the full commit hash being processed by the pipeline. Using it as a tag makes every image traceable to a source revision:

```yaml
variables:
  IMAGE_COMMIT_TAG: "$CI_COMMIT_SHA"
```

Example reference:

```text
registry.gitlab.com/acme/storefront:8f3a9b7c...<full-commit-sha>
```

Prefer the full commit SHA to minimize collision risk. `CI_COMMIT_SHORT_SHA` is shorter and easier to read, but carries higher collision probability in large commit histories. A commit tag can still be overwritten if another person or job pushes the same tag again; to guarantee immutability, enable tag immutability/protected tags in the registry or restrict write permissions.

### Release Version Tags

When a pipeline runs on a release Git tag, `CI_COMMIT_TAG` holds the Git tag name, such as `v1.4.0`. You can use that value as an image tag:

```yaml
variables:
  IMAGE_VERSION_TAG: "$CI_COMMIT_TAG"
```

Version tags help users recognize releases, but they should be pushed only from protected Git tags that follow the project's versioning convention. Docker/OCI tags have specific character rules; a valid Git tag is not necessarily a valid Docker tag. If your Git tag convention includes `/` or disallowed characters, map it deterministically to a valid image tag.

### Should You Use `latest`?

`latest` can be convenient for test environments or manual exploration, but it is a mutable tag that shifts with each push. Never use `latest` as proof of what version is running in production. If you maintain this tag, treat it strictly as a convenience alias and always record the corresponding digest.

## 3. Build Once and Apply Multiple Tags

When releasing `v1.4.0`, the same image content can carry two tags:

- Commit tag: `:8f3a...` for source traceability.
- Release tag: `:v1.4.0` so users can find the release.

Build once and push the same image with both tags. Building separately for each tag can introduce differences in dependencies, fetch timing, or build environment, yielding two different digests even though both tags represent the same release.

With Docker Buildx, you can pass multiple `--tag` flags in a single command:

```bash
docker buildx build \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_TAG" \
  --push \
  .
```

The example above assumes the pipeline runs on a Git tag that satisfies image tag rules. For branch pipelines, include only the commit tag; add the version tag only when `CI_COMMIT_TAG` is set. Buildx builds once and attaches all tags to the same push output.

## 4. Recording the Digest After Push

A digest is meaningful only when obtained from the image output pushed to the registry. Never compute or guess a digest from a tag name, commit SHA, or Dockerfile. Build/push tools can emit the manifest digest after pushing.

Docker Buildx supports `--metadata-file` to write build result metadata. The `containerimage.digest` field holds the digest of the pushed output image:

```bash
docker buildx build \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" \
  --push \
  --metadata-file image-metadata.json \
  .

IMAGE_DIGEST="$(jq -r '."containerimage.digest" // empty' image-metadata.json)"
printf 'Image digest: %s\n' "$IMAGE_DIGEST"
```

The digest typically looks like:

```text
sha256:4f8c...<64-hex-characters>
```

For deployment, combine the repository and digest:

```bash
IMAGE_REF="${CI_REGISTRY_IMAGE}@${IMAGE_DIGEST}"
```

For multi-platform builds, the digest may identify an OCI image index/manifest list containing manifests for multiple architectures. In that case, the index digest is the proper reference for deploying the same release across nodes of different architectures. Do not confuse `containerimage.digest` with the digest of an image config or an individual layer.

### Verifying the Digest

After reading the digest from metadata, validate its format before writing it to dotenv or using it in deployment:

```bash
printf '%s' "$IMAGE_DIGEST" | grep -Eq '^sha256:[0-9a-f]{64}$' || {
  echo "Build did not return a valid image manifest digest" >&2
  exit 1
}
```

You can use Buildx to confirm the registry resolves the digest reference:

```bash
docker buildx imagetools inspect "$CI_REGISTRY_IMAGE@$IMAGE_DIGEST"
```

The inspect command requires registry read credentials. If push succeeded but inspect fails, check the repository path, read permissions, registry connectivity, and the digest recorded in metadata.

## 5. GitLab CI Example: Pushing Commit and Release Tags and Saving the Digest

The following example uses GitLab Container Registry and Docker Buildx. The job publishes only from protected branches or protected Git tags to prevent untrusted pipelines from writing images to the registry.

```yaml
stages:
  - publish
  - deploy

publish_image:
  stage: publish
  image: docker:27.4.1-cli
  services:
    - name: docker:27.4.1-dind
      alias: docker
  tags:
    - docker-privileged
  variables:
    DOCKER_HOST: tcp://docker:2376
    DOCKER_TLS_CERTDIR: "/certs"
    DOCKER_TLS_VERIFY: "1"
    DOCKER_CERT_PATH: "$DOCKER_TLS_CERTDIR/client"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never
  script:
    - apk add --no-cache jq
    - docker info
    - docker buildx version
    - docker buildx inspect --bootstrap
    - printf '%s' "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
    - |
      set -eu
      set -- --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"

      if [ -n "${CI_COMMIT_TAG:-}" ]; then
        if ! printf '%s' "$CI_COMMIT_TAG" | grep -Eq '^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$'; then
          echo "Git tag is not a valid OCI/Docker image tag: $CI_COMMIT_TAG" >&2
          exit 1
        fi
        set -- "$@" --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_TAG"
      fi

      docker buildx build \
        --push \
        --metadata-file image-metadata.json \
        --label "org.opencontainers.image.revision=$CI_COMMIT_SHA" \
        --label "org.opencontainers.image.source=$CI_PROJECT_URL" \
        "$@" .

      IMAGE_DIGEST="$(jq -r '."containerimage.digest" // empty' image-metadata.json)"
      if ! printf '%s' "$IMAGE_DIGEST" | grep -Eq '^sha256:[0-9a-f]{64}$'; then
        echo "Missing or invalid pushed image digest" >&2
        exit 1
      fi

      IMAGE_REF="${CI_REGISTRY_IMAGE}@${IMAGE_DIGEST}"
      docker buildx imagetools inspect "$IMAGE_REF"

      {
        printf 'IMAGE_DIGEST=%s\n' "$IMAGE_DIGEST"
        printf 'IMAGE_REF=%s\n' "$IMAGE_REF"
        printf 'IMAGE_COMMIT_TAG=%s\n' "$CI_COMMIT_SHA"
      } > image.env

      if [ -n "${CI_COMMIT_TAG:-}" ]; then
        printf 'IMAGE_VERSION_TAG=%s\n' "$CI_COMMIT_TAG" >> image.env
      fi
  artifacts:
    reports:
      dotenv: image.env
    paths:
      - image-metadata.json
      - image.env
    expire_in: 30 days

deploy_staging:
  stage: deploy
  needs:
    - job: publish_image
      artifacts: true
  environment:
    name: staging
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - IMAGE_REF="$(sed -n 's/^IMAGE_REF=//p' image.env)"
    - test -n "$IMAGE_REF"
    - ./ci/deploy.sh "$IMAGE_REF" staging

deploy_production:
  stage: deploy
  needs:
    - job: publish_image
      artifacts: true
  environment:
    name: production
  resource_group: production
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
    - when: never
  script:
    - IMAGE_REF="$(sed -n 's/^IMAGE_REF=//p' image.env)"
    - test -n "$IMAGE_REF"
    - ./ci/deploy.sh "$IMAGE_REF" production
```

Assumptions that must be met before using this example:

- The project has GitLab Container Registry enabled and the job receives `CI_REGISTRY`, `CI_REGISTRY_IMAGE`, `CI_REGISTRY_USER`, and `CI_REGISTRY_PASSWORD`.
- Runner tag `docker-privileged` is assigned to a runner supporting Docker-in-Docker. The runner must have privileged mode enabled and share the TLS client certificate volume `/certs/client` between job and service.
- The `docker:27.4.1-cli` image includes the Docker Buildx plugin; the job installs `jq` to parse JSON metadata.
- Protected branches and protected Git tags are configured in GitLab.
- `./ci/deploy.sh` is a project script that accepts a digest-pinned image reference and deploys to the specified environment.
- The protected `production` environment and authorized deployers are configured in GitLab.
- The 30-day artifact expiration must cover review/approval and deployment windows; adjust `expire_in` to match your actual release cadence.

In a branch pipeline, the job pushes the image with the commit tag. In a release tag pipeline, the same build command pushes both the commit tag and the version tag; both point to the output of a single build. `image.env` records the digest and full reference, which is saved as an artifact and fetched via `needs:artifacts: true`. The deploy example reads `IMAGE_REF` directly from the artifact file as the authoritative source. When using dotenv to expose convenience environment variables, remember that pipeline/project variables have higher precedence and can override dotenv values; do not allow an external variable to alter the deployed image reference.

## 6. Using the Digest in the Deployment Step

After publishing, the deploy job should use `IMAGE_REF` formatted as `registry/path@sha256:...` instead of reconstructing a reference from a mutable tag.

Example deployment script:

```bash
#!/usr/bin/env bash
set -euo pipefail

image_ref="${1:?image reference is required}"
environment="${2:?environment is required}"

if ! [[ "$image_ref" =~ @sha256:[0-9a-f]{64}$ ]]; then
  echo "Expected an image reference pinned by digest" >&2
  exit 2
fi

./ci/platform-deploy-command \
  --environment "$environment" \
  --image "$image_ref"
```

This script is a template; `platform-deploy-command` should be replaced with your platform's deployment tool. The validation check ensures the script receives a digest-pinned reference before calling the target system. Retain the image reference in deployment logs or release metadata for traceability.

Once staging confirms the image works, production should receive the exact same `IMAGE_REF`. Never rebuild from the same commit inside the production job, as build environments or external dependencies may have changed and produced a different digest. If using dotenv variables directly rather than reading the artifact file, verify GitLab variable precedence and prevent pipeline callers from overriding image identifier variables.

## 7. Adding a Version Tag Without Rebuilding

If an image has already been pushed by commit and its digest recorded, you can attach a version alias to the same content without rebuilding. With Buildx, `imagetools create` creates a new tag pointing to an existing manifest:

```bash
docker buildx imagetools create \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_TAG" \
  "$CI_REGISTRY_IMAGE@$IMAGE_DIGEST"
```

This command assumes the source digest already exists in the registry and the job has read/write permissions on the repository. Verify the release tag is valid and unused according to release policy. For multi-architecture images, verify how your registry and Buildx version handle manifest lists/indexes.

Typically, the simpler approach is to build once and pass both the commit tag and version tag in the same `buildx build --push` command as in the pipeline example above. `imagetools create` is useful when adding aliases later or promoting a tested digest.

## 8. Digests and Release Immutability

A digest is a content identifier, yet image availability still depends on the registry retaining the manifest and associated blobs. If an image is purged by a retention or cleanup policy, a digest reference may no longer be pullable.

To ensure reliable deployment and rollback:

- Retain release images in the registry long enough per storage policy.
- Protect release tags against overwrites if the registry supports immutable/protected tags.
- Restrict registry push and delete permissions to authorized jobs/teams.
- Record the digest alongside the commit SHA, version, pipeline ID, and publish timestamp.
- Use the verified digest during deployments, rollbacks, and incident investigations.
- Never delete manifests/layers currently referenced by production environments.

Commit tags help locate images; version tags identify releases; digests pin exact deployment content. All three complement one another.

## 9. Verifying Consistency Between Tags and Digest

After pushing, verify that the expected tags all point to the same digest. You can run `docker buildx imagetools inspect` for each tag:

```bash
docker buildx imagetools inspect "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
docker buildx imagetools inspect "$CI_REGISTRY_IMAGE:$CI_COMMIT_TAG"
```

The output displays the manifest or image index digest. In a release pipeline, the digests of the commit tag and version tag must match the digest recorded in metadata. If they differ, a tag may have been overwritten, another job pushed the same tag, or the pipeline built twice.

The second command applies only to pipelines running on a Git tag; in branch pipelines, `CI_COMMIT_TAG` is unset, so inspect only the commit tag.

When inspecting via a registry API, distinguish manifest/index digests from config/layer digests. Compare only objects of the same type and algorithm. For multi-platform images, a tag can point to a manifest list/index, while each architecture has its own manifest underneath.

## 10. Managing Permissions and Push Sources

Pushing an image writes to the registry, so pipelines from untrusted merge requests should not be permitted to do so.

Combine these safeguards:

- Publish only from protected branches or protected tags.
- Use registry credentials scoped with write permissions solely to the target project/repository.
- Never expose publish credentials to pipelines from forks or untrusted code.
- Restrict who can create protected release tags.
- Enable tag immutability/protection if supported by the registry.
- Separate build, push, and deploy permissions when workflows have strict security requirements.
- Log digests, commits, and pipelines for auditing.

`CI_REGISTRY_PASSWORD` is tied to job credentials and is short-lived; never save it into artifacts, dotenv files, or logs. For external registries, use deploy tokens or credentials managed in CI/CD variables/secret managers with write scope limited to the appropriate repository.

## 11. Common Errors

| Symptom | Common Cause | Resolution |
|---|---|---|
| `docker: command not found` | Job image lacks the Docker CLI. | Choose an appropriate CLI image and check `docker version`. |
| Cannot connect to Docker daemon | Wrong `DOCKER_HOST`, TLS path, or runner lacks service/network config. | Check DinD service, cert volume, and runner configuration. |
| `denied: requested access to the resource is denied` | Credentials lack push permission or wrong registry path. | Check `CI_REGISTRY_IMAGE`, project registry settings, and job token permissions. |
| Tag rejected | Git tag contains characters disallowed in OCI/Docker tags. | Map to a valid tag or fix release tag conventions. |
| Push succeeded but no digest in file | Missing metadata file, build did not push, or wrong JSON field read. | Use `--metadata-file`, check file output, and read `containerimage.digest`. |
| Empty or malformed digest | Incomplete metadata or build output is not a registry image. | Halt pipeline; never release an unverified reference; inspect Buildx logs. |
| Deploy pulls a tag with different content than tested | Tag was overwritten after testing. | Deploy using `repository@sha256:...` rather than re-resolving the tag. |
| Commit tag and version tag have different digests | Two separate builds ran or a tag was re-pushed. | Build once with multiple tags and verify digests after pushing. |
| Digest becomes unpullable later | Registry retention or cleanup deleted the manifest/blobs. | Adjust retention and protect actively deployed images. |

When errors occur, retain `image-metadata.json`, push logs, image references, and the pipeline ID. Do not proceed with deployment if the digest is invalid or the registry cannot resolve the reference.

## 12. Image Release Checklist

- Image repository matches the target project/registry.
- Publish job runs only from trusted, protected sources.
- Commit tag uses the full SHA for source traceability.
- Version tag complies with release conventions and OCI/Docker rules.
- A single build creates all required tags for the same content.
- Build/push produces valid metadata and manifest digest.
- Pipeline verifies the digest and saves `IMAGE_REF` in `repository@sha256:...` format.
- Digest is passed to downstream jobs via dotenv artifact or appropriate metadata.
- Staging and production deploy the exact same verified digest.
- Registry retention keeps images long enough for deployment and rollback.
- Push/delete permissions and tag policies are restricted.
- Digest, commit, version, and pipeline ID are recorded for auditing.

## 13. Key Takeaways

Commit tags trace images back to source revisions; version tags identify releases; digests pinpoint the pushed manifest content. Build once, apply both commit and version tags in the same push, extract the digest from the build tool's metadata, validate it, and save the image reference as `repository@sha256:...`. Pass that reference to deploy jobs via dotenv/artifacts and deploy staging/production from the same digest. Tags can change and `latest` is merely an alias; the digest is the identifier needed to pin exact image content during release.
