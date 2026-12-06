# Pinning Image Versions and Recording Runtime Version Evidence

A production container must run from a clearly identified image that can be traced back after deployment. Using tags like latest, stable, or 1.2.0 makes configuration easier for humans to read, but a tag is a mutable reference that a registry can reassign to a different image. If the same tag is pushed again, two deployments at different times may pull different content even when the configuration file has not changed.

The reliable way to pin an artifact is to reference the image by digest, such as repository@sha256:.... A digest identifies the exact content of an image manifest in the registry; for multi-platform images, a digest can identify a manifest index containing multiple per-platform manifests. Once a container is created, also record the actual image ID used by Docker Engine, platform, container ID, launch timestamp, and corresponding build information. This evidence answers two distinct questions: which artifact the system requested to run, and which image the runtime actually used to create the container.

In the chapter **Safe Application Deployment and Update Lifecycle**, learners explore how to release, update, and verify application versions throughout the deployment lifecycle. This content belongs to the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, where learners practice packaging, distributing, and running images, managing networks, storage, resources, security, and the deployment lifecycle.

## 1. Why pin image versions?

An image is an artifact built from a Dockerfile, build context, base image, dependencies, and build tools. Once released, an image should be treated as immutable. Any change to source, dependencies, or build inputs should produce a new artifact with its own identity.

If deployments rely solely on mutable tags, the same configuration can yield different outcomes:

~~~text
Day 1:
  registry.example.com/team/orders-api:stable
      -> digest sha256:aaa...
  host A pulls and runs image A

Day 2:
  registry.example.com/team/orders-api:stable
      -> digest sha256:bbb...
  host B pulls and runs image B

Same tag string "stable", but different image contents.
~~~

This complicates deployment reproducibility, incident investigation, rollback, and auditing. Tags remain useful for categorizing versions or as human-readable aliases, but they are insufficient as sole proof of artifact content.

### 1.1. Tag, digest, and image ID are three different concepts

| Concept | Example | Meaning |
|---|---|---|
| Tag | registry.example.com/team/orders-api:1.4.2 | Registry-managed reference name; can be updated to point to different content |
| Registry digest | registry.example.com/team/orders-api@sha256:abc... | Digest of the manifest or image index in the registry |
| Image ID | sha256:def... | Local ID of the image config object used by Docker Engine to identify an image |
| Container ID | 64 hex characters | Identifier of a specific container created from an image |

Registry digests and image IDs usually differ because they hash different objects. A manifest digest covers references to the config and layers; a Docker image ID is typically the digest of the config JSON. Never substitute one value for the other when compiling evidence.

### 1.2. Tags can change even when version names look fixed

Tags like 1.4.2 or v1.4.2 are not automatically immutable. If a registry allows tag overwrites, any user or pipeline with push permissions can update that tag to point to another manifest.

Immutable tags can be used if the registry supports an immutable tag policy and it is enabled for the repository. Even then, deployment records should still store the digest because digests identify exact content and do not depend on tagging conventions.

### 1.3. Running containers do not auto-update when a tag changes

A container is created from a specific image ID. If the registry updates the tag referenced by a running container, the container's filesystem and image ID do not automatically change. To run the new artifact, you must pull the new image and recreate the container or perform a platform-managed rollout.

This also means merely looking at the tag in a configuration file is insufficient to prove a container is running the latest version intended by the release team.

## 2. Pinning images by digest

An image reference can use a tag:

~~~text
registry.example.com/team/orders-api:1.4.2
~~~

Or use a digest:

~~~text
registry.example.com/team/orders-api@sha256:0123456789abcdef...
~~~

In deployments requiring repeatability, prefer a verified digest stored in the deployment configuration. The digest must be the full value returned by the registry; shortened illustrative strings cannot be used in actual deployments.

### 2.1. Pulling by digest

~~~bash
docker pull registry.example.com/team/orders-api@sha256:FULL_DIGEST
~~~

Docker requests content by digest rather than asking the registry to resolve a mutable tag. If the content is no longer available or the digest is invalid, the pull fails instead of silently receiving a different image.

