# Building Images and Tagging with Source Revisions or Digests

## 1. Lesson Objectives

In the **DEVOPS_BACKSTAGE** module, Backstage combines the **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** to build a self-service developer portal. Backend plugins connect the portal to SCM, CI/CD, Kubernetes, and registries. When a change is merged, CI must build the container image, attach source metadata, push the image to a registry, and return an identifier that can be used both for deployment and for tracing back to the commit that produced it.

An image tag like **latest** or **production** is convenient for humans to read, but it can be moved to point to another image. A Git commit SHA identifies the source revision, but it does not by itself identify the built image artifact. An image digest identifies the exact manifest/index content in a registry, but it does not by itself tell you which source code, workflow, or dependencies produced that image. Pipelines must record both source identity and artifact identity, and link them via metadata/provenance.

After this lesson, learners will be able to:

1. Distinguish application versions, Git revisions, image tags, and image digests.
2. Build Backstage backend images using host-build or multi-stage build workflows.
3. Attach OCI image labels for source repository, revision, version, and build time.
4. Use Docker Buildx/GitHub Actions to build and push images.
5. Capture digests returned by the registry and use digests in deployments.
6. Understand multi-platform image indexes and platform-specific manifest digests.
7. Link images to Software Catalog entities and CI/CD pipelines.
8. Emit build metadata, SBOMs, and provenance to support traceability.
9. Verify images after pushing and troubleshoot build/tag/digest issues.

## 2. Three Identifiers to Keep Distinct

When building a container image, three types of identifiers commonly appear:

| Identifier | Example | Question Answered |
| --- | --- | --- |
| **Source revision** | Git commit SHA 8a31f... | Which exact source code was used? |
| **Version/tag** | 1.4.0, sha-8a31f..., release-2026.11.30 | What name do humans or pipelines call this build/release? |
| **Image digest** | sha256:9d1f... | Which exact image manifest/index content is stored in the registry? |

These values complement one another:

- The Git SHA identifies the source revision.
- The version/tag provides a human-readable name and enforces release conventions.
- The digest identifies the artifact by content and is the most suitable value for immutable deployments.

### 2.1. Tags Are Mutable

Tags are reference names in a registry. For example:

~~~text
ghcr.io/my-business-shop/payments-api:1.4.0
ghcr.io/my-business-shop/payments-api:main
ghcr.io/my-business-shop/payments-api:latest
~~~

A registry may allow a tag to be updated to point to a different manifest. Thus, two pulls of the same `latest` tag at different times may retrieve two different images.

Tagging by commit helps locate the image built from the corresponding revision:

~~~text
ghcr.io/my-business-shop/payments-api:sha-8a31f9c
~~~

However, a `sha-...` tag is still a tag. If the registry allows overwriting tags, it does not automatically become immutable. Configure tag immutability/retention policies at the registry if supported by your platform, and record the digest returned by the registry.

### 2.2. Digests Identify Artifacts

A digest-based image reference has the form:

~~~text
ghcr.io/my-business-shop/payments-api@sha256:9d1f4a...
~~~

A digest is a cryptographic checksum of the manifest or image index. When manifest content changes, the digest also changes. Deploying by digest ensures clusters pull the exact artifact verified by the pipeline, even if human-readable tags are moved later.

A digest does not replace signature/provenance verification. It identifies content; the deployment system must still verify the registry, release origin, and trust policies before deploying.

### 2.3. Version Does Not Necessarily Equal Git SHA

A release may carry version `1.4.0`, built from commit `8a31f...`. Multiple commits may be built before a version is released, and a single commit may be rebuilt with different configuration or dependencies.

Store at minimum:

- **version:** application/release version per team convention.
- **revision:** exact Git commit SHA.
- **digest:** digest of the pushed image.
- **build ID:** CI run identifier.
- **source:** repository URL.

## 3. Image Build Workflow for Backstage

Backstage is an application customized per organization via its workspace, rather than a generic pre-packaged image shared across organizations. The pipeline builds the image from the Backstage app's source repository, including frontend, backend, and internal plugins.

