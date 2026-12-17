# Controlling External Images via Mirrors or Pull-Through Caches

## 1. Context and Objectives

In container systems, workloads commonly consume images from Docker Hub, GitHub Container Registry, Quay, or partner registries. Even a single `docker pull`, a `FROM` line in a Dockerfile, or a Kubernetes manifest specifying `image: docker.io/library/nginx:...` can cause build machines or production nodes to connect straight out to the Internet to download manifests and layers. This introduces several challenges: uncontrolled supply sources, download rate limits, network interruptions, bandwidth costs, credential/metadata exposure, and missing evidence of which images were approved.

A **registry mirror** and a **pull-through cache** are two mechanisms that place an internal access point between container tooling and external registries. They reduce upstream traffic and improve observability while helping organizations design control points. However, **having a cache does not mean images are safe or approved**: you must still verify digests, signatures, provenance, SBOMs, vulnerabilities, and deployment policies.

This lesson belongs to the **Protecting the Registry** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. It connects upstream image source controls during build/distribution with runtime workload protections such as Linux privilege restrictions, secrets management, Pod/Kubernetes policies, runtime monitoring, and incident response.

**After this lesson, you will be able to:**

1. Distinguish registry mirrors, pull-through caches, ordinary HTTP proxies, and internal hosted registries.
2. Design an image control flow from upstream to builders/nodes: routing, permissions, TLS, caching, and policy gates.
3. Deploy a lab Docker Distribution registry configured as a pull-through cache for public Docker Hub images.
4. Configure Docker Engine, BuildKit, and containerd according to each runtime's behavior and understand when fallback occurs.
5. Pin digests, verify signatures/attestations, and separate caches from approved image repositories.
6. Operate caches: metrics, timeouts, tag mutations, access controls, capacity, outages, and rollbacks.

### Real-World Scenario

A DevOps team runs 50 CI runners and multiple Kubernetes nodes, all pulling public base images from Docker Hub. Every pipeline run or node scale-out sends external requests. The team wants to centralize downloads through `mirror.corp.example`, reduce rate-limit errors, log image sources, and prevent production nodes from pulling unapproved images.

A sensible first step is standing up a **pull-through cache** for performance, followed by establishing an **image approval checkpoint** and blocking direct external egress. Simply adding a mirror while allowing direct fallback to Docker Hub leaves the goal of "approved sources only" unfulfilled.

## 2. Concepts to Distinguish

| Concept | How It Works | Use Case | Limitations to Understand |
| --- | --- | --- | --- |
| **Registry mirror** | Alternate registry endpoint clients/runtimes prefer when pulling | Speed up pulls, route through node-local infrastructure | Some clients fall back to upstream on error |
| **Pull-through cache** | Registry proxy fetching upstream artifacts on cache miss and caching them locally | Reduce upstream load, boost cache hits, inspect traffic | Cache misses still need upstream; does not auto-approve content |
| **Internal registry (hosted)** | Stores images pushed/imported/built by the org with dedicated namespaces and RBAC | Store release images and approved artifacts | Does not automatically fetch arbitrary external images |
| **HTTP/HTTPS proxy** | Forwards network requests, often unaware of OCI manifests/layers | General egress control | Does not inherently provide OCI registry caching/semantics |
| **Approved image allowlist** | Curated set of policy-verified digests/references | Block unreviewed images in CI/Kubernetes | Needs updating, revocation, and enforcement across points |

**A mirror is a routing concept; a pull-through cache is server-side content-caching behavior when proxying upstream.** One service can act as both the runtime-configured mirror and the server-side pull-through cache.

An image named `docker.io/library/alpine:3.21` consists of registry, repository, and tag. Tags can change over time. A digest (`sha256:...`) identifies manifest content and is better suited for locking releases, tracing scan results, and verifying provenance.

### Cache Hit/Miss Flow

~~~mermaid
sequenceDiagram
    participant N as Builder or Kubernetes node
    participant M as Internal mirror / pull-through cache
    participant U as Upstream registry
    participant S as Policy checker
    N->>M: Request manifest + layers
    alt Cache miss
        M->>U: Connect upstream via permitted egress
        U-->>M: Manifest / blob
        M->>M: Verify digest per protocol and cache
    else Cache hit
        M->>M: Look up cached artifact
    end
    M-->>N: Return manifest / layers
    N->>S: Verify digest / signature / policy
    S-->>N: Allow or deny