After pulling, inspect metadata:

~~~bash
docker image inspect registry.example.com/team/orders-api@sha256:FULL_DIGEST
~~~

Note: registry access permissions, authentication, and trust policies still need enforcement. A digest identifies content, but by itself does not prove who built it or whether the content is safe.

### 2.2. Running containers by digest

~~~bash
docker run -d \
  --name orders-api \
  --pull=always \
  registry.example.com/team/orders-api@sha256:FULL_DIGEST
~~~

Depending on the Docker CLI version, pull flag support may vary. If a version does not support --pull=always on docker run, explicitly pull first and then run with the exact same digest. Crucially, do not fall back to a mutable tag at container creation time.

### 2.3. Adding a human-readable tag to a released digest

The registry can retain a version tag for lookup convenience:

~~~bash
docker tag LOCAL_IMAGE_ID registry.example.com/team/orders-api:1.4.2
docker push registry.example.com/team/orders-api:1.4.2
~~~

After pushing, capture the digest from the push output or query the registry. Deployment configuration should use repository@digest. Tags are human-friendly aliases; digests are the identity of the deployed artifact.

Do not assume a digest can be computed by concatenating a tag or image ID. Obtain the digest from the registry or an OCI-compliant tool.

## 3. Multi-platform images and manifest indexes

A tag or digest can represent an image index containing multiple platform manifests, such as linux/amd64 and linux/arm64. The Docker client selects the manifest matching the host platform when pulling an image index.

~~~text
orders-api@sha256:INDEX_DIGEST
  |
  +-- linux/amd64 -> manifest digest A
  |                   |
  |                   +-- config digest
  |                   +-- layer digests
  |
  +-- linux/arm64 -> manifest digest B
                      |
                      +-- config digest
                      +-- layer digests
~~~

The index digest fixes the set of contents and platform references in that index. However, to explain precisely which artifact a host ran, the deployment record should record both the platform the host selected and the corresponding manifest digest if provided by the registry/tooling.

### 3.1. Viewing manifests and platforms

With Docker Buildx:

~~~bash
docker buildx imagetools inspect registry.example.com/team/orders-api:1.4.2
~~~

This displays the manifest/index info and published platforms. You can query by digest:

~~~bash
docker buildx imagetools inspect registry.example.com/team/orders-api@sha256:INDEX_DIGEST
~~~

Check the platform of a local image:

~~~bash
docker image inspect --format 'os={{.Os}} arch={{.Architecture}} variant={{.Variant}} id={{.Id}}' LOCAL_IMAGE
~~~

Do not apply the same platform label to every host if the fleet spans multiple architectures. Record OS, architecture, and variant whenever they are significant to the artifact.

### 3.2. Which digest should go into deployment?

If you want the deployment to select from the released multi-platform image index, use the index digest and declare the node platform/architecture in the deployment record. If your process requires pinning a single platform-specific artifact, use that platform's manifest digest.

Ensure the deployment tool and runtime support the chosen reference. Some tools display the index digest while the runtime reports an image identifier tied to the platform manifest or config. Therefore, record each source's raw value with its field name; do not merge them all into one generic field named image digest.

## 4. Pinning images in Docker Compose

In a Compose file, images can be declared by digest:

~~~yaml
services:
  api:
    image: registry.example.com/team/orders-api@sha256:FULL_DIGEST
    ports:
      - "8080:8080"
    restart: unless-stopped
~~~

Using a digest makes Compose reference the specific artifact. Do not specify a tag and a digest in separate fields assuming Compose validates that they match. To store a readable tag, record it in deployment metadata or OCI labels while keeping the service's image field set to the digest.

### 4.1. Inspecting rendered configuration

~~~bash
docker compose config
~~~

This renders the Compose model after resolving files and variable interpolation. Verify every service's image field has a full digest. Config output can contain sensitive environment variable values; do not store it verbatim in public artifacts if files contain secrets.

