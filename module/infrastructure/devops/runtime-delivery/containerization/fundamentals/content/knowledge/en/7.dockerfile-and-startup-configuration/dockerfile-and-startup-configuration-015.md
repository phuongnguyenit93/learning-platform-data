# Writing Dockerfiles and Startup Configuration

## Attaching Metadata with LABEL and Common OCI Annotations

`LABEL` is a Dockerfile instruction used to attach key/value metadata to an image. Metadata helps operators, registries, CI/CD pipelines, and management tools identify which application an image belongs to, who produced it, where its source code lives, which version it represents, and which revision it was released from. Docker also supports labels on containers and other objects, enabling filtering and resource management by attributes rather than relying solely on names or IDs.

Keys prefixed with `org.opencontainers.image.*` are the standard label set recommended by the OCI Image Specification for common image metadata. Following these conventions lets different tools understand title, description, version, source, license, and base image details consistently. Labels merely describe an artifact; they do not verify image contents, validate signatures, generate provenance, or enforce access control.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. Consistent metadata makes images traceable across build, registry, and deployment stages, supporting inventory tracking, vulnerability response, provenance lookup, and distinguishing artifacts across environments.

### 1. What is `LABEL` in a Dockerfile?

`LABEL` declares one or more key/value pairs. Common syntax:

```dockerfile
LABEL key=value
```

Multiple pairs can be declared in a single instruction:

```dockerfile
LABEL org.opencontainers.image.title="Orders API" \
      org.opencontainers.image.description="Order processing API" \
      org.opencontainers.image.vendor="Example Engineering"
```

Label values are strings. If a value contains spaces, enclose it in double quotes. The Dockerfile parser handles quotes and escape characters per Dockerfile syntax; `LABEL` does not execute shell commands to compute values. Therefore, never write shell expressions like `$(git rev-parse HEAD)` expecting Docker to run them. Retrieve values in the pipeline first and pass them via build arguments or generate a prepared Dockerfile.

An image can hold many labels. Labels are stored in the image configuration, so tools can read metadata without starting a container. Labels do not alter file contents in the image's root filesystem, though they modify image metadata and can affect the image configuration digest and resulting artifact.

### 2. Labeling images and containers

There are two common points at which labels are applied:

- **In the Dockerfile:** `LABEL` attaches metadata to the image artifact. Fields like title, source, version, revision, and licenses belong at the image level because they describe what was built.
- **At container creation:** `docker run --label` or `--label-file` attaches metadata to a running instance. Fields like environment, owner, deployment, team, or purpose fit the container level because they vary by how the image is deployed.

Dockerfile example:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY service.jar /app/service.jar

LABEL org.opencontainers.image.title="Billing Service" \
      org.opencontainers.image.description="Payment processing service" \
      org.opencontainers.image.vendor="Example Engineering" \
      org.opencontainers.image.version="2.4.0"

ENTRYPOINT ["java", "-jar", "/app/service.jar"]
```

Creating a container with deployment-specific metadata:

```bash
docker run -d \
  --name billing-api \
  --label com.example.environment=production \
  --label com.example.owner=payments-team \
  --label com.example.component=api \
  billing-service:2.4.0
