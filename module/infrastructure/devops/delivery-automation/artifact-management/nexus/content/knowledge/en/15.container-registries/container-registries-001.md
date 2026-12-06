# Determining Docker and OCI Support Scope by Nexus Repository Version

## 1. Lesson Objectives

**Sonatype Nexus Repository** can store and distribute container images in build and release pipelines. When inspecting an instance, asking "Does Nexus support Docker/OCI?" is not precise enough. Three layers must be separated: **Docker Registry API**, **OCI image compatibility within a Docker repository**, and **native OCI repository format**.

This lesson belongs to the **Container** chapter; the objective is to determine support scope by version, choose the right repository type, and verify with appropriate clients. The content connects to Nexus operational tasks: managing Hosted/Proxy/Group repositories, access control, registry routing, storage, CI/CD, upgrades, and troubleshooting.

After this lesson, you will be able to:

1. Identify the Nexus version/build, edition, and whether the deployment is self-hosted or Cloud.
2. Distinguish between Docker Registry API, OCI image support, and the native OCI format; understand the 3.71, 3.83, 3.94, and 3.99 milestones.
3. Choose Docker or OCI Hosted/Proxy/Group based on workflow and client capabilities.
4. Identify path-based, connector port, or subdomain routing, TLS, and Bearer token authentication.
5. Inspect manifests, multi-architecture images, layers, and OCI artifacts/referrers.
6. Plan upgrades/migrations/regression tests without corrupting manifests, blobs, or access permissions.

> **Documentation baseline:** November 30, 2026. The version thresholds below are based on current Sonatype documentation at this time. Cross-check the release notes of the exact build and edition before deploying to production.

## 2. Version Map: Docker and OCI Are Not a Single Milestone

| Nexus Repository | Published Capability | Correct Interpretation |
|---|---|---|
| Nexus Repository 3 prior to 3.71 | Docker repositories and Docker Registry API V1/V2 per the capabilities of the corresponding release | Can manage Docker images; do not infer full OCI image support |
| **3.71.0 and later** | **Docker repositories support OCI Image Specification 1.0.0 and 1.0.1** | OCI images can work through a Docker repository within compatibility limits; this is not yet a native OCI repository |
| **3.83.0 and later** | **Path-based routing for Docker repositories** | Adds routing by repository name in the path; this is not the milestone when Docker support began |
| **3.94.0 and later** | **Native OCI repository format** with Hosted, Proxy, Group | Can manage OCI images and artifacts via a dedicated OCI format, following the OCI Distribution Specification |
| **3.94.0 and later** | OCI 1.1 Referrers API and supply-chain metadata per OCI documentation | Supports signatures, SBOMs, attestations, and artifacts linked to an image; must be tested on the exact edition/build |
| **From 3.99** | OCI documentation states an OCI Group can be configured as a **writable repository** | Future milestone relative to the latest 3.98.x line as of November 30, 2026; do not assume 3.94–3.98 has this capability |

### 2.1. Three Conclusions to Record Separately

**A — Docker Registry API.** Nexus supports Docker clients via Registry API V1/V2. V2 is the modern protocol used by Docker Hub and most registries. V1 can be enabled as a fallback for certain legacy client/search workflows. This is a capability of the Docker repository configuration.

**B — OCI images via Docker repository.** Sonatype's Docker Registry documentation states that Docker repositories support **OCI Specification 1.0.0 and 1.0.1 starting in Nexus 3.71**. This is image manifest/media type compatibility within the Docker format. It **does not automatically provide** native OCI artifact/referrer workflows.

**C — Native OCI repository.** Sonatype announced **new OCI repositories in 3.94.0**. The native format implements the OCI Distribution Specification; it allows using Hosted/Proxy/Group with OCI-compatible tools and non-image artifacts. If there is a requirement to store SBOMs, signatures, or attestations as OCI artifacts, this capability must be evaluated rather than relying solely on the Docker format.