You can validate just the image references from the rendered file using an appropriate YAML tool in the pipeline. Keep this check in CI to block deployments using mutable tags against policy.

### 4.2. Pulling and recreating by digest

~~~bash
docker compose pull
docker compose up -d --force-recreate
~~~

Compose pulls the images referenced in the file; up creates or replaces containers per configuration. When the digest in the file changes, containers must be recreated to run the new artifact. On supported Compose versions, appropriate pull flags can be passed to up, but pipelines should separate pull and verification steps to capture evidence.

If the digest is unchanged, recreating a container still creates a new container from the same artifact. This can be useful when applying runtime configuration changes, though it is not an image update.

### 4.3. Multiple Compose files and overrides

When using multiple Compose files, the final image can be overridden by subsequent files. Inspect the merged configuration:

~~~bash
docker compose -f compose.yaml -f compose.production.yaml config
~~~

Do not inspect only the base file. The deployment record should log the list of Compose files and each image digest after merging, along with the commits of the configuration files.

## 5. Pinning images in CI/CD pipelines

A release pipeline can be broken down into steps:

1. Resolve the source commit.
2. Build the image from pinned base images and dependencies.
3. Attach metadata such as source revision, version, and build time.
4. Scan the image and generate an SBOM.
5. Generate provenance/attestation if supported by the workflow.
6. Push the image to the registry.
7. Capture the digest returned by the registry.
8. Verify signature, provenance, and release policy.
9. Update deployment configuration with the digest.
10. Roll out and collect runtime evidence.

Do not rely solely on a tag generated from a branch as evidence. Putting the commit SHA into a tag or OCI label helps lookup, while the digest remains the content identity.

### 5.1. Using a unique tag for the build step

Example:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --label org.opencontainers.image.revision=FULL_GIT_COMMIT \
  --label org.opencontainers.image.version=1.4.2 \
  -t registry.example.com/team/orders-api:build-FULL_GIT_COMMIT \
  --push \
  .
~~~

A unique build tag helps locate the artifact after pushing. Then capture the digest from push output or query the registry and write it into the deployment manifest. Do not use the build tag as a pin value if the registry allows overwrites.

### 5.2. Attaching OCI labels

Common standard labels:

| Label | Purpose |
|---|---|
| org.opencontainers.image.created | Artifact creation timestamp |
| org.opencontainers.image.version | Application or release version |
| org.opencontainers.image.revision | Corresponding source commit |
| org.opencontainers.image.source | Source repository URL |
| org.opencontainers.image.title | Artifact title |
| org.opencontainers.image.description | Image description |
| org.opencontainers.image.vendor | Issuing organization |

Labels help link images to source and releases. They are metadata, not cryptographic proof: anyone with build or image-modification permissions can set arbitrary values. Cross-check them against CI provenance, signatures, and registry digests.

Do not put tokens, passwords, private keys, or sensitive data into labels. Metadata can be read via image inspect, registry APIs, and events.

### 5.3. Capturing the digest from push output

Buildx can export build metadata to a file:

~~~bash
docker buildx build \
  --tag registry.example.com/team/orders-api:build-12345 \
  --push \
  --metadata-file build-metadata.json \
  .
~~~

Metadata output can include the digest and build info depending on the Buildx version. Protect the file per artifact policy, read the exact digest field provided by the tool, and verify it against the registry. Do not guess JSON paths based on another version; pin the Buildx version in the pipeline and check output schemas.

If the pipeline uses another tool, save the raw push digest output along with the registry, repository, and platform.

## 6. Running image version evidence

Runtime evidence must distinguish the requested reference from the actual image. With Docker, two key fields in container inspect are:

- Config.Image: the image reference string used when creating the container, which may be a tag or digest.
- Image: the image ID/config digest from which the container was created.

To determine the registry digest, cross-reference the image ID with local image metadata or the registry. RepoDigests may contain repository@digest associated with the pulled image; if absent, obtain the digest from the registry or build record.

### 6.1. Recording container ID, state, and image reference

