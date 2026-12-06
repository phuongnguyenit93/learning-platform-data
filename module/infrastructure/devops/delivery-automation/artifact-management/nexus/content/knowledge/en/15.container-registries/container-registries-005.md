# Logging In, Tagging Images, Pushing, and Pulling Images

> **Chapter:** Container
> **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`
> **Context:** Sonatype Nexus Repository manages, distributes, and controls artifacts in build/release pipelines. This hands-on lesson covers Docker CLI with hosted, proxy, and group repositories, including authentication, tagging, pushing, pulling, digests, TLS, and CI/CD integration.

## 1. Learning Objectives

After this lesson, you will be able to:
1. Distinguish a Docker repository from the registry endpoint used by the Docker CLI.
2. Identify the connector, hostname, port, and TLS settings per Nexus/reverse proxy configuration.
3. Log in using least-privilege credentials/tokens.
4. Tag local images with hostname/port and namespace.
5. Push to Docker hosted, pull from hosted/proxy/group, and inspect manifests.
6. Use digests instead of mutable tags in releases/deployments.
7. Diagnose auth, TLS, routing, privilege, rate limit, and manifest/layer errors.
8. Design CI/CD pipelines with least-privilege credentials and post-publish image verification.

## 2. Docker Registry Endpoints in Nexus

Docker CLI communicates via the **Docker Registry HTTP API**. Nexus stores Docker images in **hosted** repositories, caches external registries with **proxy** repositories, or combines them through **group** repositories. Docker CLI requires a **Docker connector/endpoint** configured by the administrator.

| Endpoint Type | Example | Meaning |
| --- | --- | --- |
| Hostname + connector port | `nexus.example.internal:18443` | HTTPS port bound to a Docker repository |
| Alternate hostname | `registry.example.internal:5001` | DNS/reverse proxy to connector |
| Subdomain routing | `docker-hosted.example.internal` | Ingress routing by hostname |
| Path-based routing | `nexus.example.internal` + configured Docker path | Reverse proxy routing multiple repositories |

**Do not use UI URLs or Maven URLs as Docker registry endpoints.** Maven may use URLs like `https://nexus.example.internal/repository/maven-public/`; Docker CLI generally needs a hostname (and port if applicable) in the form `host[:port]`. How repository names, connectors, or paths map depends on the Nexus/reverse proxy setup.

### 2.1. Logical Architecture

```mermaid
flowchart TB
    CLIENT["Docker CLI / CI runner"] --> DNS["DNS + TLS"]
    DNS --> RP["Reverse proxy / ingress"]
    RP --> NX["Nexus Repository"]
    NX --> HOST["docker-hosted (hosted)"]
    NX --> PROXY["dockerhub-proxy (proxy)"]
    NX --> GROUP["docker-public (group)"]
    PROXY --> UP["Docker Hub / upstream"]
    GROUP --> HOST
    GROUP --> PROXY
```

Logical diagram, not a fixed connector configuration. Connectors can bind directly to repositories; ingress can route by hostname or path. Verify the actual architecture before crafting Docker commands.

### 2.2. Hosted, Proxy, and Group

| Type | Purpose | Typical Operations |
| --- | --- | --- |
| **Hosted** | Stores images built/released by the organization | Push and pull |
| **Proxy** | Caches images from remote registries like Docker Hub | Pull |
| **Group** | Unified read endpoint across multiple Docker repositories | Pull |

The foundational model is **push to hosted** and **pull from hosted/proxy/group**. Do not assume a group accepts pushes; writable groups are only used when supported by Nexus edition/license and configuration, with an explicit writable member. Unless confirmed, publish directly to hosted.

## 3. Preparation Before Running Docker CLI

Obtain the following details from the Nexus administrator:

| Detail | Example | Purpose |
| --- | --- | --- |
| Docker hosted endpoint | `nexus.example.internal:18443` | Push internal images |
| Docker group endpoint | `nexus.example.internal:18445` | Pull via group |
| Docker proxy endpoint | `nexus.example.internal:18444` | Pull via proxy |
| TLS certificate/CA | Trusted internal CA | Verify server |
| Username/token | CI service account | Authentication |
| Namespace/project | `platform` or `payments` | Image categorization |
| Repository policy | Tag/release rules | Release control |

Ports are examples; administrators must configure connectors, firewalls, and reverse proxies.

### 3.1. Checking Client and Endpoint

```bash
docker version
docker info
nslookup nexus.example.internal
curl -I https://nexus.example.internal:18443/v2/
```

The registry may return `200 OK` or `401 Unauthorized` with `WWW-Authenticate`; that can be normal for endpoints requiring login. The goal is to confirm DNS, networking, certificates, and API responsiveness—not to prove the account has push rights. Do not share `docker info` output or HTTP headers publicly if they contain sensitive data.

### 3.2. TLS

Prefer HTTPS with certificates matching the hostname and a trusted chain. If Nexus uses an internal CA, install the CA per Docker Engine/host policy. Do not disable TLS verification or use `curl -k`. Do not add an HTTPS endpoint to insecure registries simply because the certificate is not yet properly installed. HTTP should only be used in approved isolated labs.

## 4. Logging In (docker login)

Assume the hosted HTTPS connector is `nexus.example.internal:18443`:

```bash
docker login nexus.example.internal:18443
```

Docker CLI prompts interactively for username/password/token. In CI, use `--password-stdin`:

```bash
printf '%s' "$NEXUS_DOCKER_TOKEN" |
  docker login nexus.example.internal:18443 \
    --username "$NEXUS_DOCKER_USER" \
    --password-stdin
```

- `NEXUS_DOCKER_USER` and `NEXUS_DOCKER_TOKEN` come from a secret manager.
- The token only has push permission to the required hosted/project.
- Never put tokens in Dockerfiles, build arguments, Git, command history, or logs.
- Docker stores credentials in a credential store/config; runners should log out or destroy the environment per policy.

With subdomain routing, the endpoint might be `docker-hosted.example.internal` without a port. Use the hostname published by the administrator, never substituting a pod/Jetty address.

### 4.1. Logging In to Pull from a Group

If the group endpoint is `nexus.example.internal:18445`:

```bash
docker login nexus.example.internal:18445
```

Login succeeding does not mean the account has read access to every repository/member. Configure appropriate privileges and test using a read-only identity matching production consumers, rather than testing with admin.

### 4.2. Docker Bearer Token Realm

Nexus Repository 3 uses a Docker-compatible registry authentication mechanism. Administrators must enable/configure **Docker Bearer Token Realm** per version guidance if the auth model requires it. When encountering token errors, inspect the realm, reverse proxy header/path forwarding, TLS/hostname/port, token expiry, and repository privileges. Never paste tokens/passwords into tickets or logs.

## 5. Tagging Images for Docker Hosted (docker tag)

### 5.1. Image Reference Structure

```text
[registry-host[:port]/]namespace/image-name:tag
nexus.example.internal:18443/platform/orders-api:1.7.3
```

| Part | Value | Meaning |
| --- | --- | --- |
| Registry host | `nexus.example.internal` | Docker endpoint |
| Port | `18443` | Connector/ingress port |
| Namespace | `platform` | Group/team/project |
| Image | `orders-api` | Image name |
| Tag | `1.7.3` | Mutable label |

Docker CLI recognizes a registry host when the first component contains a dot, a colon, or is `localhost`. If host/port is omitted, Docker defaults to Docker Hub. A namespace is not a registry hostname.

### 5.2. Tagging a Local Image

```bash
docker build -t orders-api:1.7.3 .
docker tag orders-api:1.7.3 \
  nexus.example.internal:18443/platform/orders-api:1.7.3
docker image ls orders-api
docker image inspect \
  nexus.example.internal:18443/platform/orders-api:1.7.3
```

