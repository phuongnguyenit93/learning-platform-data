# Building and Publishing an Image with a Traceable Digest Output

A container release pipeline needs to answer three questions: which commit built the image, which image was verified, and exactly what content is running in the deployment environment. Tags such as `v2.3.0` or `main` help humans identify versions, but tags can be reassigned to different content. A SHA-256 digest uniquely identifies the image content in a registry and is the right identifier for verification, deployment, and rollback.

This lesson belongs to the **Comprehensive Practice** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module guides learners through designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners must also manage artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely. This lesson practices a complete workflow: build an image once, push it to the GitLab Container Registry, extract the digest from Buildx metadata, verify the image by digest, and deploy the exact verified image.

## Objectives

After this lesson, you will be able to:

- Distinguish between an image tag, an image digest, and a Git commit SHA.
- Configure a GitLab CI job to build and push a container image to the GitLab Container Registry.
- Authenticate to the registry using the CI job token without leaking passwords into logs.
- Extract the exact digest from Buildx metadata output.
- Pass image references formatted as `registry/repository@sha256:...` across jobs.
- Verify a pushed image by pulling and running smoke tests by digest.
- Record provenance linking the image to its commit, pipeline, and builder.
- Deploy to production by verified digest without rebuilding in the deploy job.
- Troubleshoot push errors, duplicate tags, digest mismatches, and rollbacks.
- Design runners, secrets, and registry permissions aligned with pipeline trust levels.

## 1. The Problem: Tags Alone Do Not Uniquely Identify an Image

Container images are commonly referenced by registry, repository, and tag:

```text
registry.gitlab.com/group/project/service:v2.3.0
```

Tags are human-readable but mutable. If a user or job with push access re-pushes `v2.3.0`, the tag can point to a different image than the one previously tested. This creates a gap between test results and the actual artifact deployed.

Registries also provide a digest, typically formatted as:

```text
registry.gitlab.com/group/project/service@sha256:0123456789abcdef...
```

A digest is the hash of the manifest or image index stored by the registry. When a client pulls by digest, the registry must return content matching that identifier; if the content differs, the digest differs. Therefore, the digest is an immutable identifier suited for flowing across verification and deployment stages.

| Identifier | Example | Role |
| --- | --- | --- |
| Git tag | `v2.3.0` | Marks a source version in Git |
| Git commit SHA | `a1b2c3...` | Identifies the built source revision |
| Image tag | `service:v2.3.0` | Human-readable name to locate an image in the registry |
| Image digest | `service@sha256:...` | Precisely identifies the manifest/image content |

A trustworthy pipeline maintains traceability across all four identifiers. A Git commit SHA does not replace an image digest: the same commit can yield two different images if base images, dependencies, toolchains, or build processes change.

## 2. End-to-End Practice Flow

The sample pipeline follows these steps:

```text
Protected Git tag
      |
      v
Validate source and Dockerfile
      |
      v
Build image once with Buildx
      |
      +--> Push image to GitLab Container Registry
      +--> Read containerimage.digest from metadata
      +--> Write image.env + provenance.json
      |
      v
Verify job pulls registry/repository@sha256:digest
      |
      +--> Inspect manifest
      +--> Run package/image smoke test
      |
      v
Manual protected production deployment
      |
      +--> Deploy the same image@digest
      +--> Record digest in deployment metadata
      |
      v
Monitor deployment / rollback to previous digest
```

The key point is that both the verify and deploy jobs receive the same `IMAGE_REF` from the build job. Do not run `docker build` a second time inside the deploy job because build results could differ. If the artifact needs a fix, create a new commit/tag, rebuild, and generate a new digest.

## 3. Preparing the Repository and Dockerfile

Illustrative repository layout:

```text
.
├── .gitlab-ci.yml
├── Dockerfile
├── .dockerignore
├── src/
├── ci/
│   ├── validate-image-inputs.sh
│   ├── smoke-test-image.sh
│   └── deploy-image.sh
└── README.md
```

The Dockerfile should produce a runnable image, minimize attack surface, and embed source metadata. The example below uses placeholders for organization-approved base images; replace them with real images and digests before running:

