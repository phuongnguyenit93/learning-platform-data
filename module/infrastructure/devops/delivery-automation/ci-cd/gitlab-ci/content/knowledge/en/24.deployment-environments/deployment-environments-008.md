# Identifying deployed versions using commit and digest

When an application runs in staging or production, operations teams need to answer two exact questions: **which source code produced this version** and **which binary or container image is running**. Tag names like `latest`, `stable`, or `v2.4.0` help humans recognize a version, but tags can be reassigned to different content. Therefore, recording only a tag name in deployment history is not enough to identify the exact content that ran.

A traceable deployment workflow should record at least:

- **Commit SHA:** identifies the source code revision that was built.
- **Artifact digest:** identifies the exact container image or artifact that was released.
- **Environment:** identifies the environment receiving that version.
- **Pipeline and job:** identifies the build run and deploy run that produced and delivered the version to the environment.
- **Deployment record:** records the deployment timestamp and verification outcome.

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. This lesson focuses on linking commit SHAs with OCI image digests, promoting the same image across multiple environments, and storing evidence to identify the exact running version.

## 1. Commit SHA and image digest identify two different objects

Commit SHAs and image digests are both hash values, but they identify different objects.

**Commit SHA** is the identifier of a commit in Git. It represents a repository revision, including file snapshots and commit metadata. GitLab provides the `CI_COMMIT_SHA` variable containing the revision the pipeline is building.

**Image digest** is the content identifier of an image manifest or image index in an OCI registry. Digests typically take the form `sha256:` followed by 64 hexadecimal characters. It is computed from the manifest or index contents, so changing the referenced content yields a different digest.

Example:

~~~text
Source repository:
  commit = 8a7f2c... (CI_COMMIT_SHA)

Container registry:
  image = registry.example.com/team/api
  tag   = 8a7f2c...
  digest= sha256:4f8b... (64 hex characters)

Deployment:
  environment = production
  image_ref   = registry.example.com/team/api@sha256:4f8b...
~~~

The commit SHA answers "which source code was used?". The image digest answers "which image was deployed?". Both must be recorded to link source to artifact.

A single commit does not uniquely determine a single image by itself. The same commit can be built with a different JDK or base image, different dependency resolution, different build arguments, or a different target architecture. Conversely, without storing provenance, looking solely at a digest cannot reliably deduce the source commit either.

In merge request pipelines using merged results, `CI_COMMIT_SHA` can be the SHA of the temporary merge commit GitLab creates to test combining the source and target branches. When releasing, record the exact SHA the pipeline actually built; if you also need to link back to the merge request's original commit, store the source branch SHA separately. For releases from protected branches or tags, verify that the pipeline is building the intended release ref.

For non-container artifacts such as JARs or WARs, use the SHA-256 checksum of the packaged file and store that checksum alongside the commit SHA. Do not force a JAR file's checksum into the `image@sha256:...` syntax; that syntax is for container image references in a registry.

## 2. Distinguishing tags, commit SHAs, and digests

Container registries allow referencing images by tag or by digest.

| Component | Example | Meaning | Can the referenced target change? |
| --- | --- | --- | --- |
| Human-readable tag | `api:v2.4.0` | Version name assigned by the team | Yes, if the registry permits overwriting tags |
| Commit-based tag | `api:8a7f2c...` | Tag tied to the commit SHA | Yes, unless the registry enforces an immutable tag policy |
| Digest | `api@sha256:4f8b...` | Content identifier of the manifest or index | Cannot change content while keeping the same digest |
| Commit SHA | `8a7f2c...` | Revision in Git | Identifies a specific commit |

A tag is a convenient reference name. A digest is a content identifier. A tag can point to a new digest after being pushed again; therefore, two deployments using the same tag can still run different images.

For example, tag `api:stable` today points to digest A. After another push, that tag may point to digest B. If the environment records only `api:stable`, history is insufficient to know which exact image ran.

When deploying containers, use the form:

~~~text
registry.example.com/team/api@sha256:4f8b...
~~~

This is how you pin an image by digest. Tags remain helpful for searching or displaying versions, but deployments must record the actual digest.