~~~

This is a conceptual model. Policy enforcement may sit in CI before publishing, in admission at Pod creation, or before the container runtime pulls the image. In all cases, separate **data caching** from **trust decisions**.

## 3. Threat Model: What Do Mirrors Solve and What Don't They Solve?

### 3.1. Threats Worth Addressing

- **Dependency confusion / unclear image origin:** Dockerfiles or manifests reference typosquatted namespaces, spoofed images, or unapproved tags.
- **Mutable tags:** The same tag today can resolve to a different digest tomorrow; caches may revalidate tags and shift per upstream and TTL policies.
- **Malicious or vulnerable images:** Caches faithfully store protocol-valid images containing malware or CVEs.
- **Bypass:** Runtimes skip the mirror or fall back to upstream during mirror errors, circumventing controls.
- **Credential exposure:** Proxy configs store upstream tokens or mirrors serve private artifacts to unauthorized callers.
- **TLS/MITM:** Clients reach mirrors over HTTP or trust unmanaged CAs; data and identities can be tampered with.
- **Cache poisoning/tampering:** Mirror storage is modified or lacks write restrictions, corrupting content or metadata.
- **Availability gaps:** The mirror becomes a central failure point; when upstream connectivity drops, cache misses still fail.
- **Lack of traceability:** Failure to log actual digests, upstream sources, builders/nodes, and policy check timestamps.

### 3.2. Corresponding Controls

| Concern | Primary Control | Where Mirror/Cache Helps |
| --- | --- | --- |
| Traffic and rate limits | Pull-through cache, quotas, sizing, backoff | Cuts redundant requests/layer downloads |
| Approved sources only | Registry/repository/digest allowlists, CI & admission policies, egress rules | Provides a central chokepoint, insufficient if bypassable |
| Artifact integrity | Digests and signature/attestation checks | OCI protocol uses digests; still needs separate trust policy |
| Images with CVEs | Image/SBOM scanning, patch SLAs, blocking violating digests | Provides a staging point to pair with scan/quarantine |
| Credential exposure | RBAC, short-lived tokens, vault, TLS, avoiding shared upstream creds | Mirror must protect server-side upstream credentials |
| Mirror outage | HA, cache warming, monitoring, degradation plans | Cache hits help, yet don't guarantee offline pulls for new tags |
| Hard incident forensics | Audit logs, mapping `source→digest→policy→deployment` | Centralizes logs and metadata |

**Operational takeaway:** Installing a mirror alone rarely satisfies "workloads must run only approved images". You still need reference/digest policies, artifact verification, and network/proxy/platform rules blocking direct upstream egress.

## 4. Enterprise Reference Architecture

~~~mermaid
flowchart LR
    subgraph Internal["Internal network / cluster"]
        CI["CI builder"] --> M["Mirror/Pull-through cache<br/>TLS + auth + logs"]
        NODE["Kubernetes node / CRI"] --> M
        M --> SCAN["Scan, signature, SBOM,<br/>policy decision"]
        SCAN --> A["Release registry<br/>approved images"]
        NODE --> A
    end
    M --> FW["Egress gateway<br/>upstream allowlist"]
    FW --> U["Upstream registry"]
    P["Admission / deploy policy"] --> NODE
    P --> A
~~~

The model uses two storage roles:

1. **Mirror/cache for external pulls:** Only the cache service is allowed to reach upstream; cached items may include unreviewed artifacts.
2. **Release/approved registry for production:** Holds digests that cleared policy, signature, and SBOM gates. Production nodes pull primarily from here using internal image references.

In some registry products, both roles run within one platform across distinct projects/namespaces with separate policies. Never assume the word "mirror" means cached artifacts are approved.

**Recommended standard flow:**

1. Developers declare intentional base images and versions, ideally digest-pinned.
2. CI pulls via the internal mirror/cache with TLS and auditing.
3. CI verifies source/digest, scans vulnerabilities, checks signatures/provenance, and builds or verifies SBOMs.
4. Policy-passing artifacts are *promoted* or copied by digest to the release registry.
5. Kubernetes manifests reference digests in the approved registry; admission controllers verify registry and trust attributes.
6. Nodes pull internally; runtime security continues governing executed containers.

## 5. How Registries Identify Images and Cache Implications

Consider three references:

~~~text
alpine:3.21
docker.io/library/alpine:3.21
registry.corp.example/approved/alpine@sha256:<DIGEST>
~~~