`docker tag` creates another reference name for the same local image ID; it does not rebuild and has not uploaded to Nexus yet. Before pushing, verify the image matches the right commit/version/platform and contains no `.env`, credentials, private keys, or unauthorized debug files.

### 5.3. Tagging Conventions

Examples:

```text
1.7.3
1.7.3-rc.2
sha-<short-commit>
build-<run-id>
```

Recommended practice: tag releases using SemVer/traceable conventions; record commit/build IDs in labels/attestations; avoid using only `latest`, `dev`, or `stable` for production; do not overwrite releases outside process; save the digest returned by the registry after pushing.

## 6. Pushing Images to Docker Hosted (docker push)

After logging into the hosted endpoint and tagging with the right hostname/port:

```bash
docker push nexus.example.internal:18443/platform/orders-api:1.7.3
```

Docker may show layers with states `Preparing`, `Waiting`, `Pushed`, or `Layer already exists`. On a successful push, the registry stores the manifest/layers; existing layers do not need to be re-uploaded.

**Do not use a group/proxy URL as the push target** unless writable group is supported and explicitly configured. The standard model publishes directly to Docker hosted.

### 6.1. Post-Push Verification

Verify in the UI/API appropriate for the version:
1. The repository is Docker hosted at the right endpoint.
2. Namespace and image name match.
3. Tag/version appears.
4. Manifest/layers can be pulled with a read identity.
5. Digest matches the release record.
6. Retention/cleanup will not delete images needed for deployment/rollback.

Do not rely solely on search UI; pull back with a Docker client and verify the digest.

### 6.2. Pushing Multiple Tags

```bash
docker tag orders-api:1.7.3 \
  nexus.example.internal:18443/platform/orders-api:sha-4f31c2a
docker push nexus.example.internal:18443/platform/orders-api:sha-4f31c2a
```

Multiple tags can point to the same digest. Newer builds may move tags; record the tag → digest mapping in the release manifest.

### 6.3. Multi-Architecture Images

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag nexus.example.internal:18443/platform/orders-api:1.7.3 \
  --push .
```

The registry and Nexus/reverse proxy versions must support the corresponding manifests. Inspect the image index/digest and each platform; an image running on an AMD64 laptop does not prove an ARM64 manifest exists.

## 7. Pulling Images from Hosted, Proxy, and Group (docker pull)

### 7.1. Pulling from Hosted

```bash
docker pull nexus.example.internal:18443/platform/orders-api:1.7.3
```

This is a post-publish readback. Perform it on a separate runner/job using a read-only identity and compare the digest against the release record before deploying.

### 7.2. Pulling from a Docker Hub Proxy

Suppose the proxy endpoint is `nexus.example.internal:18444` and the administrator has configured the Docker Hub remote:

```bash
docker login nexus.example.internal:18444
docker pull nexus.example.internal:18444/library/alpine:3.20
```

`library/` is commonly used for unnamespaced Docker Hub official images. Mapping image names to remotes depends on Docker Index and connector/routing settings. Use endpoints/image names verified by the administrator. A proxy only serves content already cached or fetchable from upstream; uncached images may fail to pull during upstream outages/rate limits.

### 7.3. Pulling from a Docker Group

Assume the group endpoint is `nexus.example.internal:18445`:

```bash
docker login nexus.example.internal:18445
docker pull nexus.example.internal:18445/platform/orders-api:1.7.3
docker pull nexus.example.internal:18445/library/alpine:3.20
```

The group can resolve internal images from hosted and public images from proxy per member order/format. Check connectors, namespace mappings, member order, read permissions, and proxy state. **Groups are typically used for pulls; publishers should push to hosted.**

### 7.4. Pulling by Digest

```bash
docker pull \
  nexus.example.internal:18445/platform/orders-api@sha256:<actual-digest>
