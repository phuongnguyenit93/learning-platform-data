# Attaching Release Versions, Commit IDs, and Traceability Metadata to Images

In the **Integrating Images into Continuous Integration and Delivery** chapter, a container image is the product of a build process. When an image is pushed to a registry, deployed across multiple environments, or kept in circulation for an extended period, operations teams need to know which release it belongs to, which source commit built it, which builder produced it, and when it was created. Without traceability metadata, locating the source, reconciling images between staging and production, rolling back, or investigating vulnerabilities becomes time-consuming and error-prone.

For the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners need to understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; while practicing building, distributing, and running images, as well as managing networking, storage, resources, security, and the deployment lifecycle. This lesson focuses on attaching release versions, Git commits, and OCI-standard metadata, recording the post-build digest, integrating this information into CI/CD, and maintaining traceability from the image back to its source and release process.

After this lesson, learners can:

- Distinguish between tags, versions, Git commits, image IDs, and registry digests.
- Select a metadata set sufficient to trace images in a release environment.
- Use OCI image labels and annotations for their intended purposes.
- Pass version, revision, and build timestamp into a Dockerfile or BuildKit.
- Generate release tags and commit-based tags consistently.
- Record the image digest after pushing, including for multi-architecture images.
- Distinguish self-declared metadata from provenance and SBOM attestations.
- Avoid putting secrets or sensitive data into image metadata.
- Create a release manifest for digest-based deployment and rollback.

## 1. Why Do Images Need Traceability Metadata?

An image typically passes through several steps:

1. A developer modifies source code.
2. CI checks out a commit.
3. The pipeline installs dependencies and builds the image.
4. The image is scanned, tested, and pushed to the registry.
5. The release pipeline deploys the image to staging and then production.
6. When a failure occurs, operations needs to identify which source and pipeline produced the running image.

An image name and tag alone cannot fully answer these questions:

- Which commit created the image?
- Which branch or release does that commit belong to?
- Which application version is inside the image?
- When was the image built?
- Where are the source repository and project documentation located?
- Which builder or CI workflow created the image?
- Is the running image the exact artifact that was tested?
- Which version of the base image was used?

Metadata helps answer these questions quickly. However, metadata inside an image is primarily information declared by the pipeline. To prove origin and integrity, combine digests, signatures, and provenance attestations.

## 2. Distinguishing Version, Tag, Commit, and Digest

These concepts are related but not interchangeable:

| Component | Example | Meaning |
|---|---|---|
| Release version | `2.4.1` | Product version according to project conventions |
| Git commit | `a1b2c3d4...` | Specific revision of the source repository |
| Image tag | `api:2.4.1` | Human-readable label attached to an image in a registry |
| Image ID | `sha256:...` | Digest of the image configuration in the local image store |
| Registry digest | `api@sha256:...` | Digest of the manifest or image index distributed by the registry |
| Build metadata | `created`, `source`, `revision`, `vendor` | Descriptive information about the artifact |

### Release Version

Versions often follow Semantic Versioning, such as `2.4.1`:

- MAJOR: incompatible changes.
- MINOR: backward-compatible feature additions.
- PATCH: backward-compatible bug fixes.

Not every project uses full SemVer. What matters is that the release team has a clear convention and versions are never reused for different content.

### Git Commit

A commit SHA identifies a source revision. Use the full commit SHA in metadata to avoid confusion between two commits with similar prefixes. A short SHA is convenient for tags or display, but must map back unambiguously to the full SHA.

### Image Tag

A tag such as `2.4.1` or `stable` is a reference label. A registry may allow a tag to be updated to point to a new digest. Therefore, a tag is not an immutable content identifier.

### Registry Digest

A digest identifies the contents of a manifest or image index. When you need to guarantee deployment of the exact tested image, store and use a digest-based reference:

~~~text
registry.example.com/team/api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

Versions and commits help humans understand an artifact. Digests allow systems to reference the exact content to pull and run.

## 3. Recommended Minimum Metadata Set

A practical metadata set typically includes:

| Metadata | Suggested OCI Key | Purpose |
|---|---|---|
| Image creation date | `org.opencontainers.image.created` | Timestamp when the artifact was created |
| Version | `org.opencontainers.image.version` | Release version |
| Revision | `org.opencontainers.image.revision` | Git commit SHA |
| Source | `org.opencontainers.image.source` | Repository URL |
| Documentation | `org.opencontainers.image.documentation` | Project documentation |
| Vendor | `org.opencontainers.image.vendor` | Publishing organization |
| Title | `org.opencontainers.image.title` | Human-readable image name |
| Description | `org.opencontainers.image.description` | Short description |
| Licenses | `org.opencontainers.image.licenses` | Artifact license |
| Base name | `org.opencontainers.image.base.name` | Base image used |
| Base digest | `org.opencontainers.image.base.digest` | Digest of the base image |

You can add organization-specific metadata, such as CI run ID, pipeline URL, build number, release channel, source branch or tag, build environment, and responsible owner/team. Custom metadata should use a controlled namespace, avoiding arbitrary keys or collisions with standard OCI keys.

Each field should answer a concrete question:

- To find the source: need source URL and revision.
- To identify the release: need version and tag.
- To correlate the build: need builder/run ID or provenance.
- To reproduce the environment: need base image digest and non-sensitive build parameters.
- To verify the artifact: need registry digest and signature.

## 4. OCI Labels and Annotations

The OCI Image Specification defines common annotation keys prefixed with `org.opencontainers.image`. These keys help tools and operators interpret image information under a shared convention.

In Docker, metadata is often added via `LABEL` in the Dockerfile. Labels are stored in the image configuration and can be read using `docker image inspect`.

OCI annotations can be attached to manifests, image indexes, or descriptors depending on the artifact type and build tool. They are not identical to Docker image labels:

| Mechanism | Location | Typical Inspection Method |
|---|---|---|
| Dockerfile `LABEL` | Image configuration | `docker image inspect` |
| OCI manifest annotation | Image manifest | Tools reading OCI manifests |
| OCI index annotation | Multi-platform image index | Tools reading image indexes |
| Provenance attestation | Artifact referencing the image | Attestation verification tools |

When you need metadata easily accessible via the Docker CLI, use `LABEL`. When you need annotations on manifests/indexes, verify builder and registry support. When you need to prove how the image was created, use provenance attestations.

## 5. Declaring OCI Labels in a Dockerfile

Release information can be passed into a Dockerfile via `ARG` and written as `LABEL` in the final image:

~~~dockerfile
FROM eclipse-temurin:21-jre

ARG VERSION=dev
ARG REVISION=unknown
ARG CREATED=unknown
ARG SOURCE_URL=https://example.com/team/api

WORKDIR /app
COPY build/libs/api.jar /app/api.jar

LABEL org.opencontainers.image.title="team-api" \
      org.opencontainers.image.description="API service" \
      org.opencontainers.image.version="$VERSION" \
      org.opencontainers.image.revision="$REVISION" \
      org.opencontainers.image.created="$CREATED" \
      org.opencontainers.image.source="$SOURCE_URL" \
      org.opencontainers.image.vendor="Example Team"

ENTRYPOINT ["java", "-jar", "/app/api.jar"]
~~~

`ARG`s must be declared in the stage where they are used. In multi-stage Dockerfiles, `LABEL` only appears in the stage containing the `LABEL` instruction; if metadata is needed in the final image, place `LABEL` in the final stage.

Values for `VERSION`, `REVISION`, and `CREATED` must be supplied by the pipeline. Defaults like `dev`/`unknown` are helpful for local builds but should not be accepted for production releases.

### Checking Labels After Building

~~~bash
docker image inspect \
  --format '{{json .Config.Labels}}' \
  team-api:2.4.1
~~~

Or read an individual field:

~~~bash
docker image inspect \
  --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' \
  team-api:2.4.1
~~~

Verify that the version and revision inside the image match the pipeline's release metadata.

## 6. Extracting Version and Commit from Git in CI

The pipeline should derive metadata directly from the checkout rather than asking developers to enter it manually:

~~~bash
VERSION="$(git describe --tags --exact-match 2>/dev/null || git rev-parse --short=12 HEAD)"
REVISION="$(git rev-parse HEAD)"
SOURCE_URL="$(git config --get remote.origin.url)"
CREATED="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
~~~

This snippet illustrates fetching a tag if the current commit matches a tag, or falling back to a short SHA as a temporary value for `VERSION`. A real release pipeline should obtain the version from a release tag or an approved versioning system, without treating a short SHA as SemVer.

The full commit SHA should be used for `revision`. The source URL may be an SSH URL or HTTPS URL; normalize it to the repository's canonical URL before recording metadata if pipelines use multiple checkout methods.

### Checking the Working Tree