```dockerfile
FROM registry.example.com/build/go-toolchain@sha256:<builder-digest> AS build

WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download

COPY . .
RUN mkdir -p /out && CGO_ENABLED=0 go build -trimpath -o /out/service ./cmd/service

FROM registry.example.com/runtime/minimal@sha256:<runtime-digest>
ARG VCS_REF
LABEL org.opencontainers.image.revision="$VCS_REF"
LABEL org.opencontainers.image.source="https://gitlab.example.com/group/project"

COPY --from=build /out/service /service
USER 65532:65532
ENTRYPOINT ["/service"]
```

Key considerations:

- Pin base images by digest so the same Dockerfile does not silently pull a newer base image when an upstream tag changes.
- Keep builder and runtime stages separate to exclude compilers and build packages from the runtime image.
- Run the process as a non-root user if the application supports it.
- Attach OCI labels such as revision and source to aid traceability.
- `VCS_REF` is public metadata, not a secret; never pass tokens via `ARG` or `LABEL`.
- The example assumes a Go application with `go.mod`, `go.sum`, and `cmd/service`; adjust build commands for your stack.

### Reducing Build Context with `.dockerignore`

```dockerignore
.git
.gitlab
.env
.env.*
*.pem
*.key
secrets/
node_modules/
tmp/
coverage/
```

Exclude only paths appropriate for your repository. `.dockerignore` prevents unnecessary files from entering the build context, but it does not replace proper secret controls. Never commit secrets to the repository expecting Docker to ignore them.

## 4. Preparing GitLab Container Registry and Runners

In your GitLab project, verify that Container Registry is enabled and `CI_REGISTRY` and `CI_REGISTRY_IMAGE` are populated. Common predefined variables:

| Variable | Meaning |
| --- | --- |
| `CI_REGISTRY` | Hostname of the Container Registry associated with the project |
| `CI_REGISTRY_IMAGE` | Repository path for the project's images |
| `CI_REGISTRY_USER` | Username used in jobs to push/pull from the registry |
| `CI_REGISTRY_PASSWORD` | Short-lived job password, typically backed by `CI_JOB_TOKEN` |
| `CI_COMMIT_SHA` | Commit SHA currently being built by the pipeline |
| `CI_COMMIT_TAG` | Git tag when the pipeline is triggered by a tag |
| `CI_COMMIT_REF_PROTECTED` | Indicates whether the current ref is protected |
| `CI_PIPELINE_URL` | URL of the pipeline producing the image |

The build/push job in this example uses Docker-in-Docker (DinD). The runner must be configured to support DinD, typically via the Docker executor with privileged mode and TLS certificate volumes. Privileged mode elevates job privileges; use only dedicated, protected runners that do not accept code from untrusted forks.

For example, a Docker runner configuration needs a shared TLS certificate volume for DinD, similar to:

```toml
[[runners]]
  executor = "docker"
  [runners.docker]
    privileged = true
    volumes = ["/certs/client", "/cache"]
```

This snippet is illustrative, not a complete `config.toml`. Apply it only to dedicated runners for trusted pipelines. If your organization prohibits privileged DinD, consider rootless BuildKit or dedicated builders per platform guidelines; never enable privileged mode on shared runners.

## 5. Logging into the Registry Securely

GitLab provides `CI_REGISTRY_USER` and `CI_REGISTRY_PASSWORD` to jobs when Container Registry is enabled. Log in using password stdin:

```sh
printf '%s' "$CI_REGISTRY_PASSWORD" \
  | docker login "$CI_REGISTRY" \
      --username "$CI_REGISTRY_USER" \
      --password-stdin
```

Do not use `docker login -p "$CI_REGISTRY_PASSWORD"` because the password can appear in process arguments or logs. Do not print environment variables for debugging. Job tokens are scoped to the job's lifetime; never store them in artifacts, caches, dotenv files, or image layers.

If pushing to an external registry, use a least-privilege deploy token or project token stored as a protected, masked CI/CD variable or in a secrets manager. Grant write access only to build/publish jobs; verify jobs need only read access; deploy jobs need only deployment permissions to the target environment.