~~~mermaid
flowchart TD
  A["Git push / release tag"] --> B["Checkout exact commit"]
  B --> C["Install dependencies from lockfile"]
  C --> D["Lint, typecheck, test, config validation"]
  D --> E["Build Backstage packages"]
  E --> F["Build OCI image + source labels"]
  F --> G["Push to container registry"]
  G --> H["Capture registry digest"]
  H --> I["Generate build record / provenance"]
  I --> J["Publish release metadata"]
  J --> K["Deploy image@sha256:digest"]
  K --> L["Verify running workload"]
~~~

Pre-build steps ensure artifacts are only produced from verified source. Post-push steps record the digest and link it to the source revision. Deployment uses that same digest to prevent tags from shifting between build and rollout.

## 4. Preparing the Backstage Workspace Before Building

Backstage CI typically validates lint, types, tests, config schemas, and the Docker build. The commands below illustrate a workspace created with `@backstage/create-app`; adjust scripts to match your package manager and actual repository layout.

~~~sh
yarn install --immutable
yarn backstage-cli repo lint
yarn tsc:full
yarn backstage-cli repo test
yarn build:all
yarn backstage-cli config:check --lax --strict \
  --config app-config.yaml \
  --config app-config.production.yaml
~~~

The `--lax` option allows environment variables unavailable in CI to remain unresolved; `--strict` still validates structure against config schemas. There is no need to put production secrets into CI solely to validate schemas.

Backstage can build the image once the backend bundle has been generated:

~~~sh
docker build . -f packages/backend/Dockerfile \
  --tag ghcr.io/my-business-shop/devops-backstage:local
~~~

The build context is the repository root so the Dockerfile can access `yarn.lock`, the root `package.json`, Yarn configuration, the backend bundle, and required files. The Dockerfile resides at `packages/backend/Dockerfile`.

### 4.1. Host Build vs. Multi-Stage Build

| Build Approach | How It Works | When Appropriate |
| --- | --- | --- |
| Host build | CI runner installs dependencies, runs TypeScript/backend build; Docker mainly packages the bundle | Usually faster, caches dependencies efficiently |
| Multi-stage build | Docker performs dependency installation, building, and packaging across stages | When fully containerized builds are desired or required by the CI environment |

With host builds, use the same Node.js version between the runner and the Docker base image. Differing versions can cause native module failures when running the image. Check `.dockerignore` to exclude `.git`, `node_modules`, caches, and local files; never include `app-config.local.yaml` or secrets in the build context.

### 4.2. What Should Not Be Baked Into the Image

The image should contain application code and production dependencies. Environment-specific values are injected at runtime:

- Database passwords/connection secrets.
- SCM tokens, OAuth client secrets, and webhook secrets.
- Cloud credentials or kubeconfig.
- Environment-specific endpoints and hostnames.
- Signing private keys.

Do not pass secrets via Docker `ARG` or `ENV` if values could appear in image metadata/history. Use BuildKit secret mounts for secrets genuinely required during build steps, and prefer a runtime secret manager for application credentials.

## 5. Attaching Source Metadata with OCI Image Labels

The Open Container Initiative (OCI) defines a standard set of metadata keys prefixed with `org.opencontainers.image`. Useful keys include:

| OCI Key | Meaning | Example |
| --- | --- | --- |
| org.opencontainers.image.source | Source repository URL | https://github.com/my-business-shop/devops-backstage |
| org.opencontainers.image.revision | Source control revision | 8a31f9c... |
| org.opencontainers.image.version | Packaged software version | 1.4.0 |
| org.opencontainers.image.created | Build timestamp in RFC 3339 | 2026-11-30T12:30:00Z |
| org.opencontainers.image.vendor | Publishing organization | My Business Shop |
| org.opencontainers.image.title | Image/software name | DEVOPS_BACKSTAGE |
| org.opencontainers.image.description | Software description | Internal developer portal |

These keys help registries, scanners, and image management tools identify the source and version. `org.opencontainers.image.revision` is the source revision, not the image digest.

### 5.1. Attaching Labels in the Dockerfile

You can declare build arguments and reference them in `LABEL`:

~~~dockerfile
ARG SOURCE_URL
ARG VCS_REF
ARG APP_VERSION
ARG BUILD_DATE