~~~bash
git status --short
git rev-parse HEAD
git show -s --format='%cI' HEAD
~~~

Release builds should use a fixed commit and a clean working tree. If building from a source tree with uncommitted changes, recording only the commit SHA is insufficient to accurately reproduce the built contents.

If a pipeline permits builds from a dirty workspace, it must record the dirty status and preserve a source snapshot/archive or provenance capturing the exact inputs. For standard releases, require a clean checkout.

## 7. Attaching Metadata During `docker build`

The pipeline can pass `ARG` values to the Dockerfile:

~~~bash
docker build \
  --build-arg VERSION="$VERSION" \
  --build-arg REVISION="$REVISION" \
  --build-arg CREATED="$CREATED" \
  --build-arg SOURCE_URL="$SOURCE_URL" \
  --tag registry.example.com/team/api:"$VERSION" \
  .
~~~

You can use `--label` if you do not want to declare all labels in the Dockerfile:

~~~bash
docker build \
  --label "org.opencontainers.image.version=$VERSION" \
  --label "org.opencontainers.image.revision=$REVISION" \
  --label "org.opencontainers.image.created=$CREATED" \
  --tag registry.example.com/team/api:"$VERSION" \
  .
~~~

Choose a single place to manage metadata as the primary source so the Dockerfile and pipeline do not write two different values for the same key. If a label is declared in both places, understand the builder's override rules and inspect the final image output.

### `ARG` Is Not for Storing Secrets

Never pass passwords, tokens, private keys, or credentials via `ARG` or `LABEL`. Build arguments can appear in metadata, history, or provenance depending on the builder and release mode.

For secrets needed during build, use BuildKit secret mounts:

~~~bash
docker buildx build \
  --secret id=npmrc,src="$HOME/.npmrc" \
  .
~~~

In the Dockerfile:

~~~dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    npm ci
~~~

A secret mount provides data only during that build step and does not automatically commit the secret into a layer. Applications must still avoid copying or logging secret contents.

## 8. Distinguishing Build Time from Source Modification Time

Two timestamps may differ:

- Source commit time: when the commit was created.
- Image created/build time: when the image was built.

OCI `org.opencontainers.image.created` describes when the image was created. The CI run timestamp is usually appropriate when you need to know when a specific build occurred.

If every build records the current wall-clock timestamp, the image can yield a different digest even when source and dependencies have not changed. This impacts build reproducibility.

If reproducible builds are a goal, standardize timestamp inputs, such as using `SOURCE_DATE_EPOCH` per project convention and ensuring build tools respect that value. Not every Dockerfile instruction or dependency automatically becomes reproducible solely by setting this variable.

A practical approach:

- Use `revision` to identify the source.
- Use `build run ID` to identify the CI run.
- Use `created` to record the build timestamp.
- Use `digest` to identify the specific output.
- Use `provenance` to record inputs and the builder.

## 9. Naming Release Tags Consistently

An image can carry multiple tags:

~~~text
registry.example.com/team/api:2.4.1
registry.example.com/team/api:2.4
registry.example.com/team/api:stable
registry.example.com/team/api:sha-a1b2c3d4e5f6
~~~

| Tag | Purpose | Policy |
|---|---|---|
| `2.4.1` | Specific release | Should be immutable |
| `2.4` | Latest minor stream | May be updated according to policy |
| `stable` | Stable release channel | May move |
| `sha-a1b2c3d4e5f6` | Build tied to source commit | Should not be reused for different content |

Never use `latest` or `stable` as the sole identifier in production manifests. They are convenient for manual pulls but can change.

Registries may support immutable tags or tag protection. Enable appropriate policies for release tags and commit-based tags to prevent accidental overwrites.

Branch-based tags such as `main` or `develop` can be convenient for continuous integration environments. Since branches continue to evolve, those tags can move too. Never use branch tags as proof of a fixed source state.

## 10. Multi-Platform Images and Digests

A multi-architecture image can contain separate image manifests for `linux/amd64`, `linux/arm64`, and other platforms, linked by an OCI image index (manifest list).

Build and push example:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:2.4.1 \
  --push \
  .
~~~

The registry digest of the image index represents the collection of multi-platform manifests. When a client pulls for a platform, the runtime selects the corresponding manifest from the index.

For release traceability:

- Store the digest of the released image index.
- If you need to investigate a specific platform, additionally record the digest of the corresponding manifest.
- Record architectures in build metadata or provenance.
- Do not confuse the image index digest with the image configuration digest of a single platform.