## 3. Digests operate on a content-addressable model

An OCI image is composed of parts such as a manifest, config, and filesystem layers. The manifest references the config and layers; each object is identified by the digest of its content.

For multi-architecture images, an image index (also called a manifest list) can reference manifests for each platform, such as `linux/amd64` and `linux/arm64`.

~~~mermaid
flowchart TD
  A["Image reference"] --> B["OCI image index (digest)"]
  B --> C["Manifest linux/amd64"]
  B --> D["Manifest linux/arm64"]
  C --> E["Config + filesystem layers"]
  D --> F["Config + filesystem layers"]
~~~

If the digest is taken from the image index, the runtime picks the child manifest matching the node's architecture. Using the index digest pins the released multi-architecture image set. If you need to identify the specific manifest on a single platform, record both the platform and the corresponding manifest digest.

Do not confuse different digest types in build metadata:

- `containerimage.digest`: digest of the published image manifest or index, typically the value to use as the image reference.
- `containerimage.config.digest`: digest of the config object inside the image; do not use it in place of the image reference.
- Individual layer digests: identify individual layers, not a complete reference for deploying the image.

With Docker Buildx, the `containerimage.digest` field in the metadata file is the value to read to construct `IMAGE_REF`.

## 4. Why should you not deploy by tag alone?

Deploying by tag can introduce drift between environments:

1. A build pipeline pushes `api:stable` to the registry.
2. Staging deploys `api:stable`.
3. Another pipeline pushes a new image to the same tag.
4. Production deploys `api:stable`.
5. Staging and production may now be running two different images even though both deployment manifests specify the exact same tag name.

When using digests, both staging and production reference the exact same content:

~~~text
Staging:
  registry.example.com/team/api@sha256:4f8b...

Production:
  registry.example.com/team/api@sha256:4f8b...
~~~

Kubernetes also recommends using digests when you need to guarantee that Pods run the exact same image version. If using only mutable tags, Pods created at different times can end up running different contents.

Tagging by commit helps locate images in the registry, but does not by itself make the tag immutable. If you need to protect tags, configure immutable tags or policies restricting overwrite permissions in the registry. Deployments should still pin digests.

## 5. Build once, promote the same digest

A traceable deployment workflow should separate three activities:

1. **Build:** create the image from a specific commit, push to the registry, and capture the digest.
2. **Test:** test the exact image that was pushed, without building a separate image for testing.
3. **Deploy/promote:** advance the same image digest across staging and production.

~~~mermaid
flowchart LR
  A["Git commit SHA"] --> B["Build image"]
  B --> C["Push registry"]
  C --> D["Capture image digest"]
  D --> E["Test exact digest"]
  E --> F["Deploy staging"]
  F --> G["Approval"]
  G --> H["Deploy production"]
  H --> I["Record commit + digest + environment"]
~~~

Do not rebuild a separate image for production if the goal is to promote the exact artifact tested in staging. Rebuilding, even from the same source commit, can still produce different outputs due to base images, dependencies, build arguments, or build timing.

Each environment should receive the exact `IMAGE_REF` determined at the build step. Differences between staging and production belong in runtime configuration, secrets, and environment resources—not in a rebuilt binary.

## 6. Attaching commit SHA to image metadata

OCI images can contain labels to record provenance and build metadata. Helpful labels include:

| Label | Suggested value |
| --- | --- |
| `org.opencontainers.image.revision` | Full commit SHA |
| `org.opencontainers.image.source` | Repository URL |
| `org.opencontainers.image.version` | Version or release tag |
| `org.opencontainers.image.created` | Image build timestamp in UTC |
| `org.opencontainers.image.title` | Application or service name |

Example Dockerfile:

~~~dockerfile
FROM eclipse-temurin:21-jre

ARG VCS_REF
ARG VERSION

LABEL org.opencontainers.image.revision="$VCS_REF" \
      org.opencontainers.image.version="$VERSION" \
      org.opencontainers.image.title="orders-api"

WORKDIR /app
COPY build/libs/orders-api.jar app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