LABEL org.opencontainers.image.source=$SOURCE_URL \
      org.opencontainers.image.revision=$VCS_REF \
      org.opencontainers.image.version=$APP_VERSION \
      org.opencontainers.image.created=$BUILD_DATE \
      org.opencontainers.image.vendor="My Business Shop" \
      org.opencontainers.image.title="DEVOPS_BACKSTAGE"
~~~

Place these instructions in the stage producing the final image so the labels reside on the pushed image. Do not mistakenly place them in an intermediate build stage assuming metadata automatically propagates to the final stage.

~~~sh
docker buildx build . \
  -f packages/backend/Dockerfile \
  --build-arg SOURCE_URL=https://github.com/my-business-shop/devops-backstage \
  --build-arg VCS_REF=8a31f9c1234567890abcdef1234567890abcdef12 \
  --build-arg APP_VERSION=1.4.0 \
  --build-arg BUILD_DATE=2026-11-30T12:30:00Z \
  --tag ghcr.io/my-business-shop/devops-backstage:sha-8a31f9c \
  --push
~~~

In pipelines, pull the revision from the checked-out commit, version from tag/release metadata, and build date from CI. Do not enter these values manually for each build.

### 5.2. Labels vs. Manifest Annotations

Docker `LABEL` stores metadata in the image config. Buildx also supports annotations to attach annotations to OCI manifests, image indexes, or descriptors per selected target. Both mechanisms have related purposes but are not identical:

- Image labels are typically read via image config/inspection tools.
- Manifest/index annotations reside in the OCI descriptor/manifest and can be consumed by registries/tooling at the distribution layer.

If OCI distribution metadata is required, check Buildx annotation targets and registry support. Do not assume every tool that reads labels will also read manifest annotations, or vice versa.

## 6. Tagging Strategy and Immutability Rules

A pipeline often publishes multiple tags for the same image digest:

| Tag | Meaning | Recommended Rule |
| --- | --- | --- |
| sha-<git-sha> | Built from source revision | Do not overwrite; enable immutability if registry supports it |
| 1.4.0 | Release version | Create only when releasing a version; never reuse |
| main | Latest build on main branch | Movable |
| latest | Policy-defined alias for latest image | Do not use as a production identifier |
| pr-123 | Build for review | Dedicated retention/cleanup |

One commit can produce different images if the base image, dependencies, build args, platforms, or toolchain change. Thus, a `sha-<git-sha>` tag only traces source; the digest identifies the final artifact.

### 6.1. Recommended Tagging Rules

- Pull request: temporary tag `pr-<number>-<run-id>` if pushing an image to a test environment is required.
- Push to `main`: tag `sha-<short-sha>` and alias `main`.
- Release tag: version tag such as `1.4.0`, while keeping a full-SHA tag.
- Production deploy: always record and deploy `image@sha256:...`.

If the registry supports immutable tags, enable it for version tags and commit tags. `main`/`latest` tags are moving aliases and should not have immutable policies enforced on them.

## 7. Building and Pushing with Docker Buildx

Buildx provides build metadata, digests, and provenance/SBOM attestation support. For images pushed to a registry, retrieve the digest from the build output instead of computing it manually or inferring it from tags.

~~~sh
docker buildx build . \
  -f packages/backend/Dockerfile \
  --platform linux/amd64,linux/arm64 \
  --label org.opencontainers.image.source=https://github.com/my-business-shop/devops-backstage \
  --label org.opencontainers.image.revision=8a31f9c1234567890abcdef1234567890abcdef12 \
  --label org.opencontainers.image.version=1.4.0 \
  --tag ghcr.io/my-business-shop/devops-backstage:sha-8a31f9c \
  --provenance=true \
  --sbom=true \
  --metadata-file build-metadata.json \
  --push
~~~

After building, the metadata file contains `containerimage.digest` along with descriptor metadata. Use this value to construct the image reference:

~~~text
ghcr.io/my-business-shop/devops-backstage@sha256:<digest>
~~~

Do not use `containerimage.config.digest` in place of the image manifest/index digest in deployment references. Digest-based registry image references require the digest of the pushed manifest or image index.

### 7.1. Multi-Platform Images