Inspect:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:2.4.1
~~~

When a release manifest contains the index digest, the same reference can be deployed across multiple architectures while still pinning the released set of artifacts.

## 11. Attaching OCI Annotations to Manifests and Indexes

Buildx supports adding annotations at different levels. Example:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --annotation "manifest:org.opencontainers.image.version=2.4.1" \
  --annotation "index:org.opencontainers.image.version=2.4.1" \
  --annotation "index:org.opencontainers.image.revision=a1b2c3d4e5f6" \
  --tag registry.example.com/team/api:2.4.1 \
  --push \
  .
~~~

Annotation targets may include `manifest`, `index`, or `descriptor` depending on the metadata needed and Buildx version support. Exact syntax should be verified against the Buildx version in CI.

Index annotations make metadata visible at the multi-architecture manifest list level. Labels in the image config still serve their own role; if consumers read labels via Docker inspect, ensure labels are also set in the image configuration.

Do not treat the presence of annotations as proof that the image is signed. Annotations are descriptive metadata; signatures and attestations are separate evidence mechanisms.

## 12. Recording the Digest After Building and Pushing

After pushing, save the digest returned by the registry/builder. Buildx supports writing build metadata to a file:

~~~bash
docker buildx build \
  --tag registry.example.com/team/api:2.4.1 \
  --push \
  --metadata-file build-metadata.json \
  .
~~~

The metadata file can contain the digest and output information published by Buildx. The exact schema depends on the Buildx version; the pipeline should read the supported field and verify the value exists before using it.

You can re-verify using:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:2.4.1
~~~

Once you have the digest, construct an immutable reference:

~~~text
registry.example.com/team/api@sha256:<DIGEST>
~~~

Save this reference in the release manifest and use it in deployment steps. Never compute a digest from a tag or reuse a digest from an older build.

## 13. Adding Provenance and SBOMs for Traceability

OCI labels indicate the values the pipeline wrote into the image. They do not prove that the source commit was the actual input to the build.

Provenance attestations provide structured information about the source repository and revision, builder identity, build invocation and parameters, input dependencies, and the subject digest of the output image.

Buildx can emit provenance:

~~~bash
docker buildx build \
  --tag registry.example.com/team/api:2.4.1 \
  --push \
  --provenance=mode=min \
  .
~~~

Provenance modes and granularity depend on the Buildx/BuildKit version. Before choosing `mode=max`, review what build information may be included in the attestation, including build arguments and internal metadata. Never pass secrets via build args.

An SBOM attestation lists packages and dependencies inside the image. You can instruct Buildx to generate an SBOM:

~~~bash
docker buildx build \
  --tag registry.example.com/team/api:2.4.1 \
  --push \
  --sbom=true \
  .
~~~

Provenance and SBOMs provide deeper traceability than labels. To trust this evidence, verify the publisher's signature/identity and check that the subject digest matches the deployed image.

## 14. Metadata Does Not Replace Signatures and Policy

Anyone with permission to build or push an image can declare a label with an arbitrary revision if the pipeline does not control inputs. For example, an image could list revision `abc123` while actually being built from a modified working tree.

Therefore:

- Labels assist search and display.
- Digests identify content.
- Signatures bind artifacts to a signer.
- Provenance describes the source and build process.
- Policies define which builders, repositories, and workflows are accepted.

A trustworthy release process must verify these pieces of evidence prior to deployment. Never infer that an image is safe just because version or revision labels look valid.

## 15. Integrating Metadata into CI/CD

The pipeline should establish a standard set of variables immediately after checkout:

~~~bash
RELEASE_VERSION="2.4.1"
GIT_SHA="$(git rev-parse HEAD)"
GIT_SHA_SHORT="$(git rev-parse --short=12 HEAD)"
SOURCE_URL="https://github.com/example-org/api"
BUILD_CREATED="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
IMAGE="registry.example.com/team/api"
~~~

`RELEASE_VERSION` and `SOURCE_URL` should come from release metadata or managed pipeline configuration. `GIT_SHA` comes from the actual checked-out commit.

Build and push:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --build-arg VERSION="$RELEASE_VERSION" \
  --build-arg REVISION="$GIT_SHA" \
  --build-arg CREATED="$BUILD_CREATED" \
  --build-arg SOURCE_URL="$SOURCE_URL" \
  --tag "$IMAGE:$RELEASE_VERSION" \
  --tag "$IMAGE:sha-$GIT_SHA_SHORT" \
  --metadata-file build-metadata.json \
  --provenance=mode=min \
  --sbom=true \
  --push \
  .