```

Image labels and container labels belong to two separate metadata objects. When operational filters depend on attributes like environment or owner, explicitly declare those labels when creating containers and verify the actual object with `docker inspect`. Do not rely on image labels to substitute for container deployment label conventions.

### 3. Label naming conventions

Docker does not enforce a business schema on labels. Development teams should standardize keys to prevent collisions, typos, or multiple representations of the same attribute.

A common convention uses a reverse-domain prefix owned by the organization, such as `com.example.*`:

| Metadata category | Example key | Example value | Purpose |
|---|---|---|---|
| Service | `com.example.service` | `billing-api` | Identify the workload |
| Environment | `com.example.environment` | `production` | Classify deployment target |
| Owner | `com.example.owner` | `payments-team` | Identify responsible team |
| Component | `com.example.component` | `api` | Distinguish API, worker, scheduler |
| Management tool | `com.example.managed-by` | `deployment-pipeline` | Identify system that created the object |
| Data classification | `com.example.data-classification` | `internal` | Support inventory per internal policy |

For image metadata shared across external tooling, prefer recommended OCI keys over custom keys. For organization-specific metadata, use a dedicated prefix like `com.example` or a domain controlled by the organization.

Recommended practices:

- Keep keys stable, concise, meaningful, and consistent across repositories.
- Use consistent value formatting; for instance, always use `production` rather than mixing `prod` and `prd`.
- Avoid changing the meaning of a key once pipelines and operational tools depend on it.
- Never store passwords, tokens, private keys, or sensitive data in labels.
- Never treat labels as proof that image contents genuinely match the declared metadata.

### 4. Common OCI labels

The OCI Image Specification recommends a set of annotation keys prefixed with `org.opencontainers.image`. These keys are commonly used as labels in image configurations so tools can display metadata uniformly.

| OCI Key | Meaning | Example value |
|---|---|---|
| `org.opencontainers.image.title` | Human-readable title of the image or artifact | `Billing Service` |
| `org.opencontainers.image.description` | Brief description of image contents | `Payment processing service` |
| `org.opencontainers.image.created` | Timestamp when the artifact was created | `2026-12-01T04:00:00Z` |
| `org.opencontainers.image.authors` | Author or contact team details | `Payments Platform Team` |
| `org.opencontainers.image.url` | URL for artifact information page | `https://example.com/billing` |
| `org.opencontainers.image.documentation` | URL for usage or operational docs | `https://docs.example.com/billing` |
| `org.opencontainers.image.source` | URL of the source code repository | `https://git.example.com/payments/billing` |
| `org.opencontainers.image.version` | Artifact version | `2.4.0` |
| `org.opencontainers.image.revision` | Source revision identifier, typically a commit hash | `a1b2c3d4` |
| `org.opencontainers.image.vendor` | Vendor or publishing organization | `Example Engineering` |
| `org.opencontainers.image.licenses` | Licensing information, typically an SPDX license expression | `Apache-2.0` |
| `org.opencontainers.image.ref.name` | Reference name of the image within a descriptor context | `2.4.0` |
| `org.opencontainers.image.base.name` | Name of the base image used to build this image | `eclipse-temurin:21-jre` |
| `org.opencontainers.image.base.digest` | Digest of the base image | `sha256:...` |

Certain keys such as `base.name` and `base.digest` were added in newer versions of the OCI Image Specification. Tools may support different spec versions; check schema versions and registry/build-tool compatibility when relying on specific annotations.

#### 4.1. Creation timestamp: `created`

`org.opencontainers.image.created` should format the image creation timestamp according to RFC 3339, typically in UTC:

```text
org.opencontainers.image.created=2026-12-01T04:00:00Z
```

Avoid injecting arbitrary current build timestamps if the goal is byte-for-byte reproducible builds; changing timestamps alter metadata across builds. Pipelines should define clearly whether this timestamp represents build time, packaging time, or release time.

#### 4.2. Version and revision

`version` describes the product or artifact version per project conventions, such as `2.4.0`. `revision` usually holds the commit hash or revision identifier of the source code used to build the image. These two fields complement each other: version helps humans recognize releases, while revision traces back to exact source code.

Never use an image tag as the sole source of version truth. Tags can be moved or overwritten in registries; digests uniquely identify specific artifact content. `version` and `revision` labels provide readable traceability metadata, while digests identify exact image content.

#### 4.3. Source, documentation, and URL

`source` points to the source repository; `documentation` points to technical docs or runbooks; `url` points to an informational page for the artifact. URLs should be stable and free of tokens or sensitive query strings.

#### 4.4. Licenses

`licenses` describes the license applicable to the image/artifact. Where appropriate, use SPDX expressions like `Apache-2.0`, `MIT`, or combined expressions defined by SPDX. Never fill in guessed values; determine the actual license of distributed components and comply with organizational legal policies.

### 5. Dockerfile example using OCI labels

A Dockerfile can declare metadata right after the base image or in a suitable position before the final stage ends:

```dockerfile
FROM eclipse-temurin:21-jre

ARG APP_VERSION=2.4.0
ARG VCS_REF=unknown
ARG BUILD_DATE

WORKDIR /app
COPY --chown=10001:10001 service.jar /app/service.jar
USER 10001:10001

LABEL org.opencontainers.image.title="Billing Service" \
      org.opencontainers.image.description="Payment processing service" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${VCS_REF}" \
      org.opencontainers.image.created="${BUILD_DATE}" \
      org.opencontainers.image.source="https://git.example.com/payments/billing" \
      org.opencontainers.image.documentation="https://docs.example.com/billing" \
      org.opencontainers.image.vendor="Example Engineering" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.base.name="eclipse-temurin:21-jre"

ENTRYPOINT ["java", "-jar", "/app/service.jar"]
```

Build the image from a pipeline:

```bash
docker build \
  --build-arg APP_VERSION=2.4.0 \
  --build-arg VCS_REF="$(git rev-parse HEAD)" \
  --build-arg BUILD_DATE="2026-12-01T04:00:00Z" \
  -t billing-service:2.4.0 .
```

