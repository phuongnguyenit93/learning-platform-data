# Distinguishing Mutable Tags from Content-Addressable Digests

> **Chapter:** Container  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS  
> **Scope:** Docker/OCI image references, tags, digests, manifests, multi-architecture image indexes, and operating container registries on Sonatype Nexus Repository. Repository names, hostnames, and digests in examples are illustrative.

## 1. Learning Objectives

After this lesson, learners can distinguish tags from digests; explain relationships among manifests, configs, layers, and image indexes; identify risks when tags are overwritten; retrieve digests from the registry; pin digests in deployments; choose the right digest for multi-architecture images; and design safe CI/CD, rollback, and retention workflows.

**Principle:** a tag is a convenient reference name; a digest is a content-addressed identifier of a registry object. Production should keep tags for lookup and digests to specify exact approved content.

## 2. Tags Are References, Digests Identify Content

### 2.1. Tag

Sample image reference:

```text
registry.example.com/team/billing-api:1.4.2
```

The registry host is `registry.example.com`, the image path is `team/billing-api`, and the tag is `1.4.2`.

A tag is a label assigned by a publisher to a manifest or image index. Depending on registry policy and publisher permissions, a tag can be updated to point to a different manifest. Names like `latest`, `stable`, `1.4`, or `1.4.2` are not automatically immutable just because they look like release versions.

| Tag | Intent | Risk |
|---|---|---|
| latest | Latest build by convention | Can change frequently |
| main / develop | Branch build | Each build may update it |
| 1.4 | Minor release line | May point to different patches |
| 1.4.2 | Specific version | Still mutable if registry allows |
| sha-a1b2c3d | Ties to a commit | Tag can be overwritten |

A tag is a convention, not proof of content.

### 2.2. Digest

A digest is a hash of an object's bytes, typically a manifest or image index. If the object's bytes change, that object's digest changes. The OCI Distribution Specification supports accessing manifests by tag or by digest.

```text
registry.example.com/team/billing-api@sha256:FULL_DIGEST
```

In real commands, always use the full digest returned by the registry, never a truncated string.

| Property | Tag | Digest |
|---|---|---|
| Example | billing-api:1.4.2 | billing-api@sha256:... |
| Nature | Reference label | Hash of an object |
| Can referenced content change? | Yes, if policy allows | Same digest identifies same bytes per hash algorithm |
| Readability | High | Low |
| Good for release labels | Yes | Needs image/tag alongside |
| Good for production pinning | Should not be used alone | Yes |

A digest does not guarantee the object still exists in the registry or has a trusted signature/provenance. Retention, authorization, and security policies must still be managed.

### 2.3. Risks of Deploying by Tag

Suppose QA pulls `billing-api:1.4.2` when the tag points to digest A. A later pipeline re-pushes that same tag with digest B. If the registry permits overwrites, production pulling the same tag may receive digest B.

```mermaid
sequenceDiagram
  participant A as CI build A
  participant R as Nexus registry
  participant Q as QA
  participant B as CI build B
  participant P as Production
  A->>R: Push tag 1.4.2 -> digest A
  Q->>R: Pull tag 1.4.2
  R-->>Q: Manifest A
  B->>R: Re-push tag 1.4.2 -> digest B
  Note over R: Tag may point to B if redeploy is allowed
  P->>R: Pull tag 1.4.2
  R-->>P: Manifest B
```

QA and production use the same tag yet may run different bytes. A's SBOM, scan report, signature, and rollback record may not describe B.

**Version tags are not automatically immutable.** Check Nexus write/deployment policies, publisher permissions, and actual behavior in a lab. Combine overwrite-prevention tag policies, least-privilege service accounts, auditing, and digest pinning.

## 3. OCI/Docker Image Structure

A typical image has a manifest, config, and layers. The manifest contains descriptors referencing the config and each layer by digest.

```mermaid
flowchart TD
  T["Tag 1.4.2"] --> M["Image manifest"]
  M --> C["Config digest"]
  M --> L1["Layer digest A"]
  M --> L2["Layer digest B"]
```

For multi-architecture images, a tag can reference an OCI image index or Docker manifest list containing child manifests by platform.

```mermaid
flowchart TD
  TAG["billing-api:1.4.2"] --> IDX["Index / manifest list digest"]
  IDX --> AMD["linux/amd64 manifest digest"]
  IDX --> ARM["linux/arm64 manifest digest"]
  AMD --> A["amd64 config + layers"]
  ARM --> B["arm64 config + layers"]
```