```

`<actual-digest>` is a placeholder that must be replaced with the registry-confirmed digest. Production should use tested/approved digests. If a group returns a manifest differing from hosted, check member order and the actual source.

## 8. Post-Push Image Verification

### 8.1. Distinguishing Tag, Image ID, and Digest

- **Tag:** a human-readable alias like `1.7.3`; can move.
- **Image ID/config digest:** local image configuration identifier; does not necessarily match the registry manifest digest.
- **Manifest digest:** manifest/index digest on the registry; used to pin distributed content.
- **Layer digest:** digest of each layer; multiple images can reuse layers.

Do not compare local image IDs directly against registry manifest digests and conclude the image changed.

### 8.2. Viewing Digests from the Registry

```bash
docker buildx imagetools inspect \
  nexus.example.internal:18443/platform/orders-api:1.7.3
```

OCI tools such as `skopeo inspect` can also be used if installed. Output may show an index digest or platform manifest digests depending on the image.

### 8.3. Checking RepoDigests After Pulling

```bash
docker image inspect \
  --format '{{json .RepoDigests}}' \
  nexus.example.internal:18443/platform/orders-api:1.7.3
```

Compare the digest against the protected release record. On mismatch, halt deployment and investigate tags, endpoints, manifest negotiation, multi-platform indexes, and group sources.

### 8.4. Digests Do Not Replace Signatures/Policies

Digests only identify bytes; they do not prove who created the image or that it is safe. Production should consider signing OCI images with cosign/signing services, verifying identities, attaching SBOMs/scans/provenance to the exact digest, scanning final images, and restricting push rights. Nexus does not automatically sign or verify all images by default; OCI artifact/signature storage capabilities must be verified by version/integration.

## 9. Credentials and CI/CD

### 9.1. Separating Identities

| Identity | Endpoint | Appropriate Permissions |
| --- | --- | --- |
| Build/publish CI | Docker hosted | Push to needed project/repository |
| Verifier | Hosted/group read endpoint | Read-only |
| Deployment runner | Group/hosted | Pull approved images |
| Developer | Group/hosted | Read; publish if granted |
| Nexus administrator | UI/API | Manage connectors, repositories, roles, policies |

Do not use shared admin accounts for build/deployment. Revoke tokens when runners are replaced or exposure is suspected.

### 9.2. Sample Shell Pipeline

```bash
set -euo pipefail
: "$NEXUS_DOCKER_USER"
: "$NEXUS_DOCKER_TOKEN"
REGISTRY="nexus.example.internal:18443"
IMAGE="$REGISTRY/platform/orders-api"
TAG="$RELEASE_VERSION"

printf '%s' "$NEXUS_DOCKER_TOKEN" |
  docker login "$REGISTRY" \
    --username "$NEXUS_DOCKER_USER" \
    --password-stdin
