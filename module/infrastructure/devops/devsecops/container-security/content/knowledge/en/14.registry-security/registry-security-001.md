# Registry Architecture and Trust Boundaries During Push and Pull

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Container security from image design, building, vulnerability scanning, SBOM generation, and distribution through registries to running workloads; combined with secrets management, Linux privilege restriction, Pod/Kubernetes policies, runtime monitoring, and incident response.  
> **Chapter:** Protecting the Registry.  
> **Topic:** OCI/container image registry architecture and **trust boundaries** during push, pull, tag resolution, authentication, authorization, content verification, and delivering artifacts to the execution environment.  
> **Lab Scope:** Analyzing the CI → registry → Kubernetes node flow, building a permission matrix, verifying digests, and checking distribution policies. All `example.invalid` hosts, image digest placeholders, and identities in this lesson are **simulated**, not usable endpoints or credentials.

## 1. Introduction: Is an Image That Pulled Successfully Trustworthy?

A development team builds an order service in CI and pushes the image `registry.example.invalid/team/orders:stable` to a private registry. The Kubernetes Deployment also uses the `stable` tag. Everything looks right: CI is green, the registry requires login, and Pods pull the image successfully.

One day later, an experimental build job reuses overly broad push permissions and assigns the `stable` tag to an untested image. New Pods start up with different content; the system still reports "pull successful". The scanner previously scanned the old image, while the signature and SBOM were stored against a digest that no one compared against the actual running image.

An incident does not necessarily require compromising the registry. It only takes one **misunderstood permission boundary or identity**:

- Push permission to a repository does not equate to permission to release a build trusted by production.
- The `stable` tag is a mutable reference if registry settings/policies allow it.
- A successful login only indicates the caller was granted operations on the repository according to authorization; it does not prove the artifact was built from reviewed source code.
- A digest identifies content, but does not by itself prove the content came from a trusted publisher.
- Kubernetes pulling an image is an operation of the **node/container runtime**, not evidence that admission verified its origin.
- A registry mirror/cache may sit between the node and upstream; the physical access path may differ from the image name in the PodSpec.
- A newly signed image is not automatically safe if the organization does not verify the signature, signer identity, and policy against the exact digest.

**Learning objective:** Understand the registry as a content-addressable distribution service with multiple security planes, and precisely determine **who trusts whom, what is trusted, through what evidence, and at which stage**.

### 1.1. Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish between an OCI registry, repository, tag, manifest, index, layer blob, and digest.
2. Diagram the push/pull flow along with actors: developer/CI, builder, auth service, registry, object store, mirror, admission controller, kubelet, CRI runtime, and Pod.
3. Explain the HTTP Registry API v2/OCI Distribution: `/v2/`, Bearer challenge, token scopes, blob uploads, and manifest downloads.
4. Identify boundaries across **identity, authorization, content integrity, provenance, network, runtime, and organizational trust**.
5. Design push credentials separated from pull credentials, and publisher roles separated from builders and registry administrators.
6. Distinguish TLS server authentication, repository authentication, image digest verification, and signature/provenance verification.
7. Assess risks of mutable tags, name confusion, cross-repo blob access, retention, mirrors/caches, and multi-architecture images.
8. Interpret how Kubernetes pulls images and the effects/limitations of `imagePullSecrets`, ServiceAccount, admission, and `imagePullPolicy`.
9. Design a pipeline for build → scan/SBOM → sign/attest → promote → deploy → verify by digest.
10. Perform read-only observation labs, threat modeling, ACL design, and handling registry/CI abuse scenarios.

## 2. What Problem Does a Registry Solve in the Container Supply Chain?

A registry is the point for **storing and distributing** images/artifacts. In the common OCI ecosystem, an application produces an image consisting of metadata and filesystem content; the image is pushed to a repository; and execution machines with appropriate permissions and connectivity download the required components to create containers.

A registry can be public, internal, managed cloud, self-hosted, or a proxy/mirror. Features such as scanning, tag immutability, signing enforcement, replication, quarantine, and retention are **not inherently present or enabled by default** in every product.

### 2.1. Why Is the Registry a Critical Security Boundary?

A registry connects multiple trust domains:

- **Build domain:** Runs Dockerfiles, install scripts, and dependency resolution; carries risks of untrusted inputs.
- **Publishing domain:** Holds permission to write artifacts/tags/metadata to repositories.
- **Registry storage domain:** Maintains blobs/manifests and controls access permissions.
- **Promotion domain:** Decides which digests qualify for production.
- **Deployment domain:** Kubernetes admission/CI GitOps decides which workloads are deployed.
- **Runtime domain:** Node/container runtime pulls images and executes workloads.
- **Evidence domain:** Scanner/SBOM, signatures, provenance, audit events, and policy decisions.

If all domains share a single account with admin permissions, a compromised build could overwrite releases and simultaneously delete audit evidence.

### 2.2. Do Not Confuse the Registry with Runtime

The registry does not directly run application processes. A finding detected in the registry catalog is data about a stored artifact; a running workload requires identifying the actual **image digest** and runtime configuration. A registry may contain old images that are no longer deployed, while nodes may still run cached images no longer present under the latest tag.

## 3. Overall Architecture Diagram: Three Planes and Data Flows

```mermaid
flowchart LR
    subgraph Build["Build and publishing"]
      Dev["Source repo / review"]
      CI["CI builder"]
      QA["Scan, SBOM, tests"]
      Sign["Signer / attestations"]
    end
    subgraph Dist["Distribution"]
      Auth["Auth/token service"]
      Reg["OCI registry API"]
      Obj["Blob/object storage"]
      Mirror["Mirror/cache optional"]
    end
    subgraph Run["Deployment & runtime"]
      Gate["Admission / policy"]
      Kube["Kubelet/CRI runtime"]
      App["Container workload"]
    end
    Dev --> CI --> QA --> Sign
    Sign -->|"Push manifest/blobs; scoped credential"| Reg
    Reg <-->|"Bearer challenge/token validation"| Auth
    Reg <--> Obj
    Reg <-->|"Sync/proxy per policy"| Mirror
    QA -. "SBOM/scan evidence" .-> Gate
    Sign -. "Digest/signature/provenance" .-> Gate
    Gate -->|"Accepted PodSpec"| Kube
    Kube -->|"pull; node identity / pull credential"| Reg
    Kube -. "or approved mirror" .-> Mirror
    Kube --> App
```

The diagram describes logical roles; real deployments may share API/auth services, managed object stores, reverse proxies, or other components. **Do not assume** network traffic between all components travels directly; redirects, CDNs, proxies, and private endpoints can change network paths.

### 3.1. Control Plane and Data Plane

- **Registry control plane:** Authentication, token issuance, policies, repository metadata, tags, ACLs, retention, audit, administrative APIs.
- **Data plane:** Blobs, manifest/index bytes, layer downloads/uploads, object storage/CDN.
- **Deployment control plane:** Kubernetes API, admission policy, CI/GitOps, and approvals.
- **Runtime data plane:** Nodes pulling layers, unpacking into snapshotter/content stores, and running containers.

Permission to "read the catalog" does not necessarily equal permission to "pull every repository"; it depends on the registry/auth API design. Authorization must apply to the exact operation and resource, not just verify HTTPS connectivity.

## 4. OCI Image Components: What Is Actually Pushed?

An OCI/Docker-compatible image typically consists of a **manifest**, a **config blob**, and **filesystem layer blobs**. Multi-architecture images may add an **image index/manifest list** pointing to each platform image.

| Component | What Does It Contain? | Security Significance |
|---|---|---|
| **Layer blob** | Filesystem changes, usually compressed | May contain application files, binaries, or accidentally embedded secrets |
| **Image config** | Entrypoint, CMD, ENV, user, history, and rootfs descriptors | Requires inspecting settings and permissions; image config can expose metadata/secrets |
| **Image manifest** | Descriptors pointing to the config and layers of a single image | The manifest digest identifies the JSON manifest bytes |
| **Image index** | List of manifests by platform/variant and descriptors | Multi-platform/subject must be considered for signing and scanning |
| **Tag** | Reference name inside a repository pointing to a manifest/index | Can be moved depending on policy; not a content identity |
| **Digest** | Content hash of a blob/manifest/index | Verifies byte integrity; does not by itself prove the publisher |

### 4.1. Simulated Structure Example

```text
registry.example.invalid/platform/orders:release-2026-12
             └── tag resolves → index@sha256:<index-digest>
                                  ├── linux/amd64 → manifest@sha256:<amd64-digest>
                                  │                ├── config@sha256:<config>
                                  │                └── layers@sha256:<blob-...>
                                  └── linux/arm64 → manifest@sha256:<arm64-digest>
                                                   ├── config@sha256:<config>
                                                   └── layers@sha256:<blob-...>
```

All `<...>` are placeholders only. A single-platform build may reference a manifest directly instead of an index.

### 4.2. Content-Addressable Is Not Authorization

Knowing a layer's digest does not mean the caller is allowed to download that layer. The registry must enforce repository scope and access permissions per the API/implementation. Conversely, having pull permission on one repo does not mean permission to read every private repository sharing the same object storage.

### 4.3. "Deleting a File in a Later Layer" Can Still Expose Secrets

A credential file that is `COPY`ed or created in an earlier layer and then removed with `RUN rm` in a later layer may still reside in the older layer's blob and be extracted by anyone with pull access. Do not use Docker images to transport runtime secrets; provide them via a secret manager/CSI/Kubernetes per policy and rotate them if exposed.

## 5. Repository, Namespace, Tag, and Digest: Four Things Often Conflated

Typical image references:

```text
registry.example.invalid/team/orders:1.4.2
registry.example.invalid/team/orders@sha256:<verified-manifest-digest>
```

- **Registry hostname:** Distribution endpoint resolver/organization.
- **Repository name:** `team/orders`; paths may be used to group resources.
- **Tag:** `1.4.2`, `latest`, `stable`, or a name assigned by the organization.
- **Digest:** Hashed content identity of the manifest/index.

### 5.1. Do Namespaces Automatically Create Authorization Boundaries?

You cannot assume paths `teamA/foo` and `teamB/bar` are automatically isolated just because their names differ. Registry IAM/ACLs must actually enforce who can `pull`, `push`, delete, retag, modify policies, or administer credentials.

### 5.2. Tag Immutability

Some registries support rules preventing tag overwrites in selected repositories/channels. That is a **policy the platform must enable and verify**, not a universal property of all tags. Even a locked tag still requires provenance of the bytes it points to and control over who creates the tag initially.

### 5.3. Digest Pinning

`image@sha256:...` prevents a tag from being moved to different content between review and deployment. However, an image digest does not confirm **who built it** or **which source commit was used**; signature/provenance verification and trusted publishers are needed.

### 5.4. Multi-Arch

A tag can point to an OCI index containing multiple platform images. A Linux/AMD64 node and an ARM64 node may download **different child manifests**, while sharing the same top-level index digest.