## 6. Choosing Appropriate Image Tags

A common tagging practice is using the commit SHA:

```text
${CI_REGISTRY_IMAGE}:${CI_COMMIT_SHA}
```

This tag helps locate the image built from a specific commit. In release pipelines, you can also attach a version tag like `v2.3.0`, while still deploying by digest.

Do not use `latest` as a deployment identifier. `latest` is a regular mutable tag that can point to new content at any time. Commit SHA tags are also not automatically immutable if users with push access can overwrite tags; restrict push permissions and enable tag protection rules if supported by your GitLab instance.

Recommended practices:

- Protected Git tags for releases, such as `v*`.
- Commit SHA image tags for build traceability.
- Version tags for human consumption if needed.
- Image digests as the primary identifier for verification, deployment, and rollback.

If a tag already exists, do not silently overwrite it with different content. Inspect the current digest and issue a new release/version following an audited process.

If pushing Git tags as image tags, ensure Git tag conventions conform to Docker tag syntax (e.g., `v2.3.0`); do not use Git tags containing `/` directly as Docker tags.

Registry cleanup policies should also retain currently running image digests and digests needed for rollbacks. Before deleting old tags, verify deployment inventory and release retention policies; cleanup can render a digest un-pullable if no retained reference points to its manifest.

## 7. Building and Pushing Once with Docker Buildx

Docker Buildx supports BuildKit and can write build metadata to a file. The `containerimage.digest` field in the metadata provides the digest of the published image.

Basic command:

```sh
docker buildx build \
  --pull \
  --push \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_TAG" \
  --build-arg VCS_REF="$CI_COMMIT_SHA" \
  --metadata-file build-metadata.json \
  --provenance=true \
  .
```

Explanation:

- `--pull` checks/pulls base images matching references in the Dockerfile. For reproducible builds, base images still need to be pinned by digest.
- `--push` publishes the image directly to the registry after building.
- `--tag` can attach both the commit SHA tag and the release tag; both tags are pushed from the same build.
- `--build-arg VCS_REF` passes the commit SHA as OCI metadata, not as a credential.
- `--metadata-file` records build result details so the job can extract the digest.
- `--provenance=true` instructs BuildKit to generate provenance attestations if supported by your Buildx/builder version and registry.

Never run `docker build` in another job to recreate the image. Downstream jobs use the digest from metadata and pull the exact content that was pushed.

## 8. Extracting the Digest from Buildx Metadata

After the build command succeeds, extract the digest:

```sh
IMAGE_DIGEST="$(jq -er '.["containerimage.digest"] | select(test("^sha256:[0-9a-f]{64}$"))' build-metadata.json)"
IMAGE_REF="${CI_REGISTRY_IMAGE}@${IMAGE_DIGEST}"

printf 'IMAGE_DIGEST=%s\n' "$IMAGE_DIGEST" > image.env
printf 'IMAGE_REF=%s\n' "$IMAGE_REF" >> image.env
```

`jq -e` causes the job to fail if the field is missing or does not match the SHA-256 digest format. Never compute a digest manually from a tag or scrape arbitrary strings from logs; use the value Buildx reports for the pushed image.

Example `image.env`:

```dotenv
IMAGE_DIGEST=sha256:0123456789abcdef...
IMAGE_REF=registry.gitlab.com/group/project@sha256:0123456789abcdef...
```

This is metadata, not a secret. GitLab dotenv reports let downstream jobs receive `IMAGE_DIGEST` and `IMAGE_REF` as environment variables. Never put registry passwords, tokens, or credentials into dotenv reports.

## 9. Recording Provenance Linked to Commit and Pipeline

A digest identifies image content; provenance explains where the image came from. At a minimum, record:

- Project path and commit SHA.
- Git tag if the pipeline was triggered by a tag.
- Pipeline URL and job URL.
- Image repository, tag, and digest.
- Builder/Buildx version and build timestamp.
- Base image digest and dependency lockfile revision if applicable.
- SBOM/provenance attestation when required by policy.

Example generating JSON metadata:

```sh
jq -n \
  --arg project "$CI_PROJECT_PATH" \
  --arg commit "$CI_COMMIT_SHA" \
  --arg tag "${CI_COMMIT_TAG:-}" \
  --arg pipeline "$CI_PIPELINE_URL" \
  --arg image "$CI_REGISTRY_IMAGE" \
  --arg digest "$IMAGE_DIGEST" \
  --arg built_at "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
  '{project:$project,commit:$commit,tag:$tag,pipeline_url:$pipeline,
    image:$image,digest:$digest,built_at:$built_at}' \
  > image-provenance.json
```

This file is pipeline-generated metadata; it does not automatically become a digital signature or independently verifiable attestation. If stronger supply chain evidence is required, store BuildKit provenance/SBOM in a supported format, sign attestations with a trusted identity, and verify signatures during deployment.

Job artifacts can expire based on `expire_in`. For releases requiring long-term traceability, store provenance/attestations alongside the registry or in a storage system with appropriate retention; do not rely solely on temporary pipeline dotenv files or artifacts.

## 10. Complete GitLab CI/CD Pipeline

The example below uses Docker-in-Docker with TLS, Buildx metadata, dotenv, and digest-based verify/deploy jobs. Docker CLI and DinD must be pinned to the same organization-vetted version; `27.5.1` and digest placeholders in the example only illustrate pinning—replace them with supported versions and verified image digests in your environment.

```yaml
stages:
  - validate
  - build
  - verify
  - deploy

variables:
  DOCKER_CLI_IMAGE: "docker:27.5.1-cli@sha256:<approved-cli-image-digest>"
  DOCKER_DIND_IMAGE: "docker:27.5.1-dind@sha256:<approved-dind-image-digest>"
  DOCKER_HOST: "tcp://docker:2376"
  DOCKER_TLS_CERTDIR: "/certs"
  DOCKER_TLS_VERIFY: "1"
  DOCKER_CERT_PATH: "/certs/client"
  BUILD_PLATFORM: "linux/amd64"

validate_image:
  stage: validate
  image: alpine:3.21@sha256:<approved-alpine-image-digest>
  script:
    - test -f Dockerfile
    - test -f .dockerignore
    - ./ci/validate-image-inputs.sh
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'

build_and_push_image:
  stage: build
  image: "$DOCKER_CLI_IMAGE"
  tags:
    - protected-dind
  services:
    - name: "$DOCKER_DIND_IMAGE"
      alias: docker
  needs:
    - validate_image
  before_script:
    - apk add --no-cache jq
    - docker info
    - docker buildx version
    - printf '%s' "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
  script:
    - docker buildx create --name ci-builder --use
    - docker buildx inspect --bootstrap
    - >-
      docker buildx build
      --pull
      --push
      --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
      --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_TAG"
      --platform "$BUILD_PLATFORM"
      --build-arg VCS_REF="$CI_COMMIT_SHA"
      --metadata-file build-metadata.json
      --provenance=true
      .
    - IMAGE_DIGEST="$(jq -er '.["containerimage.digest"] | select(test("^sha256:[0-9a-f]{64}$"))' build-metadata.json)"
    - IMAGE_REF="${CI_REGISTRY_IMAGE}@${IMAGE_DIGEST}"
    - BUILDX_VERSION="$(docker buildx version)"
    - BUILT_AT="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    - printf 'IMAGE_DIGEST=%s\n' "$IMAGE_DIGEST" > image.env
    - printf 'IMAGE_REF=%s\n' "$IMAGE_REF" >> image.env
    - >-
      jq -n
      --arg project "$CI_PROJECT_PATH"
      --arg commit "$CI_COMMIT_SHA"
      --arg tag "${CI_COMMIT_TAG:-}"
      --arg pipeline "$CI_PIPELINE_URL"
      --arg job "$CI_JOB_URL"
      --arg image "$CI_REGISTRY_IMAGE"
      --arg digest "$IMAGE_DIGEST"
      --arg builder "$BUILDX_VERSION"
      --arg platform "$BUILD_PLATFORM"
      --arg built_at "$BUILT_AT"
      '{project:$project,commit:$commit,tag:$tag,pipeline_url:$pipeline,job_url:$job,image:$image,digest:$digest,builder:$builder,platform:$platform,built_at:$built_at}'
      > image-provenance.json
  artifacts:
    access: developer
    reports:
      dotenv: image.env
    paths:
      - build-metadata.json
      - image-provenance.json
    expire_in: 1 week
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'

verify_image:
  stage: verify
  image: "$DOCKER_CLI_IMAGE"
  tags:
    - protected-dind
  services:
    - name: "$DOCKER_DIND_IMAGE"
      alias: docker
  needs:
    - job: build_and_push_image
      artifacts: true
  before_script:
    - docker info
    - printf '%s' "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
  script:
    - test -n "$IMAGE_REF"
    - echo "$IMAGE_REF" | grep -Eq '@sha256:[0-9a-f]{64}$'
    - docker pull "$IMAGE_REF"
    - docker image inspect "$IMAGE_REF" > pulled-image-inspect.json
    - ./ci/smoke-test-image.sh "$IMAGE_REF"
    - printf 'Verified image: %s\n' "$IMAGE_REF" > verification.txt
  artifacts:
    access: developer
    paths:
      - pulled-image-inspect.json
      - verification.txt
    expire_in: 1 week
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'

deploy_production:
  stage: deploy
  image: registry.example.com/ci/deploy-tools@sha256:<approved-image-digest>
  tags:
    - production-deploy
  needs:
    - job: build_and_push_image
      artifacts: true
    - job: verify_image
      artifacts: false
  environment:
    name: production
  resource_group: production
  script:
    - test -n "$IMAGE_REF"
    - echo "$IMAGE_REF" | grep -Eq '@sha256:[0-9a-f]{64}$'
    - ./ci/deploy-image.sh "$IMAGE_REF"
    - printf 'DEPLOYED_IMAGE_REF=%s\n' "$IMAGE_REF" > deployment.env
  artifacts:
    access: maintainer
    paths:
      - deployment.env
    expire_in: 90 days
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
```