docker build --pull -t "orders-api:$TAG" .
docker tag "orders-api:$TAG" "$IMAGE:$TAG"
docker push "$IMAGE:$TAG"
docker logout "$REGISTRY"
```

This is a simplified example. Production needs base image digest pinning, tests/secret scans/SBOM/vulnerability gates, avoiding secrets in `ARG`/`ENV`, using BuildKit secrets when needed, recording digests/release records, and verifying images with a read identity before deployment. Use ephemeral runners or proper credential stores; `logout` does not erase copies of credentials already logged/cached.

### 9.3. Never Leave Secrets in Images

Do not copy `.npmrc`, Maven `settings.xml`, SSH keys, or cloud credentials into the build context; do not put passwords in `ARG`/`ENV`; do not print the entire environment when debugging. Deleting files in a later layer does not remove bytes from prior layers. Use `.dockerignore`, BuildKit secret mounts, and short-lived tokens. If a secret ends up in a pushed layer, revoke/rotate it and build a clean image.

## 10. Connectors and Reverse Proxies

Administrators must verify which repository owns a connector port, that the port binds to the right interface, that firewalls allow clients, where TLS terminates, that the external hostname matches auth/tokens, and that ingress forwards `/v2/`, manifests, blobs, and token paths accurately. Do not collide connector ports and do not point a registry hostname to the UI page without Docker routing.

Some deployments share one hostname across multiple Docker repositories via paths. This requires configuring the reverse proxy/Nexus per a supported version model. Do not prepend Maven paths like `/repository/docker-hosted/` to image names unless Docker path routing is provisioned.

Docker pushes can transfer large layers. Reverse proxies require suitable body limits/timeouts. When encountering `413`, `502`, `504`, or connection resets, inspect ingress and Nexus logs; do not immediately assume a tag/permission error.

## 11. Common Troubleshooting

| Symptom | Possible Cause | Investigation |
| --- | --- | --- |
| `unauthorized: authentication required` | Wrong token, realm not enabled, wrong endpoint | Check endpoint, Bearer Token Realm, credentials |
| `denied: requested access to the resource is denied` | Missing push/read permission | Check privileges, namespace, roles, and hosted target |
| `x509: certificate signed by unknown authority` | Docker host does not trust CA | Install CA, verify chain |
| Certificate hostname mismatch | SAN missing client-used hostname | Use right endpoint or matching certificate |
| `http: server gave HTTP response to HTTPS client` | HTTPS/HTTP mismatch or wrong routing | Check connector/TLS |
| `manifest unknown` | Wrong image/tag, not pushed, wrong mapping | Pull directly from hosted, check manifest |
| `name unknown: repository ... not found` | Wrong namespace/path or permission | Verify image name, connector, privileges |
| Push `413 Request Entity Too Large` | Reverse proxy body limit | Adjust ingress limit per policy |
| Push `502/504`/timeout | Proxy/Nexus timeout, storage I/O | Correlate ingress/Nexus logs/backend |
| Proxy pull `429 Too Many Requests` | Docker Hub quota/rate limit | Check Docker Index, auth/quota/cache |
| Proxy `503` | Upstream unavailable/auto-blocked | Check proxy/upstream status |
| Right tag but different digest | Tag overwritten, group picked another member | Compare digests across hosted/proxy/group |
| `no space left on device` | Blob store/filesystem/PVC or inodes full | Check bytes/inodes, cleanup/quotas |
| Admin can pull but CI fails | Roles/privileges/token/realm | Test with CI identity and inspect auth logs |
| Docker not hitting `/v2/` properly | Wrong connector/path routing | Test endpoint, hostname, port, rewrites |
| Image only runs on one architecture | Missing image index/platform manifest | Check Buildx inspect and `--platform` |

### 11.1. Layer-by-Layer Isolation

1. Endpoint: hostname, port, DNS, connector, and `/v2/`.
2. TLS: CA, SAN, TLS termination, reverse proxy.
3. Authentication: Bearer Token Realm, tokens, header forwarding.
4. Authorization: roles/privileges for push vs. pull.
5. Image reference: registry prefix, namespace, image, tag/digest.
6. Repository: hosted/proxy/group, member order, Docker Index, remote URL.
7. Backend: blob store, disk/inodes, DB, network, and upstream rate limits.
8. Client/cache: local images/layers, manifests/platforms, credential helpers.
9. Verification: pull with a read identity and compare digest/release record.

### 11.2. Diagnostic Commands

```bash
curl -i https://nexus.example.internal:18443/v2/
docker image ls
docker image inspect nexus.example.internal:18443/platform/orders-api:1.7.3
docker buildx imagetools inspect nexus.example.internal:18443/platform/orders-api:1.7.3
docker pull nexus.example.internal:18445/platform/orders-api:1.7.3
```

Do not share output containing sensitive tokens/headers. Redact credentials before sharing verbose/debug logs.

## 12. Practical Exercise: Login, Tag, Push, and Pull

### 12.1. Lab Prerequisites

- Nexus lab has Docker hosted `docker-hosted` and an HTTPS connector, e.g., `nexus.example.internal:18443`.
- Optionally Docker proxy `dockerhub-proxy` and Docker group `docker-public` with separate endpoints `18444`/`18445`.
- A demo image containing no secrets.
- A lab user with push access to hosted and read access to hosted/group; do not use admin for every step.
- Docker Engine/CLI installed and host trusting the TLS CA.

Hostnames/ports are placeholders; substitute endpoints provided by the administrator.

### 12.2. Step A — Log In

```bash
docker login nexus.example.internal:18443
```

Log in with the lab account; verify success and record the endpoint. Do not leave passwords/tokens in shell history/logs.

### 12.3. Step B — Build and Tag

Demo Dockerfile:

```dockerfile
FROM nginx:1.27-alpine
COPY ./site/ /usr/share/nginx/html/
```

Production must pin base images by digest after verification. Build/tag:

```bash
docker build -t web-demo:1.0.0 .
docker tag web-demo:1.0.0 \
  nexus.example.internal:18443/lab/web-demo:1.0.0
