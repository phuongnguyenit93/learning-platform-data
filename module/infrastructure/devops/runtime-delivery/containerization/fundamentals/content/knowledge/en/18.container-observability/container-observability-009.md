# Attaching Labels or Metadata to Link Containers to Deployment Releases

When an application goes through many builds and deployments, looking only at container names or image tags is often insufficient to know exactly which source revision a container is running, which pipeline built it, or which release it belongs to. Docker labels let you attach key-value pairs to images or containers so you can look up, categorize, and correlate runtime resources with release information.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study images, runtimes, container lifecycles, and how to observe running systems. This lesson explains the difference between image metadata and container metadata, how to establish consistent labeling conventions, how to query labels via the Docker CLI and Compose, and the limitations of labels as artifact provenance evidence.

## 1. What Is a Label?

A Docker label is a string-based key-value pair attached to a Docker object such as an image, container, network, or volume. Labels add metadata so operators and automated tools can identify resources.

For example, a container might carry:

| Key | Illustrative Value | Meaning |
|---|---|---|
| `org.example.environment` | `production` | Deployment environment |
| `org.example.release` | `2026.12.1` | Release name |
| `org.example.deployment.id` | `deploy-8472` | Specific deployment run |
| `org.opencontainers.image.revision` | `a1b2c3d4` | Commit that built the image |
| `org.opencontainers.image.version` | `2.7.0` | Software version |

Labels help answer questions like "Which release does this container belong to?" or "List all production containers for the payments service." Label values are supplied by whoever creates the resource; Docker does not verify whether those values match the actual image or source code.

## 2. Distinguishing Image Labels from Container Labels

Images and containers have separate lifecycles, so metadata should be placed in the right scope:

| Metadata Type | Attached To | When Determined | Examples |
|---|---|---|---|
| Image label | Image config | When building or packaging the image | Source repository, commit SHA, version, build timestamp |
| Container label | Container config | When creating the container | Environment, deployment ID, team, release rollout |
| Compose labels | Containers created by Compose | When Compose creates/recreates services | Project, service, environment, release |
| OCI manifest/index annotations | OCI manifest or image index | When packaging/publishing the artifact | Metadata at manifest/platform/index level |

Image labels describe the built artifact. Container labels describe the deployed instance. One image with the same digest may run in both staging and production, so avoid baking deployment-specific values like `production` or `staging` into the image when the same artifact is promoted across environments.

Conversely, the software commit SHA and version belong on the image so that metadata travels with the artifact whenever it is pushed, pulled, or run on another host.

## 3. Label Naming Conventions

Choose stable, namespaced keys to avoid collisions with external tools or other teams. Examples:

- `org.opencontainers.image.*`: widely used image metadata keys across the OCI ecosystem.
- `com.example.*`: a private namespace belonging to an organization or product.
- `io.company.platform.*`: an internal namespace following organizational conventions.

Avoid overly generic keys like `version`, `team`, or `env` when multiple systems manage Docker objects. Clear namespaces reduce confusion in filtering and automation.

Standardize the following:

- Key casing and formatting, e.g., lowercase dot-separated segments.
- Valid environment names: `development`, `staging`, `production`.
- Version and commit SHA formats.
- Which fields are mandatory on every image/container.
- Which fields appear only at deployment runtime.
- How missing or unknown values are represented.

Docker label values are strings. If you store numbers, booleans, or timestamps, normalize their representation and time zone so downstream tools parse them consistently.

## 4. Common Image Metadata Keys

The OCI Image Specification defines common annotation keys under the `org.opencontainers.image` namespace. These keys are widely adopted as image metadata conventions; when placed in a Dockerfile `LABEL` instruction, they are stored as image config labels. OCI annotations attached directly to a manifest or image index form a separate metadata layer and are not identical to image config labels.