### Prerequisites for This Example

- GitLab Container Registry must be enabled for the project.
- Protected tag patterns must be configured, and tag creators must have appropriate permissions.
- Runners using the Docker executor must support DinD, TLS, and privileged mode per policy.
- Runners tagged `protected-dind` must be marked protected and accept jobs only from protected refs; tags only select runners, while protected settings and project permissions establish trust boundaries.
- Runners tagged `production-deploy` must be restricted to deployments and configured with least-privilege access to the production environment.
- Docker CLI and DinD images must share the same tested version; replace `27.5.1` and digest placeholders with approved image references.
- The Docker CLI image in this example is Alpine-based and includes `apk`; if choosing a different variant, install `jq` with the corresponding package manager.
- The Buildx plugin must be present in the CLI image, and the builder must be able to reach the registry.
- `validate-image-inputs.sh`, `smoke-test-image.sh`, and `deploy-image.sh` are repository scripts that must be implemented for your application.
- `deploy-image.sh` must deploy the exact `IMAGE_REF` parameter and record the digest in the deployment system.
- The `deploy-tools` image must include actual deployment tools (e.g., `kubectl` or Helm), pinned by digest and vetted before use.
- The `production` environment should be configured as protected in GitLab; deploy tokens/secrets should be granted only to this job.

The pipeline runs only on protected tags to establish a clear release path. You can extend build validation to merge requests, but never grant release push permissions or production credentials to fork pipelines.

## 11. Verifying the Exact Image Digest

The verify job does not use the `CI_COMMIT_SHA` tag; it uses `IMAGE_REF` formatted as `repository@sha256:digest`. `docker pull` must fetch the exact manifest by digest. Afterward, run checks suited to the application.

Example smoke test script:

```sh
#!/bin/sh
set -eu

IMAGE_REF="$1"

# Verify the image starts and reports healthy status.
docker run --detach --rm --name image-smoke "$IMAGE_REF"
trap 'docker stop image-smoke >/dev/null 2>&1 || true' EXIT

attempt=0
until docker exec image-smoke /service healthcheck; do
  attempt=$((attempt + 1))
  if [ "$attempt" -ge 20 ]; then
    echo "Image did not become healthy" >&2
    exit 1
  fi
  sleep 2
done
```