Scanning/signing policies must specify whether they check the top-level index, each child manifest, or both. A security exception for a package on amd64 does not automatically apply to arm64.

## 6. What Steps Make Up a Real Push Flow?

From a logical perspective, a push is not an operation of "uploading a single tar file":

1. The CI/build client has the image/config/layer descriptors to publish.
2. The client connects to the registry endpoint over TLS and discovers `/v2/`.
3. The registry requires authentication/authorization if the repository is not public.
4. The client obtains or presents an appropriately scoped credential/token.
5. The client checks whether blobs already exist; uploads missing blobs per the API.
6. The registry receives/completes the upload and verifies the digest per protocol/implementation.
7. The client pushes the manifest/index referencing the valid blobs.
8. The client may create/update a tag according to ACLs and policies.
9. The registry stores metadata and blob data in a backend/storage with its own permissions.
10. The publisher records the digest, along with scan/SBOM/signing evidence and the release decision.

```mermaid
sequenceDiagram
    participant CI as CI Publisher
    participant Reg as Registry API
    participant Token as Auth/Token Service
    participant Store as Blob Storage
    CI->>Reg: GET /v2/ (TLS)
    Reg-->>CI: 401 WWW-Authenticate Bearer challenge
    CI->>Token: Get token for repository:team/orders:push,pull
    Token-->>CI: Short-lived scoped token
    CI->>Reg: HEAD blob (authorized)
    Reg-->>CI: Missing/existing blob
    CI->>Reg: POST/PATCH/PUT upload blob as required
    Reg->>Store: Store/deduplicate blob under policy
    CI->>Reg: PUT image manifest/index and update tag
    Reg-->>CI: Manifest digest / response
    Note over CI,Reg: Scan/approval/signature gates live in pipeline/policy, not guaranteed by HTTP push alone
```

### 6.1. Why Does Push Often Need Both `pull` and `push`?

Some clients/workflows check if blobs exist (`HEAD`), import caches, or mount blobs, so they may need read permission alongside write permission. However, **do not grant wildcard admin** just to avoid permission errors; inspect the actual scopes required by the registry/client.

### 6.2. Cross-Repository Blob Mount

The OCI Distribution/Docker Registry HTTP API can support mounting existing blobs from another repository to reduce uploads. This is a scenario where ACLs must be enforced properly: a caller must not use mounting as a bypass to read private blobs. **Do not assume** every registry supports mounting or uses the same permission model; test against the specific product.

### 6.3. The Registry Does Not Review Your Dockerfile

The registry accepting a protocol-valid image manifest does not mean it automatically reviews Dockerfiles, code dependencies, secrets in layers, or vulnerabilities. **Allowing publishing** requires scan/approval and publisher trust outside the transport protocol, or dedicated policies integrated with the registry.

## 7. What Steps Make Up a Real Pull Flow?

A machine/node receiving an image reference needs to:

1. Determine the registry and repository based on the image reference and proxy/mirror configuration.
2. Authenticate with the registry endpoint, receive a challenge, and obtain an appropriate token.
3. Resolve the tag to a manifest/index, or request an exact digest.
4. Select the platform-specific manifest when the index contains multiple platforms.
5. Fetch config and layers by digests, leveraging content cache if applicable.
6. Verify content integrity against descriptors/digests per implementation.
7. Unpack into a snapshot/root filesystem and use the appropriate config to launch the process.
8. If additional policies apply, verify signature/attestation/SBOM/trust before the workload is allowed to run at the corresponding enforcement point.

```mermaid
sequenceDiagram
    participant Node as Kubelet/CRI
    participant Reg as Registry API
    participant Token as Auth Service
    participant CDN as Storage/CDN optional
    Node->>Reg: GET /v2/<repo>/manifests/<tag-or-digest>
    Reg-->>Node: Auth challenge if required
    Node->>Token: Request scoped pull token
    Token-->>Node: Token subject to auth policy
    Node->>Reg: GET manifest/index with pull token
    Reg-->>Node: Descriptors + digests
    Node->>Reg: GET layer blobs (if not cached)
    Reg-->>Node: Blob content or redirect to controlled storage
    Node->>CDN: Follow verified/authorized redirect if supplied
    CDN-->>Node: Blob bytes
    Node->>Node: Check digests, unpack and start via CRI
```

### 7.1. Whose Action Is a Pull in Kubernetes?

The kubelet on the node works with the CRI/container runtime to ensure the image is available. **The Pod application does not necessarily receive the image pull token**; kubelet/runtime may use credentials from `imagePullSecrets`, node-level credential providers, or configured cloud-specific mechanisms.

This differs from an app container using a secret to call business APIs. Do not conflate image pull identity with runtime application identity.

### 7.2. What Does Caching Mean?

Blobs already in the node content store may not need to be re-downloaded. Caching helps performance but creates points that require verification: tag resolution, pull policy, local bytes, credential/token validity, and consistency across nodes.

A Pod running an old image may continue running after a registry tag changes; **a new registry push does not automatically trigger a rolling restart of every Pod**.

## 8. Registry HTTP API and Distinguishing 401 from Security Errors