| Object | Meaning | Digest Identifies |
|---|---|---|
| Image index / manifest list | List of manifests by platform | Bytes of the index/list |
| Image manifest | Descriptors for config and layers | Bytes of the manifest |
| Config blob | OS, architecture, command, environment, history | Bytes of the config |
| Layer blob | Filesystem layer | Bytes of the layer |

**Not all digests are at the same level.** The index digest differs from child manifest digests. If you pin an amd64 digest but the workload runs on arm64, the runtime may fail to find a compatible manifest.

| Scenario | Digest to Record |
|---|---|
| One release running on multiple architectures | Index digest |
| Fixed amd64 node pool | amd64 manifest digest if platform is constrained |
| Fixed arm64 node pool | arm64 manifest digest |
| Multi-platform QA | Index digest plus testing each child manifest |
| Per-platform SBOM | Child digest and relationship to index |
| Multi-arch rollback | Retained previous index digest |

Changing layers, configs, manifests, or platform lists produces different corresponding digests. Changing only the tag label does not alter old digests.

## 4. Build Once, Verify Once, Deploy by Digest

```mermaid
flowchart TD
  SRC["Source commit + pinned inputs"] --> BUILD["Build image once"]
  BUILD --> PUSH["Push candidate to Nexus hosted"]
  PUSH --> RESOLVE["Resolve tag to digest"]
  RESOLVE --> VERIFY["Test, scan, SBOM, provenance"]
  VERIFY --> APPROVE{"Approve exact digest?"}
  APPROVE -->|No| HOLD["Hold / reject"]
  APPROVE -->|Yes| RECORD["Release record: tag + digest"]
  RECORD --> PROMOTE["Expose same content"]
  PROMOTE --> DEPLOY["Deploy by digest"]
  DEPLOY --> RUNTIME["Verify runtime identity"]
```

1. **Build once:** build from a pinned commit and pinned inputs.
2. **Push candidate:** upload the image to Docker/OCI hosted.
3. **Resolve digest:** read the digest returned by the registry.
4. **Verify:** run tests, scans, SBOM, provenance, and signatures per policy.
5. **Approve:** approve the exact digest, not just the tag name.
6. **Promote same content:** expose the same artifact to production endpoints via a supported workflow.
7. **Deploy by digest:** deployments reference the approved digest.
8. **Runtime verify:** verify actual runtime image identity and platform.

### 4.1. Pinning Base Images and Build Inputs

Example Dockerfile:

```dockerfile
FROM node:22-alpine@sha256:BASE_IMAGE_DIGEST
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build
```

`BASE_IMAGE_DIGEST` must be replaced with a real verified digest. Pinning base images, lockfiles, builders/toolchains, and source commits supports repeatable builds. Do not rely on the mutable `node:22-alpine` tag when exact input control is required.

Example attaching source revision:

```bash
docker build \
  --label org.opencontainers.image.revision=FULL_GIT_SHA \
  --label org.opencontainers.image.version=1.4.2 \
  -t nexus.example/docker-incoming/team/billing-api:1.4.2 .
```

Replace `FULL_GIT_SHA` with the actual commit. Labels are only metadata and do not replace signatures or attestations.

### 4.2. Pushing and Retrieving the Digest

Push to Nexus hosted per configured routing:

```bash
docker push nexus.example/docker-incoming/team/billing-api:1.4.2
```

Use Buildx inspect:

```bash
docker buildx imagetools inspect \
  nexus.example/docker-incoming/team/billing-api:1.4.2
```

Output can show MediaType, Digest, and platform manifests. Record the full digest, source commit, CI run ID, base image digest, and related SBOM/provenance.

Skopeo can also inspect:

```bash
skopeo inspect \
  docker://nexus.example/docker-incoming/team/billing-api:1.4.2

skopeo inspect --raw \
  docker://nexus.example/docker-incoming/team/billing-api:1.4.2
```

Do not confuse local image IDs or config digests with registry manifest/index digests.

### 4.3. Deploying by Digest

```bash
docker pull \
  nexus.example/docker-prod/team/billing-api@sha256:FULL_DIGEST
```

Replace `FULL_DIGEST` with the actual value. Kubernetes Pod templates can also reference `registry/path@sha256:...` Provide credentials via `imagePullSecret` or a credential provider; never embed usernames/passwords in manifests.