This illustrative script assumes the image provides `/service healthcheck` and the Docker daemon can run containers. Adjust for your application: you might check `--version`, call an internal health endpoint, or run integration tests against service dependencies. Never use `docker run` with privileged mode unless genuinely required.

If the image needs configuration to start, supply non-sensitive fixtures in the verify job. Never pass production secrets into smoke tests; test the artifact with a dedicated test environment and test credentials.

## 12. Inspecting Digests in Registries and Manifest Lists

For multi-architecture images, a digest can refer to an OCI image index/manifest list containing multiple platform manifests. When pulling by digest, Docker selects the manifest matching the client's platform from that index.

Distinctions to keep clear:

- Image index digest: identifies the collection of manifests across multiple architectures.
- Platform manifest digest: identifies the specific image for a single architecture.
- Config/layer digest: identifies internal components inside an image.

When deploying across multiple architectures, document whether the recorded digest is the index digest or a platform digest. If the goal is for a single release to support both `amd64` and `arm64`, publish a manifest list/index and deploy using the index digest so runtimes select the matching platform manifest.

You can use Buildx inspect to inspect the pushed image:

```sh
docker buildx imagetools inspect "$IMAGE_REF"
```

If the registry does not return the image by digest, check read permissions, whether the push finished, registry proxies/caches, and metadata files. Never substitute a tag for a digest just to turn the verify job green.

## 13. Using Digests in Deployment

The deploy job must receive `IMAGE_REF` from the build job's dotenv artifact and run only after `verify_image` succeeds. Deployment scripts must not rebuild or resolve mutable tags.

Example with a Kubernetes Deployment:

```sh
kubectl set image deployment/service \
  service="$IMAGE_REF" \
  --namespace production

kubectl rollout status deployment/service \
  --namespace production \
  --timeout=180s
```

`IMAGE_REF` should be `registry/repository@sha256:...`. The service account used by the deploy job should have least-privilege permissions on the `production` namespace. In real environments, manage versioned manifests/Helm/Kustomize and record the digest in desired state rather than relying solely on unaudited imperative commands.

Once rollout completes, record:

- Release tag and commit SHA.
- Image repository and digest.
- Pipeline/job URL.
- Environment and deployment ID.
- Deployment timestamp and rollout result.
- Previous digest to support rollback.

## 14. Rolling Back Using a Previously Deployed Digest

Rollbacks should point to the digest of a previously verified image. Do not use tags like `previous` or `stable` if those tags can be overwritten.

Example:

```sh
kubectl set image deployment/service \
  service="registry.gitlab.com/group/project@sha256:<previous-digest>" \
  --namespace production

kubectl rollout status deployment/service \
  --namespace production \
  --timeout=180s
```

Before rolling back, verify the old digest is still present in the registry, has provenance, and is compatible with the current schema/configuration. Rolling back an image does not automatically roll back database migrations or external state; maintain a separate data compatibility plan.

## 15. Securing Build Secrets with BuildKit

Some builds need to access private package registries or fetch internal dependencies. Never pass credentials via Docker build arguments:

```sh
# Do not do this
docker build --build-arg NPM_TOKEN="$NPM_TOKEN" .
```

Build args can surface in metadata, image history, or build output depending on usage. Use BuildKit secret mounts instead:

```dockerfile
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    npm ci
```

Build command:

```sh
docker buildx build \
  --secret id=npmrc,src="$NPMRC_FILE" \
  --push \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" \
  --metadata-file build-metadata.json \
  .
```

`NPMRC_FILE` should be a protected CI/CD file variable granted only to protected tag jobs. Secret mounts expose the file only during the corresponding `RUN` step; do not `COPY` the file into the image and do not print its contents to logs. Delete any temporary files created by the job once they are no longer needed.

## 16. SBOM and Provenance Attestations