Reference sources: [Docker Registry](https://help.sonatype.com/en/docker-registry.html), [OCI Repositories](https://help.sonatype.com/en/oci-repositories.html), [Nexus 3.94.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-94-0-release-notes.html).

## 3. Distinguishing Docker Image, OCI Image, and OCI Artifact

| Object | Standard/Protocol | Example | How Nexus Can Manage It |
|---|---|---|---|
| Docker image | Docker Registry HTTP API V2; Docker image manifest | Image team/api:1.2.3, config, and layers | Docker Hosted/Proxy/Group |
| OCI image | OCI Image Specification; OCI Distribution | Manifest, config, layers | Docker repository with OCI image compatibility from 3.71; native OCI from 3.94 |
| OCI image index | OCI Image Index / Docker manifest list | One tag serving linux/amd64 and linux/arm64 | Inspect the index and each platform |
| OCI artifact | OCI Distribution and artifact metadata | Helm chart, SBOM, signature, attestation | Native OCI repository from 3.94 |
| OCI referrer | OCI 1.1 Referrers API | SBOM/signature linked to a subject image digest | Native OCI feature; verify endpoint/referrer discovery |

An **OCI image is still a container image**, whereas an **OCI artifact is not necessarily an image runnable with docker run**. For example, a Helm chart can be stored as OCI; SBOMs and attestations can be published as artifacts linked to an image digest; ORAS can push/pull generic artifacts according to OCI Distribution.

**Docker format compatibility with OCI images** does not mean it supports every type of OCI artifact, media type, referrer, and supply-chain relationship. When requirements go beyond basic image manifests/layers, verify the native OCI format.

### 3.1. From Image Tag to Digest

A tag such as `team/api:1.2.3` is a human-readable reference and can change if deployment policy allows it. A digest such as `sha256:...` identifies manifest content by bytes. To verify a release, record:

- Registry host and image path.
- Published tag.
- Manifest digest and, if applicable, image index digest.
- Tested platforms.
- CI build ID, commit, provenance, and publish timestamp.

Do not rely solely on the `latest` tag to prove a deployment is reproducible. For production releases, prefer a verified digest or an immutable tag enforced by policy.

## 4. Docker and OCI Scope Matrix by Feature

| Feature | Docker repository prior to 3.71 | Docker repository from 3.71 | Native OCI from 3.94 |
|---|:---:|:---:|:---:|
| Docker Registry API V1/V2 | Yes, per configuration | Yes, per configuration | Uses OCI Distribution API; compatible clients can interact |
| Docker Hosted/Proxy/Group | Yes | Yes | OCI has dedicated Hosted/Proxy/Group |
| OCI image 1.0.0/1.0.1 via Docker format | Do not infer | **Yes** | Covered by OCI image handling |
| Multi-architecture images | Verify per release/client | Supports manifest lists per Docker docs | Supports OCI image indexes |
| Non-image OCI artifacts | Do not assume | Not guaranteed by image compatibility alone | **Purpose of native OCI** |
| OCI 1.1 Referrers API | No | Do not infer from Docker image support | Yes, per native OCI documentation |
| SBOM/signature/attestation as OCI artifacts | Should not assume | Should not assume | Can be stored and distributed via native OCI |
| Podman/Helm/ORAS/Cosign/Syft/Crane/Skopeo | Verify API/format per tool | Do not infer full workflow support | Listed as OCI-compatible tools |
| Dedicated OCI repository recipe | No | No | **Yes, from 3.94.0** |
| Writable OCI Group | Not applicable | Not applicable | Docs state starting in **3.99**; does not apply to 3.94–3.98 |

This is a **product capability** matrix, not a substitute for inspecting the instance. A feature in release notes may still depend on edition, license, Cloud/self-hosted, permissions, routing, and client. In particular, do not use the writable OCI Group capability documented for 3.99 when designing production on 3.98.x.

## 5. Identifying Version, Edition, and Deployment Type Before Concluding

| Data | Where to Check | Why It Matters |
|---|---|---|
| Nexus version/build | About/System Information or instance status page | Cross-check 3.71, 3.83, 3.94, 3.99 milestones |
| Edition/license | Administration/License or product page | OCI availability depends on edition/deployment |
| Self-hosted or Cloud | Contract and instance configuration | Cloud and self-hosted differ in routing/auth |
| Docker repositories | Repository list/API | Identify Docker format and existing types |
| OCI repositories | Create Repository/API when version supports it | Distinguish native OCI from Docker format |
| Routing mode | Path, connector port, subdomain, reverse proxy | Determines the client URL |
| Security realms/auth | Security → Realms and repository config | Docker/OCI require appropriate Bearer challenge/token |
| Client/tool versions | docker, podman, helm, oras --version | Client may not support required media types/APIs |

### 5.1. Checking Version from the UI

Log in with an authorized administrator account, open About/System Information or the corresponding version section. Menu names may differ between Classic UI and Nexus One UI. Record the **full build**, not just "Nexus 3".

Nexus One UI is the default experience in the 3.98.x line, but switching UIs does not automatically change repository formats or data. When older menu instructions do not match the new UI, consult the release-specific documentation and the API/Swagger on the server.

### 5.2. Listing Existing Repositories via REST API

Nexus Repository 3 typically provides a repository listing endpoint:

```bash
export NEXUS_URL='https://nexus.example.internal'
export NEXUS_USER='repository-auditor'

curl --fail --silent --show-error \
  --user "$NEXUS_USER" \
  "$NEXUS_URL/service/rest/v1/repositories" |
  jq -r '.[] | [.name, .format, .type, (.online | tostring), .url] | @tsv'
```

Illustrative output:

```text
docker-hosted      docker   hosted   true   https://nexus.example.internal/repository/docker-hosted/
docker-hub-proxy   docker   proxy    true   https://nexus.example.internal/repository/docker-hub-proxy/
docker-all         docker   group    true   https://nexus.example.internal/repository/docker-all/
oci-images         oci      hosted   true   https://nexus.example.internal/repository/oci-images/
oci-upstream       oci      proxy    true   https://nexus.example.internal/repository/oci-upstream/
oci-all            oci      group    true   https://nexus.example.internal/repository/oci-all/
```

The example above is not output from a live instance. If the API returns `format=docker` and `format=oci`, these are two separate repository types. The endpoint only shows **existing repositories**; it does not prove all types can be created or that client push/pull succeeds.

### 5.3. Checking Type Creation Capability

Open **Settings → Repositories → Create Repository**, select a format, and inspect the available types. On versions prior to 3.94, no native `oci` recipe is available matching the feature milestone. On 3.94+, if the format does not appear, check the build/edition/license, Cloud/self-hosted, admin privileges, and version-specific UI/API.

Do not create repositories by mocking API payloads from newer versions on an older server. Use the Swagger documentation of the instance itself and the published capabilities for the current build.

## 6. Docker Repositories: Hosted, Proxy, and Group

The Docker format existed prior to the native OCI milestone. The three types serve different data flows:

| Type | Purpose | Example | Client Action |
|---|---|---|---|
| **Hosted** | Stores images published by the organization/CI | docker-releases | docker push and docker pull |
| **Proxy** | Caches images from upstream registries | docker-hub-proxy | docker pull; Nexus reaches out to remote when needed |
| **Group** | Combines Hosted + Proxy into a single consume endpoint | docker-public | Typically used for docker pull |

Hosted is usually the internal publish target; Proxy caches Docker Hub, ECR, or other registries; Group provides a unified pull URL for developers and clusters. Do not assume a Group can accept pushes just because it contains a Hosted repository. The common pattern is **push to Hosted, pull via Group**.

### 6.1. Docker Hosted

Hosted stores images built by development teams or pipelines:

1. Create a Docker Hosted repository.
2. Select a blob store with sufficient capacity; define deployment policy and tag redeploy behavior.
3. Choose the appropriate routing mode and connector.
4. Grant push role to CI and pull role to consumers.
5. Test pushing a canary image, record the digest, then pull it back with a read-only identity.

Sonatype describes Docker Hosted as a private registry. Docker clients can push/pull directly or through a Docker Group. Some configurations provide **Disable redeploy** and **Allow redeploy only on latest tag** options. Verify their exact behavior on the running build; do not let production tags be overwritten outside the release process.

### 6.2. Docker Proxy

For Docker Hub, the common remote storage URL is:

```text
https://registry-1.docker.io
```

Select the appropriate Docker index (Use Docker Hub or custom index), configure remote credentials if the upstream is private, and set up outbound network/TLS. Proxying to Amazon ECR or private registries has specific credential requirements; 3.94.x documentation announces support for proxying private Amazon ECR using Docker repositories. Verify the exact feature/version instead of copying Docker Hub settings.

A proxy does not turn upstream images into organization-owned artifacts. When using third-party images in production, record the source, digest, license/security results, and update policy.

### 6.3. Docker Group

A Group aggregates multiple members of the same Docker format:

```text
docker-public
  ├── docker-hosted
  └── docker-hub-proxy
```

Member order can affect colliding image names and which source a client receives. If both Hosted and Proxy contain team/api:1.2.3, define clear precedence and digests. Avoid letting public upstreams serve the same namespace as internal images.

## 7. Docker Registry API and Routing

Docker clients use the Registry API via the `/v2/` endpoint. Docker has its own registry host, namespace, and image path rules; Docker URLs cannot be treated like Maven artifact URLs.

| Method | How It Works | Milestone/Condition |
|---|---|---|
| **Path-based routing** | Repository name sits in the image path | **New in 3.83.0** |
| **Port connector** | Each Docker repository/group has its own host port | Requires connector, firewall, and TLS |
| **Subdomain routing** | Subdomain identifies the repository | DNS/TLS/reverse proxy must route properly |
| **Reverse proxy redirects** | Reverse proxy maps hostname/path to connector | Must verify headers, redirects, and TLS |

Sonatype documentation states that **Nexus Repository Cloud only supports path-based routing**; self-hosted supports path-based, subdomain, and port routing depending on configuration. Do not copy port-based self-hosted routing to Cloud.

### 7.1. Path-Based Routing

Example URL:

```text
registry.example.internal/repository/docker-public/team/api:1.2.3
```

Illustrative commands for an instance with path-based routing enabled:

```bash
docker login registry.example.internal
docker pull registry.example.internal/repository/docker-public/library/alpine:3.20
docker tag local-api:1.2.3 registry.example.internal/repository/docker-hosted/team/api:1.2.3
docker push registry.example.internal/repository/docker-hosted/team/api:1.2.3
```

Hosted push and Group pull are shown separately. This URL does not apply to every instance.

### 7.2. Port Connector or Subdomain

Example:

```text
docker-public.example.internal:18443/team/api:1.2.3
docker-hosted.example.internal/team/api:1.2.3
```

When using a connector, the Docker client sees the host and port as the registry. Do not add `/repository/docker-hosted/` if the routing mode does not require this path. The reverse proxy, certificate SAN, DNS, port exposure, and `WWW-Authenticate` header must be consistent. The Docker daemon may cache credentials per registry host/port; running `docker login` against the wrong hostname is a common cause of authentication errors.

### 7.3. Path Routing Is Not a Format Change

The 3.83 milestone adds accessing Docker repositories via path. It **does not create a native OCI format**, does not replace the Docker Registry API, and does not change the meaning of Hosted/Proxy/Group. When migrating from port/subdomain to path-based, create new repositories/Groups or plan a cutover per Sonatype guidance; do not mix routing styles in the same client configuration if the product does not support it.

## 8. Docker Authentication, TLS, and Push/Pull Permissions

Docker clients typically perform Bearer-token authentication:

1. The client calls a registry endpoint.
2. The registry may return `401 Unauthorized` with a `WWW-Authenticate` challenge.
3. The client contacts the token service per the challenge and requests a token with the appropriate scope.
4. The client retries the request to the registry with the Bearer token.

Therefore, **an initial 401 at `/v2/` can be a valid challenge**, not a final login failure. Test with an actual Docker client; do not just run `curl /v2/` and draw conclusions.

For Docker repositories, the **Docker Bearer Token Realm** needs to be enabled when using Docker client authentication. Access permissions:

| Role | Action | Expected Permissions |
|---|---|---|
| Developer/cluster | Pull images from Group | read/browse per repository and policy |
| CI build | Push images to Hosted | appropriate add/edit on Hosted |
| Release bot | Publish release tags | Scoped write and immutability policy |
| Auditor | View image metadata | Read-only |
| Nexus admin | Administer repositories/realms | Authorized operators only |

Do not grant `nx-admin` to every runner. Docker login credentials must come from a secret manager, never committed to Dockerfiles, compose files, shell history, or build logs.

### 8.1. TLS

- Use HTTPS with certificates trusted by the Docker daemon/Podman.
- SAN must match the actual registry hostname and port/path route.
- If using a private CA, distribute the CA through OS/container runtime management; do not disable TLS validation in production.
- Do not rely on `--insecure-registry` to bypass certificate configuration; Sonatype warns this flag can cause implementation issues and is not supported as a TLS workaround.
- If a reverse proxy terminates TLS, ensure the upstream scheme, host, forwarded headers, and challenge URL match the public endpoint.

### 8.2. Testing Docker Read/Write

Example with a configured canary registry:

```bash
docker login registry.example.internal
docker pull registry.example.internal/repository/docker-public/library/alpine:3.20
docker tag local-test:1.0 registry.example.internal/repository/docker-hosted/team/cache-test:1.0
docker push registry.example.internal/repository/docker-hosted/team/cache-test:1.0
docker pull registry.example.internal/repository/docker-public/team/cache-test:1.0
```

Run push commands only against a permitted test Hosted repository. After pushing, record the digest and verify via Group. Test with a read-only user: pull must succeed, and push must be denied.

## 9. Native OCI Repositories Starting in Nexus 3.94.0

Starting in **3.94.0**, Nexus added a **dedicated OCI repository format**. Sonatype documentation describes implementing the OCI Distribution Specification and supporting Hosted/Proxy/Group along with OCI-compatible tools such as Docker, Podman, Helm, ORAS, Cosign, Syft, Crane, and Skopeo.

Native OCI is useful when requirements go beyond storing images:

- Proxy images/artifacts from external OCI registries.
- Host images/artifacts published by developers and CI.
- Group and expose multiple Hosted/Proxy repositories through one endpoint.
- Store Helm charts, SBOMs, signatures, attestations, and other OCI artifacts.
- Support multi-architecture image indexes.
- Referrers API enables discovering artifacts attached to a subject image.
- Tag immutability protects Hosted tags from being overwritten with different content by policy.

### 9.1. Three Native OCI Types

| Type | Role | Example |
|---|---|---|
| **OCI Hosted** | Stores OCI content published by the organization | oci-releases |
| **OCI Proxy** | Caches from remote OCI registries | oci-upstream |
| **OCI Group** | Aggregates Hosted and Proxy into one endpoint | oci-public |

Nexus OCI Hosted can enforce immutability on tags. OCI Group brings multiple repositories to one URL; however, **writable OCI Group capability is only documented starting in 3.99**. For 3.94–3.98, the standard pattern remains publishing to Hosted and consuming via Group. Do not configure CI to push through a Group on older releases if the documentation does not confirm it.

### 9.2. Edition and Deployment

OCI documentation notes native OCI is available in **Community and Pro self-hosted**, as well as Nexus Repository Cloud:

| Deployment | Routing | Authentication |
|---|---|---|
| Self-hosted | Path-based, subdomain, and port routing per configuration | User token, username/password; anonymous can be enabled per policy |
| Nexus Repository Cloud | **Path-based routing** | **All client access requires authentication** |

Verify the contract/edition and Create Repository on the actual instance; do not infer from another environment's license.

### 9.3. OCI Distribution and Referrers API

OCI clients communicate via the Distribution API, typically starting from `/v2/`. The OCI 1.1 Referrers API allows discovering artifacts linked to a subject digest:

```text
Image subject:
  registry.example/team/api@sha256:<manifest-digest>

Referrer artifacts:
  SBOM
  Signature
  Attestation
```

Referrers do not replace image layers. They add artifacts attached to the image digest. Testing must verify:

1. The image manifest and digest are readable.
2. The referrer artifact is published with the exact subject digest.
3. The client calls the referrers discovery endpoint and finds the artifact.
4. Signatures/attestations actually verify under the trust policy; seeing an artifact in Nexus does not prove the signature is valid.

If you only use Docker CLI and run `docker pull`, you have only tested part of the image flow, not proven the SBOM/signature/referrer workflow.

## 10. Connecting OCI-Compatible Clients

OCI clients use the registry endpoint and Bearer-token handshake. Clients typically handle the challenge automatically after login; credentials are stored in the Docker config or the tool's auth file. On isolated runners, use least-privilege accounts/tokens and do not print auth config files to logs.

### 10.1. Podman

Podman can log in and pull images from an OCI registry:

```bash
podman login registry.example.internal
podman pull registry.example.internal/oci-public/team/api:1.2.3
podman image inspect registry.example.internal/oci-public/team/api:1.2.3
```

The path is a path-based example; use the configured routing mode. For Cloud, the endpoint must be path-based and the client must authenticate. Save the digest from inspect to compare with the build manifest.

### 10.2. ORAS

ORAS is suited for OCI artifacts that are not necessarily container images. Example:

```bash
oras login registry.example.internal
oras push registry.example.internal/oci-hosted/team/release-bundle:1.0.0 \
  ./sbom.spdx.json:application/spdx+json \
  ./release-notes.txt:text/plain
oras pull registry.example.internal/oci-hosted/team/release-bundle:1.0.0
```

This is a conceptual example; media types, artifact names, permissions, and CLI versions must match the workflow. With Nexus native OCI, verify Create Hosted OCI, upload/pull via API, and then inspect assets/referrers in the appropriate UI/API. Do not expect ORAS commands to work properly with legacy Docker repositories just because the server accepts OCI image manifests.

### 10.3. Helm OCI Charts

Helm can store charts in an OCI registry:

```bash
helm registry login registry.example.internal
helm push ./payments-1.2.3.tgz oci://registry.example.internal/oci-hosted/helm
helm pull oci://registry.example.internal/oci-public/helm/payments --version 1.2.3
```

Repo/path names are illustrative. The chart must be packaged and the target namespace/path must follow Helm OCI rules. A Helm OCI chart is an OCI artifact; do not treat it as a runnable Docker image.

### 10.4. Cosign and Syft

In a supply-chain pipeline, tools like Cosign can sign images by digest; Syft can generate SBOMs. Native OCI repositories support storing/discovering supply-chain artifacts per OCI 1.1 capabilities:

```bash
# Example generating an SBOM from an image digest in CI.
syft registry.example.internal/oci-public/team/api@sha256:<digest> \
  -o spdx-json=sbom.spdx.json

# Example verifying a signature against a distributed public key/trust policy.
cosign verify --key cosign.pub \
  registry.example.internal/oci-public/team/api@sha256:<digest>
```

Commands depend on Cosign/Syft versions and the organization's keyless/key-based setup. If Cosign signs/publishes referrers, ensure the registry endpoint and referrers API are compatible. An SBOM file can be uploaded as an artifact, but to be automatically discovered as a **referrer attached to the subject image**, the proper OCI referrer workflow must be used. Simply being able to pull the image with Docker does not prove this.

### 10.5. Skopeo and Crane

Skopeo/Crane can copy or inspect images between registries. They are useful tools for migration/canary checks:

```bash
skopeo inspect docker://registry.example.internal/oci-public/team/api:1.2.3

crane digest registry.example.internal/oci-public/team/api:1.2.3
```

Check tool versions, media types, and auth config. When moving images from an old registry to a new one, compare manifest digests per manifest/platform; converting media types or copying a multi-arch index can validly change the digest, which must be documented.

## 11. Inspecting Multi-Architecture Images

An image tag can point to a single manifest for one platform or a **manifest list/image index** containing multiple platforms. For heterogeneous Kubernetes clusters, a shared tag needs to contain the right manifest for each node.

| Component | Verification Question |
|---|---|
| OCI index/Docker manifest list | Does the tag return an index or only a single manifest? |
| Platform descriptor | Are linux/amd64, linux/arm64, or other required platforms present? |
| Child manifest | Does each platform have a valid manifest? |
| Layer blobs | Can each child manifest's referenced layers be downloaded? |
| Digest | Do the index digest and child manifest digests match the release record? |
| Client/runtime | Do Docker, Podman, and containerd/CRI-O select the right platform? |

Example inspecting a manifest with Docker CLI:

```bash
docker manifest inspect registry.example.internal/repository/docker-public/team/api:1.2.3
```

Illustrative output may contain platforms:

```json
{
  "manifests": [
    {
      "platform": {"architecture": "amd64", "os": "linux"},
      "digest": "sha256:<amd64-manifest-digest>"
    },
    {
      "platform": {"architecture": "arm64", "os": "linux"},
      "digest": "sha256:<arm64-manifest-digest>"
    }
  ]
}
```

For an OCI index, use OCI-capable tools to inspect accordingly. A successful pull on an amd64 machine does not prove arm64 manifests and layers are cached/served. Test at least each critical platform using an appropriate runner or builder.

## 12. Docker and OCI Repository Routing: Differences to Verify

| Topic | Docker Repository | Native OCI Repository |
|---|---|---|
| API | Docker Registry API V1/V2 | OCI Distribution Specification |
| Image compatibility | OCI image 1.0.0/1.0.1 from 3.71 per Docker repository docs | OCI images in native OCI workflow |
| Routing | Path-based from 3.83, port connector, subdomain on self-hosted | Path-based, port, and subdomain on self-hosted; Cloud path-based |
| Clients | Docker CLI/daemon, some OCI-compatible clients depending on use case | Docker, Podman, Helm, ORAS, Cosign, Syft, Crane, Skopeo |
| Non-image artifacts | Do not assume | Helm, SBOMs, signatures, attestations, and other artifacts |
| Group writable | Do not assume; depends on format/feature | Docs state from 3.99; verify version |
| Auth | Docker Bearer Token Realm and registry auth flow | OCI bearer-token handshake, user token/username/password |

**Do not mix the two routings arbitrarily.** A host/path might be mapped by a reverse proxy to a Docker Group without mapping to an OCI Group. Clearly document the hostname, port, repository type, and format in operational documentation.

### 12.1. Example of Separating Endpoints in Architecture

```text
Docker:
  push: registry.example.internal/repository/docker-hosted/team/api:1.2.3
  pull: registry.example.internal/repository/docker-public/team/api:1.2.3

OCI:
  push: registry.example.internal/oci-hosted/team/sbom:1.2.3
  pull: registry.example.internal/oci-public/team/sbom:1.2.3
```

The URLs are illustrative conventions. Actual URLs depend on path-based/port/subdomain routing, reverse proxy, and Nexus edition. Do not copy illustrative paths without creating the repository/connector and verifying the endpoint.

## 13. Migration and Upgrade: Avoid Treating Native OCI as Relabeling Docker

Upgrading from an older version to 3.94+ does not automatically convert a Docker repository into a native OCI repository. **Docker and OCI are different formats**; migration requires defining goals, data, routing, and consumers.

### 13.1. Pre-Migration Assessment

1. Record the Nexus version/build, edition, database, deployment type, and topology.
2. List Docker Hosted/Proxy/Group repositories, connectors, remote URLs, member order, blob stores, permissions, deployment policies, and tag usage.
3. Identify which images only need the Docker Registry workflow and which need OCI referrers/SBOMs/signatures or Helm OCI.
4. Collect image digests, tags, manifests/indexes, platforms, and data to retain.
5. Inventory consumers: Docker Engine, Kubernetes/containerd, Podman, Helm, ORAS, Cosign, scanners, and other mirrors.
6. Read the release notes for both the current and target versions, including Known Issues/Upgrade Guidance.
7. Confirm the edition/license and native OCI capability on the target.

### 13.2. Creating Parallel OCI Repositories on Staging

Do not overwrite Docker Hosted/Proxy to "convert to OCI". On staging:

- Create OCI Hosted, OCI Proxy, and OCI Group as needed.
- Configure routes/TLS/auth/roles.
- Copy a set of canary images and artifacts; preserve digest/manifest metadata.
- Test Docker/Podman image pull, Helm chart pull, ORAS artifact pull, and Cosign/Syft referrer flows.
- Verify multi-arch, signature verification, and Group member order.
- Compare bytes, digests, metadata, and permissions between the old and new systems.

Migration can use Skopeo, Crane, ORAS, or supported tools for copying. Confirm that the commands preserve manifest lists/indexes, annotations, media types, referrers, and artifact associations as required. Some tools have schema/media type conversion modes; record if digests change.

### 13.3. Cutover and Rollback

1. Choose a release window, define the source of truth, and freeze pushes during cutover if needed.
2. Run a final sync and verify manifests/digests, tags, permissions, and policies.
3. Update Kubernetes image references, Helm registry URLs, CI push targets, and client configurations.
4. Roll out canary workloads first, monitoring pull latency, 401/403/404 errors, image digests, and node platforms.
5. Once thresholds are met, migrate consumers in waves; keep the legacy Docker paths for an agreed retention period.
6. If rolling back, point clients back to the old endpoint; do not delete OCI repositories/blobs during investigation.

Upgrading Nexus may require a database migration; do not downgrade by copying back data directories or databases. Perform rollbacks according to Sonatype documentation for the exact release and consistent backups.

## 14. Version-Based Testing: Decision Workflow

| Step | Question | Evidence |
|---|---|---|
| 1. Version | Is the build 3.71, 3.83, or 3.94 and later? | About/System Information and release notes |
| 2. Edition | Is the feature supported in this license/deployment? | License/Feature Matrix and Create Repository UI |
| 3. Format | Is Docker or OCI being used? | Repository API/UI and format field |
| 4. Type | Do Hosted, Proxy, and Group appear? | Create Repository and repository list |
| 5. Routing | Does the client URL use path, port, or subdomain? | Repository configuration, DNS, ingress/reverse proxy |
| 6. Auth | Is the Bearer challenge/token valid? | docker login/OCI client, realm, role |
| 7. Protocol | Are API/media type/client workflows compatible? | Registry/OCI requests, client output, server logs |
| 8. Data | Are digests, indexes, layers, and referrers consistent? | Manifest inspect, digest, SBOM/signature verification |
| 9. Policy | Are tag immutability, cleanup, retention, and permissions correct? | Repository policies and negative tests |
| 10. Release gate | Have consumer smoke tests passed for all platforms/tools? | CI reports, deployment evidence, approval |

### 14.1. Minimum Smoke Test Suite for Docker

- Log in with an authorized user.
- Pull a cached image and a cold image from Proxy.
- Push a canary image to Hosted.
- Pull the canary through Group.
- Attempt a push with a read-only user and confirm it is denied.
- Verify the digest, manifest list, and required platforms.
- Test TLS, DNS, port/path routes, and Bearer challenge.

### 14.2. Minimum Smoke Test Suite for Native OCI

- Create/verify OCI Hosted, Proxy, and Group on Nexus 3.94+.
- Push/pull an image with an OCI-compatible client.
- Push/pull a non-image OCI artifact using ORAS or an appropriate tool.
- Test a Helm chart if workloads require it.
- Test the Referrers API, SBOM, and signature/attestation association.
- Verify the signature against the trust policy; do not merely count objects.
- Test a multi-architecture image index.
- Verify the Group read path; if Group write is needed, confirm a sufficiently new version (3.99 documentation milestone).

## 15. Common Error Diagnostics

| Symptom | Possible Cause | Remediation |
|---|---|---|
| OCI format missing in Create Repository | Nexus prior to 3.94, edition/deployment, or permissions | Verify build, edition, release notes, and admin privileges |
| Docker pull works but ORAS artifact push fails | Docker repository only has OCI image compatibility, not native OCI artifact workflows | Check native OCI format from 3.94 and the correct endpoint |
| OCI Group rejects push | Version does not support writable Group or unsupported workflow | Use OCI Hosted; verify the 3.99 milestone on future builds |
| Docker client returns 401 at /v2/ | Bearer challenge or incomplete authentication | Inspect WWW-Authenticate, Docker Bearer Token Realm, token service, and client login |
| Push returns 403 | Missing add/edit privilege, deployment policy, or repository scope | Check roles on the specific Hosted repository |
| Pull returns 404 | Wrong path/route/tag, Group missing member, or tag not published | Check repository format, routing, members, and manifest |
| Pull from Cloud via port connector fails | Cloud only supports path-based routing | Switch the endpoint to path-based |
| Docker login succeeds but pushes to wrong repo | Host/port or route does not point to the right connector | Verify the image reference and routing mode |
| Multi-arch image only runs on amd64 | Index missing arm64 or platform layer/manifest error | Inspect the index and test each architecture |
| Image tag appears but digest is wrong | Mutable tag, upstream/member conflict, or redeploy | Compare manifest digests, Group order, immutability |
| SBOM uploaded but not visible via Referrers | Artifact not attached to subject digest properly or using Docker repo | Check OCI 1.1 Referrers API and native OCI workflow |
| Cosign verify fails | Signature does not match digest/key/identity/trust policy | Compare subject digest, key/identity, and provenance |
| Docker V1 search/client fails | V1 fallback not enabled or legacy client | Enable V1 only when needed; prefer modern V2 clients |
| TLS handshake/PKIX error | Untrusted CA, wrong SAN, wrong reverse proxy route | Fix certificate chain and hostname; do not disable TLS verification |
| After upgrade Browse shows images but pull breaks | Route, permissions, tag/manifest metadata, or format behavior changed | Run Docker regression tests, check release notes and server logs |
| OCI feature documented but unusable | Wrong edition/build, authentication, or routing | Verify against the instance; do not infer from marketing docs |

Distinguish status codes: an initial 401 can be a challenge; 403 is usually permissions; 404 may be a wrong path/tag; 429 can be rate limiting; 5xx may be service/upstream issues. Record the request ID, secret-redacted endpoint, Nexus build, client version, and digest. Never record tokens, Docker config auth, or `Authorization` headers.

## 16. Practical Exercise: Choosing Docker or Native OCI

**Context:** An organization currently runs self-hosted Nexus 3.88.x. Teams use Docker to pull images from Docker Hub Proxy and push images to Docker Hosted. The Platform team wants to add SBOMs and signatures attached to image digests, while using OCI Helm charts and Podman. They are considering upgrading to the 3.94+ line.

### Task A — Determine Version Scope

1. Does 3.88.x have Docker path-based routing per the 3.83 milestone?
2. Does 3.88.x support OCI image specification 1.0.0/1.0.1 via Docker repositories per the 3.71 milestone?
3. Does 3.88.x have the native OCI repository format?
4. Why does a successful Docker pull on 3.88.x not prove the OCI Referrers API/SBOM workflow works?
5. On 3.94.x, can OCI Hosted/Proxy/Group be created?
6. Should a writable OCI Group be assumed on 3.98.x?

### Task B — Architecture Design

Proposal:

- Keep Docker Hosted/Proxy/Group for existing Docker workloads during the transition period.
- Upgrade staging to a release supporting native OCI, then create separate OCI Hosted/Proxy/Group repositories.
- Choose registry URLs/routing suited to self-hosted; configure TLS and Bearer tokens.
- Use OCI Hosted for CI pushes per standard workflow; Group for consumer pulls.
- Use ORAS/Helm/Cosign/Syft to test OCI artifacts rather than relying solely on Docker CLI.

### Task C — Verification

1. Publish a multi-arch canary image and record the index digest.
2. Pull using Docker and Podman from the Group.
3. Publish an OCI SBOM artifact attached to the subject digest.
4. Verify whether the Referrers API discovers the artifact.
5. Verify the signature against the public key/trust policy.
6. Pull the OCI Helm chart using Helm.
7. Run negative role tests: a read-only user cannot push.
8. Record results by version, format, and client.

### Task D — Evaluating Results

Assume:

| Test | Result | Conclusion |
|---|---|---|
| Docker pull on 3.88 | PASS | Existing Docker workflow functions |
| OCI image manifest via Docker format 3.88 | PASS | Matches the 3.71 OCI image compatibility milestone |
| ORAS push SBOM to Docker Hosted 3.88 | FAIL | Does not prove native OCI artifact capability |
| ORAS push/pull on OCI Hosted 3.94 | PASS | Native OCI path works for that artifact |
| OCI Group push on 3.98 | FAIL | Do not expect a writable Group before the 3.99 documentation milestone |
| Cosign verify | FAIL | Requires investigating signature/key/subject digest; cannot immediately blame the repository |

**Reference Answer:** 3.88 has the Docker API and supports OCI image 1.0.0/1.0.1 via the Docker format; native OCI starts in 3.94. A Docker pull test does not prove OCI 1.1 Referrers/SBOM support. For 3.94–3.98, push to OCI Hosted and pull via Group; writable OCI Group requires verification from 3.99 onward.

**Pass Criteria:** Learners correctly state the milestones, distinguish image compatibility from artifact/referrer support, choose the right endpoints and clients, verify digests and permissions, and establish a rollout/rollback plan.

## 17. Support Scope Determination Report Template

| Field | Value to Record |
|---|---|
| Environment | Staging/Production, region/node |
| Nexus version/build | Full version |
| Edition/deployment | Community/Pro; Self-hosted/Cloud |
| Docker format | Yes/No; available Hosted/Proxy/Group |
| Docker API | V1/V2 config and client test |
| OCI image via Docker | Yes/No; check spec/client |
| Native OCI format | Yes/No; 3.94+ milestone |
| OCI types | Existing Hosted/Proxy/Group |
| Writable OCI Group | Not applicable / yes per verified build; do not assume prior to 3.99 |
| Routing | Path/Port/Subdomain; URL with sensitive details redacted |
| Auth/TLS | Realm, role, certificate/CA, and client login |
| Image evidence | Tag, digest, manifest/index, platforms |
| OCI artifact evidence | Media type, subject digest, referrer list, signature/SBOM |
| Clients | Docker/Podman/Helm/ORAS/Cosign/Syft versions |
| Regression | Pull/push, negative permissions, multi-arch, cold/warm proxy |
| Rollback | Old endpoint, cutover, owner, and retention period |
| Conclusion | Supported / Partially supported / Not supported / Not verified |

### Production Checklist

- [ ] Full Nexus version/build, edition, and deployment type recorded.
- [ ] Docker Registry API distinguished from OCI image compatibility and native OCI format.
- [ ] 3.71, 3.83, and 3.94 milestones cross-checked against the instance's release notes.
- [ ] Native OCI Group not assumed writable prior to the 3.99 milestone.
- [ ] Docker/OCI Hosted, Proxy, and Group verified in Create Repository UI/API.
- [ ] Routing mode, hostname/port, TLS, reverse proxy, and challenge URL consistent.
- [ ] Docker Bearer Token Realm and OCI authentication working with least-privilege roles.
- [ ] Push to Hosted and pull via Group tested with real clients.
- [ ] Multi-architecture index and each platform verified.
- [ ] OCI artifacts/referrers/SBOM/signatures tested separately if required by the use case.
- [ ] Signatures verified against trust policy, not just file existence checked.
- [ ] Tag immutability, retention, cleanup, and backup reviewed.
- [ ] Known Issues/Upgrade Guidance reviewed and rollback/migration plan prepared.
- [ ] Report records version, endpoint, digest, tool versions, and evidence without secrets.

## 18. Official References

1. [Sonatype — Docker Registry](https://help.sonatype.com/en/docker-registry.html): Docker Registry API V1/V2, routing, OCI image specification 1.0.0/1.0.1 in Docker repositories starting in 3.71.
2. [Sonatype — OCI Repositories](https://help.sonatype.com/en/oci-repositories.html): native OCI format, OCI Distribution, Hosted/Proxy/Group, edition, Referrers API, and routing.
3. [Sonatype — Configure OCI Repository](https://help.sonatype.com/en/configure-oci-repository.html): OCI client authentication, `/v2` endpoint, and Bearer handshake.
4. [Sonatype — Create OCI Repository](https://help.sonatype.com/en/create-oci-repository.html): creating native OCI Hosted/Proxy/Group repositories.
5. [Sonatype — Proxy Repository for Docker](https://help.sonatype.com/en/proxy-repository-for-docker.html): configuring Docker Proxy and Docker Hub upstream.
6. [Sonatype — Hosted Repository for Docker](https://help.sonatype.com/en/hosted-repository-for-docker.html): push/pull, deployment policy, and tag redeploy.
7. [Sonatype — Grouping Docker Repositories](https://help.sonatype.com/en/grouping-docker-repositories.html): Docker Group members and endpoint.
8. [Sonatype — Nexus Repository 3.94.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-94-0-release-notes.html): native OCI format, Docker management/performance, and connector improvements.
9. [Sonatype — 2026 Self-Hosted Release Notes](https://help.sonatype.com/en/nexus-repository-2026-release-notes.html): release timeline, edition, and Known Issues/Upgrade Guidance.
10. [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): registry API and referrer discovery.
11. [OCI Image Specification](https://github.com/opencontainers/image-spec): manifest, config, layers, and image index.
12. [Docker Registry HTTP API V2](https://distribution.github.io/distribution/spec/api/): Docker Registry endpoints and authentication flow.

**Remember:** Nexus supports Docker Registry API from legacy Docker repository releases; Docker repositories support OCI image specification 1.0.0/1.0.1 starting in **3.71**; path-based Docker routing appeared in **3.83**; and **native OCI repository format starts in 3.94** with Hosted/Proxy/Group and supply-chain artifact capabilities. Record these three conclusions separately, verify edition/deployment/client/routing, and use the proper Docker or OCI tests to prove support scope on an actual instance.