When building for `linux/amd64` and `linux/arm64`, registries usually store an image index (manifest list) referencing each platform's manifest. The digest returned for the index may differ from the digest of each platform-specific manifest.

For multi-architecture deployments, record the digest of the pushed index. The runtime selects the manifest matching the node's platform. When investigating a specific node, you may also need to inspect the platform-specific digest.

Do not manually combine per-architecture digests into one digest; use the descriptor/index provided by Buildx and the registry.

## 8. GitHub Actions: Building, Pushing, and Recording the Digest

The sample workflow below illustrates pushing an image to GitHub Container Registry (GHCR). Action versions are shown for readability; production should pin actions by reviewed full commit SHA with controlled updates.

~~~yaml
name: Build Backstage image

on:
  push:
    branches: [main]
    tags: ['v*']

permissions:
  contents: read
  packages: write

jobs:
  build:
    runs-on: ubuntu-latest
    outputs:
      image_ref: ${{ steps.publish.outputs.image_ref }}
    steps:
      - name: Checkout source
        uses: actions/checkout@v6

      - name: Set up Node
        uses: actions/setup-node@v6
        with:
          node-version: 24

      - name: Install dependencies
        run: yarn install --immutable

      - name: Validate and build
        run: |
          yarn backstage-cli repo lint
          yarn tsc:full
          yarn backstage-cli repo test
          yarn backstage-cli config:check --lax --strict \
            --config app-config.yaml \
            --config app-config.production.yaml
          yarn build:all

      - name: Login to GHCR
        uses: docker/login-action@v4
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Set up Buildx
        uses: docker/setup-buildx-action@v4

      - name: Build and push
        id: build
        uses: docker/build-push-action@v7
        with:
          context: .
          file: packages/backend/Dockerfile
          push: true
          platforms: linux/amd64,linux/arm64
          tags: |
            ghcr.io/my-business-shop/devops-backstage:sha-${{ github.sha }}
            ghcr.io/my-business-shop/devops-backstage:${{ github.ref_name }}
          labels: |
            org.opencontainers.image.source=https://github.com/${{ github.repository }}
            org.opencontainers.image.revision=${{ github.sha }}
            org.opencontainers.image.version=${{ github.ref_name }}
          provenance: true
          sbom: true

      - name: Record immutable image reference
        id: publish
        shell: bash
        run: |
          IMAGE="ghcr.io/my-business-shop/devops-backstage"
          IMAGE_REF="${IMAGE}@${{ steps.build.outputs.digest }}"
          echo "image_ref=${IMAGE_REF}" >> "$GITHUB_OUTPUT"
          echo "Published ${IMAGE_REF}"
~~~

The workflow above is a template for branches/tags authorized to release. For pull requests, normally run lint/type/test/config and build the image without pushing; never grant `packages: write` or deploy credentials to workflows triggered from forks. If PR image testing is needed, use a temporary registry and appropriately scoped permissions.

In the example, `ref_name` is used as the version label to illustrate reading metadata from the event. On `main`, this value is the branch name rather than SemVer. If your organization requires SemVer application versions, obtain the version from the release tag or package metadata, pass that value into the OCI version label, and still record the Git SHA separately.

### 8.1. Passing the Digest to the Deployment Job

The deployment job should consume the `image_ref` output from the build job:

~~~yaml
  deploy:
    needs: build
    runs-on: ubuntu-latest
    steps:
      - name: Checkout deployment manifests
        uses: actions/checkout@v6

      - name: Deploy immutable image
        env:
          IMAGE_REF: ${{ needs.build.outputs.image_ref }}
        run: |
          echo "Deploying ${IMAGE_REF}"
          # Update manifest/Helm values with IMAGE_REF.
          # Apply deployment using the approved deployment mechanism.
~~~

In a real pipeline, the deploy step must use an organization-approved deployment mechanism. Do not merely print the digest to logs while production manifests continue referencing a mutable tag.

### 8.2. Note on Git Context

By default, `docker/build-push-action` may build from the event's Git context. When that happens, file modifications generated in steps prior to the build do not automatically appear in the build context. If the workflow needs to build from the checked-out workspace with previously generated files, specify `context: .` after the checkout step.

## 9. Storing Build Metadata and Release Records