The example above uses a base image tag for readability. For reproducible release builds, pin the base image by a verified digest, such as `FROM eclipse-temurin:21-jre@sha256:<base-image-digest>`, and update the digest through a base image upgrade process. Pinning the output image is insufficient if the base image and input dependencies can still change.

The pipeline passes values during build:

~~~bash
docker buildx build \
  --build-arg VCS_REF="$CI_COMMIT_SHA" \
  --build-arg VERSION="$CI_COMMIT_TAG" \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" \
  .
~~~

If the pipeline does not run on a tag, `CI_COMMIT_TAG` is empty. You can use a version from a build file or pass a fallback value with a clear convention.

Labels help operators inspect metadata inside an image, but labels alone are not cryptographic proof. Someone could build a different image and manually set the same revision label. For stronger provenance verification, combine digests with signatures and provenance/attestation.

## 7. Capturing the digest after push with Docker Buildx

Do not try to compute the digest from a tag or guess it from the image name. Capture the digest from the push output of the registry/build tool.

Docker Buildx supports `--metadata-file`. After a successful build and push, the JSON file contains result metadata, including `containerimage.digest`.

Example command:

~~~bash
docker buildx build \
  --push \
  --metadata-file image-metadata.json \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" \
  --label "org.opencontainers.image.revision=$CI_COMMIT_SHA" \
  --label "org.opencontainers.image.source=$CI_PROJECT_URL" \
  .
~~~

Reading the digest:

~~~bash
IMAGE_DIGEST="$(jq -er '."containerimage.digest"' image-metadata.json)"
printf '%s\n' "$IMAGE_DIGEST" | grep -Eq '^sha256:[0-9a-f]{64}$'
IMAGE_REF="$CI_REGISTRY_IMAGE@$IMAGE_DIGEST"
printf 'IMAGE_DIGEST=%s\n' "$IMAGE_DIGEST"
printf 'IMAGE_REF=%s\n' "$IMAGE_REF"
~~~

The validation command ensures the value has SHA-256 format. If the metadata file lacks the field or the value is malformed, the job should fail before producing deployment artifacts.

Do not take `containerimage.config.digest` instead of `containerimage.digest`. The config digest identifies the config object; the image reference requires the manifest or index digest.

## 8. Passing digests between jobs via dotenv artifacts

GitLab CI/CD can pass the digest from the build job to the deploy job via a dotenv report. The build job creates `image.env` and declares it under `artifacts:reports:dotenv`.

Example:

~~~yaml
stages:
  - build
  - test
  - deploy

build_image:
  stage: build
  image: docker:27.5.1-cli
  services:
    - name: docker:27.5.1-dind
      alias: docker
  variables:
    DOCKER_HOST: tcp://docker:2376
    DOCKER_TLS_CERTDIR: "/certs"
    DOCKER_TLS_VERIFY: "1"
    DOCKER_CERT_PATH: "$DOCKER_TLS_CERTDIR/client"
  before_script:
    - apk add --no-cache jq
    - echo "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
    - docker buildx create --use --name ci-builder
  script:
    - docker buildx build --push --metadata-file image-metadata.json --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" --label "org.opencontainers.image.revision=$CI_COMMIT_SHA" --label "org.opencontainers.image.source=$CI_PROJECT_URL" .
    - IMAGE_DIGEST="$(jq -er '."containerimage.digest"' image-metadata.json)"
    - printf '%s\n' "$IMAGE_DIGEST" | grep -Eq '^sha256:[0-9a-f]{64}$'
    - printf 'IMAGE_DIGEST=%s\n' "$IMAGE_DIGEST" > image.env
    - printf 'IMAGE_REF=%s@%s\n' "$CI_REGISTRY_IMAGE" "$IMAGE_DIGEST" >> image.env
    - printf 'SOURCE_COMMIT=%s\n' "$CI_COMMIT_SHA" >> image.env
    - printf 'IMAGE_TAG=%s\n' "$CI_COMMIT_SHA" >> image.env
  artifacts:
    reports:
      dotenv: image.env
    paths:
      - image.env
      - image-metadata.json
    expire_in: 30 days
~~~