## 5. Multi-Architecture with Buildx

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag nexus.example/docker-incoming/team/billing-api:1.4.2 \
  --push .
```

The registry can store an index/manifest list at the tag and child manifests per platform. Inspect:

```bash
docker buildx imagetools inspect \
  nexus.example/docker-incoming/team/billing-api:1.4.2
```

Verify the platform list includes both `linux/amd64` and `linux/arm64`. At release, record the index digest and key child digests; test each platform. Multi-architecture CD typically pins the index digest so the runtime selects the appropriate child manifest automatically.

## 6. Docker/OCI Repositories in Nexus

### 6.1. Hosted, Proxy, and Group

| Type | Purpose |
|---|---|
| Docker/OCI hosted | Stores images pushed by the organization |
| Docker/OCI proxy | Caches images from Docker Hub/upstreams |
| Docker/OCI group | Read endpoint combining hosted/proxy members |

Example: `docker-hosted` stores internal images; `docker-hub-proxy` fetches public images; `docker-group` lets consumers pull. Member order can influence which source supplies an image with colliding name/tag. Use team namespaces, restrict push permissions, and verify image sources.

### 6.2. Choosing Docker Routing

| Routing | Image Reference | Notes |
|---|---|---|
| Path-based | nexus.example/docker-hosted/team/api:1.4.2 | Available from Nexus 3.83.0; repo name in path |
| Subdomain | docker-hosted.nexus.example/team/api:1.4.2 | Self-hosted; requires DNS/TLS and appropriate entitlement |
| Port connector | nexus.example:18443/team/api:1.4.2 | Configure connector/port |
| Reverse proxy | Per reverse proxy mapping | Must properly forward Registry API |

Sonatype advises using only one routing method at a time. Path-based routing **does not include `/repository/`** in the image reference; this differs from standard Maven/Raw URLs.

Path-based example:

```bash
docker login nexus.example
docker pull nexus.example/docker-group/library/alpine:3.20
docker tag local-billing-api:1.4.2 nexus.example/docker-hosted/team/billing-api:1.4.2
docker push nexus.example/docker-hosted/team/billing-api:1.4.2
```

With port connectors, use `host:port` for login and pull/push. Do not mix path-based with port/subdomain routing.

### 6.3. Authentication and TLS

Self-hosted Nexus may need **Docker Bearer Token Realm** enabled under Security → Realms. Verify the auth flow per version. Log in using the registry host/port or subdomain:

```bash
docker login nexus.example
```

Docker stores credentials or credential-helper references in the user's config, typically `~/.docker/config.json`. Never commit this file and never print tokens in CI logs. Use HTTPS with certificates/CAs trusted by clients. Do not use insecure registries as a permanent solution; fix the certificate chain.

## 7. Registry API and Digest Verification

The OCI Distribution Specification uses the endpoint:

```http
GET /v2/<name>/manifests/<tag-or-digest>
```

Manifests are accessed by tag or digest. Clients send `Accept` headers matching Docker/OCI media types; the registry returns the manifest and a digest header if supported.

When verifying:
1. Record the repository and tag.
2. Record the media type of the returned object.
3. Read the digest from the registry.
4. When needed, compute the hash over the exact manifest bytes.
5. Do not hash a `docker save` tar file and call it the registry manifest digest.
6. Do not compare an index digest against a child manifest digest expecting them to match.

Media type negotiation can affect the returned representation; record which manifest type was inspected.

## 8. Immutable Tag Policies and Permissions

Digest pinning does not eliminate the need for tag governance:

- Enforce SemVer for release tags; candidates use build numbers or commits.
- Block overwrites/redeploys if supported by repository policy.
- Publisher roles only push to designated hosted repositories.
- Consumer roles only read through group/production endpoints.
- Restrict edit/delete and administrator rights.
- Audit tag changes, member order changes, and write policy changes.
- Test pushing a duplicate tag in the lab using a publisher account.
- Maintain release records mapping tags to digests.

Tag immutability is a registry/process policy; digest identity is an object property. Use both, and deploy by digest.

## 9. Rollback

Example:

```text
billing-api:1.4.2 -> sha256:AAA...
billing-api:1.4.3 -> sha256:BBB...
```

If `1.4.3` causes errors, roll back to the still-retained digest A; do not assume tag `1.4.2` still points to A.

1. Retrieve the digest from the release record.
2. Verify the manifest still exists in Nexus.
3. Confirm platform compatibility with the node pool.
4. Deploy using the old digest.
5. Verify the runtime image identity.
6. Log the deployment and incident record.
7. Publish a fix under a new version; do not replace bytes under old release tags.

Cleanup policies must retain current images, previous versions needed for rollback, and audit artifacts. Digests cannot be pulled if manifests or blobs have been deleted.

## 10. CI/CD, SBOM, and Provenance

Scans, SBOMs, and signatures must be bound to the released digest. If scanning is done by tag and the tag later moves, reports may describe a different image.

Sample release record:

```text
Nexus version / edition / routing: __________________________
Hosted repository / consumer group: ________________________
Registry image path: _______________________________________
Release tag: _______________________________________________
Index/manifest digest: _____________________________________
Platform manifest digests: _________________________________
Source commit / CI build ID: _______________________________
Base image digest / builder version: _______________________
SBOM / signature / attestation reference: __________________
Scan and test result: ______________________________________
Publisher account / upload timestamp: ______________________
Approval identity / timestamp: _____________________________
Production endpoint: _______________________________________
Deployment image reference (digest): _______________________
Runtime image identity / platform: _________________________
Rollback digest / retention date: __________________________
```

Signatures/attestations must be verified against a trust root, signer identity, and subject digest. An SBOM file merely existing does not prove its contents are trustworthy.

Example Kubernetes digest pinning:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: billing-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: billing-api
  template:
    metadata:
      labels:
        app: billing-api
    spec:
      containers:
        - name: billing-api
          image: nexus.example/docker-prod/team/billing-api@sha256:FULL_DIGEST
          ports:
            - containerPort: 8080
```