After the image is pushed, the pipeline should store a record queryable from deployments, Backstage, or a release system:

~~~json
{
  "component": "component:default/devops-backstage",
  "source": "https://github.com/my-business-shop/devops-backstage",
  "revision": "8a31f9c1234567890abcdef1234567890abcdef12",
  "version": "1.4.0",
  "image": "ghcr.io/my-business-shop/devops-backstage",
  "digest": "sha256:9d1f4a...",
  "imageRef": "ghcr.io/my-business-shop/devops-backstage@sha256:9d1f4a...",
  "buildId": "github-actions-1842",
  "workflow": ".github/workflows/build-image.yml",
  "platforms": ["linux/amd64", "linux/arm64"],
  "created": "2026-11-30T12:30:00Z"
}
~~~

This is an example internal release record schema, not a mandatory Backstage schema. It can be stored as a build artifact, release asset, deployment record, or inside a dedicated backend plugin.

### 9.1. Linking with Software Catalog

A Backstage Catalog entity describes a component and its ownership relations. Annotations can link the entity to SCM or pipelines understood by corresponding plugins.

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: devops-backstage
  description: Internal developer portal
  annotations:
    github.com/project-slug: my-business-shop/devops-backstage
    circleci.com/project-slug: github/my-business-shop/devops-backstage
    delivery.my-business-shop.io/image: ghcr.io/my-business-shop/devops-backstage
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-engineering
  system: developer-platform
~~~

`github.com/project-slug` and `circleci.com/project-slug` are annotations supported by Backstage/plugins for their respective integrations. `delivery.my-business-shop.io/image` is an illustrative custom annotation; an internal plugin or processor must read it for specific behavior to occur.

Catalog descriptors are suited for storing stable links such as repositories, pipelines, registry image names, or dashboards. Do not update `catalog-info.yaml` with a new commit after every build just to record the latest digest. Digests change with every artifact; store per-build digests in release/deployment records and surface them via a CI/CD/deployment plugin. If your organization wants the Catalog to hold a pointer to the current deployment, update it automatically via a controlled entity provider/processor or API while keeping release history in an appropriate store.

### 9.2. Do Not Confuse Catalog Annotations with Image Metadata

There are two metadata layers:

- **OCI image labels/annotations:** travel with the image in the registry, used to identify the source/version of the artifact.
- **Backstage Catalog annotations:** metadata on the entity, used to link the component with external systems.

Both layers may carry the same repository URL or version, but they do not automatically synchronize with each other. Pipelines or integration services must record and reconcile them.

## 10. Verifying the Image After Pushing

After pushing, verify the registry returns the expected digest and metadata:

~~~sh
docker buildx imagetools inspect \
  ghcr.io/my-business-shop/devops-backstage@sha256:<digest>

docker image inspect \
  ghcr.io/my-business-shop/devops-backstage:sha-8a31f9c \
  --format '{{json .Config.Labels}}'
~~~

Verify:

1. The registry reference points to the right repository and digest.
2. `org.opencontainers.image.revision` equals the checked-out commit SHA.
3. `org.opencontainers.image.source` points to the right repository.
4. `org.opencontainers.image.version` matches the release version or build convention.
5. The image index contains the required deployment platforms.
6. Provenance/SBOM attestations were generated and attached to the expected digest if required by the pipeline.
7. The image can be pulled using the cluster's runtime identity.
8. The container boots, health checks pass, and Backstage connects to the database/auth provider.

Do not merely check that a tag exists. A tag could already point to a different digest from a later build.

## 11. Provenance, SBOM, and Signing

A digest identifies an artifact, but does not explain how it was produced. For production releases, link the digest to build evidence:

- **Provenance:** source revision, builder/workflow, build parameters, and relationship between source and artifact.
- **SBOM:** list of packages/dependencies packaged inside the image.
- **Signature:** cryptographic proof that the image/attestation was signed by a trusted identity or key.
- **Policy verification:** validating signatures, builder identity, source repository, branch/workflow, and security rules prior to deployment.

Docker Buildx and `docker/build-push-action` support generating provenance and SBOM attestations. Setting `provenance: true` and `sbom: true` generates the evidence; the deployment pipeline must still verify attestations against your trust policy.