~~~bash
docker inspect --format 'container_id={{.Id}} created={{.Created}} status={{.State.Status}} started_at={{.State.StartedAt}} image_ref={{.Config.Image}} image_id={{.Image}}' orders-api
~~~

The output records:

- Container ID: runtime object identifier.
- Created and StartedAt: creation and start timestamps.
- State.Status: status at query time.
- Config.Image: reference requested at container creation.
- Image: actual image ID bound to the container.

Save the output alongside collection time and daemon/host identity. If a container was recreated, the old and new container IDs differ; retain both records for rollout history.

### 6.2. Cross-referencing image ID with registry digest

Get the image ID from the container:

~~~bash
docker inspect --format '{{.Image}}' orders-api
~~~

Use that value to inspect image metadata:

~~~bash
docker image inspect --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}} variant={{.Variant}} repo_digests={{json .RepoDigests}}' sha256:IMAGE_CONFIG_ID
~~~

If RepoDigests has values, record repository@digest verbatim. If the list is empty, do not conclude the image lacks provenance; it may have been built locally or lack attached registry metadata. Cross-reference the image ID with build records and query the registry by digest.

### 6.3. Saving image inspect selectively

You can save image metadata as JSON:

~~~bash
docker image inspect sha256:IMAGE_CONFIG_ID > image-inspect.json
~~~

Image inspect may contain environment variables, commands, labels, or internal information. Review contents and protect the file before uploading to tickets or shared stores. In routine records, prefer exporting only necessary fields rather than the full configuration.

Similarly, do not save full container docker inspect output unconditionally. Config.Env, mount sources, commands, and labels can expose secrets or sensitive paths.

## 7. Collecting evidence via script

A simple script can capture necessary runtime fields. Shell example:

~~~bash
#!/bin/sh
set -eu

CONTAINER_NAME="orders-api"
OUTPUT="runtime-evidence.txt"

docker inspect --format \
  'container_id={{.Id}} created={{.Created}} status={{.State.Status}} started_at={{.State.StartedAt}} requested_image={{.Config.Image}} image_id={{.Image}}' \
  "$CONTAINER_NAME" > "$OUTPUT"

IMAGE_ID="$(docker inspect --format '{{.Image}}' "$CONTAINER_NAME")"

docker image inspect --format \
  'image_id={{.Id}} os={{.Os}} architecture={{.Architecture}} variant={{.Variant}} repo_digests={{json .RepoDigests}}' \
  "$IMAGE_ID" >> "$OUTPUT"

docker context show >> "$OUTPUT"
docker version --format 'client={{.Client.Version}} server={{.Server.Version}}' >> "$OUTPUT"
date -u '+collected_at=%Y-%m-%dT%H:%M:%SZ' >> "$OUTPUT"
~~~

The script assumes the Docker CLI has daemon access and the container exists. In PowerShell, variable and redirection syntax differ; write a version tailored to the runner instead of running the POSIX shell script verbatim.

### 7.1. Recording daemon identity

docker context show only prints the current context name. For long-term evidentiary value, also record endpoint/host identity from inventory or managed deployment configuration. Do not save authentication credentials from contexts or credential helpers into evidence.

You can retrieve partial daemon information:

~~~bash
docker info --format 'name={{.Name}} id={{.ID}} operating_system={{.OperatingSystem}} architecture={{.Architecture}}'
~~~

Output and fields may vary by Engine version. Combine this with host inventory ID, environment, and platform-managed cluster/node identity.

### 7.2. Recording UTC timestamps

Record collection times in UTC for cross-host correlation. Keep Created and StartedAt timestamps from Docker inspect intact; do not replace them with the script execution time. The delta between created, started, and collected timestamps helps determine how long a container has been running.

Synchronize host clocks using NTP or platform time synchronization. If clocks drift, correlating events and deployment records becomes difficult.

### 7.3. Storing results as a deployment evidence bundle

A release dossier might include:

~~~text
release-2026-12-01/
  release.json
  image-digest.txt
  manifest-platforms.txt
  runtime-evidence.txt
  deployment-config.yaml
  sbom.spdx.json
  provenance.json
  signature-verification.txt
~~~

Only store files actually produced in the pipeline. Do not create dummy files to pad a structure. Protect deployment-config.yaml if it has interpolated variables or sensitive parameters; stored copies should be sanitized and accompanied by the original configuration's digest if integrity proof is needed.

## 8. Additional evidence from application and image metadata

An image digest identifies image content, but operators often also need source revision, build pipeline, and application version.

Combine:

- Registry digest of the manifest/index.
- Platform manifest digest when identifying the selected variant.
- Docker image ID/config digest.
- Container ID and runtime state.
- OCI labels for version, revision, source, and created time.
- CI run ID, builder identity, and source commit.
- SBOM bound to the digest.
- Provenance/attestation and signature verification results.
- Deployment ID, environment, node, and rollout timestamp.
- Application version reported by an endpoint or application telemetry, if available.

### 8.1. Application version does not replace image digest

A /version endpoint may return:

~~~json
{
  "application": "orders-api",
  "version": "1.4.2",
  "revision": "a1b2c3d4"
}
~~~

This is useful to confirm the app reports running the expected source revision. However, it can be misconfigured or fail to reflect the entire image filesystem. Store it alongside the image digest and container identity, not as a replacement for the digest.

### 8.2. SBOM bound to the artifact

A Software Bill of Materials lists software components inside the image. The SBOM must be bound to a specific digest so you know which artifact it describes. If rebuilt under the same tag with different content, the old SBOM is no longer valid evidence for the new image.

An SBOM can be generated with a compatible tool like Syft:

~~~bash
syft registry.example.com/team/orders-api@sha256:FULL_DIGEST -o spdx-json > sbom.spdx.json
~~~

Record the tool version and input digest alongside the output. Verify the output contains no unintended sensitive data.

### 8.3. Provenance and signatures

Provenance describes source inputs, builder, and build workflow. Signatures verify that artifacts or attestations come from a trusted identity. Tools like Cosign or an organization's artifact signing system can be used.

Verification workflows must check signer identity, issuer, repository, source revision, and policy—not merely whether any valid signature exists. The digest is the join key linking image, SBOM, provenance, and signature.

Do not treat OCI labels or tags as signatures. Self-declared metadata can be modified by anyone with build/push privileges.

## 9. Rollout and post-deployment version verification

After updating deployment configuration to a new digest:

1. Pull the artifact by digest.
2. Verify signature/provenance per policy.
3. Check the platform the node will run.
4. Create the new container or roll out the workload.
5. Wait for health/readiness criteria.
6. Collect container ID, image reference, and image ID.
7. Cross-check registry digest, platform, source revision, and release record.
8. Inspect all replicas, not just one container.
9. Save evidence before cleaning up old containers if history is needed.

### 9.1. Inspecting every replica

A multi-replica service may temporarily run multiple versions during a rolling update. Collect evidence per container ID or pod UID. Do not inspect one representative container and conclude the entire service has updated.

In Docker Compose:

~~~bash
docker compose ps --all
docker ps --no-trunc --filter label=com.docker.compose.project=orders-production
~~~

Capture every replica's container ID, then inspect its image reference and image ID. Compare all of them against the target digest.

### 9.2. Old containers still exist after a tag changes

If a tag is updated in the registry, existing containers still run the old image ID. Recreation or rollout is required to use the new image. Running docker pull alone does not alter an existing container's filesystem.

Example with Compose:

~~~bash
docker compose pull
docker compose up -d --force-recreate
~~~

Afterward, verify the new container IDs, Created/StartedAt timestamps, and image IDs. If the digest in Compose did not change, recreation may still run the same artifact.

### 9.3. Verifying the application is ready

A matching image digest alone is insufficient to declare a rollout successful. Check health checks, readiness, actual requests, error rates, and dependencies. Record the readiness success timestamp alongside the release record.

A container can be running while the application is not yet able to serve requests. Runtime state and application state are two separate pieces of evidence.