The Runner must support Docker-in-Docker and be configured with appropriate permissions, typically privileged mode. If your organization uses BuildKit, Buildah, or another builder, keep the same principle: capture the actual digest after push and store it in an artifact.

With Docker-in-Docker using TLS, the Runner must mount a shared volume for client certificates, typically `/certs/client`, according to the Docker executor configuration. If the Runner does not have privileged mode enabled or does not share the certificate volume properly, the Docker daemon service may fail to start or the CLI may fail to connect. Adjust image versions and Runner configuration according to standards approved by your administrator.

In downstream jobs, declare `needs` with `artifacts: true` to receive the dotenv report:

~~~yaml
test_published_image:
  stage: test
  image: docker:27.5.1-cli
  needs:
    - job: build_image
      artifacts: true
  script:
    - test -n "$IMAGE_REF"
    - docker pull "$IMAGE_REF"
    - ./scripts/test-container-image.sh "$IMAGE_REF"
~~~

GitLab loads the dotenv values as job variables. Thus, test and deploy jobs use the exact digest produced by the build job.

Do not reconstruct `IMAGE_REF` from a tag in the deploy job. Use the variable passed from the build job and verify its presence before deploying.

Dotenv artifacts should contain only non-sensitive metadata such as digests, image references, and commit SHAs. Do not use dotenv reports to pass passwords, tokens, or private keys; artifacts can be downloaded by jobs and users with corresponding access.

## 9. Deploying an image by digest to a GitLab Environment

A GitLab Environment represents a specific deployment target such as development, staging, or production. When a deploy job declares `environment:name`, GitLab creates or updates the environment and records a deployment in the environment's history once the job runs the deployment.

Useful predefined variables:

| Variable | Meaning |
| --- | --- |
| `CI_COMMIT_SHA` | Commit built by the pipeline. |
| `CI_COMMIT_REF_NAME` | Branch or tag of the pipeline. |
| `CI_PIPELINE_ID` | Pipeline ID. |
| `CI_JOB_ID` | Current deploy job ID. |
| `CI_ENVIRONMENT_ID` | Environment ID, when the job declares an environment name. |
| `CI_ENVIRONMENT_NAME` | Environment name. |
| `CI_ENVIRONMENT_URL` | Environment URL, when declared. |
| `CI_ENVIRONMENT_TIER` | Environment tier. |

Example staging deployment:

~~~yaml
deploy_staging:
  stage: deploy
  image: alpine:3.21
  needs:
    - job: build_image
      artifacts: true
    - job: test_published_image
      artifacts: false
  before_script:
    - apk add --no-cache jq
  script:
    - test -n "$IMAGE_DIGEST"
    - test "$IMAGE_REF" = "$CI_REGISTRY_IMAGE@$IMAGE_DIGEST"
    - ./scripts/deploy.sh "$IMAGE_REF" staging
    - ./scripts/verify-deployment.sh "$IMAGE_REF" staging
    - |
      jq -n \
        --arg environment "$CI_ENVIRONMENT_NAME" \
        --arg environment_id "$CI_ENVIRONMENT_ID" \
        --arg commit "$CI_COMMIT_SHA" \
        --arg digest "$IMAGE_DIGEST" \
        --arg image "$IMAGE_REF" \
        --arg pipeline "$CI_PIPELINE_ID" \
        --arg job "$CI_JOB_ID" \
        --arg deployed_at "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
        '{environment: $environment, environment_id: $environment_id, commit: $commit, image_digest: $digest, image_ref: $image, pipeline_id: $pipeline, deploy_job_id: $job, deployed_at: $deployed_at}' \
        > deployment-record.json
  artifacts:
    paths:
      - deployment-record.json
    expire_in: 1 year
  environment:
    name: staging
    url: https://staging.example.com
    deployment_tier: staging
~~~

The `deploy.sh` and `verify-deployment.sh` scripts belong to the project and must deploy the image and confirm the actual workload is using the passed image reference. The `deployment-record.json` artifact stores evidence linking commit, digest, pipeline, job, and environment.

GitLab Environment history shows which deployments were created. JSON metadata helps teams trace a specific digest even when cross-checking against external runtime systems or observability tools.