The first two can resolve to the same upstream repository when Docker defaults to Docker Hub, yet **tags** can change. The third pins an internal registry image by **digest**. `<DIGEST>` is a placeholder and must be replaced with the real manifest digest.

### Digests and Platforms

A multi-architecture image may use an **image index/manifest list** pointing to manifests for `linux/amd64`, `linux/arm64`, etc. When pinning digests, distinguish the index digest from platform-specific manifest digests. Scanning a single architecture does not protect nodes on other architectures.

~~~bash
# Inspect manifest or index to determine platforms/digests.
docker buildx imagetools inspect docker.io/library/alpine:3.21

# Pull by approved digest, substituting the real DIGEST.
docker pull docker.io/library/alpine@sha256:<DIGEST>
~~~

In shells, `<DIGEST>` is documentation notation, not valid command syntax verbatim; replace the whole placeholder without keeping angle brackets.

**A cached image is not immutable merely because it was downloaded once.** Upstream tags can change, and pull-through caches may revalidate manifests over time. For reproducible releases, pin digests and retain evaluation evidence bound to those digests.

## 6. Lab: Deploying a Pull-Through Cache for Docker Hub

This lab runs Docker Distribution Registry in **proxy** mode, caching public images from Docker Hub. It focuses on pull and storage mechanics and requires **no real credentials**. Other registry products (e.g., Harbor Proxy Cache) have separate configs and must be checked for compatibility with specific upstreams.

**Prerequisites:** Docker Engine, Docker Compose v2, container execution rights, and Internet access to Docker Hub. Run on a personal machine/test runner, never on production nodes. Bind strictly to **127.0.0.1:5000** using loopback HTTP only to avoid generating certs in the lab. Real environments require HTTPS with trusted certificates and authorization.

### 6.1. Create the Distribution Proxy Configuration

In an isolated lab folder, create `registry-config.yml`:

~~~yaml
version: 0.1
log:
  level: info
storage:
  filesystem:
    rootdirectory: /var/lib/registry
http:
  addr: :5000
proxy:
  remoteurl: https://registry-1.docker.io
~~~

Explanation:

- `storage.filesystem` stores cached data in a registry volume; never rely on ephemeral container filesystems for persistent caches.
- `proxy.remoteurl` sets the upstream Docker Hub registry endpoint.
- This config adds **no** upstream account; practice solely with public images.
- Cached data persists in the volume after container stop.
- TLS is omitted in this lab container solely because the port binds to loopback. Real deployments require TLS from clients to mirror (directly or via reverse proxy), authN/authZ, and storage protection.

Docker Distribution pull-through cache is designed primarily for Docker Hub; to proxy other registries, verify product, version, token auth, and endpoint compatibility first. Never assume changing the upstream URL works uniformly across all OCI registries.

### 6.2. Run the Registry via Docker Compose

Create `compose.yml` in the same folder:

~~~yaml
services:
  mirror:
    image: registry:2
    container_name: mirror-lab-008
    ports:
      - "127.0.0.1:5000:5000"
    volumes:
      - ./registry-config.yml:/etc/docker/registry/config.yml:ro
      - mirror-data:/var/lib/registry

volumes:
  mirror-data:
~~~

Start and check the Registry API port:

~~~bash
docker compose up -d
docker compose ps

# Registry V2 API returns a success status when available.
curl -i http://127.0.0.1:5000/v2/
~~~

Typical output is **HTTP 200** with an empty body or `{}`. If the port is occupied, change it in both Compose and check commands. Never expose the lab HTTP port to the Internet.

### 6.3. Pull an Image Through the Cache

Official Docker Hub images require the `library/` namespace when accessing the full registry API:

~~~bash
# Pass 1: mirror may need to fetch manifest/layers from Docker Hub.
docker pull 127.0.0.1:5000/library/alpine:3.21

# Inspect image and digest recorded by the client.
docker image inspect 127.0.0.1:5000/library/alpine:3.21 \
  --format '{{json .RepoDigests}}'

# Remove local tag/image so the next pull must talk to the registry.
docker image rm 127.0.0.1:5000/library/alpine:3.21

# Pass 2: cached data can be served from the mirror.
docker pull 127.0.0.1:5000/library/alpine:3.21

# Monitor requests and errors in the mirror service.
docker compose logs --tail=100 mirror
~~~