Replace `FULL_DIGEST` with the actual digest. Given an index digest, the runtime selects the appropriate child manifest. After deploying, verify the Pod image reference and runtime image identity; runtimes may display a config/image ID differing from the index digest, so correlate the semantics accurately.

## 11. Troubleshooting Tag and Digest Issues

| Symptom | Cause | Check |
|---|---|---|
| QA and prod share tag but differ in content | Tag overwritten or different build inputs | Inspect tag over time, compare digests/CI runs |
| Pull digest 404 | Wrong digest/repository/host or deleted by cleanup | Release record, hosted/group, retention |
| Tag changes digest after promotion | Promotion rebuilt/copied or tag updated | Compare pre/post digests; require identical content |
| amd64 runs, arm64 fails | Index missing arm64 or child manifest error | Buildx inspect, descriptors |
| Runtime identity differs from index digest | Runtime selected child manifest/config digest | Check index/child/platform |
| Pulling old tag still uses local image | Daemon cache | Check image ID and test by digest |
| Pull 401/403 | Wrong realm/token/read privilege/login host | Docker login, Realm, roles |
| Push 401/403 | Publisher auth or add privilege missing | Credentials and hosted target |
| Pushing old tag not blocked | Write policy allows overwrite/overly broad account | Policy and principal |
| Timeout | TLS, port, reverse proxy, network, blob store | Connector, cert, firewall, server logs |
| Wrong path | Confused path-based with `/repository/` or port mode | Routing and image reference |
| Old digest fails to pull after cleanup | Manifest/blob deleted | Retention, Trash/backup |

### Quick Decision Tree

```mermaid
flowchart TD
  A["Wrong image / pull error"] --> B{"Using tag or digest?"}
  B -->|Tag| C["Inspect tag -> manifest/index digest"]
  B -->|Digest| D["Check digest, repo, retention"]
  C --> E{"Matches release record?"}
  E -->|Yes| F["Check platform/runtime"]
  E -->|No| G["Investigate overwrite/promotion/build inputs"]
  D --> H{"Manifest still in Nexus?"}
  H -->|No| I["Retention / restore"]
  H -->|Yes| J["Auth, TLS, routing, platform"]
```

Do not clear caches or swap tags to hide errors. Record the expected digest, registry-returned digest, deployed image reference, account, and runtime platform before fixing.

## 12. Lab: Proving Tags Are Mutable, Digests Identify Content

Perform on a Nexus lab with a hosted repository and test account; never overwrite production tags.

### Part A — Initial Push

1. Build a simple image, tag `tag-digest-lab:1.0.0`.
2. Push to the Docker hosted lab repository.
3. Inspect the tag with Buildx, record digest A.
4. Pull by tag and by digest A.
5. Record image metadata and digest.

### Part B — Attempt Updating the Same Tag