A digest identifies image contents, but on its own it does not explain which source, toolchain, or dependencies produced the image. To improve traceability:

- Generate an SBOM from the final image or trusted build metadata.
- Store provenance linking commit, pipeline, builder, and base image.
- Sign images or attestations using a managed CI identity.
- Verify signatures/provenance before deploying to production.
- Store evidence alongside the digest in the registry or a long-retention artifact store.

Buildx provides `--provenance` and `--sbom` options in supported versions. Check your Buildx version, registry type, and verification tools to understand how attestations are stored and retrieved. Do not assume a JSON file generated by a job is signed or independently proves origin.

Example adding SBOM if supported by your Buildx and registry:

```sh
docker buildx build \
  --push \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" \
  --metadata-file build-metadata.json \
  --provenance=true \
  --sbom=true \
  .
```

If using an external scanner, scan the image by digest after pushing and attach the report to that exact digest. Do not scan a mutable tag and record results as if they belonged to a specific digest.

## 17. Protecting Push, Verify, and Deploy Permissions

Separate permissions by job function:

| Job | Required Permissions | Permissions to Avoid |
| --- | --- | --- |
| Build/push | Push images to project registry; read required dependencies | Production deploy credentials unless also deploying |
| Verify | Pull image by digest and run tests | Registry write or production access |
| Deploy | Read published image; update target environment | Modify source/tags or push new images |
| Rollback | Read prior release digest and update environment | Overwrite published images |

Safeguards:

- Use protected tags and protected environments.
- Never expose protected variables to fork pipelines or untrusted branches.
- Use job tokens or deploy tokens with minimal scopes.
- Separate privileged build runners from deploy runners where possible.
- Never share Docker sockets/credentials across workloads of different trust levels.
- Never store `docker config.json` containing credentials in artifacts or caches.
- Restrict who can push release tags or delete published images.
- Maintain an audit trail for deploy and rollback actions.

## 18. Ensuring Reproducibility and Traceability

Building the same commit can yield different digests if build inputs vary. Sources of variation include:

- Base image tags pointing to new digests.
- Dependencies resolved without locked versions/checksums.
- Toolchain or BuildKit version changes.
- Build scripts downloading unpinned resources.
- Nondeterministic timestamps or metadata baked into layers.
- Builds running on different architectures or platforms.

To reduce variance:

- Pin base images by digest.
- Commit lockfiles and use locked dependency installation modes.
- Pin builder/Buildx and CI images to tested versions.
- Record non-sensitive build arguments and platform.
- Record provenance per digest.
- For multi-platform builds, explicitly specify `--platform` and store the index digest.

Bit-for-bit reproducibility depends on the toolchain and application; do not claim two builds are identical solely because they share a commit SHA. The digest returned by the actual build is the definitive identifier for the pushed artifact.

## 19. Common Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `docker login` fails | Registry disabled, job token lacks permissions, or empty variables | Check `CI_REGISTRY*`, registry settings, and job token permissions |
| Cannot connect to Docker daemon | DinD service not ready, wrong TLS volume, or wrong `DOCKER_HOST` | Check service logs, TLS cert path, and runner volumes |
| Runner rejects privileged service | Runner disallows privileged DinD | Use an approved dedicated runner or rootless builder |
| `docker buildx` not found | CLI image lacks the plugin or uses an incompatible version | Pin a Docker CLI image with Buildx and verify `docker buildx version` |
| Buildx push succeeds without digest | Metadata file not written or wrong jq filter | Preserve `build-metadata.json`, inspect `containerimage.digest`, and fail closed |
| Downstream job missing `IMAGE_REF` | Dotenv report not downloaded via `needs` or malformed file | Declare `artifacts:reports:dotenv`, `needs:artifacts: true`, and check `image.env` |
| Pull by digest returns 404 | Push incomplete, wrong digest extracted, or missing read permissions | Check registry manifest, digest, and auth; never fall back to tags |
| Verify job pulls image but smoke test fails | Image fails to start, missing config, or broken healthcheck | Run runtime-appropriate checks with safe fixtures |
| Deploy runs a different image than verify | Deploy used a mutable tag or rebuilt the image | Pass and deploy only `IMAGE_REF` by digest |
| Same commit produces different digests | Base image/dependency/toolchain changed | Pin digests, lock dependencies, and record provenance |
| Multi-arch image runs wrong platform | Used platform manifest digest or omitted architecture in build | Publish/verify manifest index and specify platforms explicitly |
| Provenance cannot be retrieved | Registry/Buildx does not store attestations as expected | Check versions, registry support, and inspect/verify tools |