**Observations to record:** pull count, duration, mirror-to-upstream requests (if visible in logs/metrics), returned manifest digest, and latency. A faster second pull alone does not prove a cache hit: Docker Engine and networks also cache data. Measuring cache hit/miss accurately requires registry metrics/logs and storage stats, not wall-clock timing alone.

For tags, the mirror may revalidate upstream state for updates, generating external metadata requests even when layers are cached. Therefore, a **warm cache does not mean the system can pull completely offline**.

### 6.4. Test Direct Mirror Access Behavior

In this lab, referencing `127.0.0.1:5000/library/alpine:3.21` forces the Docker client to hit the mirror. Observe behavior when the mirror stops:

~~~bash
docker compose stop mirror

# Next command must contact the mirror; expected to report connection failure.
docker pull 127.0.0.1:5000/library/alpine:3.21

# Restart after negative test.
docker compose start mirror
~~~

**Note:** This test demonstrates *direct reference* behavior, not that Docker Engine or containerd `registry-mirrors` configs won't fall back upstream. Fail-closed behavior must be verified separately through egress and runtime policy tests.

### 6.5. Clean Up Lab Resources

~~~bash
# Stop the registry container and remove the compose network.
docker compose down

# Only if intentionally wiping lab cache: run ONLY inside confirmed lab directory.
docker compose down --volumes

# If the image was purely for lab use and no longer needed:
docker image rm 127.0.0.1:5000/library/alpine:3.21
~~~

Never run `docker compose down --volumes` on a shared registry: it deletes the project's named cache volume. Deleting local images does not purge artifacts cached in external registries. Verify volume and project names before cleaning up.

## 7. Configuring Docker Engine to Use a Mirror

Using direct mirror paths requires rewriting every Dockerfile and pull command. Docker Engine also supports daemon-level `registry-mirrors`, primarily for Docker Hub pulls.

Example configuration on a Linux daemon:

~~~json
{
  "registry-mirrors": [
    "https://mirror.corp.example"
  ]
}
~~~

Typically located in `/etc/docker/daemon.json` on Linux; Docker Desktop manages Engine settings via its own UI. After updating, reload/restart the daemon per your environment's procedure and verify:

~~~bash
docker info
docker pull docker.io/library/alpine:3.21
~~~

**Important notes:**

- `registry-mirrors` is a daemon setting, not a Kubernetes admission rule or firewall.
- Docker Engine mirror config applies mainly to Docker Hub and does not automatically rewrite arbitrary registries.
- Depending on client/runtime, a failing mirror can cause pulls to fall back to upstream; configuring a mirror alone does not guarantee all traffic stays on-mirror.
- Use **HTTPS** with a node-trusted certificate chain; never add `insecure-registries` for production mirrors to bypass TLS errors.
- `docker info` shows configured mirrors recognized by the daemon; proving zero bypass requires checking network egress and mirror logs.

**Stronger security setup:** Reference approved images via internal registry names and enforce outbound DNS/network rules from nodes so only the cache/registry service can reach upstream. When the mirror is unavailable, production policies should prefer fail-closed over falling back to uncontrolled Internet sources.

## 8. BuildKit/Buildx Has Its Own Builders

A common surprise: Docker daemon has a mirror configured, yet `docker buildx build` still pulls base images from upstream. This happens when the builder uses the `docker-container` driver or a remote BuildKit instance with its own registry config.

Example `buildkitd.toml` for a BuildKit builder:

~~~toml
[registry."docker.io"]
  mirrors = ["mirror.corp.example"]
~~~

Create a builder with that config:

~~~bash
docker buildx create \
  --name secure-buildkit \
  --driver docker-container \
  --buildkitd-config ./buildkitd.toml

docker buildx inspect --builder secure-buildkit --bootstrap

docker buildx build \
  --builder secure-buildkit \
  --progress=plain \
  -t app:build \
  .
~~~

With a Dockerfile:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM docker.io/library/alpine:3.21
CMD ["echo", "hello from mirror-aware builder"]
~~~

The builder must trust the mirror's CA per BuildKit/node configuration; `buildkitd.toml` above illustrates routing, not installing certificates or provisioning credentials. Docker Buildx supports adding certificates into builder configs depending on driver and version; verify TLS behavior directly.

**What to test:** Does the builder hit the mirror? When blocking direct egress to Docker Hub, do cache misses succeed through the mirror and fail cleanly when the mirror stops? Which backend logs prove requests traversed the mirror? If production requires approved images, build outputs must still undergo scanning/signing and promotion to the release registry.