## 10. Rollback by digest

Rollback requires a known, retained artifact. If the previous deployment used a mutable tag, that tag might have been updated to point elsewhere since release.

Record the digest of every approved release:

~~~text
orders-api
  release 1.4.1 -> sha256:PREVIOUS_DIGEST
  release 1.4.2 -> sha256:CURRENT_DIGEST
~~~

When rolling back, update deployment configuration to the previous digest, verify signatures/provenance if policy requires, and re-rollout. Do not assume reverting a tag to the old version name restores the exact same artifact.

### 10.1. Retaining artifacts long enough

Registry retention policies must keep digests needed for rollbacks, investigations, and compliance requirements. Do not delete manifests/blobs of old releases while active deployments or rollback plans still depend on them.

A tag can be deleted while its digest remains if the manifest is still referenced or the registry has not run garbage collection. Conversely, after garbage collection, a digest may no longer be pullable. Retention workflows must be driven by artifacts and deployment records, not just tag lists.

### 10.2. Do not roll back by modifying a running container

Do not edit the filesystem inside a container directly to simulate a previous version. That creates unverified state that no longer matches any image digest and cannot be reproduced. A proper rollback redeploys the previously approved immutable artifact.

## 11. Docker Compose deployment record

A minimal release record may store:

~~~yaml
application: orders-api
environment: production
release: 1.4.2
source_revision: a1b2c3d4
image:
  reference: registry.example.com/team/orders-api
  digest: sha256:FULL_DIGEST
  platform: linux/amd64
deployment:
  id: deploy-2026-1201-0042
  started_at: "2026-12-01T08:30:00Z"
  completed_at: "2026-12-01T08:32:14Z"
  config_revision: f6e5d4c3
runtime:
  container_id: FULL_CONTAINER_ID
  image_id: sha256:IMAGE_CONFIG_DIGEST
  status: running
  verified_at: "2026-12-01T08:33:00Z"
~~~

This is an illustrative structure, not a mandatory schema. Use full digests, real IDs, and actual timestamps. Do not populate fake values or sample strings in production release dossiers.

### 11.1. Separating release metadata from runtime secrets

Do not store passwords, tokens, private keys, or full environment dumps in release records. To prove runtime configuration, store the digest of the sanitized config file, secret reference revision, or version ID from the secret manager; never store secret values.

### 11.2. Integrity of the evidence record

You can store release records in a versioned artifact store, sign records, or write to an immutable audit system. Ensure:

- Controlled read and write access.
- Records are linked to release ID and image digest.
- Timestamps and pipeline/operator identities are recorded.
- Records cannot be silently modified without leaving an audit trail.
- Retention aligns with investigation and rollback timeframes.

## 12. Kubernetes scenario

When deploying containers via Kubernetes, declare images by digest in the Pod template:

~~~yaml
containers:
  - name: api
    image: registry.example.com/team/orders-api@sha256:FULL_DIGEST
~~~

Once the pod is running, Kubernetes Pod status can provide containerStatuses[].imageID. This value is reported by the container runtime, and its format may vary across containerd, CRI-O, or other runtimes.

Retrieve the info:

~~~bash
kubectl get pod orders-api-xxxxx -o jsonpath='{range .status.containerStatuses[*]}{.name}{" "}{.image}{" "}{.imageID}{"\n"}{end}'
~~~

Record pod UID, node name, container ID, declared image, runtime imageID, and start timestamp. A Deployment has multiple Pods; inspect all Pods belonging to the rollout.

Do not compare imageID against a Docker image ID assuming identical formats. Cross-check according to the runtime, registry digest, and corresponding platform manifest.

## 13. Evidence to record at each stage