Do not treat the `org.opencontainers.image.revision` label as complete provenance. Labels are written by the build process; they do not independently prove the builder fetched source from that commit or that the pipeline was trusted. Use signed and verified attestations when supply-chain proof is required.

## 12. Deploying Images by Digest

Kubernetes Deployments should use the full digest-based image reference:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: devops-backstage
spec:
  replicas: 3
  selector:
    matchLabels:
      app: devops-backstage
  template:
    metadata:
      labels:
        app: devops-backstage
    spec:
      containers:
        - name: backstage
          image: ghcr.io/my-business-shop/devops-backstage@sha256:9d1f4a...
          ports:
            - name: http
              containerPort: 7007
~~~

The digest in this example is a placeholder; production must pull it from the actual output of the build job. Never copy example digests into manifests.

When using Helm, keep `repository` and `digest` as two separate values:

~~~yaml
image:
  repository: ghcr.io/my-business-shop/devops-backstage
  digest: sha256:9d1f4a...
~~~

Template:

~~~yaml
image: "{{ .Values.image.repository }}@{{ .Values.image.digest }}"
~~~

Do not combine tag and digest in the `:tag@sha256:...` format unless a tool specifically requires retaining the tag for display; the digest remains the authoritative part determining what content is pulled.

### 12.1. Recording the Running Image

After rollout, compare the desired image reference against the image reported by the Kubernetes runtime:

~~~sh
kubectl get pods -l app=devops-backstage \
  -o jsonpath='{range .items[*]}{.metadata.name}{": "}{.status.containerStatuses[0].imageID}{"\n"}{end}'
~~~

`imageID` usually contains the pulled digest, though formatting varies across container runtimes. Use this data to confirm Pods are running the expected artifact rather than only checking the Deployment spec.

## 13. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Docker build cannot find yarn.lock | Build context is packages/backend instead of repository root | Run build from root with -f packages/backend/Dockerfile |
| Native module fails when container starts | Host build Node version differs from base image Node version | Synchronize Node versions |
| Image builds locally but lacks internal plugin | Dockerfile skips copying package/plugin or backend bundle wasn't built | Check yarn build:all, bundle, and Dockerfile context |
| Labels are empty | Build args not passed or LABEL placed in non-final stage | Check args and final stage |
| Tag exists but digest changed | Mutable tag was re-pushed | Use recorded digest and enable immutable tag policy |
| Buildx returns no digest | Build was not pushed, output isn't a registry, or action output wasn't captured | Verify push: true and build metadata |
| Multi-platform pull fails | Missing platform manifest or invalid registry/index | Inspect image index and platforms |
| Deployment runs old image | Manifest still uses cached tag or digest wasn't updated | Check rendered manifest and Pod imageID |
| Provenance/SBOM missing | Attestations not enabled or unsupported by registry/tool | Check Buildx flags, registry, and attestation referrers |
| Backstage Catalog shows no build status | Missing CI annotation/plugin or entity unlinked from pipeline | Check annotations, plugin integrations, and API permissions |
| Catalog displays stale digest | Deployment metadata not updated | Read release records/deployment plugin or update entity provider |
| Workflow misses files generated before build | Buildx using default Git context | Use checkout and context: . |
| Registry rejects push | Missing permissions/package visibility or bad login | Check token scopes and registry auth |

### Diagnostic Procedure

1. Record the commit SHA, workflow run ID, and expected tag.
2. Inspect build logs and Docker build context.
3. Inspect labels/annotations in the image config and manifest.
4. Confirm the registry received the image.
5. Extract the digest from Buildx/action output or the registry.
6. Inspect the image by digest and verify platforms.
7. Cross-check provenance/SBOM if required by release policy.
8. Confirm the release record contains the matching source revision and digest.
9. Inspect the Deployment spec and Pod `imageID`.
10. Roll back or roll forward only after verifying both the currently running digest and the target digest.

## 14. Hands-On Exercise

**Scenario:** DEVOPS_BACKSTAGE has a Backstage monorepo repository. On every merge to `main`, the pipeline must build the backend image and publish it to GHCR. Currently, the Deployment uses the `latest` tag, and the Catalog entity links to the GitHub repository, making it impossible to determine which commit a running Pod is executing.