Never delete or modify another team's builders for testing. Create the example builder only in isolated lab/CI environments and remove it afterward with `docker buildx rm secure-buildkit`.

## 9. Containerd and Kubernetes: Node-Level Mirrors

Kubernetes `imagePullSecrets` handles registry authentication for image references; it does not route pulls through a mirror. Mirroring depends on each node's container runtime. Clusters running containerd configure the containerd/CRI resolver according to their version.

Example `hosts.toml` for the `docker.io` namespace:

~~~toml
# Example path: /etc/containerd/certs.d/docker.io/hosts.toml
server = "https://registry-1.docker.io"

[host."https://mirror.corp.example"]
  capabilities = ["pull", "resolve"]
~~~

Meaning:

- `docker.io` is the registry namespace parsed from the image reference.
- The mirror is permitted to serve `pull` and `resolve` (manifests/tags). Never grant `push` to a read-only mirror.
- The `server` field points upstream; in this example containerd can fall back upstream if the mirror fails. This is **mirror-preferred**, not fail-closed.
- Where `hosts.toml` lives, how `config_path` is enabled, and CRI plugin structure vary across containerd versions; check your node/runtime docs and roll out through node/cluster management. Never assume copying one file works on every release.
- Mirrors require valid TLS and stable networking/DNS from every node. With a private CA, distribute the trust chain per OS and runtime requirements.

**Test on test nodes before production:** Roll out configs across the target node pool, restart runtimes if required by version docs, pull a fresh image via CRI (`crictl pull`), and verify mirror logs. Then simulate a mirror outage to see whether upstream fallback occurs. Always keep a config rollback path.

### Two Patterns for Production Kubernetes

**A. Transparent mirror:** Manifests still specify `docker.io/...`, while runtimes prefer the mirror. Convenient for legacy workloads, yet admission controllers only see upstream references; network and runtime controls are needed to block mirror bypass.

**B. Explicit internal registry:** Manifests use `registry.corp.example/approved/app@sha256:...`. Admission policies can strictly enforce registry/prefix/digest rules, simplifying provenance and release control. CI imports/promotes external images and scans/SBOMs/signs them before placing them into permitted namespaces.

Pattern B fits best whenever strict trust boundaries are required. Pattern A helps centralize caching/egress, but must never be confused with an image approval policy.

## 10. Making Caching Part of Image Policy

### 10.1. Approved Sources Inventory

Organizations should maintain a curated list covering:

- Permitted upstream registries and cache service egress routes.
- Allowed repositories or namespaces (e.g., `docker.io/library/alpine`, rather than opening an entire public registry when strict control is needed).
- Reviewed digests, owners, and business justifications.
- Scan dates, CVE findings, time-bound exceptions, and end-of-support statuses.
- Vendor or internal-pipeline signatures/attestations.
- Links to SBOMs and digest-promoted images.

**Design-level policy example:**

~~~yaml
# Illustrates internal schema; NOT a runnable admission controller policy file.
approvedImages:
  - repository: registry.corp.example/approved/alpine
    digest: sha256:REPLACE_WITH_VERIFIED_DIGEST
    platforms: ["linux/amd64", "linux/arm64"]
    status: approved
    owner: platform-security
    requireSignature: true
    requireSBOM: true
~~~

Real controllers like Kyverno/Gatekeeper require translating this intent into product-specific schemas/rules and testing admission. Never treat this snippet as a valid Kubernetes manifest.

### 10.2. CI/CD: Verify Then Promote

Typical pipeline:

~~~mermaid
flowchart TD
    A["Define upstream source and version"] --> B["Pull via internal mirror"]
    B --> C["Resolve manifest and digest"]
    C --> D["Signature/provenance verification"]
    D --> E["SBOM + vulnerability scan + policy"]
    E -->|PASS| F["Copy/promote by digest to approved registry"]
    E -->|FAIL| X["Quarantine/block, open ticket"]
    F --> G["Sign or record release evidence"]
    G --> H["Deploy by digest + admission"]
~~~

Tools may include `skopeo`, `crane`, `oras`, scanners, and signature verifiers like `cosign`; exact commands depend on registry/credentials/Sigstore and trust policies. Example digest check via Docker Buildx:

~~~bash
docker buildx imagetools inspect docker.io/library/nginx:1.27
~~~