| Stage | Evidence |
|---|---|
| Source | Git repository, commit SHA, working tree status, and Dockerfile revision |
| Build | Pipeline ID, builder/version, non-sensitive build parameters, base image digest |
| Artifact | Repository, tag, manifest/index digest, platform manifest digest if applicable |
| Trust | Signature verification, signer identity, provenance, SBOM |
| Deployment | Deployment ID, config revision, environment, host/node, timestamp |
| Runtime | Container ID, image reference, image ID, OS/architecture, Created/StartedAt, status |
| Application | Version/revision endpoint, health/readiness, and relevant telemetry |
| Rollback | Previous digest, rollback timestamp, and outcome |

Capture evidence at each stage rather than waiting until an incident occurs. Once old containers are deleted, some runtime metadata may no longer be queryable.

## 14. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using latest in production | Same config can receive different artifacts | Pin digest and save release record |
| Assuming semver tags are immutable | Tags can be overwritten | Enable immutable tag policy and use digests |
| Confusing registry digest with image ID | Incorrect artifact cross-referencing | Record each ID type under clear distinct field names |
| Recording only Config.Image | Unknown actual content if reference is a mutable tag | Also record container Image ID and RepoDigests/registry evidence |
| Inspecting only one replica | May miss containers still running an old version | Check every container/pod |
| Pulling image without recreating | Existing containers still use old image ID | Rollout/recreate then verify runtime |
| Using old tag for rollback | Tag content may have changed | Roll back by saved digest |
| Not recording platform | Hard to explain selected manifest on multi-arch hosts | Record OS/architecture/variant and matching manifest |
| Saving full inspect output | Can leak sensitive environment or mount paths | Export only necessary fields and sanitize |
| Not retaining old artifacts | Cannot pull back for rollback/investigation | Design retention around digests and releases |
| Using OCI labels as sole proof | Self-declared metadata may be untrustworthy | Cross-check provenance, signatures, and CI records |

## 15. Standard workflow for a release

1. Lock source commit and build configuration.
2. Pin base images and dependencies via digests or appropriate lockfiles.
3. Build image with a unique tag for traceability.
4. Generate SBOM and provenance, and sign the artifact per policy.
5. Push image and capture the manifest/index digest from the registry.
6. Inspect platform manifests and save relevant digests.
7. Verify signature, provenance, and scan results.
8. Update Compose/Kubernetes manifests with the digest.
9. Record deployment config revision and release ID.
10. Pull and roll out the pinned image.
11. Inspect all replicas/pods, container IDs, and actual image IDs.
12. Verify application version, health/readiness, and telemetry.
13. Save runtime evidence along with daemon/node identity and UTC timestamps.
14. Retain the previous artifact per retention policy for rollback.
15. Close the release record after confirming rollout and complete evidence.

## 16. Pre-release checklist

- Production image references use full digests.
- Human-readable tags are governed by immutable policies if required by the organization.
- Registry digests are obtained from push output or the registry, never guessed.
- Manifest/index digests are distinguished from Docker image IDs.
- Platforms and corresponding manifests are recorded for multi-architecture hosts.
- OCI labels link source revisions and releases without containing secrets.
- SBOM, provenance, and signatures are bound to the exact digest.
- Merged/overridden deployment config still uses the approved digest.
- All replicas/pods are verified after rollout.
- Runtime evidence includes container ID, requested image reference, image ID, and timestamp.
- RepoDigests or registry evidence has been cross-checked.
- Daemon/host/node identity is recorded.
- Environment or inspect outputs containing secrets are not stored in public dossiers.
- Health/readiness and application version evidence are present.
- Previous release's digest remains pullable per retention policy.
- Rollback uses a known digest, not mutable tags.

## 17. Concluding principles

Tags help humans recognize versions, while digests fix the deployed artifact's content. Docker's image ID is a local config identifier distinct from the registry manifest/index digest; container ID identifies a specific runtime instance. For multi-platform images, record both platform and selected manifest to accurately account for the artifact on each host.

A verifiable deployment record must link source commit, build pipeline, registry digest, platform, container ID, image ID, and runtime timestamps. Collect evidence immediately after rollout, inspect every replica, combine image metadata with health and application version, and protect dossiers from leaking secrets. When rolling back, redeploy the saved prior digest rather than relying on tags that may have changed.