The example uses `BUILD_DATE` to illustrate passing a timestamp from a pipeline. If reproducible builds are required, standardize a deterministic timestamp or omit varying timestamps from the artifact. `VCS_REF` should come from the actual checked-out revision; never enter it manually when the pipeline can determine it automatically.

`ARG` is used to pass build values into labels. Once the image is built, those labels become image metadata; `APP_VERSION`, `VCS_REF`, and `BUILD_DATE` do not become runtime environment variables merely because they were declared with `ARG`.

### 6. `LABEL` in multi-stage builds

In a multi-stage Dockerfile, metadata for the final image should be declared in the final stage or the stage selected as output. Labels declared in a build stage do not automatically become labels of an independent runtime stage.

```dockerfile
ARG GO_VERSION=1.23

FROM golang:${GO_VERSION}-alpine AS build
ARG VCS_REF=unknown
WORKDIR /src
COPY . .
RUN go build -o /out/service ./cmd/service

FROM alpine:3.20 AS runtime
ARG APP_VERSION=1.0.0
ARG VCS_REF=unknown
COPY --from=build /out/service /usr/local/bin/service
LABEL org.opencontainers.image.title="Example API" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${VCS_REF}"
ENTRYPOINT ["/usr/local/bin/service"]
```

If the same build argument is needed across independent stages, redeclare it in each stage that uses it. Labels in the final stage describe the distributed runtime image; do not rely on metadata in intermediate stages to describe the final artifact.

### 7. Distinguishing Docker image labels from OCI annotations

The terms "label" and "annotation" are often used close together, yet they are not identical fields in the OCI structure:

- **Docker image labels** are stored in the image configuration, typically in `config.Labels` of the image config. The Dockerfile `LABEL` instruction creates metadata this way.
- **OCI annotations** are key/value pairs attachable to OCI objects such as an image manifest, image index, or descriptor. Annotations in those locations belong to the manifest/index structure and are managed by tools creating or packaging artifacts.
- **OCI recommended image annotation keys** are standardized key names like `org.opencontainers.image.version`, `source`, or `revision`. Those keys can be used in image config labels or in appropriate annotation fields per the OCI spec.

Consequently, declaring `LABEL org.opencontainers.image.version=...` in a Dockerfile creates a label in the image configuration; do not assume it automatically populates annotations on every manifest, index, or descriptor of an OCI image layout. When manifest/index-level metadata is needed, use build/publishing tools supporting annotations and inspect the exported artifact.

### 8. Reading and inspecting image labels

`docker image inspect` displays image metadata:

```bash
# View the entire label map
docker image inspect \
  --format '{{json .Config.Labels}}' \
  billing-service:2.4.0

# Retrieve a specific label
docker image inspect \
  --format '{{index .Config.Labels "org.opencontainers.image.version"}}' \
  billing-service:2.4.0
```

You can view the full JSON:

```bash
docker image inspect billing-service:2.4.0
```

When using Go templates, pay attention to accessing keys containing dots. Using the `index` function reads dotted keys without treating dots as nested field paths.

### 9. Filtering images and containers by label

The Docker CLI supports filtering images by label:

```bash
# Find images with vendor label
docker image ls \
  --filter 'label=org.opencontainers.image.vendor=Example Engineering'

# Find images by version
docker image ls \
  --filter 'label=org.opencontainers.image.version=2.4.0'
```

You can filter containers by deployment labels:

```bash
# Find production containers owned by the payments team
docker ps -a \
  --filter 'label=com.example.environment=production' \
  --filter 'label=com.example.owner=payments-team'
```

Label filters are handy when managing many containers, images, volumes, or networks. Confirm which object types and commands support corresponding filters; not every filter supported on `docker ps` behaves identically on `docker image ls` or `docker volume ls`.

### 10. Labeling containers, Compose services, and other objects

Container labels typically describe deployment instances:

```bash
docker run -d \
  --name billing-api-prod \
  --label com.example.environment=production \
  --label com.example.owner=payments-team \
  --label com.example.release=2.4.0 \
  billing-service:2.4.0
```

In Docker Compose:

```yaml
services:
  billing-api:
    image: billing-service:2.4.0
    labels:
      com.example.environment: production
      com.example.owner: payments-team
      com.example.component: api
```

Compose also attaches internal labels to identify the Compose-managed project, service, and container. Avoid overwriting Compose-managed labels without clear justification; use a distinct prefix for application metadata.

Labels can also be attached to volumes or networks to classify resources:

```bash
docker volume create \
  --label com.example.owner=payments-team \
  --label com.example.environment=production \
  billing-data

docker network create \
  --label com.example.owner=payments-team \
  billing-backend
```