## 10. Example updating a Kubernetes Deployment with an image digest

In Kubernetes, a container's `image` field can accept a digest-based reference. Example:

~~~bash
kubectl set image deployment/orders-api \
  orders-api="$IMAGE_REF" \
  --namespace=staging

kubectl rollout status deployment/orders-api \
  --namespace=staging \
  --timeout=180s
~~~

Where `IMAGE_REF` has the form:

~~~text
registry.example.com/team/orders-api@sha256:4f8b...
~~~

To check whether Pods have been updated, inspect the image declared in the Pod spec:

~~~bash
kubectl get pods \
  --namespace=staging \
  --selector=app=orders-api \
  -o jsonpath='{range .items[*]}{.spec.containers[*].image}{"\n"}{end}'
~~~

To inspect the image ID reported by the runtime:

~~~bash
kubectl get pods \
  --namespace=staging \
  --selector=app=orders-api \
  -o jsonpath='{range .items[*]}{.status.containerStatuses[*].imageID}{"\n"}{end}'
~~~

With multi-architecture images, the Pod spec can retain the index digest in the image reference while runtime `imageID` reflects the child manifest matching the node architecture. When comparing, understand whether the digest being inspected is the index or the platform manifest.

Do not merely check that `kubectl set image` returns success. Wait for rollout completion, check Pod readiness, and verify health endpoints. If the rollout fails, record both the requested digest and the actual digest reported by the workload.

## 11. Promoting the same digest from staging to production

A safe deployment approach is to build once and promote the same artifact across environments.

~~~yaml
deploy_production:
  stage: deploy
  image: alpine:3.21
  needs:
    - job: build_image
      artifacts: true
    - job: test_published_image
      artifacts: false
    - job: deploy_staging
      artifacts: false
  before_script:
    - apk add --no-cache jq
  script:
    - test -n "$IMAGE_DIGEST"
    - test "$IMAGE_REF" = "$CI_REGISTRY_IMAGE@$IMAGE_DIGEST"
    - ./scripts/deploy.sh "$IMAGE_REF" production
    - ./scripts/verify-deployment.sh "$IMAGE_REF" production
    - |
      jq -n \
        --arg environment "$CI_ENVIRONMENT_NAME" \
        --arg commit "$CI_COMMIT_SHA" \
        --arg digest "$IMAGE_DIGEST" \
        --arg image "$IMAGE_REF" \
        --arg pipeline "$CI_PIPELINE_ID" \
        --arg job "$CI_JOB_ID" \
        --arg deployed_at "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
        '{environment: $environment, commit: $commit, image_digest: $digest, image_ref: $image, pipeline_id: $pipeline, deploy_job_id: $job, deployed_at: $deployed_at}' \
        > deployment-record.json
  artifacts:
    paths:
      - deployment-record.json
    expire_in: 1 year
  environment:
    name: production
    url: https://app.example.com
    deployment_tier: production
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
    - when: never
  allow_failure: false
~~~

This example permits production deployment only on protected tags and requires a manual action. The project must configure protected tags, a protected environment, and corresponding deploy permissions. Real-world configurations can incorporate approval rules or other organizational release processes.

The critical point is that the production job receives the exact same `IMAGE_REF` from the build job. Do not run Docker build again in the production job. If staging tested digest A, production must also deploy digest A.

## 12. Recording deployment identity outside GitLab

GitLab stores environment and deployment job history. However, for incident investigation or long-term auditing, teams should maintain a deployment record that can be exported and queried independently.

JSON example:

~~~json
{
  "service": "orders-api",
  "environment": "production",
  "source": {
    "project": "platform/orders-api",
    "commit_sha": "8a7f2c1d...",
    "ref": "v2.4.0"
  },
  "artifact": {
    "image": "registry.example.com/team/orders-api",
    "tag": "8a7f2c1d...",
    "digest": "sha256:4f8b..."
  },
  "deployment": {
    "pipeline_id": "8124",
    "job_id": "44120",
    "deployed_at": "2026-12-01T12:00:00Z",
    "result": "success"
  }
}
~~~