~~~

After building:

1. Read the digest from `build-metadata.json` using the pinned Buildx schema.
2. Verify the digest against the registry.
3. Inspect OCI labels inside the image.
4. Verify the provenance subject and source revision.
5. Run scans/tests against the exact digest.
6. Sign the digest if required by the release process.
7. Generate the release manifest.
8. Pass the digest to the deployment step.

The pipeline should halt if version, revision, digest, or mandatory metadata is missing. Never silently substitute `unknown` for missing values in production releases.

## 16. Provider-Neutral CI Workflow Example

The workflow below illustrates logical steps independent of a specific CI provider:

~~~yaml
name: build-image

on:
  release:
    types: [published]

permissions:
  source: read
  registry: write

jobs:
  build:
    steps:
      - name: Checkout exact release commit
        run: checkout-release-source

      - name: Derive metadata
        run: |
          RELEASE_VERSION=read-release-version
          GIT_SHA=read-checked-out-commit
          BUILD_CREATED=utc-build-time
          SOURCE_URL=canonical-repository-url

      - name: Build and push
        run: |
          docker buildx build \
            --build-arg VERSION="$RELEASE_VERSION" \
            --build-arg REVISION="$GIT_SHA" \
            --build-arg CREATED="$BUILD_CREATED" \
            --build-arg SOURCE_URL="$SOURCE_URL" \
            --tag "$IMAGE:$RELEASE_VERSION" \
            --metadata-file build-metadata.json \
            --provenance=mode=min \
            --sbom=true \
            --push \
            .
~~~

This is a workflow sketch; commands like `checkout-release-source` and `read-release-version` are placeholders to be replaced by your CI provider's actions. In real deployments, declare permissions using provider syntax, pin action/plugin versions, and protect release triggers.

Key controls:

- Check out the exact commit being released.
- Do not build from a workspace containing uncommitted changes.
- Derive version from authoritative release metadata.
- Registry credentials only grant push access to required repositories.
- Save build metadata and digest as run artifacts.
- Include a step verifying metadata before publishing the release.

## 17. Attaching Metadata in Docker Compose Builds

Compose supports passing build arguments:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:2.4.1
    build:
      context: .
      args:
        VERSION: "2.4.1"
        REVISION: "a1b2c3d4e5f67890"
        CREATED: "2026-12-01T09:00:00Z"
~~~

In CI, avoid hard-coding commits and timestamps into shared Compose files. Variables can be passed from the pipeline:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:$RELEASE_VERSION
    build:
      context: .
      args:
        VERSION: $RELEASE_VERSION
        REVISION: $GIT_SHA
        CREATED: $BUILD_CREATED
~~~

Compose interpolation resolves values from the environment or env files according to Compose rules. Before sharing `docker compose config` output, inspect it because resolved variables could contain secrets.

For production releases, generate a deployment file with the image pinned by digest after building and verifying; do not let Compose rebuild a different image during the deployment step.

## 18. Metadata in Multi-Stage Dockerfiles

In multi-stage builds, metadata must be attached to the final stage that produces the released image:

~~~dockerfile
FROM node:22 AS build
WORKDIR /src
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:stable
ARG VERSION=dev
ARG REVISION=unknown
ARG CREATED=unknown

COPY --from=build /src/dist /usr/share/nginx/html

LABEL org.opencontainers.image.version="$VERSION" \
      org.opencontainers.image.revision="$REVISION" \
      org.opencontainers.image.created="$CREATED"
~~~

Labels in the build stage do not automatically appear in the final image. If build-stage metadata is needed for internal checks, use a separate mechanism; do not assume labels are inherited through `COPY --from`.

The base image is also a critical part of traceability. When high stability is required, pin the base image by digest and record `base.name`/`base.digest` so it is clear what foundation the final image was built upon.

## 19. Reconciling Metadata After Pushing

After building, check the labels:

~~~bash
docker pull registry.example.com/team/api:2.4.1

docker image inspect \
  --format '{{index .Config.Labels "org.opencontainers.image.version"}}' \
  registry.example.com/team/api:2.4.1

docker image inspect \
  --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' \
  registry.example.com/team/api:2.4.1
~~~