Docker Registry HTTP API V2/OCI Distribution typically uses the `/v2/` endpoint for protocol discovery. For an authenticated registry, an unauthenticated request may receive:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="https://auth.example.invalid/token",service="registry.example.invalid",scope="repository:team/orders:pull"
```

This is an **illustrative HTTP header example**, not a live endpoint. For different requests, the scope may vary and not every challenge contains all the same fields. A public registry may allow certain requests without auth.

### 8.1. Meaning of the Challenge

- **Realm:** Address of the token service the client will contact according to the auth mechanism.
- **Service:** Identifier of the service the token is intended for.
- **Scope:** Action on the repository, such as `repository:team/orders:pull`.
- **Bearer token:** Client presents a token with a scope and lifetime accepted by the registry.

The token service validates identity/context and issues a token per policy; the registry validates the token and authorization matching the request.

### 8.2. TLS Must Be Protected on Both Paths

Even when the registry API is protected by HTTPS, the client may contact a **token service** and receive a **redirect to blob storage/CDN**. Every endpoint in the flow must use proper TLS/CA verification and be allowlisted by architecture; do not disable certificate verification due to proxy errors.

### 8.3. HTTP Status Codes to Understand

| Result | What Might It Mean? | What Not to Assume |
|---|---|---|
| `401 Unauthorized` | Unauthenticated, invalid/expired token, or valid challenge | Registry is definitely broken |
| `403 Forbidden` | Identified, but action denied by policy, depending on implementation | Just add an admin token |
| `404 Not Found` | Repo/tag/blob does not exist **or** server hides unauthorized resources | Proof that the artifact does not exist |
| `429 Too Many Requests` | Rate limiting/quota | System is compromised |
| `5xx` | Registry/backend/proxy error | Bypass TLS or switch to another public registry immediately |

Status codes are **investigation indicators**, insufficient to pinpoint the exact cause without logs from the token service, registry, and client.

### 8.4. Example Endpoint Check Without Secrets

```bash
# Example only; example.invalid has no real service.
# A private registry returning 401 + WWW-Authenticate is normal.
curl --head --fail-with-body https://registry.example.invalid/v2/
```

`curl --fail-with-body` may return a non-zero exit code on HTTP 401, and not all older curl versions support this flag. When you only want to inspect headers, use a check appropriate to your tool version and organizational policies; do not put real tokens in URLs or command logs.

## 9. Authentication vs. Authorization: Who Is Doing What?

**Authentication (AuthN):** Who is the principal, or does it hold credentials trusted by the issuer?

**Authorization (AuthZ):** Which operations is that principal allowed to perform on repositories, tags, metadata, artifacts, or administrative resources?

### 9.1. Example IAM Matrix

| Principal | Pull | Push | Retag/promote | Delete | Admin |
|---|---:|---:|---:|---:|---:|
| Untrusted PR job | Allowed public/mirror repos | No | No | No | No |
| Protected CI builder | Dependencies needed for build | Specific staging/quarantine repo | Cannot self-promote to production | No | No |
| Publisher job | Read needed source artifacts | Project release repo | Yes, per approval and policy | No by default | No |
| Kubernetes runtime node | Pull approved images only | No | No | No | No |
| Scanner | Pull artifacts needing scan | No | No | No | No |
| Retention/GC service | Per task | Per task | Possibly no | Yes per policy | Separate restricted perms |
| Registry admin | Per ops permissions | Per ops permissions | Per change policy | Restricted/2-person when needed | Dedicated admins only |

This is a **design pattern**, not the default permissions of any specific registry. Depending on the product, `push` may imply tag modification rights, so the table cannot be implemented directly if the product does not support that granularity; in that case, separate repositories/channels and pipeline gates must be used.

### 9.2. What Happens with an Account Having Broad Push Permissions?

If any CI job can push to `production/orders`, an unreviewed job or malicious dependency can publish an image under a release tag. Even if the application runs as non-root, the problem has already occurred **before runtime**: an unauthorized artifact is allowed to run from the wrong source.

### 9.3. Admin Is Not a Deploy Credential

Registry admin is needed for configuring IAM/replication/storage/policies and should not appear in Kubernetes `imagePullSecrets` or CI build jobs. Separate break-glass access, use approvals and audits, and establish dedicated roles for publishers and pullers.

### 9.4. Repository Paths Can Cause Name Confusion

Repositories like `team/payments`, `teams/payments`, and `team/payments-test` can cause confusion. Admission policies should evaluate full identities and digests, not just image name suffixes. Registry ACLs and naming conventions also help reduce typosquatting/namespace confusion.

## 10. Human Credentials, Robot Tokens, and Workload Identity

Common authentication sources:

- Developer SSO/OIDC with personal login permissions and auditing.
- **Robot/service accounts** for CI or mirroring, restricted by repository and duration.
- Short-lived tokens issued after OIDC federation for protected publishers.
- Kubernetes `imagePullSecrets` or node credential providers.
- Cloud-managed registry IAM integration.
- Automation identities for scanning, signing, replication, and deletion.

### 10.1. Prefer Short-Lived Credentials

If CI can exchange an OIDC identity for a short-lived registry credential with proper audience/subject/branch policies, this reduces storing long-lived passwords. However, it **does not protect you** if untrusted jobs are allowed to assume the same publisher role.

### 10.2. Separate Push and Pull

- **Push identity** can modify distribution state and is therefore highly sensitive.
- **Pull identity** primarily permits reading artifacts; still carries risks of exposing source code, private binaries, or embedded secrets.
- **Signer identity** attests origin/approval under signature policy; not synonymous with a publisher credential.
- **Promoter identity** can create release references trusted by production; should be separated from the builder when the threat model requires it.

### 10.3. Narrow Scope by Environment

Do not use the same robot token with `production/*` permissions across dev, staging, fork PRs, and production. Partition by project/namespace, environment, and action. If a provider does not support fine-grained permissions, consider repository/tenant separation or a token broker.

## 11. TLS, CA, Reverse Proxy, and Network Boundaries

All critical connections should be protected with TLS per policy:

- Client → registry API.
- Client → token service.
- Registry → object storage/backend (if networked).
- Client → blob redirect/CDN or cache.
- Registry replication → target registry.
- CI signing/attestation → registry/evidence service.

### 11.1. HTTPS Is Necessary, Not Sufficient

TLS verifies server identity and protects the connection. It **does not** by itself verify that a manifest was built from reviewed source, that packages have no CVEs, or that a maintainer account was not compromised.

### 11.2. Registry Mirrors Can Change the Trust Endpoint

A node may think it is pulling `registry.vendor.invalid/platform/base@sha256:...`, while registry configuration redirects requests through an internal mirror. You need to know:

- Which upstream source is the mirror proxying from?
- How are TLS/CAs verified for both the mirror and upstream?
- Which repos are mirrored?
- Does the cache preserve immutable blobs matching the exact digest?
- Does the mirror allow writing/overriding content or tag mappings outside policy?
- Can requests be audited back to the node/job?

### 11.3. Do Not Disable TLS to Fix Build Errors

"Insecure registries", skipping certificate verification, or falling back to plain HTTP may be acceptable in an isolated lab under special policy, **not as a production pattern**. When CA errors occur, inspect the trust store of the exact process: Docker client/daemon, containerd, buildkitd, registry mirror, or webhook.

### 11.4. Control Egress to Real Endpoints

Registry image pulls may access a token realm, redirects to storage/CDN, and DNS. Allowlisting only `registry.example.invalid` may cause pulls to fail if the architecture uses other endpoints. Open only the specific approved endpoints, rather than opening the entire Internet to nodes just because of HTTP timeouts.

## 12. Object Storage, CDN, Redirects, and Blob Access Control

Many registries do not store every layer directly in the registry API application, instead using object storage/CDN. A registry may return a redirect with a signed/time-limited URL to the blob.

### 12.1. Boundaries to Maintain

- The registry enforces AuthN/AuthZ and only issues blob download paths when the caller is authorized.
- The storage bucket should not be completely public just because the registry requires pull auth.
- Pre-signed URLs should not have overly broad permissions or excessive lifetimes.
- Query parameters containing tokens/signatures must be protected in logs, tracing, referers, and support tickets.
- Redirect paths must use TLS and host allowlists per policy.
- Blob integrity is verified via digest; if a CDN returns wrong bytes, a compliant client must detect the mismatch.

### 12.2. Storage Optimization Does Not Mean Shared Read Access

Blob deduplication by digest saves space across repositories; **authorization must remain scoped by repository/resource**. Do not allow cross-repository mounting, blob existence probes, or URL reuse to become a way to read unauthorized private packages.

### 12.3. Delete, Garbage Collection, and Retention

Deleting a tag usually does not mean layer data disappears immediately. A blob may be referenced by multiple manifests/tags, and GC/retention have vendor-specific semantics. Incident response procedures must understand:

- Does deleting a tag revoke download access by digest?
- Where else are manifests still referenced?
- Do registry caches, replicas, and node content stores still hold copies?
- Are there legal holds/retentions in place?
- Does GC run periodically or require privileged operations?

Do not declare an exposed secret/image "deleted everywhere" simply because a tag delete operation succeeded.

## 13. Tag and Release Versioning Policies

### 13.1. Tag Categories to Classify

| Type | Example | Recommended Policy |
|---|---|---|
| Dev/testing | `dev-<commit>` | Short TTL, restricted write access, no production deploy |
| Immutable build ref | `build-20261214-001` | No overwrites, traceable to source commit/CI |
| Release version | `v2.4.1` | Signed/promoted, tag immutability if available |
| Moving channel | `stable`, `production` | Only promoter allowed to change, audited/approved |
| Floating default | `latest` | Do not use as sole identity for prod |

Tag names are a **convention**, not self-enforcing. Apply ACLs, registry retention, and policies controlling tag mutation conditions.

### 13.2. Tag Replay/Race

If `stable` is scanned/signed at T1, but another publisher updates the tag before deployment at T2, admission/deployment may pull a different image. Prevent this by:

1. Resolving and storing the **digest** before scanning/signing.
2. Binding scan, SBOM, provenance, and signature to the digest.
3. Promoting and deploying by digest.
4. Using tags only as human-readable labels, not as the sole decision key.
5. Verifying runtime image identity and platform after rollout.

### 13.3. Do Not Equate Digest Pinning with Patch Automation

Pinning digests prevents uncontrolled drift, but applications still need a process to **produce new digests when patches/CVEs arrive**, test, sign, and promote them. An old digest does not automatically update when upstream releases a fixed image.

## 14. The Registry Stores Artifacts; It Is Not Automatically the Publisher's Trust System

In a supply-chain security threat model, two distinct questions are needed:

1. **Is there permission to fetch/push this artifact?** → Registry AuthN/AuthZ.
2. **Does this artifact come from the right source, follow the right build process, and qualify to run?** → Digest, signature, provenance, SBOM/scan, and deployment policy.

A private registry can still hold compromised images if a publisher token leaks. A public registry can contain images validly signed by a trusted publisher. **Do not infer content trustworthiness solely from whether a registry is "private" or "public".**

### 14.1. What Should a Trust Policy Bind?

- Allowlisted registry/repository.
- Exact artifact digest or identifier.
- Signer identity/key/certificate and trust root.
- Protected CI workflow/source repo/branch/tag.
- Build provenance and reproducibility evidence per policy.
- SBOM/scan coverage/timestamp and vulnerability policies.
- Approval/promotion record for the release channel.
- Runtime properties or Kubernetes admission requirements.

### 14.2. Signatures Do Not Replace Vulnerability Scans

A signature can prove that a publisher identity signed the artifact under a trust policy; it does not prove the code has no vulnerabilities. Conversely, a clean scan does not prove the publisher is trustworthy or free of unknown backdoors.

## 15. OCI Artifact Signatures, Provenance, SBOMs, and Trust Roots

Image signing ecosystems can use tools like Sigstore/Cosign, Notation/Notary Project, or vendor solutions. OCI artifacts/referrers can attach signatures, SBOMs, and attestations to a **subject digest**; OCI referrers API support and fallbacks vary by registry/tool version.

### 15.1. What Must Be Known Before Allowing an Artifact to Run

| Evidence | Question |
|---|---|
| **Digest** | Do the fetched bytes match the evaluated artifact? |
| **Signature** | Which key/identity signed the subject? Is the signature valid? |
| **Signing identity policy** | Is that identity allowed to sign for this repository/workload? |
| **Provenance attestation** | Do the source, builder, workflow, and materials match expectations? |
| **SBOM** | Which components does the artifact contain according to current tool coverage? |
| **Vulnerability report/VEX** | Do findings actually affect the workload, and how are they handled/excepted? |
| **Promotion approval** | Who approved promoting this digest to production? |
| **Deployment record** | Which digest or platform child is the Pod/node actually running? |

### 15.2. Logical Release Sequence

1. Build in a sufficiently trusted environment from a protected source commit.
2. Lock the image digest.
3. Scan the artifact and generate an SBOM for that exact digest/platform.
4. Apply policies/exceptions and functional tests.
5. Only a protected publisher/signer identity attaches signatures/attestations per trust rules.
6. Promote the digest to the appropriate release repository/channel.
7. Admission/GitOps verifies the digest, identity, and policy.
8. Runtime audit verifies the actual running digest.

### 15.3. Pitfall of Signing by Mutable Tag

If a sign command signs `repo:stable`, the tool may resolve the tag to a digest at signing time; operators must ensure policies check **the exact signed digest**. Never claim a signature for digest A also validates digest B merely because they shared a tag at different times.

### 15.4. Keyless and Key-Based Signatures

- **Key-based:** Manage private keys, rotation, key custody, signer permissions, and trust roots.
- **Keyless/OIDC-based:** Verify identity issuer, subject, workflow/branch, certificate trust, and transparency evidence if policy requires.

Both can fail if the trust policy allows **too many identities** to sign for production. Distinguish between "cryptographically valid signature" and "allowed signer for this service".

## 16. Promotion Between Repositories and Environments

A typical design separates:

```text
quarantine / build-output → staging-approved → production-release
```

Bytes do not necessarily have to be copied multiple times if the registry uses content-addressable storage, but **publish/tag/approve permissions** must be separable.

### 16.1. Why Is a Promotion Gate Needed?

- Untrusted PRs cannot write directly to the production namespace.
- Scanners and reviewers have time to verify the digest.
- The signer has a protected identity source.
- Production deployments pull only from the release repo.
- Auditability exists from release ID → digest → source commit → approver.

### 16.2. Promotion Does Not Automatically Make an Image Clean

Copying a digest from staging to production preserves bytes; it **does not** fix vulnerabilities in the image. Promotion is a decision authorizing distribution of an inspected artifact. If scan evidence expires or a new KEV emerges, policy may require re-evaluation.

### 16.3. Mirrors and Replication May Alter Storage Representation

Some replication workflows preserve manifest bytes/digests, while transformations or re-serialization produce a different digest. Do not assume digest invariance when copying across tools/registries; record **source and destination digests** and verify the relationship/new trust when bytes change.

## 17. From Registry to Kubernetes: Who Decides Pull and Execution?

A Kubernetes Deployment/PodSpec contains an image reference. When a Pod is assigned to a node by the scheduler:

1. Kubernetes API/admission processes the resource per installed policies.
2. Kubelet on the node evaluates the PodSpec and `imagePullPolicy`.
3. Kubelet/CRI runtime uses the image reference and credentials/config to resolve/pull.
4. Runtime verifies manifest/layers, unpacks them, and applies runtime config.
5. The container runs with the appropriate ServiceAccount, namespace, UID/capabilities, mounts, seccomp, and network policy.
6. Controllers observe health/rollout; images and policies may be re-evaluated by separate monitoring systems.

```mermaid
flowchart TD
    Git["Deployment manifest"]
    API["Kubernetes API"]
    Admission{"Admission/policy"}
    Deny["Deny: missing trust/evidence"]
    Schedule["Schedule Pod to node"]
    Kubelet["Kubelet + CRI runtime"]
    Cred["imagePullSecret / node credential"]
    Registry["Approved OCI registry"]
    Cache["Node image cache"]
    Start["Container running"]
    Verify["Runtime digest inventory & reconciliation"]
    Git --> API --> Admission
    Admission -->|"Deny"| Deny
    Admission -->|"Allow"| Schedule --> Kubelet
    Cred --> Kubelet
    Kubelet --> Registry
    Registry --> Cache --> Kubelet --> Start --> Verify
```

### 17.1. No Default Admission Signature Policy

Core Kubernetes does not automatically verify Cosign/Notation signatures, provenance, or CVE thresholds for every Pod. Organizations need an admission controller, policy engine, or deployment gate integrated with evidence/registries and configured properly.

### 17.2. Image Pull May Happen After Admission

A mutating/validating admission webhook evaluates the reference at request time, while the node pulls **afterward**. If policy only approves a mutable tag without locking the digest, there is a **time-of-check vs. time-of-use** risk. Admission should evaluate/mutate to an immutable digest when possible, and enforcement must match the threat model.

### 17.3. Existing Pods Are Not Automatically Re-Evaluated

Admission typically runs on create/update of matching resources, not automatically scanning every running Pod when a registry tag changes or a new CVE appears. **Runtime reconciliation** and playbooks are needed to identify stale digests, orphan artifacts, expired exemptions, and live workloads.

## 18. `imagePullSecrets`, ServiceAccount, and Application Identity

### 18.1. What Role Does `imagePullSecrets` Play?

Kubernetes can use a Secret of type `kubernetes.io/dockerconfigjson` or another supported type to supply registry credentials during pulls. This is a credential for the node/container runtime to pull the image, **not by default a token that the application container uses to access the registry**.

### 18.2. Namespaces and Permissions

`imagePullSecrets` in a Pod references a Secret in the **same namespace** per Kubernetes semantics. Authorization risks:

- An actor with permission to create Pods in a namespace may be able to reference pull secrets, depending on additional controls.
- Overly broad pull credentials can grant read access to private images across multiple teams.
- If a registry admin token is used as a pull secret, exposing operational privileges greatly expands blast radius.
- Secrets must be protected by RBAC, encryption at rest per configuration, auditing, and Pod creation controls.

### 18.3. Kubernetes ServiceAccount ≠ Registry Account

A Pod ServiceAccount is an identity used for the Kubernetes API and workload identity integrations; registry credentials can be configured via ServiceAccount `imagePullSecrets` or node providers, **but they do not share identical permissions**. An attacker holding a ServiceAccount token does not automatically get push permission unless an IAM/registry policy mapping grants that permission.

### 18.4. Pod Fragment Example

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: registry-pull-demo
  namespace: training
spec:
  serviceAccountName: app-reader
  imagePullSecrets:
    - name: read-only-registry-credential
  containers:
    - name: app
      image: registry.example.invalid/team/orders@sha256:<approved-manifest-or-index-digest>
      securityContext:
        allowPrivilegeEscalation: false
        runAsNonRoot: true
```

This is **illustrative YAML**, not to be applied verbatim. The namespace, ServiceAccount, Secret, image digest, and the image's ability to run as non-root must exist/be tested. The manifest does not prove the image is signed, specify the actual UID, or satisfy all Pod Security Standards; appropriate policies and tests are required.

## 19. `imagePullPolicy` and Image Cache: Exact Meaning

Kubernetes supports these values:

- `Always`: Kubelet requires resolving the image reference when starting the container; it can still reuse cached layers if content matches.
- `IfNotPresent`: Uses local image if present; otherwise pulls.
- `Never`: Runs only if the image is already present locally; otherwise fails.

Kubernetes has defaulting behavior based on the image reference/tag when the field is omitted; the default may be set when the Pod template is created. **Do not assume changing a tag later automatically changes `imagePullPolicy` or modifies running Pods.**

### 19.1. `Always` Does Not Automatically Guarantee Scan/Signature Verification

It is not a publisher authentication mechanism. With a mutable tag, `Always` can resolve to a different digest on a new start; therefore digest pinning and trust policies are needed, not just `imagePullPolicy: Always`.

### 19.2. `IfNotPresent` Can Retain Stale Content

If the image is already on the node with the same tag, the runtime can use local content. This helps during registry outages but is unsuitable for guaranteeing deployment of the latest patch via tag. Deploy using a **new immutable digest** and verify node images.

### 19.3. `Never` Does Not Mean an Image Is Safe

It means no registry pull occurs at that time. A local image could be unsigned or non-compliant if the node cache is tainted; node image store management, admission/runtime verification, and deployment inventory are needed.

## 20. Push Is Not Publish: Risk of Unchecked Artifacts Reaching Production

A builder typically needs to create images and store outputs. Only a protected publisher/promoter should be permitted to move images into production-trusted sources.

```mermaid
flowchart LR
    Repo["Protected source commit"]
    Build["Unprivileged builder"]
    Quarantine["Quarantine registry"]
    Gate{"Tests + scan + SBOM + provenance"}
    Review["Approval/policy"]
    Promote["Release publisher"]
    Release["Immutable release digest"]
    Node["Kubernetes node"]
    Repo --> Build --> Quarantine --> Gate
    Gate -->|"PASS"| Review --> Promote --> Release --> Node
    Gate -->|"FAIL"| Fix["Fix/contain; no release"]
```

### 20.1. Why Not Grant Production Push to Every CI Job?

Install scripts or malicious PR code running at build time can execute inside the job. If the job holds a production write token, the boundary between **unreviewed code** and **production artifacts** is erased.

### 20.2. Avoiding TOCTOU Between Scan and Push

Assigning a `candidate` tag, scanning it, and then pushing a different image to the same tag before promotion defeats the verification. Record the digest and lock/promote artifacts by bytes, not merely by text tag.

### 20.3. Build Cache and Remote Cache Are Separate Inputs

BuildKit remote cache import/export via a registry can make build outputs depend on cached data. Separate caches by trust tier, restrict write access, authenticate cache sources, and do not import untrusted caches into protected releases without policy checks. A cache registry is not inherently approved runtime content.

## 21. Threat Model: Common Paths Crossing Trust Boundaries

| Attack or Error | Affected Boundary | Primary Defenses |
|---|---|---|
| Push token leaked in CI | Job ↔ release repository | Short-lived scopes, role separation, audit, revocation |
| `stable` tag overwritten | Publisher ↔ deployment identity | Immutable digests, protected tags/promoters |
| Fake registry/endpoint | Client ↔ registry network | TLS, CA trust, registry allowlist |
| Repo typosquatting | Image name ↔ publisher identity | Exact repository allowlist, signer policy |
| Misconfigured token service | Auth service ↔ registry | Audience/service/scope checks, token TTL |
| Public blob storage bucket | Registry auth ↔ object storage | Private bucket, signed short-lived URLs |
| Cache/mirror pointing to wrong upstream | Internal cache ↔ source registry | Source pinning, digests, trust, audit |
| Image containing secrets in layers | Artifact distribution ↔ secret boundary | BuildKit secrets, scanners, credential rotation |
| Signed image with wrong signer | Signature math ↔ authorization | Allowed signer and source/workflow policy |
| Admission checking tag only | Control plane ↔ node pull | Resolve/pin digest, verify subject identity |
| Unscanned multi-platform child | OCI index ↔ platform manifests | Scan/verify coverage across all platforms |
| Node using old cached image | Registry state ↔ runtime state | Deployment digest checks, reconciliation |
| Broad registry admin credentials | User/job ↔ platform management | Admin role separation, MFA, break-glass |
| Artifact deletion causing outage | Retention ↔ availability | GC/retention review, immutable release records |
| Private package exposed via shared token | Namespace ACL ↔ organization | Per-repo pull scopes, secret lifecycle |

### 21.1. What Constitutes a "Trust Boundary"?

A boundary appears whenever permissions, identity, issuer, network, data classification, or policy enforcement changes. For example, CI allowed to create images is **not automatically** allowed to sign/approve production images; a manifest accepted by a registry is **not automatically** allowed to run in a production namespace.

### 21.2. Do Not Treat a Scanner as Source Attestation

A scanner only checks a set of findings/metadata based on its coverage and database at that point in time. It cannot replace AuthN/AuthZ, publisher identity, attestations, registry integrity, or runtime admission.
## 22. Reference Registry Architecture Design for DevSecOps

An architecture can clearly separate channels:

```text
Developer/source review
          |
          v
CI builder (holds no release push token)
          |
          v
Build-output repository (write: builder, read: scanner)
          |
          v
Scanner + SBOM + provenance + policy
          |
          v
Publisher/promoter (protected identity + approval)
          |
          v
Production release repository (read: runtime node)
          |
          v
Kubernetes admission / GitOps + exact digest
          |
          v
Kubelet/CRI → verified image bytes → runtime policy
```

### 22.1. Trust Zones

| Zone | Trusted to Do What? | What Not to Trust |
|---|---|---|
| Source control | Commit ID, review status after policy checks | That any branch/PR can publish |
| Builder | Produce candidate image | Self-deciding release, self-signing with prod keys |
| Artifact scanner | Generate evidence per coverage | Deciding business risk or publisher identity |
| Registry | Store/serve OCI content by digest and ACL | Proving authentic source or clean scan |
| Publisher | Attach approval/signature and promote digest | Bypassing independent checks |
| Admission | Evaluate Pod and evidence per policy | Auto-updating running Pods when new CVEs appear |
| Node runtime | Pull bytes/verify digest and run container | Ensuring packages have no CVEs or every path is safe |
| Runtime monitoring | Observe actual digests/anomalies | Replacing patching or secret rotation |

### 22.2. Multiple Registries or One Registry with Multiple Repositories?

Both can make sense:

- **One multi-repo registry:** Lower management overhead; requires fine-grained ACLs, protected repository policies, and strong auditing.
- **Multiple registries/tenants:** Isolates trust domains and eases compliance/region separation, but requires replication, secrets, and management across multiple instances.
- **Managed registry:** Simplifies IAM integration, yet still requires reviewing tokens, regions, retention, egress, and service quotas.
- **Pull-through mirror:** Reduces upstream dependency and improves control, but requires governing source trust/cache/GC.

Never pick "an internal registry" and assume every artifact inside it is cleared for production.

### 22.3. Designing an Emergency Channel

During incidents, a fast path to deploy an approved digest is needed without turning emergencies into permanent bypasses:

1. Only an assigned emergency publisher identity has timeboxed permissions.
2. At minimum verify source/digest and evaluate CVEs/mitigations per incident severity.
3. Log approver, reason, scope, and expiration.
4. Deploy by digest and verify runtime.
5. Conduct post-incident review, revoke emergency permissions, and complete any missing evidence.

## 23. Secure Push Pipeline: From Source to Releasable Artifact

### 23.1. Minimal Pipeline

1. **Source:** Verify repo, protected branch/tag, code review, base image/dependencies.
2. **Build:** Use isolated builder/runner with minimal network/secret privileges; pin image sources where appropriate.
3. **Output:** Push candidate to build-output/quarantine repo using scoped credentials.
4. **Inventory:** Generate SBOM and scan final digest/platforms; record tool/database timestamps.
5. **Gate:** Enforce policies for CVEs, licenses, misconfigurations, and time-bound exceptions.
6. **Sign:** Protected signer identity signs the exact digest and emits appropriate provenance/attestations.
7. **Promote:** Approved publisher moves artifact to the release channel, retaining source and destination digest evidence.
8. **Deploy:** GitOps/CI references the digest; admission verifies signer and subject.
9. **Verify:** Runtime inventory proves nodes are running the evaluated digest/platform.

### 23.2. Release Gate Pseudocode

```yaml
# PSEUDOCODE: not a directly runnable config for any specific product.
registry_release_policy:
  source:
    protected_branch_or_tag: true
    approved_repository: true
  builder:
    trusted_workflow_identity: true
    no_untrusted_pr_release_credentials: true
  artifact:
    require_exact_digest: true
    require_final_runtime_sbom: true
    scan_os_and_application_dependencies: true
    verify_all_required_platforms: true
    allow_only_approved_registries: true
  provenance:
    required: true
    allowed_builder_identities: ["protected-build-job"]
  signatures:
    required: true
    allowed_signer_identities: ["release-publisher"]
  risk:
    vulnerability_policy: enforce
    exceptions_require_approval_scope_expiry: true
  promotion:
    protected_role_only: true
    immutable_release_reference: true
  deployment:
    digest_only: true
    verify_running_image_identity: true
```

These fields express **control requirements**, not a schema for Kubernetes, Sigstore, OPA, or a specific registry. Implementation must use supported engine syntax, unit tests, and approved failure modes.

### 23.3. Pushing to Staging Is Not Launch

A candidate may need to be pushed before scanning. This is reasonable if pull access to the candidate is restricted and production admission does **not** allow that repo. The key is separating **artifact storage** from **artifact approval**.

### 23.4. Vulnerability Databases Change After Release

An image that passed scanning yesterday may have a new CVE today. The registry does not patch bytes automatically; rescanning/continuous assessment and the ability to locate running digests for remediation are required. Do not treat "signed once" as a permanent security guarantee.

## 24. Secure Pull Pipeline: Conditions for a Pod to Run

### 24.1. What an Admission Policy Can Check

| Condition | Evidence / Verification Check |
|---|---|
| Registry/repo allowlist | Host and repository reference |
| Immutable subject | Exact image digest/index digest |
| Publisher trust | Valid signature, signer identity matching project |
| Build provenance | Approved workflow/commit/builder |
| Risk gate | SBOM/CVE report for same subject, unexpired exceptions |
| Runtime policy | Non-root Pod, capabilities, readOnlyRootFilesystem, seccomp, mounts, network |
| Environment scope | Prod vs. staging, namespace, and service owner |
| Multiarch | Policy covers the child manifest selected by the node |
| Existing workloads | Controller/monitoring reconciling actual image identity |

### 24.2. Failure Policy Must Balance Availability

- If signature verification or the evidence store is unavailable, some organizations choose **fail closed** for new production releases; HA/caching must be designed to avoid widespread outages.
- If policy permits exceptions for emergency services, an approver, expiry, audit trail, and scope are required.
- Do not turn verification failures into a permanent "allow all images" rule.
- Do not automatically kill all running Pods during a registry outage or key rotation; maintain risk-tiered runbooks.

### 24.3. TOCTOU and Image Pull on the Node

If admission approves `repo:stable` and kubelet later resolves the tag to a different digest, a window of risk exists. A sound design freezes the subject digest early and binds decisions to the digest, including in canaries/rollbacks.

### 24.4. Compromised Trust Root

When a signer key or OIDC identity policy is abused, every artifact previously valid under that signer must be reviewed. Revoking the registry push token alone is insufficient if the attacker also had authority to create signatures or tamper with admission policy.

## 25. Image Trust and Runtime Hardening Are Complementary Layers

Even when an image is signed and from the right registry, a container can still be exploited through runtime configuration:

- Running as root with unnecessary capabilities.
- Mounting `hostPath` or the Docker socket.
- Using privileged mode without justification.
- Overly broad ServiceAccount RBAC.
- Unrestricted network egress.
- Secrets mounted into all workloads.
- Missing appropriate seccomp/AppArmor/SELinux policies.

**Conversely**, strong Pod Security Standards or NetworkPolicies do not make an image of unknown origin trustworthy. The trust chain must combine **artifact admission** with **runtime restrictions**.

### 25.1. Set Conditions by Risk Tier

Internet-facing production or workloads handling sensitive data may require stricter signer policies, shorter scan freshness windows, and tighter runtime least privilege. Never use a dev exception to disable protections in production namespaces.

### 25.2. Separate Image Pull Credentials and App Secrets

Pull credentials are generally used by kubelet/runtime, whereas app runtime secrets are supplied to running processes. A pull token should not have permissions to call cloud admin APIs; a DB password should not live in image config/layers.

## 26. Credentials: How Logins Work and Where They Leak

### 26.1. Docker CLI Login in Authorized Environments

```bash
# EXAMPLE: /secure/runtime/registry-token must be created by a secret manager,
# protected with ACLs, and destroyed per the CI runner lifecycle.
docker login registry.example.invalid \
  --username "$ROBOT_USER" \
  --password-stdin < /secure/runtime/registry-token
```

Do not run verbatim: the host is fake; `ROBOT_USER` and the token file exist only per approved credential management. **Do not** write token values directly in commands, `docker login -p ...`, Git, issues, or CI logs.

Docker client credential store/config may persist auth depending on configuration. Prefer credential helpers/OS keychains or organization-managed secret stores; do not treat `~/.docker/config.json` as harmless if it contains base64-encoded auth.

### 26.2. `docker logout` Does Not Automatically Revoke Server Credentials

Logout typically clears client-side stored credentials. If a token/robot account is exposed, you must **revoke or rotate at the issuer/registry** and check issued sessions/tokens per provider semantics. Deleting a local file does not revoke access for someone who already stole the token.

### 26.3. Managing Robot Tokens

- Narrow pull or push scope by repository.
- Short TTL; issuer rotation/revocation on incidents.
- Audit actor and originating job.
- Restrict ability to create/delete tags, modify ACLs, or delete images.
- Do not reuse across dev/staging/production.
- Do not expose to fork PRs or untrusted build scripts.
- Assign an owner and track unused tokens.

### 26.4. Keys/Signing Identities Are Also Secrets

Signing keys, webhook credentials, replication tokens, and storage backend keys need separate management. Registry API credentials do not necessarily grant object bucket access, but IAM misconfigurations can bridge risks across them.

## 27. Practicing Reading Metadata Without Pulling Images into Workloads

Below are **observation** commands usable in an authorized lab/registry, depending on installed tools and current permissions.

### 27.1. Inspecting Tags and Platform Manifests

```bash
# Registry and tag are placeholders only.
docker buildx imagetools inspect \
  registry.example.invalid/team/orders:release-2026-12
```

Actual output can show index/media type, child manifests, and platform metadata. This command is not a signature verification mechanism; it only views references/digests permitted by your access.

### 27.2. Distinguishing Tag Digest from Runtime Digest

```bash
# Docker CLI with appropriate registry access:
docker manifest inspect \
  registry.example.invalid/team/orders:release-2026-12
```

For a multi-platform index, the output lists descriptors. A node may run a child manifest different from the top-level index digest. When comparing against runtime `imageID`, normalize by registry/runtime platform.

### 27.3. Finding Images on Existing Pods

```bash
# Read-only; authorized namespace/labels only.
kubectl -n training get pods -l app=orders -o wide

kubectl -n training get pods -l app=orders \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.containers[*].image}{"\t"}{.status.containerStatuses[*].imageID}{"\n"}{end}'
```

A Pod may have `initContainers`, sidecars, or ephemeral containers. The snippet only prints regular `containers`; real audits must enumerate **every running image**, and recognize that `imageID` may appear in runtime-specific formats.

### 27.4. Do Not Use `docker inspect image` to Infer All Registry Manifests

The local Docker image store may contain a single platform, while the registry tag references a multi-platform index. Use the appropriate tool and target when multi-platform reporting is required.

## 28. SBOM, Scanning, and Attestations at the Registry Boundary

### 28.1. Bind the SBOM to the Subject Digest

An SBOM should describe the published artifact within tooling capabilities, including base/runtime packages, application libraries, and copied/statically linked components when detectable.

An SBOM stored by source commit without a subject digest causes confusion when CI rebuilds against a different base image.

### 28.2. Scan the Final Image, Not Just the Dockerfile

- Scan OS package metadata of the final runtime image.
- Scan language packages, binaries, and embedded dependencies per tool coverage.
- Separate builder-stage vulnerabilities from runtime image findings while still reviewing build supply-chain risk.
- Record scanner version/database timestamp.
- Account for vendor distro backports to avoid false positives.
- Distinguish CVSS severity from exploit status, workload exposure, and priority.
- Maintain VEX/risk exceptions bound to the exact subject/expiry if applicable.

### 28.3. Attestations Alone Do Not Mean "Approved"

Someone permitted to push arbitrary JSON attestations must not be able to forge release approval. Policy must verify issuer/signer identity, schema, subject digest, source/workflow, and trust root. An unsigned attestation or one from an untrusted identity is merely unverified data.

### 28.4. Separate SBOM Visibility from Secrets

SBOMs/metadata can disclose private package names, artifact paths, or internal build topology. While they should not contain secret values, they still warrant ACLs/retention and should not be uploaded to public services without approval.

## 29. Mirrors, Pull-Through Caches, and Offline/Air-Gapped Environments

### 29.1. Why Use Mirrors?

- Reduce latency and upstream bandwidth.
- Reduce reliance on public CDNs/registries at scale.
- Centralize logs and package/source allowlists.
- Store approved digests for continuity.
- Support Internet-restricted environments.

A mirror **does not authenticate sources on its own** if it freely syncs any upstream or allows cache poisoning.

### 29.2. A Pull-Through Cache Is Not Equivalent to a Promoted Repository

A cache can fetch artifacts on demand, whereas a promoted repo requires explicit approval of a digest. If production nodes pull directly from a cache lacking allowlists and release gates, a mutated upstream tag can propagate into the environment.

### 29.3. Air-Gapped Distribution

An isolated environment can use:

1. Online staging fetches from approved sources.
2. Verification of digest, signature, provenance, and scan/SBOM.
3. Artifact export with manifests/metadata using compatible tooling.
4. Transfer across a controlled channel preserving integrity.
5. Import into offline registry, recording source/destination identities.
6. Re-verification of signatures/digests and policy execution in the target environment.
7. Retention of rollback/audit evidence.

Do not assume archive export/import automatically preserves manifest digests if tooling transforms content/serialization. Compare actual digests and bind evidence accordingly.

### 29.4. Offline Does Not Mean Exempt from Patching

An air-gapped environment becomes stale without scheduled CVE syncs, base image updates, key rotation, and rescanning. Establish an ingestion workflow for new artifacts with owners, SLAs, and emergency plans.

## 30. Replication, HA, and Disaster Recovery

The registry can be a critical production dependency when new nodes need to pull images.

### 30.1. Design Questions

- Are there single points of failure in the API/auth/token service or storage?
- How are blob stores, repository metadata/tag mappings, and signature/referrer artifacts replicated?
- Do replicas share identical trust/IAM policies?
- Is there storage consistency/replication lag?
- If region A fails, where do region B nodes pull approved digests from?
- Do token service endpoints/CA trust remain functional during failover?
- Does the DR plan preserve artifact signatures/provenance and audit logs?

### 30.2. Do Not Relax Permissions During Failover

A pull failure caused by a primary registry outage is no reason to accept images from arbitrary registries or disable TLS. A DR registry should be pre-approved, sync digests/tags per policy, and have appropriate read-only credentials.

### 30.3. Cached Image Considerations

Running Pods may continue working during a registry outage, but scale-out or new nodes can fail pulls. **Caching does not replace HA**; test empty-node scenarios during DR drills.

### 30.4. Retention Affects Recovery

Deleting old images too early can leave rollbacks without valid artifacts. Safely retain a set of known-good digests per release policy; handle compromised or secret-leaking artifacts via incident processes rather than relying on infinite retention by default.

## 31. Audit Logs and Anomaly Signals in the Registry

Events should correlate **actor, repository, action, digest/tag, and timestamp**.

| Event | Fields to Record | Suggested Alert |
|---|---|---|
| Registry login/token issuance | Subject, role, scope, issuer, time, source metadata | PR token requesting production push |
| Blob upload | Actor, repo, blob digest, job/build ID | Upload outside approved channels |
| Manifest/tag update | Actor, repo, old/new digest, tag, time | Release tag moved outside change window |
| Pull | Actor/node/cluster, repo, digest, location | Private image pulled from unfamiliar environment |
| Artifact delete | Actor, manifest/tag/digest, reason | Protected release deleted |
| ACL/policy change | Admin identity, old/new, approval | Wildcard pull/push enabled |
| Replication event | Source/destination, digest, status | Missing signature/SBOM sidecar |
| Signature/provenance decision | Subject, signer ID, policy version | Unexpected signer or verification failure |
| Admission decision | Namespace/workload, digest, allow/deny reason | Release repo bypass or expired exception |
| Expiry/revocation | Token/key ID, issuer, result | Credential still used after revocation |

### 31.1. Do Not Log Secrets

Bearer tokens, presigned object URLs, HTTP Authorization headers, or Docker config contents should not appear in logs. Redact so audit identity remains without retaining plaintext credentials.

### 31.2. Correlation Requires IDs

A solid investigation links:

```text
source commit → CI run → candidate digest
              → scan/SBOM/provenance → signer identity
              → release digest/tag change → deployment ID
              → node pull → Pod UID/runtime imageID
```

Without this chain, assessing impact after a tag modification or publisher token leak becomes very difficult.

### 31.3. Separate Operational and Security Metrics

Metrics like 5xx/latency/throughput monitor availability; alerts on push roles, unexpected repos, signer mismatches, token audiences, new image digests, and unauthorized pulls monitor security. Both are necessary; a registry with 100% uptime can still be abused.

## 32. Layer-by-Layer Push/Pull Troubleshooting

| Symptom | Suspect | Safe Verification |
|---|---|---|
| `401` calling `/v2/` unauthenticated | Normal challenge | Read `WWW-Authenticate`, check realm/service |
| Login OK but push `denied` | Token lacks repo push scope | Check role/repo/action; do not immediately grant admin |
| Pull `403` | Repo ACL/policy deny, expired token | Token issuer logs, pull permissions |
| `manifest unknown` | Tag/digest missing or wrong repo | Compare full image reference, manifest/index |
| `blob unknown` | Inconsistent storage/GC/replication metadata | Registry blob logs, backend health, cross-repo refs |
| `TLS unknown authority` | Misconfigured CA trust store | Check client daemon/buildkitd/containerd, chain |
| `x509 hostname mismatch` | Wrong endpoint/TLS certificate SAN | Fix DNS/certificate; do not disable verification |
| Pull timeout | Network/proxy/CDN/redirect | Egress logs, DNS, endpoint inventory |
| `429` | Rate limit/quota | Tune concurrency/cache/limits per policy |
| `ImagePullBackOff` | Kubelet retrying due to auth/network/image issue | Pod events + node/registry logs |
| Pod runs different digest than scanned tag | Mutable tag or cache/pull policy | Resolve digest, compare platform child |
| Signature verify failure | Wrong signer/policy/subject/key rotation | Inspect trust root and digest; do not auto-allow |
| SBOM mismatch | Scanned different digest/platform | Recreate evidence with exact subject |
| Tag deleted but image still pullable | Manifest/blob references, caches/replication | Check registry semantics/GC/node caches |
| Registry outage affects only new Pods | Existing nodes have cached images | Test new empty node and DR pull |

### 32.1. Seven-Step Diagnostic Sequence

1. Identify actor/process: Docker client, CI builder, registry/token service, kubelet, containerd, or proxy.
2. Identify request phase: auth, tag resolution, blob transfer, signature verification, admission, or runtime.
3. Compare hostname/repo/tag/digest against the approved inventory.
4. Inspect TLS/CA and realm/scope/token expiry at the corresponding layer.
5. Check registry/object store/redirect and cache availability.
6. Read audit evidence without printing tokens or private artifacts.
7. Remediate at the right layer, re-verify image digest and least privilege.

### 32.2. Risky "Quick Fixes"

- Enabling `--insecure`/HTTP registry without approved justification.
- Replacing all robot tokens with registry admin.
- Disabling image signature verification/admission.
- Switching from the release repo to an arbitrary public registry during outages.
- Using the `latest` tag instead of an approved digest.
- Turning off logging/scanning because pipelines are slow.
- Clearing caches/running GC without a recovery plan.

## 33. Case Study A — Compromised CI Push Token

**Context:** A protected CI runner uses a static token with push rights across multiple repositories. An untrusted build script accidentally prints the token into logs readable by a wide audience.

### 33.1. Attack Path

1. The token can be copied from the logs.
2. An attacker can push manifests, upload blobs, or mutate tags within the token's scope.
3. If production deploys by tag, new Pods may pull unreviewed images.
4. If the token has delete permission, the attacker can wipe rollback artifacts.
5. If the same token also authorizes release signatures, publisher trust is severely impacted.

### 33.2. Response

- Identify token ID, role, repo scopes, and leak window; do not paste the token.
- Revoke/rotate at the registry/issuer; check active sessions/tokens per provider.
- Freeze production tag changes if needed and restrict log access.
- Compare tag history and digests before/after the leak, auditing push/delete events.
- Cross-check new artifacts against signatures/provenance from trusted sources.
- Find workloads that pulled unexpected digests; isolate as needed.
- Fix CI secret injection/logging and migrate to narrowly scoped short-lived identities.
- Review publisher, signer, and admission permissions.
- Document the incident timeline and verify recovery.

### 33.3. Lesson

Rotating a token does not revert already-replaced images or clear node pulls. Both **content audit + revocation + runtime reconciliation** are required.

## 34. Case Study B — Mutable Tag Leading to TOCTOU

**Context:** A scanner checks `orders:stable` at T1 and passes. Another publisher updates `stable` from digest A to B at T2. Admission approves by tag name at T3, and kubelet pulls B at T4.

**Breakage point:** Scan evidence binds to digest A, while nodes run B.

### 34.1. Redesign

1. Pipeline resolves the tag to digest A and stores the immutable subject.
2. Scan/sign/attest digest A.
3. Protected publisher promotes only A after policy checks.
4. Deployment uses `repo@sha256:<digest-A>`.
5. Admission verifies signer/source/scan against A.
6. Runtime inventory verifies nodes run A or a platform child of A.
7. The `stable` tag remains a convenience label only, never a security decision key.

**Lesson:** Tags are a naming mechanism; digests are a content-identification mechanism. Signatures and approvals must bind to **the content itself**.

## 35. Case Study C — Public Object Storage or Leaked Blob Download URLs

**Context:** The registry enforces authentication, but backend object storage is configured with public read, or long-lived presigned URLs are written to logs.

**Risk:** Someone without registry pull permission can still fetch layer bytes if they know the URL. Layers may contain internal source code or mistakenly embedded secrets.

### 35.1. Investigation and Mitigation

- Check private ACLs on storage buckets/containers/object prefixes.
- Confirm the registry gates access rather than letting a CDN bypass AuthZ.
- Limit presigned URL TTL, scope, and logging/redaction.
- Audit cross-repo ACLs and blob redirects.
- If bytes were exposed, inspect contents, rotate secrets, and rebuild clean artifacts.
- Review backups/replication/CDN caches and retention.
- Re-test unauthenticated requests against object URLs in an authorized test environment.

**Do not** scan unauthorized buckets or fetch private blobs outside permitted scope.

## 36. Case Study D — Registry Mirror Distributing Unapproved Sources

**Context:** Production nodes use an internal pull-through mirror. The mirror syncs all upstream tags; an image from an unapproved publisher namespace looks very similar to an approved image.

### 36.1. What to Determine

- Which registry/mirror endpoint do nodes use?
- What is the original registry/repository/digest?
- Does the mirror enforce source allowlists, upstream auth, and TLS?
- Is tag resolution history recorded?
- Are signatures/provenance verified against the original publisher identity?
- Can caches be overwritten by lower-trust jobs?

### 36.2. Remediation

- Restrict mirror sources via repository allowlists and provenance policies.
- Pin approved digests; never trust an artifact just because it sits in the mirror.
- Separate cache/replication jobs from the promoter role.
- Audit source→destination digests and sync timestamps.
- Restrict direct node egress to other upstreams.
- Test that attackers cannot write artifacts into the source cache/production mirror.

## 37. Case Study E — Valid Signature, Wrong Publisher Identity

**Context:** An image is validly signed with a test job key, while production policy only permits protected release workflows to sign.

### 37.1. Logical Fallacy

"Signature valid" only proves the signature matches the key/identity used. If policy accepts **any** known signer, a development key can spoof a release.

### 37.2. Policy Fix

- Bind signer identity to the exact repository and environment.
- Verify OIDC issuer/subject/audience/workflow/branch per tool capability.
- Separate signing keys/tokens between test and release.
- Never allow untrusted PRs to trigger protected signers.
- Record approved builder/source provenance.
- Verify all required platforms per subject policy.
- Block deployment when identity fails policy, even if the cryptographic signature is valid.

## 38. Lab A — Mapping Trust Boundaries in Push/Pull Flows

> **Environment:** Paper exercise; requires no cluster access and uses no secrets.

**Prompt:** A project uses Git hosting, a CI builder, an internal registry, object storage, an authentication service, and Kubernetes. CI pushes to `orders:stable`, and nodes pull via a mirror.

### 38.1. Tasks

1. Diagram source→CI→registry→node→Pod.
2. Mark points where identity/role changes.
3. Indicate where AuthN, AuthZ, TLS, integrity, signature, and admission are enforced.
4. Separate permissions for builder, publisher, scanner, registry admin, and node pull.
5. Choose where to store scan/SBOM/provenance evidence by digest.
6. Identify where tags can mutate or caches can hold stale content.
7. List at least 3 audit streams needing correlation.

### 38.2. Guided Solution

- Identities change across source review→CI, CI→registry, publisher→release, admission→node, and node→runtime.
- Registry AuthN/AuthZ is not image trust; signer/policy verification is required.
- Tags are unstable when the repository lacks immutability.
- Node pulls are not executed directly by the app container.
- Audit correlation uses source commit/CI ID/image digest/token subject/Pod imageID.

## 39. Lab B — Observing Bearer Challenge Without Sending Tokens

> **Environment:** Authorized private lab registry. No real credentials needed in output.

### 39.1. Observation Requests

```bash
# Example only; example.invalid is a placeholder name.
curl -i https://registry.example.invalid/v2/

curl -i -X HEAD \
  https://registry.example.invalid/v2/team/orders/manifests/release
```

The second command requires the registry to support HEAD on manifest paths and may return auth/404 errors depending on state. In real labs, do not dump headers/tokens onto unprotected channels.

### 39.2. Questions

- Is `401` always an error?
- What do realm/service/scope in `WWW-Authenticate` mean?
- Can a token from service A be used for repo B and a push operation?
- If `403` occurs, should you grant an admin token?
- If the registry returns a redirect to storage, what must be checked?
- Can the token realm TLS chain differ from the registry TLS chain?

### 39.3. Answers

`401` is a normal part of unauthenticated challenge/response. Tokens should be restricted by audience/service, resource, and action. Do not grant admin to fix scope errors; grant the proper pull/push permission. Token/storage redirect paths still require TLS, auth/authorization, and avoiding logging presigned URLs.

## 40. Lab C — Distinguishing Tags and Digests in Multi-Platform Images

**Simulated setup:**

```text
team/orders:release
    → index digest I
      → linux/amd64 manifest digest A
      → linux/arm64 manifest digest B

CI scanned: A only
Deployment PodSpec: team/orders@sha256:<I>
Nodes: both amd64 and arm64
```

### 40.1. Tasks

- State whether a tag always corresponds to a single binary image.
- Point out missing vulnerability/scan coverage.
- Explain why an arm64 node's runtime `imageID` might be B instead of I.
- Choose a signature strategy: subject I, children A/B, sufficient attestations per policy?
- If digest A is patched while B is unpatched, is the release considered complete?

### 40.2. Answers

A tag can point to an index containing multiple platform manifests. Policy must ensure coverage across **both A and B**; scanning A does not prove B is safe. Depending on runtime, `imageID` may report the child digest. If platform B remains vulnerable, the multi-arch release is not adequately remediated.

## 41. Lab D — Designing Least-Privilege ACLs and CI Identities

Given five principals:

```text
untrusted-pr
protected-build
release-publisher
k8s-node-puller
registry-operator
```

And operations:

```text
pull from mirror
push to build-output
promote to release
pull release
delete protected release
manage registry IAM
```

### 41.1. Exercise

Build a who-can-do-what matrix; block untrusted PRs from production pushes and registry admin. Specify:

- Which short-lived OIDC credentials or robot tokens are appropriate.
- Specific repository permissions for each principal.
- How caller identity is audited.
- Lifetimes/rotation policies.
- Separation strategies when the registry lacks fine-grained ACLs.

### 41.2. Summary Sample Answer

| Principal | Primary Permissions | What Is Prohibited |
|---|---|---|
| Untrusted PR | Read approved dependencies | Push release, sign production |
| Protected build | Push build-output to assigned repo | Admin or self-promote |
| Release publisher | Promote/push release from approved digest | Bypass scan/approval |
| Node puller | Pull needed release repo | Push, delete, admin |
| Registry operator | Manage platform per change approvals | Using admin account for applications |

Complete security also requires restricting networks, endpoints, repository namespaces, and auditing. Not every product makes promote a distinct permission; when lacking, use pipeline/repository separation.

## 42. Lab E — Observing Kubernetes Pull Identity and Image Identity

> **Environment:** Kubernetes training namespace, read-only RBAC. Do not run `kubectl get secret -o yaml` or print token values.

### 42.1. Practical Questions

1. Does the PodSpec reference the image by tag or digest?
2. What is `imagePullPolicy`?
3. Are `imagePullSecrets` or a ServiceAccount specified?
4. Which kubelet/CRI handles the pull?
5. What is the `imageID` of the running container?
6. Does the Pod have init/sidecars using different images?
7. How did the admission policy verify the signer/digest?
8. Can you prove from available evidence that the registry pull token is not exposed to the app?

### 42.2. Read-Only Command Examples

```bash
kubectl -n training get pods -o wide
kubectl -n training get pod registry-pull-demo \
  -o jsonpath='{.spec.imagePullSecrets}{"\n"}{.spec.serviceAccountName}{"\n"}'
kubectl -n training get pod registry-pull-demo \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.imageID}{"\n"}{end}'
```

These commands only display **reference names** and image IDs, not Secret values. A Pod might not exist in your lab; substitute an authorized Pod name. To prove a token isn't mounted into the app, inspect Pod config/RBAC and runtime observations rather than inferring absolutely from the `imagePullSecrets` name.

### 42.3. Conclusion

`imagePullSecrets` serves pulls at the kubelet/runtime layer. It is insufficient to verify signatures/provenance; whether the app can read secret objects also depends on RBAC and how the Pod is constructed.

## 43. Lab F — Designing a Digest-Based Release Gate

**Simulated Input:**

```text
Candidate: registry.example.invalid/build/orders@sha256:<A>
Source commit: commit-42
Build identity: protected-build
Signature identity: release-publisher
SBOM subject: A
Scan subject: A
Release repository: registry.example.invalid/release/orders
```

### 43.1. Eight Mandatory Checks

1. Correct approved source commit/branch.
2. Build identity matches trust tier.
3. SBOM and scan match the same subject digest A.
4. CVE policies and exception expirations are checked.
5. Signature verification matches an **allowed signer**.
6. Promotion preserves/records destination digest B; if B differs from A, explain why.
7. Deployment references the exact verified release digest.
8. Runtime inventory proves nodes run the correct image/platform.

### 43.2. Failure Injection

- Valid signature, but signer is `untrusted-pr` → **deny**.
- Scan report is for digest C, deploying A → **deny**.
- `release` tag changed between review and deploy → **pin digest, re-evaluate**.
- Referrer API returns no SBOM because registry lacks support → check compatibility/fallback, **do not conclude SBOM is unnecessary**.
- Critical CVE exists with expired exemption → **block/escalate** per policy.
- One arm64 child manifest is unscanned → **do not declare platform coverage complete**.

## 44. Lab G — Investigating Unauthorized Tag Mutation and Revoking Access

**Paper scenario:** Monitoring detects `release-2026-12` moved from digest A to B outside the change window. Registry logs show a robot token outside the approved publisher set.

### 44.1. Tasks

1. Record timestamp, actor, repo, old/new digests, and affected environments.
2. Freeze write access on the release channel if needed.
3. Revoke/rotate the robot token at the issuer.
4. Cross-check signers/provenance/scans of A and B.
5. List which nodes/clusters are running A and B.
6. Decide rollback using a **known-good digest**, not blindly flipping the tag.
7. Assess whether secrets in images or CI logs were exposed.
8. Preserve evidence and update policies to block PR jobs from mutating tags.

### 44.2. Core Answer

Address **credentials**, **distribution state**, and **running workloads**. Deleting B or retagging A does not evict B from node caches or deployments pinned to B; runtime reconciliation is needed.

## 45. Lab H — Registry Outage and Scale-Out Pulls

**Scenario:** Primary registry and token service go down. 20 running Pods remain healthy; the autoscaler provisions 5 new nodes, and new Pods report `ImagePullBackOff`.

### 45.1. Questions

- Why do old Pods keep running?
- Do new nodes have an image cache?
- Is the auth service or blob store failing?
- Is there an approved DR registry/mirror?
- Why shouldn't you switch to any public registry?
- How do you prove the DR mirror holds the exact digest/signature?
- What should be audited after recovery?

### 45.2. Answers

Running containers generally do not need the registry to stay running; new nodes must pull/resolve the image. Recover via HA/token service/approved DR mirror, verifying digests and trust policies. Never bypass TLS/signatures. Record the timeline, missed pulls, and recovery behavior with empty node caches.

## 46. Dangerous Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "It's a private registry so every image is trustworthy." | Private only describes access control, not source/provenance |
| "Pull succeeded means the image is safe." | Pull only indicates the client was authorized and received bytes per protocol |
| "A digest is the publisher's signature." | Digests verify bytes; signatures verify identity against a trust root |
| "The `stable` tag is always immutable." | Tags can change if policy allows |
| "A signed image has no CVEs." | Signatures do not replace scanners or code review |
| "A valid signature from anyone is fine." | Must verify allowed signer/workflow/repository |
| "A registry admin token can serve as an imagePullSecret." | Must use a read-only scoped pull identity |
| "CI robot tokens don't need rotation." | Require TTL/scope, revocation/rotation, and auditing |
| "Kubernetes verifies all OCI signatures by default." | Requires an appropriate policy engine/controller/integration |
| "Once admission passes, the tag can't change." | Mutable tags suffer TOCTOU before node pull |
| "`imagePullPolicy: Always` always re-downloads all layers." | Cached blobs can still be reused |
| "`IfNotPresent` guarantees the latest patched tag." | May keep stale local images |
| "Deleting a tag deletes all layers everywhere." | Manifests/digests/replicas/caches/GC may still retain data |
| "Object storage can be public since the registry API enforces auth." | Bypasses private blob read boundaries |
| "One index SBOM covers every platform." | Must verify subject/child manifest coverage |
| "No CVEs in the final image means no builder risk." | Build-stage/CI threats are separate |
| "An internal mirror protects against upstream compromise." | Source allowlists, digests, and signature verification are still required |
| "A Kubernetes ServiceAccount is always a registry account." | Different identities; integrations vary by platform |
| "An old Pod running fine proves registry HA is healthy." | The Pod may rely on cache without pulling anew |
| "Changing a tag is a complete rollback." | Workloads may have pulled old/new digests; check runtime |

## 47. Pre-Production Registry Security Checklist

### Registry and Storage

- [ ] Endpoints, TLS/CA, DNS, and token realms are approved.
- [ ] Object storage is private; redirects/presigned URLs have appropriate TTLs and scopes.
- [ ] Registry logs auth, push/pull, tag changes, deletes, and policy changes.
- [ ] Repository ACLs and admin rights are clearly separated.
- [ ] Protected release tags or digest promotions have overwrite protections.
- [ ] Retention/GC will not unexpectedly delete known-good rollback digests.
- [ ] HA/DR exists for API, token service, blob store, and metadata.
- [ ] Mirror/replication sources, CAs, and digest mappings are controlled.

### Build and Publish

- [ ] Untrusted PRs have no release push/sign permissions.
- [ ] Builders write only to role-appropriate repositories.
- [ ] Signers/publishers use dedicated identities, short-lived where supported.
- [ ] No registry tokens/secrets are embedded in Dockerfiles/image layers/logs.
- [ ] Base/dependency sources and remote build caches are controlled.
- [ ] Final runtime image digests are scanned, SBOM-generated, and tested.
- [ ] Provenance and signatures are attached to exact artifact digests.
- [ ] Every platform in a multi-arch release has verified coverage.
- [ ] Vulnerability exceptions/policies have approvals and expirations.

### Deployment and Runtime

- [ ] Release manifests use exact digests per policy.
- [ ] Kubernetes `imagePullSecrets` or node credentials are scoped pull-only.
- [ ] Admission verifies allowed registries and exact signer/provenance/subject.
- [ ] Pod securityContext, capabilities, mounts, IAM, secrets, and networking are appropriate.
- [ ] Runtime inventory checks digests of app, init, sidecar containers across all nodes/regions.
- [ ] Existing running Pods are re-evaluated when CVEs/trust/exceptions change.
- [ ] `ImagePullBackOff` and unauthorized pulls have alerts/on-call owners.
- [ ] Incident response plans cover tag mutation, token leaks, signer compromise, and registry outages.

### Audit and Conformance

- [ ] Every change records actor, source commit, CI run, old/new digests, and approval.
- [ ] Logs exclude bearer tokens, auth headers, or storage presigned URLs.
- [ ] Scanner/provenance evidence has retention and ACLs.
- [ ] Token rotation/revocation and emergency access are drilled.
- [ ] Negative tests verify untrusted push/pull, signature denial, and expired exceptions.
- [ ] New-node pulls are drilled when the primary registry is unavailable.
- [ ] Rollback by digest and verification of known-good artifacts happen prior to cutover.

## 48. Sample Evidence Record for a Release/Pull

```text
RELEASE-ID:
Repository: registry.example.invalid/release/orders
Artifact tag (optional human label):
Source commit / protected branch:
Build job ID + builder identity:
Candidate image digest + platform coverage:
Target release registry/repository:
Target index digest + child manifest digests:
Registry auth role (ID/scope, NOT token):
Publisher identity / approver:
Signature verification policy and result:
Provenance subject / CI workflow:
SBOM and scan report subject/datetime:
Vulnerability exception IDs and expiration:
Registry old/new tag mapping:
Upload/replication audit IDs:
Deployment namespace/workload/revision:
Admission policy version and decision:
Kubelet/CRI runtime image IDs on nodes:
ImagePullSecret/node pull role (ID, NOT value):
Rollback known-good digest:
Result: APPROVED / BLOCKED / INVESTIGATE
Evidence owner and retention:
```

This record stores metadata and IDs only, **never** tokens/private keys/secret values. When deploying across multiple architectures, explain the mapping between the index digest and selected child manifest digests rather than treating string differences as errors.

## 49. Self-Assessment Questions with Answers

**Q1.** How do an OCI image tag and a digest differ?  
**Answer:** A tag is a reference name that can be mutable; a digest identifies manifest/index bytes by hash.

**Q2.** Does a digest prove the builder was a protected release job?  
**Answer:** No. Signature/provenance and a trust policy linking identity/commit/workflow are required.

**Q3.** Is a registry returning `401` on an unauthenticated `/v2/` request always an error?  
**Answer:** No. That can be a normal Bearer challenge.

**Q4.** Does a Kubernetes Pod having pull access via `imagePullSecrets` mean the app process holds a push token?  
**Answer:** No. Kubelet/runtime uses the pull credential; app identity/secrets are separate, and Secret reference rights still require RBAC checks.

**Q5.** Why shouldn't a registry admin token be used for image pulls?  
**Answer:** The permissions are overly broad and amplify impact if leaked; only scoped read-only pull is needed.

**Q6.** How many platform images can a release tag pointing to an index digest contain?  
**Answer:** Multiple; child manifests/scan coverage must be checked across platforms.

**Q7.** Is scanning digest A and then deploying a tag moved to digest B valid?  
**Answer:** Not sufficient; bind the decision to the exact scanned and verified digest.

**Q8.** Does an internal mirror replace signer trust policies?  
**Answer:** No; a mirror only caches/serves bytes per policy, and origin and subject verification are still required.

**Q9.** Does deleting a tag immediately remove every copy of a blob from object storage and nodes?  
**Answer:** Cannot be assumed; GC, replication, and caches have separate lifecycles.

**Q10.** If a registry has an outage while Pods keep running, does that mean the registry isn't critical?  
**Answer:** No; new-node scale-out may need to pull and fail.

**Q11.** Does Docker CLI logout revoke a stolen registry token?  
**Answer:** No; revoke/rotate at the issuer/registry.

**Q12.** Does Kubernetes admission verify Sigstore signatures by default?  
**Answer:** No; policy/trust enforcement integration is required.

**Q13.** Does scanning "0 Critical" prove an image is not compromised?  
**Answer:** No; it depends on scanner coverage/database, and unknown malicious code can exist.

**Q14.** Can the same publisher identity be used for untrusted PRs and production signing?  
**Answer:** It should not be; separate trust tiers, roles, and approvals.

**Q15.** Does a successful registry push mean production is already running the new digest?  
**Answer:** No; it must be promoted, deployed, and verified via runtime image IDs/digests.

**Q16.** Can public object storage bypass registry AuthZ?  
**Answer:** Yes, if bytes can be fetched directly without going through registry authorization; buckets and CDNs must be protected.

## 50. Glossary

- **OCI:** Open Container Initiative — specifications for container images, distribution, and runtimes.
- **Registry:** Service storing and distributing OCI images/artifacts.
- **Repository:** Namespace/resource holding manifests/tags/blobs per the registry's permission model.
- **Tag:** Named reference that can change if policy permits.
- **Digest:** Content hash of a blob, manifest, or image index.
- **Image manifest:** Descriptor document pointing to an image config and layers.
- **Image index:** List of manifests across platforms/variants.
- **Layer/blob:** Content-addressable data, shareable or cacheable.
- **Distribution API:** HTTP protocol used to push/pull manifests and blobs.
- **Bearer challenge:** HTTP mechanism requiring a client to fetch/present an authorization token.
- **Token scope:** Resource/action boundaries permitted to a token.
- **AuthN/AuthZ:** Identity authentication and action authorization.
- **Robot/service account:** Machine/automation account with dedicated permissions.
- **Publisher/promoter:** Approved actor/role releasing artifacts into a release channel.
- **Signed image:** Artifact with a signature bound to a subject digest, requiring a verifier/policy trusting the right signer.
- **Attestation/provenance:** Statement about artifact creation, source, builder, and materials.
- **SBOM:** Software Bill of Materials — inventory of artifact components within tooling capabilities.
- **OCI referrers:** Mechanism referencing OCI artifacts to a subject (e.g., signatures, SBOMs) per registry/tool support.
- **Pull-through cache:** Registry mirror fetching/storing content from upstream on demand.
- **Replication:** Synchronizing artifacts/metadata between registry instances.
- **Tag immutability:** Policy preventing tag overwrites per product capability.
- **Garbage collection:** Cleaning up unreferenced blobs per retention/storage semantics.
- **Admission policy:** Allow/deny decision on Kubernetes resources at the control point.
- **CRI:** Container Runtime Interface — interface between kubelet and container runtimes.
- **`imagePullSecrets`:** Kubernetes Secret references providing credentials for image pulls.
- **`imagePullPolicy`:** Conditions under which kubelet pulls/reads local images.
- **TOCTOU:** Time-of-Check to Time-of-Use — artifacts can change between verification and execution if references are mutable.
- **Trust root:** Certificate/key/issuer/identity used by policy as the root of verification.
- **Least privilege:** Granting only the exact permissions, scope, and duration needed.
- **Defense in depth:** Multiple layers of control from build to runtime.
- **Runtime reconciliation:** Reconciling actual running state against the latest release/security policy.

## 51. Technical References

Official documentation to check APIs and semantics for the **specific versions of registry, builder, Kubernetes, and policy engine in use**:

- OCI Image Specification: https://github.com/opencontainers/image-spec
- OCI Distribution Specification: https://github.com/opencontainers/distribution-spec
- OCI Artifact Specification (historical and related links): https://github.com/opencontainers/artifacts
- Docker Registry HTTP API V2: https://distribution.github.io/distribution/spec/api/
- Docker Registry token authentication: https://docs.docker.com/reference/api/registry/auth/
- Docker CLI login and credential store: https://docs.docker.com/reference/cli/docker/login/
- Kubernetes Images and `imagePullPolicy`: https://kubernetes.io/docs/concepts/containers/images/
- Kubernetes private registry image pulls: https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/
- Kubernetes Admission controllers: https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- Kubernetes Secrets: https://kubernetes.io/docs/concepts/configuration/secret/
- Sigstore/Cosign documentation: https://docs.sigstore.dev/
- Notary Project / Notation: https://notaryproject.dev/
- ORAS OCI registry tooling: https://oras.land/
- SLSA supply chain provenance: https://slsa.dev/

Do not assume referrers, tag immutability, authorization scopes, registry deletion, or GC behave identically across products. Test against the **exact vendor/implementation/version** and verify actual storage behavior. Examples using `example.invalid` are for study only and make no real network calls.

## 52. Summary: Pull Permission Is Not Enough to Grant Trust

The registry is the intersection of **artifact publishing rights**, **content download rights**, **publisher trust**, and **node execution permissions**. A single overlooked boundary can turn an unvetted image into a production workload even while every API call reports "success".

Eight things to remember:

1. **Understand OCI objects accurately:** Tags can be mutable; manifests/indexes/layers use digests for content identity; multi-platform images require analyzing child manifests.
2. **Separate actors:** Builders, publishers, signers, scanners, registry admins, and node pullers have distinct identities/permissions.
3. **Push/pull crosses multiple boundaries:** API/auth/token services, storage redirects, mirrors, CI admission, and node runtimes each have separate policies.
4. **AuthN/AuthZ is not content trust:** Permission to download an image does not prove legitimate origin or patched CVEs.
5. **Use digest as the evidence key:** SBOMs, scans, provenance, signatures, promotion, and deployment must all bind to the exact subject.
6. **Enforce signer and runtime policies:** A valid signature is insufficient if the signer is unauthorized for that repository; trusted images still need runtime least privilege.
7. **Protect distribution state:** Restrict push/tag/delete permissions, maintain audits, TLS, secret rotation, retention, and verified DR.
8. **Verify down to the node:** A release is only truly operating properly when Pods/CRI run the approved digest and remain compliant with policy.

**Core message:** A registry is not just a place to "stash Docker images". It is a **supply-chain security boundary**. To protect it properly, DevSecOps teams must control **who can push, who can pull, which bytes are released, which signatures and provenance are trusted per policy, and which image actually runs on Kubernetes**.