| Key | Content |
|---|---|
| `org.opencontainers.image.created` | Artifact creation timestamp |
| `org.opencontainers.image.authors` | Authors or owning team |
| `org.opencontainers.image.url` | Related image URL |
| `org.opencontainers.image.documentation` | Documentation URL |
| `org.opencontainers.image.source` | Source repository URL |
| `org.opencontainers.image.version` | Software version |
| `org.opencontainers.image.revision` | Source repository revision/commit |
| `org.opencontainers.image.vendor` | Vendor name |
| `org.opencontainers.image.licenses` | License identifier |
| `org.opencontainers.image.title` | Human-readable title |
| `org.opencontainers.image.description` | Image description |
| `org.opencontainers.image.base.name` | Base image used |
| `org.opencontainers.image.base.digest` | Digest of the base image |

Not every key is mandatory. Pick a subset that pipelines can populate automatically and that genuinely helps during release investigations.

## 5. Attaching Labels to Images in a Dockerfile

Dockerfiles support the `LABEL` instruction. Example:

~~~dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
COPY build/libs/service.jar /app/service.jar

ARG APP_VERSION=0.0.0-dev
ARG VCS_REF=unknown
ARG BUILD_DATE=unknown
ARG SOURCE_URL=https://example.com/team/service

LABEL org.opencontainers.image.title="payments-api" \
      org.opencontainers.image.description="Payments API service" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${VCS_REF}" \
      org.opencontainers.image.created="${BUILD_DATE}" \
      org.opencontainers.image.source="${SOURCE_URL}"

ENTRYPOINT ["java", "-jar", "/app/service.jar"]
~~~

Build the image and pass metadata from the pipeline:

~~~bash
docker build \
  --build-arg APP_VERSION=2.7.0 \
  --build-arg VCS_REF=a1b2c3d4 \
  --build-arg BUILD_DATE=2026-12-01T05:00:00Z \
  --build-arg SOURCE_URL=https://example.com/team/payments-api \
  -t registry.example.com/team/payments-api:2.7.0 .
~~~

These values are examples. In real pipelines, version, commit, and build date must come from release metadata or source control/build systems rather than manual entry.

Dockerfile `ARG` passes build-time values. Never pass passwords, access tokens, or private keys via build args to write into labels. Build args and labels can remain visible in metadata or build history; secrets must be supplied via proper build secret mounts or secret mechanisms.

## 6. Attaching Labels at Build Time via CLI

You can add or override image labels during a build:

~~~bash
docker build \
  --label org.opencontainers.image.version=2.7.0 \
  --label org.opencontainers.image.revision=a1b2c3d4 \
  --label org.example.build.pipeline=ci-1842 \
  -t payments-api:2.7.0 .
~~~

With Buildx:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --label org.opencontainers.image.version=2.7.0 \
  --label org.opencontainers.image.revision=a1b2c3d4 \
  --push \
  -t registry.example.com/team/payments-api:2.7.0 .
~~~

Buildx can publish an image index alongside per-platform manifests. Labels in image config belong to each platform image; OCI annotations on the index/manifest must be set with dedicated annotation flags or tools. Do not assume an image config label automatically becomes an annotation on every manifest or index.

## 7. Inspecting Image Labels

View full image metadata:

~~~bash
docker image inspect payments-api:2.7.0
~~~

View only labels:

~~~bash
docker image inspect \
  --format '{{json .Config.Labels}}' \
  payments-api:2.7.0
~~~

Fetch a specific label value:

~~~bash
docker image inspect \
  --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' \
  payments-api:2.7.0
~~~

If a key does not exist, output may be empty or `nil` depending on template and data. Pipelines should validate mandatory labels before publishing.

Image labels are stored inside the image config, so they travel with the artifact across push and pull operations. When building a new image from a base image that already carries labels, base labels can be inherited; redefining the same key in the child image overrides it per build rules.

## 8. Attaching Labels to Containers at Creation Time

Container labels are specified when creating a container using `--label`:

~~~bash
docker run -d --name payments-api \
  --label org.example.environment=production \
  --label org.example.release=2.7.0 \
  --label org.example.deployment.id=deploy-8472 \
  --label org.example.owner=payments-team \
  registry.example.com/team/payments-api:2.7.0
~~~

These labels describe the specific instance. When running the same image in staging, the staging container can carry `environment=staging` while the underlying image labels retain the identical version and commit.

View container labels:

~~~bash
docker inspect \
  --format '{{json .Config.Labels}}' \
  payments-api
~~~

Retrieve the deployment ID:

~~~bash
docker inspect \
  --format '{{index .Config.Labels "org.example.deployment.id"}}' \
  payments-api
~~~

Container labels are fixed when the container is created. Docker does not support a `docker update --label` option to mutate labels on an existing container. When metadata must change, create a new container with updated labels via deployment commands or Compose.

## 9. Combining Image Labels and Container Labels

A practical metadata model:

| Category | Example Key | Data Source |
|---|---|---|
| Artifact identity | `org.opencontainers.image.version` | Release version |
| Source identity | `org.opencontainers.image.revision` | Git commit SHA |
| Source location | `org.opencontainers.image.source` | Repository URL |
| Build identity | `org.example.build.id` | CI pipeline |
| Deployment environment | `org.example.environment` | Deployment config |
| Deployment identity | `org.example.deployment.id` | Release/deployment controller |
| Runtime service | `org.example.service` | Service definition |
| Ownership | `org.example.owner` | Team/service catalog |

For example, the image carries:

~~~text
org.opencontainers.image.version=2.7.0
org.opencontainers.image.revision=a1b2c3d4
org.opencontainers.image.source=https://example.com/team/payments-api
~~~

The production container adds:

~~~text
org.example.environment=production
org.example.deployment.id=deploy-8472
org.example.release=2.7.0
org.example.owner=payments-team
~~~

When investigating a container, read container labels for environment and deployment context, then inspect the image ID/digest to trace back to image labels, SBOMs, and scan reports.

## 10. Filtering Containers by Label

The Docker CLI supports filtering container lists:

~~~bash
docker ps --filter "label=org.example.environment=production"
~~~

Filter by release:

~~~bash
docker ps -a --filter "label=org.example.release=2.7.0"
~~~

Filter by key existence:

~~~bash
docker ps -a --filter "label=org.example.deployment.id"
~~~

Combine multiple conditions:

~~~bash
docker ps -a \
  --filter "label=org.example.environment=production" \
  --filter "label=org.example.owner=payments-team"
~~~

Label filters combine with AND logic across separate filter flags. Verify exact syntax and semantics for your Docker CLI version when writing automated scripts.

You can also filter images by label:

~~~bash
docker image ls --filter "label=org.opencontainers.image.version=2.7.0"
~~~

Filters enable fast inventory queries, yet they only match resources tagged according to convention. Containers missing expected labels will be omitted from filtered results, so enforce required metadata policies at creation or deployment time.

## 11. Attaching Labels in Docker Compose

Compose lets you declare labels as a mapping or a list:

~~~yaml
services:
  api:
    image: registry.example.com/team/payments-api:2.7.0
    labels:
      org.example.environment: production
      org.example.release: "2.7.0"
      org.example.deployment.id: deploy-8472
      org.example.owner: payments-team

  worker:
    image: registry.example.com/team/payments-worker:2.7.0
    labels:
      - "org.example.environment=production"
      - "org.example.release=2.7.0"
      - "org.example.owner=payments-team"
~~~

Compose attaches these labels to the containers created for each service. Values can use variable interpolation:

~~~yaml
services:
  api:
    image: "${API_IMAGE}"
    labels:
      org.example.environment: "${DEPLOY_ENV}"
      org.example.release: "${RELEASE_VERSION}"
      org.example.deployment.id: "${DEPLOYMENT_ID}"
~~~

Supply values from the deployment environment or an env file:

~~~bash
DEPLOY_ENV=production RELEASE_VERSION=2.7.0 DEPLOYMENT_ID=deploy-8472 docker compose up -d
~~~

In Windows PowerShell, setting inline environment variables before a command differs from Bash; assign variables like `$env:DEPLOY_ENV = "production"` before running Compose. Do not copy Bash syntax verbatim into PowerShell.

Inspect the resolved configuration:

~~~bash
docker compose config
~~~

Inspect labels on the created container:

~~~bash
docker compose ps -q api
docker inspect --format '{{json .Config.Labels}}' "$(docker compose ps -q api)"
~~~