Check the digest:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:2.4.1
~~~

Verify that the label version matches the release tag, the label revision matches the workflow's full commit SHA, the source matches the approved repository, the registry digest matches the build metadata digest, the provenance subject matches that digest, and the SBOM corresponds to the released image.

If a label is wrong, do not fix it by creating another tag for the same image. Rebuild from the source with the correct metadata, then release the new digest.

## 20. Creating a Release Manifest

A release manifest is a record linking version, source revision, image reference, and build evidence:

~~~yaml
release:
  name: api
  version: "2.4.1"
  source:
    repository: https://github.com/example-org/api
    revision: "a1b2c3d4e5f678901234567890abcdef12345678"
  image:
    repository: registry.example.com/team/api
    tag: "2.4.1"
    digest: "sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
    platform: "linux/amd64,linux/arm64"
  build:
    created: "2026-12-01T09:00:00Z"
    workflow: "release-image"
    run_id: "123456"
  evidence:
    provenance: present
    sbom: present
    signature: verified
~~~

Values in this example only illustrate the structure. The pipeline must populate digest, revision, and run ID from actual outcomes. The manifest can be stored in release artifacts or a deployment repository.

Never put tokens, passwords, private keys, or registry credentials in the manifest. If the manifest contains internal details, control access and retention according to policy.

## 21. Using Metadata for Rollback and Investigation

When a new release causes an incident:

1. Identify the running image digest.
2. Look up the release manifest to find the version and source revision.
3. Correlate the commit with code changes.
4. Check provenance to identify the builder and workflow.
5. Compare metadata of the faulty image against the previous image.
6. Select a previously tested digest to roll back to.

Do not roll back by pulling the `stable` or `latest` tag if that tag may have moved. Use the previous release's digest:

~~~yaml
services:
  api:
    image: registry.example.com/team/api@sha256:<PREVIOUS_DIGEST>
~~~

After rolling back, verify the container is actually running the expected digest and check that persistent data is compatible with the older version.

## 22. Protecting Metadata from Drift and Tampering

Metadata is only valuable when the pipeline generates and controls it properly:

- Derive revision from the actual checkout.
- Require a clean working tree for release builds.
- Derive version from a protected release tag.
- Do not allow users to arbitrarily override release metadata.
- Record builder/workflow identity in provenance.
- Save the digest from registry/buildx output.
- Sign the digest or attestation according to trust policy.
- Verify metadata after pushing.
- Never reuse release tags for different content.

If someone can push an image and declare any arbitrary revision, labels are insufficient to prove the image came from that commit. Signatures and provenance produced by a trusted builder identity are required.

### Metadata Is Not for Storing Runtime Configuration

Do not use OCI labels to store database passwords, API tokens, private keys, secret endpoints, credentials, or personal data. Images should hold descriptive artifact metadata. Runtime configuration and secrets are supplied at runtime through dedicated config/secret management mechanisms.

## 23. Common Mistakes

**Using a tag as the sole identifier.** Tags can move. Record the digest in the release manifest and deploy by digest.

**Recording a short SHA without saving the full SHA.** Prefixes can be ambiguous. Store the full revision in metadata and use short SHAs only for display tags.

**Manually entering a version different from the release tag.** Pipelines should have a single authoritative version source and verify consistency before building.

**Placing `LABEL` in the build stage instead of the final stage.** Metadata will not appear in the released image. Place `LABEL` in the final stage.

**Recording build timestamps while claiming the build is reproducible.** Changing timestamps can alter digests. Separate build time from deterministic inputs and use `SOURCE_DATE_EPOCH` where supported.

**Passing secrets via `ARG` or `LABEL`.** Values may appear in metadata/history/provenance. Use BuildKit secret mounts.

**Trusting labels as proof of origin.** Labels are self-declared metadata. Use provenance, signatures, and policies for verification.

**Failing to store the digest after pushing.** Tags can be overwritten. Save the digest output from the registry/buildx and pass it across stages.

**Confusing image index digests with platform manifest digests.** Multi-platform images have multiple manifest levels. Explicitly note whether a digest refers to the index or a platform.

**Rebuilding in production during deployment.** Artifacts may differ from the tested image. Build once, verify, then promote the exact digest across environments.

## 24. Practice: Attaching Version and Commit to an Image

Suppose a team is releasing API version `2.4.1` from a reviewed commit. The goal is an image with OCI metadata, tagged by release and commit, with its digest saved.