Key fields:

- `service`: service or workload deployed.
- `environment`: environment name.
- `commit_sha`: source revision.
- `image.digest`: digest of the deployed image.
- `pipeline_id` and `job_id`: links to GitLab logs.
- `deployed_at`: deployment timestamp in UTC.
- `result`: post-deploy verification outcome.

The deployment record can be stored as a GitLab Job Artifact, sent to a deployment tracking service, or written to a release metadata store. Do not record secrets, tokens, passwords, or sensitive environment variable contents in the record.

If the record exists solely as a short-lived artifact, it may disappear before an investigation needs it. Choose an appropriate retention period or store release records in longer-lived storage.

## 13. Verifying the image has the right source and digest

A digest guarantees the content identity of the image. It does not by itself prove the image was built from a trusted repository or pipeline.

For stronger provenance verification, combine:

1. **Commit label:** record revision in OCI metadata.
2. **Build provenance:** store builder, source, materials, and image build process details.
3. **SBOM:** record the list of components and dependencies inside the image.
4. **Image signature:** sign the image by digest.
5. **Pre-deploy verification:** verify signatures and policies before updating workloads.

GitLab provides guidance on using Cosign to sign images by digest. The signing workflow captures the digest after push, signs that exact digest, and verifies the signature before deploying. This prevents accidentally signing a tag that was later altered.

Illustrative digest verification in a deployment job:

~~~bash
test -n "$IMAGE_DIGEST"
case "$IMAGE_REF" in
  "$CI_REGISTRY_IMAGE@$IMAGE_DIGEST") ;;
  *)
    echo "Image reference does not match the recorded digest"
    exit 1
    ;;
esac
~~~

If the project uses Cosign, add a job to verify the signature and provenance against your organization's identity policy. Do not merely check that "a signature exists"; verify the permitted signer, issuer, repository, workflow, and commit.

## 14. Rolling back using a previously deployed digest

Rollback must restore the exact artifact that previously ran. If deployment records store digests, teams can take the previous digest and redeploy without rebuilding the old commit.

Example:

~~~text
Current production:
  commit = 9bc123...
  digest = sha256:bbbb...

Previous stable deployment:
  commit = 8a7f2c...
  digest = sha256:aaaa...
~~~

Rollback uses:

~~~bash
PREVIOUS_IMAGE_REF="registry.example.com/team/orders-api@sha256:aaaa..."
./scripts/deploy.sh "$PREVIOUS_IMAGE_REF" production
./scripts/verify-deployment.sh "$PREVIOUS_IMAGE_REF" production
~~~

Do not use a `previous` or `stable` tag without verifying which digest the tag currently points to. If the tag has been reassigned, a rollback could deploy the wrong image.

Before rolling back, verify:

- The old digest still exists in the registry and can be pulled.
- The image is compatible with the current database schema and API.
- Migrations can be rolled back or the older application remains compatible with the newer schema.
- Secrets and runtime configuration match the older version.
- Health checks and rollout verification can confirm the outcome.

Rolling back an image does not automatically roll back database migrations or modified data. Maintain a separate plan for data and schema.

## 15. Managing digests for multi-architecture images

An image can contain multiple manifests for different architectures. Buildx can push an image index pointing to `amd64`, `arm64`, and other platform manifests.

When storing digests:

- Record the index digest if you want a single shared reference across architectures.
- Also record the list of published platforms.
- If you need to cross-check runtime images on specific nodes, store each platform and its child manifest digest.
- Do not compare a config digest with an index digest as if they were the same object.

Example metadata:

~~~json
{
  "image_ref": "registry.example.com/team/api@sha256:1111...",
  "index_digest": "sha256:1111...",
  "platforms": [
    {
      "platform": "linux/amd64",
      "manifest_digest": "sha256:aaaa..."
    },
    {
      "platform": "linux/arm64",
      "manifest_digest": "sha256:bbbb..."
    }
  ]
}
~~~

The values above illustrate structure only. Actual digests must be read from build metadata or the registry after pushing.