The command substitution above uses Bash/POSIX shell syntax. In PowerShell, capture the ID from `docker compose ps -q api` and pass it to `docker inspect` using PowerShell syntax.

Do not declare custom keys under the `com.docker.compose.*` namespace; that namespace is reserved for and managed by Docker Compose.

## 12. Automatic Metadata Added by Docker Compose

Compose automatically attaches internal labels to identify projects, services, and containers. Common examples include:

- `com.docker.compose.project`: project name.
- `com.docker.compose.service`: service name.
- `com.docker.compose.container-number`: instance sequence number for the service.
- `com.docker.compose.oneoff`: whether the container was created for a one-off run.
- `com.docker.compose.config-hash`: hash of service configuration managed by Compose.

Exact label names and sets can change across Compose versions. Inspect actual metadata with `docker inspect`, and avoid treating internal Compose labels as a stable API unless guaranteed by version documentation.

Internal labels map containers to projects and services, but they do not capture Git commits, release versions, or deployment IDs. Add application-namespaced labels for release traceability.

## 13. Updating Metadata When Deploying a New Release

Because container labels are locked in at container creation, modifying labels in a Compose file typically causes Compose to recreate the container to apply the new configuration:

~~~bash
docker compose up -d api
~~~

To update only the API service without starting dependencies:

~~~bash
docker compose up -d --no-deps api
~~~

To force recreation:

~~~bash
docker compose up -d --no-deps --force-recreate api
~~~

Recreation can cause brief disruption depending on replica count, proxies, health checks, and deployment strategy. Before recreating, confirm persistent data resides in durable volumes and the service shuts down and starts up cleanly.

`docker update` adjusts select resource limits without changing labels. To apply updated metadata, edit the declarative source and recreate the container.

## 14. Linking Labels to Image Digests

Labels aid lookup, yet image tags can change what content they point to over time. To identify an artifact unambiguously, record its digest:

~~~bash
docker image inspect \
  --format '{{.Id}} {{json .RepoDigests}}' \
  registry.example.com/team/payments-api:2.7.0
~~~

- Image ID identifies the local image config and content.
- Repo digest identifies the manifest published in the registry.
- Multi-platform tags may resolve to an image index containing child manifests for multiple architectures.

A container label claiming `release=2.7.0` is merely deployer-supplied metadata. It does not prove the container actually runs the approved digest. Cross-check the image reference, image ID/digest, and deployment records to confirm.

For multi-architecture images, record both the index digest and the platform/child manifest digest chosen by the runtime if granular traceability is needed. Inspect the index with:

~~~bash
docker buildx imagetools inspect registry.example.com/team/payments-api:2.7.0
~~~

## 15. Using Labels to Link Logs to Releases

Some logging drivers allow attaching selected container labels as log metadata. Example with a driver supporting the `labels` option:

~~~bash
docker run -d --name api \
  --label org.example.environment=production \
  --label org.example.release=2.7.0 \
  --log-driver json-file \
  --log-opt labels=org.example.environment,org.example.release \
  example/api:1.0
~~~

Attached metadata depends on the driver and configuration. You can view it with:

~~~bash
docker logs --details api
~~~

In Compose:

~~~yaml
services:
  api:
    image: example/api:1.0
    labels:
      org.example.environment: production
      org.example.release: "2.7.0"
    logging:
      driver: json-file
      options:
        labels: "org.example.environment,org.example.release"
        max-size: "10m"
        max-file: "3"
~~~

Not every logging backend preserves metadata identically. Verify actual records in your backend before building dashboards or alerts keyed off labels.

## 16. CI/CD Workflow for Consistent Metadata

A pipeline can generate consistent metadata from a single release source:

~~~mermaid
flowchart TD
    A[Commit and release version] --> B[CI resolves commit SHA/build ID]
    B --> C[Build image with image labels]
    C --> D[Push image and capture digest]
    D --> E[Scan, SBOM, sign/provenance]
    E --> F[Deployment sets container labels]
    F --> G[Inventory and logs linked to release]
    G --> H[Correlate runtime against release record]
~~~

Fields that should be generated automatically:

| Field | Recommended Source |
|---|---|
| Image version | Approved release/tag |
| Revision | Commit SHA |
| Source | Repository URL |
| Created | UTC build timestamp |
| Build ID | CI run/job ID |
| Image digest | Registry response after push |
| Environment | Deployment target |
| Deployment ID | Release controller/pipeline |
| Owner | Service catalog or team config |

Never derive versions from mutable tags that can be overwritten. Record the registry-returned digest in the deployment record and deploy by immutable digest where the platform supports it.

## 17. Labels Are Not Signatures or Provenance Proof

Labels are self-declared metadata provided by whoever built the image or created the container. Anyone authorized to build or launch containers can supply arbitrary label values—for example, claiming a commit SHA that does not match actual source code.

Therefore:

- Labels are useful for search, classification, and operational correlation.
- Digests identify exact artifact content.
- Digital signatures verify the artifact was signed by a trusted identity.
- Provenance/attestations describe how an artifact was built and its source inputs in a verifiable format.
- SBOMs list the software components inside an artifact.

Never rely on labels like `signed=true` or `approved=true` as proof an image was signed or approved. Verify signatures and attestations using proper policy tools tied to the digest.

## 18. Security When Storing Metadata

Labels are generally visible to anyone authorized to read Docker metadata. Never store:

- Passwords, API tokens, private keys, or credentials.
- Session cookies or authorization headers.
- Personal data or customer information.
- Confidential deployment configuration contents.

Labels should hold non-sensitive identifiers or references. To reference a secret, store the secret object's name or version rather than the secret's value.

Avoid misleading labels such as `compliance=passed` unless verified by a real policy system. Keep self-reported descriptive metadata separate from security policy states attested by verification tooling.

## 19. Designing a Metadata Schema for a Service

Suggested schema for a payments service:

| Group | Key | Required | Example |
|---|---|---:|---|
| Artifact | `org.opencontainers.image.version` | Yes | `2.7.0` |
| Artifact | `org.opencontainers.image.revision` | Yes | `a1b2c3d4` |
| Artifact | `org.opencontainers.image.source` | Yes | Repository URL |
| Build | `org.example.build.id` | Yes | `ci-1842` |
| Runtime | `org.example.environment` | Yes | `production` |
| Runtime | `org.example.release` | Yes | `2.7.0` |
| Runtime | `org.example.deployment.id` | Yes | `deploy-8472` |
| Ownership | `org.example.owner` | Yes | `payments-team` |
| Runtime | `org.example.region` | Optional | `ap-southeast-1` |

Version the schema and share it across build, deploy, observability, and platform teams. When renaming keys, allow a transition window so existing dashboards, filters, and automation do not break.

Avoid putting high-cardinality values like request IDs or user IDs into container labels. Labels describe resources, not per-request metadata; high-cardinality fields belong in logs or trace events rather than object labels.

## 20. Troubleshooting

| Symptom | Possible Cause | How to Check / Fix |
|---|---|---|
| Container missing release label | Compose file or run command omitted labels | Check resolved config and `docker inspect` |
| Image labels are right, container labels are stale | Container was created from an earlier deployment config | Recreate container with updated labels |
| `docker update` rejects label flags | Docker does not support mutating container labels via `update` | Update declarative config and recreate container |
| Filter finds no containers | Typo in key/value, missing label, or wrong project | Inspect container and check filter syntax |
| Image tag matches, digest differs | Mutable tag was overwritten | Compare `RepoDigests` and deployment records |
| Labels contain empty strings | Variable interpolation lacked input values | Check `docker compose config` and env sources |
| Compose rejects a label | Used reserved `com.docker.compose.*` namespace | Switch to an organization-owned namespace |
| Log backend lacks label metadata | Driver did not select labels or backend dropped them | Check logging options and actual backend records |
| Label says `production` on a staging container | Deployer passed mismatched metadata | Cross-check deployment controller and actual environment |
| Image label reports wrong commit | Pipeline passed wrong build arg or spoofed metadata | Verify CI source revision and provenance |

Quick verification commands:

~~~bash
docker ps -a --filter "label=org.example.environment=production"
docker inspect --format '{{json .Config.Labels}}' payments-api
docker inspect --format '{{.Image}}' payments-api
docker image inspect --format '{{json .RepoDigests}}' payments-api
docker image inspect --format '{{json .Config.Labels}}' payments-api
~~~

During release investigations, record container ID, image ID, registry digest, deployment ID, and observation timestamp—never just tags or container names.

## 21. Practice: Tracing a Container Back to Its Release

Create an image with metadata:

~~~dockerfile
FROM alpine:3.20
ARG APP_VERSION=1.0.0
ARG VCS_REF=local
LABEL org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${VCS_REF}" \
      org.opencontainers.image.source="https://example.com/lab/app"
CMD ["sh", "-c", "while true; do echo running; sleep 30; done"]
~~~

Build the image:

~~~bash
docker build \
  --build-arg APP_VERSION=1.0.0 \
  --build-arg VCS_REF=abc1234 \
  -t label-lab:1.0.0 .
~~~

Inspect image labels:

~~~bash
docker image inspect --format '{{json .Config.Labels}}' label-lab:1.0.0
~~~

Create a container with deployment metadata:

~~~bash
docker run -d --name label-lab-api \
  --label org.example.environment=staging \
  --label org.example.release=1.0.0 \
  --label org.example.deployment.id=lab-deploy-001 \
  label-lab:1.0.0
~~~

Query containers by environment:

~~~bash
docker ps --filter "label=org.example.environment=staging"
~~~

Read container and image metadata:

~~~bash
docker inspect --format '{{json .Config.Labels}}' label-lab-api
docker inspect --format '{{.Image}}' label-lab-api
docker image inspect --format '{{json .Config.Labels}}' label-lab:1.0.0
~~~

Update the release label by recreating the container with new values. Do not attempt `docker update` to change labels:

~~~bash
docker rm -f label-lab-api
docker run -d --name label-lab-api \
  --label org.example.environment=staging \
  --label org.example.release=1.0.1 \
  --label org.example.deployment.id=lab-deploy-002 \
  label-lab:1.0.0
~~~

Clean up the lab:

~~~bash
docker rm -f label-lab-api
docker image rm label-lab:1.0.0
~~~

## 22. Deployment Metadata Checklist

- [ ] Images carry version, source repository, and commit revision.
- [ ] Build pipelines generate consistent build IDs and timestamps.
- [ ] Image digests are recorded after publishing.
- [ ] Containers carry environment, release, and deployment ID.
- [ ] Keys use stable, non-conflicting namespaces.
- [ ] Label values are normalized strings.
- [ ] No secrets or personal data are stored in labels.
- [ ] Compose does not use the reserved `com.docker.compose.*` namespace.
- [ ] Applied labels are verified after container creation or recreation.
- [ ] Logging backends receive necessary label metadata if configured.
- [ ] Deployment records link container IDs to image digests.
- [ ] Signatures and provenance are verified separately; labels are never trusted as cryptographic proof.

## 23. Key Takeaways

- Docker labels are key-value metadata attached to images or containers.
- Image labels describe the artifact; container labels describe the instance and deployment.
- `org.opencontainers.image.*` keys are standard conventions for image metadata.
- OCI manifest/index annotations are a separate metadata layer from image config labels.
- Dockerfile `LABEL`, build `--label`, container `docker run --label`, and Compose `labels:` target distinct scopes.
- Use `docker inspect` to read labels and `docker ps --filter label=...` to locate resources.
- Container labels are fixed at creation; updating them requires changing configuration and recreating the container.
- Pair release/version/commit labels with image digests and deployment IDs for accurate traceability.
- Logging drivers can include selected labels in log metadata when supported and configured.
- Labels can be misconfigured or spoofed; they never replace digests, signatures, SBOMs, or provenance attestations.
- Never store secrets in labels and avoid high-cardinality values on Docker objects.

When images carry source and build metadata while containers carry environment and deployment metadata, operations teams can tie running workloads back to their exact releases. Combining labels with digests, logs, and deployment records makes investigations, audits, and rollbacks far more reliable.