**Requirements:**

1. Complete CI checks: lint, typecheck, tests, config validation, and `yarn build:all`.
2. Build the image using the Dockerfile at `packages/backend/Dockerfile` with the repository root as build context.
3. Attach OCI labels for `source`, `revision`, `version`, and `created`.
4. Push the `sha-<full-git-sha>` tag to the registry.
5. Enable registry tag immutability if available.
6. Enable Buildx provenance and SBOM attestations.
7. Capture the output digest and form the `repository@sha256:digest` image reference.
8. Save a release record containing component, source URL, Git SHA, version, digest, build ID, and platforms.
9. Link the Catalog entity to the repository and CI/CD provider using appropriate annotations.
10. Use the release/deployment record to display per-build digests.
11. Update the Kubernetes Deployment from `latest` to a digest-based image reference.
12. After rollout, verify Pod `imageID` matches the expected digest.
13. Test re-pushing a mutable tag to observe the digest change, then confirm the digest-pinned deployment still points to the prior artifact.
14. Write a traceability runbook tracing Pod → digest → release record → Git commit → workflow run.

**Completion criteria:** every production image carries a source revision and digest; the pipeline never deploys mutable tags; Catalog links to the repository/CI; release records connect artifacts to sources; deployments and Pod runtimes are verified by digest.

## 15. Pre-Production Checklist

- [ ] CI checks out the exact commit and records the full Git SHA.
- [ ] Lint, typecheck, tests, and config validation pass before image build.
- [ ] Backstage backend bundle is built before Docker packaging.
- [ ] Docker build context is repository root when using `packages/backend/Dockerfile`.
- [ ] Host build Node version matches base image.
- [ ] `.dockerignore` excludes local files, secrets, caches, and `node_modules`.
- [ ] No production secrets are baked into the image.
- [ ] OCI `source`, `revision`, `version`, and `created` labels are attached.
- [ ] Version/tag strategy is clearly defined.
- [ ] Commit/release tags cannot be overwritten if the registry supports immutability.
- [ ] Buildx pushes the image and the pipeline captures the digest from actual output.
- [ ] Multi-platform image index is verified if building multiple architectures.
- [ ] Provenance/SBOM are generated when release policy requires them.
- [ ] Signatures/attestations are verified per trust policy.
- [ ] Release records store source revision, digest, build ID, and image reference.
- [ ] Catalog annotations link repository/CI; custom annotations have clear consumers.
- [ ] Deployment manifests use `image@sha256:digest`.
- [ ] Pod runtime `imageID` is verified after rollout.
- [ ] A rollback procedure using known digests exists.
- [ ] Retention policies exist for images, build records, SBOMs, and provenance.

## 16. Key Takeaways

Building an image creates an artifact from source; attaching source revisions and digests makes that artifact traceable and accurately deployable. The Git SHA identifies source, tags give humans convenient names for builds, and the digest identifies exact manifest/index contents in the registry. For DEVOPS_BACKSTAGE, CI must build the Backstage bundle, construct the image with OCI metadata, push the image, store the digest alongside release records, and link the component to its repository/CI in the Catalog. Production deployments should use `repository@sha256:digest`, followed by reconciling Pod `imageID`. Provenance, SBOMs, and signatures add evidence proving how the image was built and who published it.

## References

- [Backstage — Setting up CI](https://backstage.io/docs/getting-started/ci/)
- [Backstage — Building a Docker image](https://backstage.io/docs/deployment/docker/)
- [Backstage — Deploying with Kubernetes](https://backstage.io/docs/deployment/k8s/)
- [Backstage — Well-known Annotations on Catalog Entities](https://backstage.io/docs/features/software-catalog/well-known-annotations/)
- [Backstage — Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [OCI — Image Specification Annotations](https://specs.opencontainers.org/image-spec/annotations/)
- [Docker — Buildx build reference](https://docs.docker.com/reference/cli/docker/buildx/build/)
- [Docker — Build and push GitHub Action](https://github.com/docker/build-push-action)
- [Docker — GitHub Actions build guide](https://docs.docker.com/build/ci/github-actions/)