When copying multi-platform manifests across registries, preserve the index, every child manifest, and attached artifacts (signatures/SBOMs/attestations). Never assume `docker tag; docker push` preserves multi-arch manifests and all referrers. Compare before/after digests on the actual promoted object and re-verify signatures if copying alters manifests/digests.

### 10.3. Tags, Pull Policies, and Admission

- Controlled semver tags are easier to read than `latest`, yet tags can still mutate.
- Use `@sha256:digest` to bind artifacts and verify target platforms.
- `imagePullPolicy: Always` forces runtime registry checks on container creation, yet **does not** guarantee trustworthy images or immutable tags.
- Registry-hostname allowlist policies must account for transparent mirrors: references may still read `docker.io` even though traffic hits the mirror.
- Signature verification requires managed trust roots, identities/issuers, or public keys—not merely "any signature present".

## 11. Securing the Mirror/Cache Service Itself

A mirror centralizes storage and traffic; if compromised, it can distribute bad artifacts or leak internal repository patterns.

### 11.1. Access Control and Credentials

- **Client→mirror:** TLS, auth if non-public, read-only permissions for consumers, separated admin/delete roles.
- **Mirror→upstream:** Egress limited strictly to allowed domains/endpoints. Store upstream credentials in a secret manager with least privilege, rotation, and zero plaintext in Git/manifests.
- **CI and nodes:** Separate pull tokens per environment with minimal permissions; production nodes must have zero push rights to caches/releases.
- **Private upstream repos:** Never cache and serve private artifacts to all internal clients just because the proxy authenticated upstream via one shared account. Ensure clients see only authorized repositories, separating projects/caches per tenant or using RBAC-capable registries.
- **Auditing:** Record repository, digest, status, latency, account/identity, source IP, and cache hit/miss where supported; never log tokens, `Authorization` headers, or secrets.

### 11.2. Networking and TLS

- Host mirrors on internal networks with valid TLS certificates; protect server private keys and CA chains.
- Restrict inbound access strictly to authorized nodes/runners; restrict mirror outbound egress strictly to approved upstreams.
- Enforce DNS/egress policies so production nodes cannot bypass the mirror directly to public registries.
- Decide explicitly on fallback vs. fail-closed. Strict compliance favors fail-closed, paired with HA and incident playbooks to avoid outages.
- Never disable TLS checks, skip hostname validation, or add `insecure-registries` in production as a quick fix.
- Consider mTLS or identity-aware proxies in sensitive multi-tenant environments.

### 11.3. Storage, Availability, and Integrity

- Secure cache backend storage: encryption at rest if required, ACLs, restricted deletion, backups, and config change control.
- Monitor capacity, GC, logs, upstream errors, manifest resolution latency, and layer download latency.
- Design HA per product architecture: never point multiple instances at a shared filesystem lacking synchronized locking.
- Separate cached blobs/manifests from approved release data; never clear caches by wiping production release registries.
- Plan upgrades while checking Registry HTTP API v2, OCI artifacts/referrers, and upstream compatibility.

## 12. Verifying Mirrors Cannot Be Bypassed

A mirror merely "working" is insufficient. Test routing, security enforcement, and failure behavior.

| Scenario | How to Test | Pass Criteria |
| --- | --- | --- |
| Cache miss | Pull an uncached digest from a test environment | Mirror hits approved upstream, caches, and returns valid manifest/layers |
| Cache hit | Repeat the pull via the mirror | Data served efficiently; metrics/logs confirm cache activity |
| DNS/TLS | Inspect certificate and host from runners/nodes | Valid certificate without disabling TLS |
| Upstream bypass | Block direct egress from a test node while keeping mirror egress | Node pulls strictly through mirror; zero direct upstream requests |
| Mirror outage | Stop mirror in a controlled test | Matches policy: documented fail-closed or fallback behavior |
| Tag change | Use a test repository with a mutable tag | Detects new digest and re-triggers policy gates |
| Blocked digest | Flag a digest as violating policy in a test | CI/admission blocks it even when cached |
| Multi-platform | Pull on both amd64 and arm64 nodes | Right index/manifests returned; policy covers both |
| Credentials | Use an under-privileged identity | Mirror/release registry denies access; logs hide tokens |
| Cache expiration | Simulate TTL/GC in a lab environment | Cache miss observed and recovers cleanly |

**Never run abrupt firewall experiments on production cluster nodes.** Use lab namespaces/nodes, staging environments, or approved change windows, recording actual network impact.