1. Change app content or a build arg so the image differs.
2. Build and attempt to push the same `1.0.0` tag in the lab.
3. If the registry permits redeploy, re-inspect the tag and record digest B.
4. If policy blocks it, save the response; that is the immutable tag test result.
5. Attempt pulling digest A if the manifest remains.

Conclusion: a tag can move if policy allows it; digest A still refers to the old object while retained by the registry.

### Part C — Multi-Architecture

1. Build/push `linux/amd64` and `linux/arm64`.
2. Inspect the index, record index/child digests.
3. Pull on a runner for each platform if available.
4. Record test results by architecture.
5. Save the release record.

### Part D — Deploy and Rollback

1. Create a release record containing tag, digest, commit, SBOM, and scan.
2. Update a lab Deployment to use the full digest.
3. Verify the runtime identity.
4. Roll back to a retained older digest.
5. Compare with a deployment using only a mutable tag.

## 13. Handover Form

```text
Nexus version / edition / routing: __________________________
Hosted repository / consumer group: ________________________
Registry image path: _______________________________________
Release tag: _______________________________________________
Index/manifest digest: _____________________________________
Platform manifest digests: _________________________________
Source commit / CI build ID: _______________________________
Base image digest / builder: _______________________________
SBOM / signature / attestation: ____________________________
Scan/test result: __________________________________________
Publisher account / timestamp: _____________________________
Approval identity / timestamp: _____________________________
Deployment reference (digest): _____________________________
Runtime image identity / platform: _________________________
Rollback digest / retention date: __________________________
Owner / next review: ________________________________________
```

## 14. Self-Check Questions

1. Why does `billing-api:1.4.2` not guarantee an immutable image?
2. How does a digest differ from a local image ID? Which digest references a registry manifest?
3. How does a tag change content while old digests remain unchanged?
4. Which descriptors does a manifest contain?
5. How does an image index differ from a single-platform manifest?
6. Is amd64 QA sufficient to prove an image runs properly on arm64?
7. When deploying multi-architecture, when should you pin an index digest vs. a child digest?
8. Why must SBOM/scan reports be bound to a digest?
9. What advantages does build once/promote same content have over rebuilding in QA and prod?
10. Why does pinning base images by digest support reproducibility?
11. How do you retrieve a tag's digest from Nexus using Buildx or Skopeo?
12. What does a blocked duplicate-tag push prove? Does it replace digest pinning?
13. Why must cleanup retain old digests for rollback?
14. How does path-based routing differ from port connectors in image references?
15. Why does path-based routing not use `/repository/docker-hosted/`?
16. Runtime image identity differs from index digest: what do you check?
17. Which fields does a release record need for audit/rollback?
18. Production tag changed unexpectedly: how do you prove it and restore the right bytes?

## 15. Official References

1. [Open Containers Initiative — Distribution Specification](https://specs.opencontainers.org/distribution-spec/) — registry API, tags/digests, manifests, blobs, and referrers.
2. [Open Containers Initiative — Image Specification](https://github.com/opencontainers/image-spec) — manifests, configs, layers, descriptors, and image indexes.
3. [Docker — Prove where your container image came from](https://docs.docker.com/learn/content/prove-where-your-image-came-from/) — tags, digests, and inspecting multi-architecture digests.
4. [Docker — Multi-platform images](https://docs.docker.com/build/building/multi-platform/) — Buildx and multi-platform images.
5. [Docker — Pull an image by digest](https://docs.docker.com/reference/cli/docker/image/pull/) — pull syntax.
6. [Sonatype — Docker Registry](https://help.sonatype.com/en/docker-registry.html) — hosted/proxy/group, routing, and manifest lists.
7. [Sonatype — Configure OCI Repository](https://help.sonatype.com/en/configure-oci-repository.html) — path-based/subdomain/port routing and authentication.
8. [Sonatype — Pulling Images](https://help.sonatype.com/en/pulling-images.html) and [Pushing Images](https://help.sonatype.com/en/pushing-images.html) — client syntax and connectors.
9. [Sonatype — Docker Authentication](https://help.sonatype.com/en/docker-authentication.html) — login, credentials, and Bearer Token Realm.
10. [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html) — retention and impact on container images.

> **Completion criteria:** release records store tags and digests; tests, scans, SBOMs, provenance, and approvals all reference the exact content; multi-architecture is verified by platform; production deploys/rolls back using retained digests; Nexus routing, authentication, and permissions are tested.