```

### 12.4. Step C — Push to Hosted

```bash
docker push nexus.example.internal:18443/lab/web-demo:1.0.0
```

Record the tag, timestamp, runner, and commit. Verify the image in Docker hosted via the appropriate UI/API.

### 12.5. Step D — Pull with a Read Identity

```bash
docker logout nexus.example.internal:18443
docker login nexus.example.internal:18445
docker pull nexus.example.internal:18445/lab/web-demo:1.0.0
```

If testing hosted directly, use the hosted endpoint instead of the group.

### 12.6. Step E — Verify Digest

```bash
docker buildx imagetools inspect nexus.example.internal:18445/lab/web-demo:1.0.0
docker image inspect --format '{{json .RepoDigests}}' nexus.example.internal:18445/lab/web-demo:1.0.0
```

Compare the digest with the release record. Note whether the digest belongs to an index or a platform manifest if multi-architecture.

### 12.7. Step F — Test Proxy

```bash
docker login nexus.example.internal:18444
docker pull nexus.example.internal:18444/library/alpine:3.20
```

Retry to observe caching. If upstream is temporarily disconnected in the lab, compare a cached image with an image never pulled before. Do not cause outages on production proxies.

### 12.8. Results Sheet

| Step | Result to Record | Evidence |
| --- | --- | --- |
| Login hosted | Success/failure | Endpoint and secret-redacted logs |
| Tag image | Full tag name | `docker image ls` |
| Push hosted | Manifest/layer upload | Docker output, Nexus hosted |
| Pull with read account | Success | Pull output, endpoint |
| Pull group | Correct source/content | Digest and group config |
| Pull proxy | Success/upstream error | Remote state/cache |
| Digest verification | Matches/mismatches baseline | Registry digest/release record |
| Runner cleanup | Credentials handled | CI job outcome |

**Pass criteria:** pushes go only to hosted; pulls via group/hosted use a read identity; digest matches release record; TLS is verified; and secrets never appear in images/logs.

## 13. Tagging Conventions and Image Lifecycle

Conventions should include:
- **Release tag:** version such as `1.7.3`.
- **Candidate tag:** `1.7.3-rc.2` for staging.
- **Commit tag:** `sha-4f31c2a` for traceability.
- **Floating tag:** `stable`, `latest`, `dev` for appropriate environments.
- **Digest pin:** deploy the exact approved bytes.

Docker cleanup requires care because tags, manifests, and layers have reference relationships. Deleting a tag does not necessarily free all layers immediately; compaction/reclamation depends on version/backend. Never delete blob files directly.

## 14. Operational Scenarios

### 14.1. Login Succeeds but Push Is Denied

CI logs into hosted successfully, but pushing `platform/orders-api:1.7.3` returns `denied`. Authentication does not prove the account has write rights to the hosted path. Check upload privileges, namespace, version policy, and runner credentials; do not grant admin.

### 14.2. Hosted Pull Works but Group Fails

Check group membership, order, connector/path mapping, image name, and read identity. Test direct hosted before concluding the image is missing.

### 14.3. Docker Hub Proxy Returns 429

Check Docker Index, remote authentication, quota, cache hits, and whether runners actually use Nexus. Verify cached tags/digests/platforms; consider upstream credentials and build schedules. Do not claim increasing cache age will solve all rate limits.

### 14.4. Production Tag Remains but Digest Changed

An account re-pushed tag `1.7.3`; CD pulling the tag gets the new digest. Protect push permissions, deploy approved digests, inspect audit logs, and release a new version instead of silently overwriting.

### 14.5. Reverse Proxy Blocks Large Layer Uploads

Pushing a large image returns `413`. Check body size limits, buffering, timeouts, and ingress logs. Adjust per policy and verify in the lab.

### 14.6. Image Runs Only on One Architecture

Check the image index, platform entries, per-architecture digests, and Buildx output. Publish a complete index and deploy tested digests.

## 15. Deployment Checklist

- [ ] Docker hosted/proxy/group roles properly defined.
- [ ] Connector/hostname/port or subdomain/path routing provisioned and tested.
- [ ] `/v2/` endpoint responds; DNS/firewall/TLS valid.
- [ ] Docker clients trust CA; TLS verification not disabled.
- [ ] Docker Bearer Token Realm and reverse proxy auth/header forwarding properly configured.
- [ ] CI publishers have push permission on hosted; verifiers/CD need read only.
- [ ] Image references match `registry-host[:port]/namespace/name:tag`.
- [ ] Push to hosted; pull from configured endpoints.
- [ ] Tags follow release policy; no out-of-process overwrites.
- [ ] Base images verified/digest-pinned; final images contain no secrets.
- [ ] Registry digests tied to commits/builds/provenance.
- [ ] CD deploys approved digests, not just `latest`.
- [ ] Multi-architecture indexes/platforms verified.
- [ ] Reverse proxy allows large layer uploads/downloads and adequate timeouts.
- [ ] Push, readback, group/proxy pulls, and auth/TLS tested in lab.
- [ ] Retention/backup/cleanup covers manifests/layers needed for rollback.
- [ ] Logs contain no tokens; runners are ephemeral/cleaned up per policy.

## 16. References

Cross-reference according to Nexus Repository, Docker Engine/CLI, and ingress versions:

1. [Sonatype — Docker Registry](https://help.sonatype.com/en/docker-registry.html): Docker hosted/proxy/group.
2. [Sonatype — Docker Repository Configuration](https://help.sonatype.com/en/docker-repository-configuration.html): connectors, Docker Index, remote storage.
3. [Sonatype — Grouping Docker Repositories](https://help.sonatype.com/en/grouping-docker-repositories.html): Docker groups and members.
4. [Sonatype — Realms](https://help.sonatype.com/en/realms.html): authentication realms and Docker Bearer Token Realm.
5. [Docker Docs — docker login](https://docs.docker.com/reference/cli/docker/login/): registry login and `--password-stdin`.
6. [Docker Docs — docker tag](https://docs.docker.com/reference/cli/docker/image/tag/): image references and tags.
7. [Docker Docs — docker push](https://docs.docker.com/reference/cli/docker/image/push/): pushing images.
8. [Docker Docs — docker pull](https://docs.docker.com/reference/cli/docker/image/pull/): pulling images.
9. [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): Registry HTTP API, manifests, and blobs.
10. [Docker Docs — Buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): inspecting manifests/indexes.

## 17. Summary

To use Docker with Nexus, distinguish **logical repositories** from **Docker registry endpoints**. Docker CLI logs in using a hostname/port or hostname via ingress; image references must start with that endpoint. Pipelines typically **push to Docker hosted**, while developers/deployment runners **pull from hosted, proxy, or group** as needed. TLS, authentication, and repository permissions must be configured separately and verified with real identities.

After pushing, pull back using a read-only account and check the digest on the registry. Tags help select versions but can change; digests identify the distributed manifest/index. Clear endpoints, least privilege, verified images, digest pinning, and rollback retention make Nexus a reliable container distribution hub for build and deployment pipelines.