### Anti-Bypass Verification Procedure

1. Record image names/references in Dockerfiles or Pod manifests and identify exact active runtimes/drivers.
2. Verify clients/nodes resolve internal DNS/TLS endpoints.
3. Watch mirror access logs/metrics while pulling an *uncached* image.
4. Watch node or egress gateway traffic: zero direct upstream connections when policy forbids them.
5. Temporarily take the mirror down in staging and verify whether runtimes fall back unexpectedly.
6. Verify admission/policies reject non-compliant digests even when blobs sit in the mirror cache.
7. Document PASS/FAIL outcomes, configs, timestamps, owners, and remediation plans.

Seeing `Registry Mirrors` in `docker info` alone never proves all builders and Kubernetes nodes are protected.

## 13. Common Troubleshooting

| Symptom | Possible Causes | How to Inspect |
| --- | --- | --- |
| `docker pull` still hits Docker Hub | Mirror set on wrong daemon, separate builder, fallback, or non-Docker-Hub image | Check daemon/BuildKit driver, endpoints, egress, and mirror logs |
| Pull reports `x509: certificate signed by unknown authority` | Mirror CA untrusted | Install CA in the exact daemon/runtime; inspect chain/hostname |
| Mirror returns `401 Unauthorized` | Missing client or upstream token/credentials, or wrong RBAC | Inspect auth flow and permissions; never log tokens |
| Mirror returns `429 Too Many Requests` | Upstream rate limits or cold cache | Check upstream logs/quotas, throttle bursts, consider policy-driven pre-warming |
| Pulling tag yields different digest than last time | Mutable tag, cache revalidated upstream, or different mirror | Pin digests and check manifests/sources |
| Multi-arch image fails on one node | Single-platform artifact only, or copy dropped image index | Inspect manifest index across all platforms; use index-preserving copy tools |
| Warm cache fails offline pulls | Tags require revalidation, missing blobs/platforms, or purged by GC | Verify digests, TTLs, artifact completeness, and offline strategy |
| Mirror disk full | Unbounded cache growth/retention or uncollected blobs | Audit storage and run product-supported GC/retention |
| Image scan PASS, deploy blocked | Divergent trust policies, changed digest, signature mismatch | Compare digests, scan timestamps, and issuers/identities |
| Nodes pull from the wrong registry | `hosts.toml`/CRI config missing on some nodes | Check `config_path`, runtime versions, and rolling node updates |

**Diagnose by layer:** client/daemon → DNS/TLS → mirror auth → cache storage → upstream auth/egress → manifest/platform → policy/scanner. Avoid disabling TLS or opening wide outbound access before pinpointing the failing layer.

## 14. Responding When a Malicious Image Is Cached

If a malicious or critically vulnerable digest lands in the mirror, clearing the cache is insufficient. Nodes may already have pulled and started running it.

1. **Scope:** Identify the image reference, real digest, related manifests/indexes/platforms, cache fetch time, builders/CI jobs, and affected Pods/nodes.
2. **Halt further distribution:** Block the digest/repository in policy, quarantine in registries, and restrict upstream access if needed.
3. **Assess workloads:** Inspect Deployments and `imageID`s across Pods/container runtimes to locate every running instance.
4. **Replace the artifact:** Build/promote a patched image with SBOM, signatures, and passing policies; roll out per workflow.
5. **Purge copies:** Handle local/remote blobs/tags/caches per registry mechanisms, GC, backups, and TTLs—accounting for node caches and other systems.
6. **Inspect runtime:** Check anomalous events, ServiceAccount permissions, exposed secrets, network activity, logs, and exploitation indicators.
7. **Lessons learned:** Update digest allowlists, scan rules, tag policies, revalidation windows, and bypass test cases.

**Illustration:** An `nginx:1.27` image was cached last week; later the upstream tag moved. A fresh build using the tag pulls a new digest. If the pipeline checks only the tag name without checking digest/signatures, build outputs change silently. The right workflow pins approved digests, re-scans, and promotes only policy-compliant artifacts.

## 15. Capstone Exercise for Platform Security Teams

**Prompt:** A Kubernetes cluster and CI runners currently pull `docker.io/library/alpine` and `docker.io/library/nginx` directly. The company wants to centralize outbound traffic, restrict production registries, and retain evidence that release images passed inspection.

In a lab/staging environment:

1. **Map current flows:** Who pulls images, from where, using which runtimes, over which egress paths, and with which credentials?
2. **Stand up a cache:** Use the Docker Distribution lab in Section 6; demonstrate pulling through `127.0.0.1:5000/library/alpine:3.21` and inspect logs.
3. **Route builders:** Write `buildkitd.toml` for a test `docker-container` builder; prove `FROM docker.io/library/alpine:3.21` uses the expected mirror.
4. **Design Kubernetes controls:** Contrast containerd transparent mirrors with explicit approved registries; choose the production option meeting fail-closed requirements.
5. **Pin content:** Capture real digests of a multi-arch image, record platforms, and simulate scan/signature/SBOM checks and promotion gates.
6. **Negative tests:** Flag a digest as policy-denied and prove it stays blocked even when cached. Simulate a mirror outage in staging.
7. **Operations proposal:** Define owners, metrics, SLOs, storage sizing, TTLs, retention/GC, backups, and upstream outage recovery.

### Acceptance Criteria Table

| Criterion | Required Evidence |
| --- | --- |
| Mirror serves valid images | Pull outputs and mirror logs/configs |
| No production HTTP | TLS/certificate architecture, ACLs, egress policies |
| Bypass prevented | Egress/fallback test results from test nodes/builders |
| Immutable artifacts | Digests, index/platforms, and upstream mappings |
| Policy separated from cache | Rules blocking violating images and negative test outputs |
| SBOM/scans/signatures | Digest-bound inspection records and update workflows |
| Stable operations | Docs for cache sizing, metrics, alerts, GC/retention, incident plans |

### Self-Check Questions

1. Does configuring mirrors in `daemon.json` automatically make all `docker buildx` builders and Kubernetes nodes use the mirror? Why or why not?
2. Why doesn't a pull-through cache with a high cache-hit ratio guarantee offline operation?
3. Why must `registry.corp.example/cache/alpine:3.21` still be scanned and verified despite living on an internal registry?
4. When manifests use tags, what risks arise if upstream tags change? What parts do digests solve?
5. If nodes can still reach `registry-1.docker.io`, what can happen when the mirror goes down?
6. When deploying across multi-architecture clusters, what else needs checking beyond whether the image runs on an amd64 machine?
7. Why doesn't deleting blobs from the cache stop Pods already running vulnerable images?

## 16. Implementation and Operations Checklist

### Design

- [ ] Approved upstreams, repositories, and image digests listed with clear owners.
- [ ] Transparent mirror vs. approved registry model selected per control requirements.
- [ ] Anti-bypass controls, DNS, TLS, and fail-closed/fallback behavior designed.
- [ ] Production, staging, pull caches, and release registries separated as needed.
- [ ] Read, write, admin permissions and identities defined across clients/mirrors/upstreams.

### CI and Supply Chain

- [ ] Docker Engine, BuildKit builders, and Kubernetes runtimes configured and verified separately.
- [ ] Dockerfiles and Kubernetes manifests use verified digests at release points.
- [ ] Vulnerability scanning, signature/provenance verification, and SBOMs run by digest.
- [ ] Promotion pipelines preserve multi-platform manifests and linked artifacts.
- [ ] Admission/policies block unapproved images even when already cached.

### Operations

- [ ] Cache hit/miss, storage, HTTP errors, upstream rate limits, and latency monitored.
- [ ] Upstream credentials kept in secret managers with scoped, lifecycle-managed tokens.
- [ ] Mirrors use valid HTTPS/CAs with secret-free, retention-bound audit logs.
- [ ] Retention and GC tested on cache data; backups/HA fit product semantics.
- [ ] Incident procedures exist for mirror outages, tag shifts, critical CVEs, and revoked digests.
- [ ] Negative tests prove fallback/egress match policy on both builders and nodes.

## 17. Key Takeaways

- **Registry mirrors** handle routing; **pull-through caches** store downloaded content. Neither makes an image trustworthy on its own.
- Controlling external images requires **TLS + RBAC + auditing + egress controls + digest/signature/SBOM/scan policies**, not just pointing to one endpoint.
- Docker Engine, BuildKit, and containerd configure mirrors differently; always test each builder/node type actually in use.
- Tags can change and caches can serve different versions over time; use **digests** backed by inspection evidence to lock releases.
- Cached data, release images, logs, and node-local stores have distinct lifecycles. During incidents, halt distribution, replace workloads, and address copies across the entire system.