### Step 1: Extract Source Metadata

~~~bash
RELEASE_VERSION="2.4.1"
GIT_SHA="$(git rev-parse HEAD)"
SOURCE_URL="https://github.com/example-org/api"
BUILD_CREATED="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

git status --short
printf '%s\n' "$GIT_SHA"
~~~

Confirm the working tree is clean and the commit matches the release.

### Step 2: Declare Dockerfile Labels

~~~dockerfile
FROM eclipse-temurin:21-jre
ARG VERSION
ARG REVISION
ARG CREATED
ARG SOURCE_URL

WORKDIR /app
COPY app.jar /app/app.jar

LABEL org.opencontainers.image.version="$VERSION" \
      org.opencontainers.image.revision="$REVISION" \
      org.opencontainers.image.created="$CREATED" \
      org.opencontainers.image.source="$SOURCE_URL"

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

### Step 3: Build and Push

~~~bash
IMAGE="registry.example.com/team/api"
SHORT_SHA="$(git rev-parse --short=12 HEAD)"

docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --build-arg VERSION="$RELEASE_VERSION" \
  --build-arg REVISION="$GIT_SHA" \
  --build-arg CREATED="$BUILD_CREATED" \
  --build-arg SOURCE_URL="$SOURCE_URL" \
  --tag "$IMAGE:$RELEASE_VERSION" \
  --tag "$IMAGE:sha-$SHORT_SHA" \
  --metadata-file build-metadata.json \
  --provenance=mode=min \
  --sbom=true \
  --push \
  .
~~~

### Step 4: Save the Digest

Read the digest from `build-metadata.json` according to the pinned Buildx schema. Then verify against the registry:

~~~bash
docker buildx imagetools inspect "$IMAGE:$RELEASE_VERSION"
~~~

Record the full digest in the release manifest.

### Step 5: Verify Labels and Provenance

~~~bash
docker pull "$IMAGE:$RELEASE_VERSION"
docker image inspect --format '{{json .Config.Labels}}' "$IMAGE:$RELEASE_VERSION"
~~~

Check that `revision` matches the full Git SHA, `version` matches the release, and `source` URL is accurate. Verify the provenance subject matches the digest and the builder/source comply with policy.

### Step 6: Deploy by Digest

Create a deployment manifest using the digest-based image reference. Run staging tests against that exact digest, then promote the same artifact to production.

## 25. Check Your Understanding

Explain or perform the following scenarios:

1. Distinguish between release version, Git commit, image tag, image ID, and registry digest.
2. Why should the full commit SHA be stored in the OCI revision label?
3. Which OCI keys help trace source, version, created time, and base image?
4. How does a Docker `LABEL` differ from an OCI manifest/index annotation?
5. Why does a `LABEL` in a build stage not automatically appear in the final image?
6. Why must passwords or tokens never be passed via build `ARG`?
7. How do you verify a clean working tree and confirm which commit CI actually builds?
8. Why can using the current build timestamp affect reproducible builds?
9. For multi-platform images, how does the image index digest differ from a platform manifest digest?
10. Why do metadata labels not prove that an image was built from the source revision listed in the label?
11. How do Buildx metadata files, provenance, and SBOMs contribute to traceability?
12. How do you ensure the deployed image is the exact digest that was tested?
13. When rolling back, why must you use the previous release's digest instead of the `stable` tag?
14. Which metadata fields should be avoided because they might expose configuration or secrets?

## 26. Key Takeaways

- Version describes the release, commit identifies the source revision, tag is a mutable label, and digest identifies the image content.
- Record OCI metadata such as `created`, `version`, `revision`, `source`, `vendor`, `documentation`, and base image.
- Docker `LABEL` lives in the image configuration; OCI annotations can reside in manifests, indexes, or descriptors.
- Derive the full Git SHA and version from controlled release sources rather than arbitrary manual input.
- Attach labels in the final stage and inspect them again after building/pushing.
- Never use `ARG`, `LABEL`, or metadata to store secrets; use BuildKit secret mounts for sensitive data during builds.
- Distinguish build timestamps from source commit times; reproducible builds require consistent time inputs.
- For multi-platform images, store the image index digest and platform manifest digests when needed.
- Record the digest from Buildx/registry into a release manifest and deploy by digest.
- Provenance and SBOMs provide additional evidence of source, builder, and dependencies; signatures and policies verify the release origin.
- Build once, test one digest, and promote that exact digest across environments.