## 16. Troubleshooting common issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Staging and production use the same tag but run different images | Tag was pushed again between the two deployments | Capture the digest after build and deploy using `image@sha256:...`. |
| Cannot read `containerimage.digest` | Buildx metadata file was not created, push failed, or jq did not find the key | Check build exit code, metadata contents, and validate the key before creating dotenv. |
| `IMAGE_REF` is empty in deploy job | Deploy job did not download dotenv artifact or `needs` lacks artifacts | Declare `needs: build_image` with `artifacts: true`; inspect dotenv file. |
| Image pull fails after deploy | Missing registry credentials, digest does not exist, or image was cleaned up | Check pull permissions and retention policies; retain active digests and rollback releases. |
| Digest in manifest differs from deployed digest | Deploy pipeline recreated a tag or resolved a tag instead of using the digest artifact | Pass `IMAGE_REF` unmodified from the build job and validate before deploy. |
| Kubernetes runs Pods with an image ID differing from the index digest | Runtime displays the platform manifest digest for the node's architecture | Check platform and match child manifest against the OCI index. |
| Commit label does not match pipeline commit | Build args or labels sourced from the wrong variable | Pass full `CI_COMMIT_SHA` directly and save it with the deployment record. |
| GitLab does not display environment deployment | Job lacks `environment:name` or did not complete deployment successfully | Check the `environment` keyword and deploy job status. |
| Rolling back an old tag deploys the wrong image | Tag was overwritten or deleted | Roll back using the digest saved in the deployment record. |
| Same commit produces different digests | Base image, dependencies, build arguments, or build timestamps differ | Pin toolchain and dependencies; store provenance and build metadata. |
| Signature verification fails | Signature does not match digest or signer is disallowed by policy | Check digest, issuer, identity, repository, and attestation policy. |

## 17. Pre-deploy version identification checklist

- [ ] Pipeline records the full commit SHA from `CI_COMMIT_SHA`.
- [ ] Images are tagged with the full commit SHA for easy lookup.
- [ ] After push, the pipeline captures the actual digest from Buildx or the registry.
- [ ] `containerimage.digest` is distinguished from `containerimage.config.digest`.
- [ ] The digest format is validated before creating deployment artifacts.
- [ ] Build job stores `IMAGE_DIGEST`, `IMAGE_REF`, and `SOURCE_COMMIT` via a dotenv report.
- [ ] Test and deploy jobs download the exact artifact from the build job.
- [ ] Deployments use `image@sha256:...`, not merely mutable tags.
- [ ] Staging and production promote the exact same digest.
- [ ] GitLab deployment jobs declare `environment:name` and deployment tier.
- [ ] Deployment records store commit, digest, pipeline ID, deploy job ID, environment, and timestamp.
- [ ] Workloads are verified after deploy, including rollout and health checks.
- [ ] Older digests are retained in the registry under retention policies to support rollbacks.
- [ ] Rollbacks use the recorded digest.
- [ ] For multi-architecture images, index digests and platform details are stored.
- [ ] For high security requirements, signatures, provenance, and SBOMs are verified before deploy.
- [ ] Deployment metadata contains no secrets or credentials.

## 18. References

- [GitLab Predefined CI/CD Variables](https://docs.gitlab.com/ci/variables/predefined_variables/) — `CI_COMMIT_SHA`, `CI_ENVIRONMENT_NAME`, `CI_ENVIRONMENT_ID`, `CI_ENVIRONMENT_URL`, and deployment tiers.
- [GitLab Environments](https://docs.gitlab.com/ci/environments/) — creating environments, declaring deployment jobs, and viewing deployment history.
- [GitLab Sign and Verify Container Images](https://docs.gitlab.com/artifact-registry/workflows/sign_images/) — building images, capturing digests after push, and signing images by digest.
- [Docker Buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/) — using `--metadata-file` to capture digests from build results.
- [OCI Image Manifest Specification](https://github.com/opencontainers/image-spec/blob/main/manifest.md) — content-addressable images, manifests, and image indexes.
- [Kubernetes Images](https://kubernetes.io/docs/concepts/containers/images/) — using digests to pin images and understanding how runtimes pull images.