## 20. Hands-On Exercises

### Exercise A — Build and Push Image

1. Create a multi-stage Dockerfile and `.dockerignore`.
2. Enable Container Registry for the project.
3. Configure protected tags and a dedicated runner.
4. Create a test release tag on a reviewed commit.
5. Run the `build_and_push_image` job.
6. Confirm the commit tag appears in the registry.
7. Open `build-metadata.json` and locate `containerimage.digest`.

Expected result: the job produces an image and the metadata file contains a properly formatted `sha256:` digest.

### Exercise B — Verify by Digest

1. Check that `image.env` contains `IMAGE_REF` ending with `@sha256:<64 hex>`.
2. Run the verify job and confirm pulling by digest succeeds.
3. Run the smoke test on that exact pulled image.
4. Compare the verified digest against the digest in provenance.

Expected result: the verify job does not reference mutable tags and does not rebuild the image.

### Exercise C — Deploy and Rollback

1. Configure the `production` environment as protected.
2. Run the manual deploy job using the verified digest.
3. Record the digest in deployment metadata.
4. Test rolling back to a previous release digest in a test environment.
5. Confirm the runtime is running the exact specified digest.

Expected result: both deployment and rollback use digest-based image references.

### Exercise D — Failure Scenarios

- Edit `IMAGE_REF` to an invalid digest and confirm verification fails.
- Remove pull permissions from the verify job and confirm it does not fall back to a tag.
- Run the pipeline on an unprotected branch/fork and confirm no production secrets are exposed.
- Change the base image digest and rebuild; observe the new image digest.
- Recreate a test tag and verify registry policy prevents overwriting release tags if configured.

## Completion Checklist

- [ ] Dockerfile uses pinned base images and includes source metadata.
- [ ] `.dockerignore` excludes unnecessary files from the build context.
- [ ] Runner has the appropriate executor and permissions for the builder.
- [ ] Registry login uses `--password-stdin` and does not print credentials.
- [ ] Protected tag pipeline builds and pushes the image exactly once.
- [ ] Buildx writes `build-metadata.json` and the job extracts `containerimage.digest`.
- [ ] `IMAGE_REF` is formatted as `repository@sha256:...` and passed via dotenv report.
- [ ] Provenance links the image digest to the commit and pipeline.
- [ ] Verify job pulls and tests the exact image by digest.
- [ ] Deploy job runs only after verify and uses the same `IMAGE_REF`.
- [ ] Production environment is protected and deployments maintain an audit trail.
- [ ] Rollback uses a previously verified digest.
- [ ] Secrets never enter build args, image layers, artifacts, or caches.
- [ ] SBOM/provenance attestations are stored and verified if required by policy.

## References

- [GitLab Docs: Build and push container images](https://docs.gitlab.com/user/packages/container_registry/build_and_push_images/) — registry authentication and build/push in CI/CD.
- [GitLab Docs: Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/) — `CI_REGISTRY`, `CI_REGISTRY_IMAGE`, `CI_REGISTRY_USER`, `CI_REGISTRY_PASSWORD`, and commit/pipeline metadata.
- [GitLab Docs: CI/CD job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/) — passing dotenv reports and artifacts between jobs.
- [Docker Docs: Buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/) — `--push`, `--metadata-file`, provenance, and SBOM.
- [Docker Docs: Image digests](https://docs.docker.com/dhi/core-concepts/digests/) — identifying images by digest.

By building once, extracting the digest from the push metadata, and using that same digest across verification and deployment, the pipeline establishes an end-to-end chain of traceability from commit to running image. Tags help humans find versions; digests ensure every stage tests and deploys the exact same image content.