Labeling across resource types supports consistent querying and asset inventory. However, labels do not automatically enforce security policies or access controls for volumes, networks, or containers.

### 11. Labels, digests, tags, and provenance

These concepts serve distinct roles:

| Component | Meaning | Proves image content? |
|---|---|---|
| Tag, e.g. `billing-service:2.4.0` | Human-readable reference name for an image | No; tags can be moved or overwritten |
| Digest, e.g. `sha256:...` | Content-based identifier for the corresponding manifest or artifact | Identifies exact referenced content; verify the digest and distribution chain |
| `version` label | Version metadata declared by the builder | Does not independently verify the actual version |
| `revision` label | Declared source revision metadata | Does not independently prove the image came from that commit |
| Provenance/attestation | Evidence about build process, builder, source, and parameters in supported formats | Can provide verifiable evidence when properly generated and verified |
| Signature | Cryptographic signature verifying artifact per trust policy | Can verify signing identity and integrity under the signature mechanism |

Labels make lookup fast for humans and tools, yet they can be misdeclared or altered when an image is rebuilt. For supply chain security, pair metadata with digests, signatures, and verified provenance/attestations per organizational policy.

### 12. Common mistakes when using `LABEL`

| Mistake | Consequence | Fix |
|---|---|---|
| Using unprefixed custom keys | High risk of colliding with other tools or organizations | Use OCI keys where appropriate or an organization-controlled prefix |
| Multiple keys representing the same attribute | Inconsistent filters and dashboards | Standardize label schema and validate in CI |
| Recording version without revision | Hard to trace back to the commit that produced the artifact | Attach both version and actual pipeline revision |
| Using changing timestamps on every build | Reduces build reproducibility and makes metadata constantly differ | Define timestamp semantics and value source explicitly |
| Putting tokens or passwords into labels | Sensitive data exposed via inspect/registry | Use a secret manager or secret mount |
| Assuming labels verify content | Metadata may mismatch actual binaries | Pair with digests, provenance, and signatures |
| Baking deployment labels into images shared across environments | Images carry inaccurate instance metadata | Attach environment/owner labels at container or service level |
| Thinking `LABEL` creates OCI manifest annotations | Metadata ends up in a different location than expected | Use tools supporting manifest/index annotations and inspect the artifact |

### 13. Metadata tagging workflow in CI/CD

A pipeline can produce consistent metadata following these steps:

1. Derive version from the release/tag per project conventions.
2. Read revision from the checked-out commit rather than manual input.
3. Obtain source repository, vendor, documentation, and licenses from managed metadata.
4. Build the image with recommended OCI labels in the final stage.
5. Build and apply readable tags; record the digest after pushing to the registry.
6. Verify labels with `docker image inspect` or an OCI image config reader.
7. Where required by workflow, generate provenance/attestations and sign the artifact.
8. At deployment time, attach instance labels such as environment, owner, component, and release.
9. Use filters to inventory and reconcile metadata against deployment records.

Example build snippet in a pipeline:

```bash
APP_VERSION="2.4.0"
VCS_REF="$(git rev-parse HEAD)"

docker build \
  --build-arg APP_VERSION="$APP_VERSION" \
  --build-arg VCS_REF="$VCS_REF" \
  -t registry.example.com/payments/billing:"$APP_VERSION" .

docker image inspect \
  --format '{{json .Config.Labels}}' \
  registry.example.com/payments/billing:"$APP_VERSION"
```

The pipeline must ensure values passed to the build match the source/artifact being produced. If a tag is rebuilt from different source while reusing the same version, labels can mislead; digests and revisions expose such discrepancies.

### 14. Key principles to remember

- `LABEL` attaches key/value metadata to images; `docker run --label` attaches metadata to container instances.
- Use `org.opencontainers.image.*` for standard image metadata such as title, description, created, version, revision, source, documentation, vendor, and licenses.
- Use a dedicated prefix for internal metadata such as owner, environment, team, or managed-by.
- Place metadata at the right level: artifact info on images, deployment info on containers/services.
- Labels are descriptive data—not secrets, authorization policies, signatures, or provenance proof.
- Distinguish image configuration labels from OCI annotations on manifests, indices, or descriptors.
- Inspect labels using `docker image inspect`, `docker inspect`, and Docker CLI filters.
- Combine labels with digests, signatures, and provenance when supply chain traceability and verification are required.

Structured metadata keeps images easy to inventory, query, and trace throughout development and operations. Using `LABEL` alongside standard OCI keys under consistent conventions lets teams describe artifacts clearly, separate image metadata from deployment metadata, and integrate that information cleanly into pipelines, registries, and container management platforms.
