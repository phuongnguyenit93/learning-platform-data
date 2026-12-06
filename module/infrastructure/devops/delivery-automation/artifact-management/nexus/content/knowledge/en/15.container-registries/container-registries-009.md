# Scoping Nexus Registry Responsibilities Against Specialized Container Topics

## 1. Objectives and Responsibility Boundaries

Sonatype Nexus Repository can store, proxy, and distribute container images using Docker/OCI registry formats supported by the version and edition. In build/release pipelines, CI publishes images to a hosted repository; developers, CI, or clusters pull images from authorized endpoints; proxy repositories fetch images from upstream and cache them per Nexus mechanisms.

A container platform also includes builders, runtimes, orchestrators, networking, storage, vulnerability scanners, image signers, admission controllers, and observability systems. Nexus fulfills the role of **artifact repository and registry endpoint**; it does not replace components that build, run, orchestrate, or protect runtime workloads.

This lesson in the **Container** chapter helps you:
- Understand Nexus Docker/OCI hosted, proxy, and group repositories.
- Distinguish endpoints, image paths, tags, manifest digests, and layers.
- Define responsibilities across the registry, builder, scanner, signer, and runtime.
- Design push/pull flows between CI, Nexus, and clusters.
- Control TLS, authentication, authorization, namespaces, tags, and digests.
- Build acceptance tests and operational runbooks.

**Scope:** Examples use Nexus Repository 3 and Docker/OCI-compatible registry endpoints. Connectors/ports, reverse proxies, Bearer Token Realm, groups, and media types depend on version/edition. Domains and repository names are illustrative; consult documentation for the deployed version.

## 2. What Is the Registry Responsible For?

A container registry stores and distributes image artifacts. Within supported product boundaries, the Nexus registry can receive images from publishers, store and serve manifest/config/layer blobs, serve tags/digests, proxy upstream images, aggregate repositories into groups, authenticate and authorize clients, manage artifact lifecycles and blob store capacity, and provide logs/APIs or operational data supporting traceability.

| Question | Registry Scope |
| --- | --- |
| Where are images published? | Hosted repositories and push endpoints |
| Where are external images fetched from? | Proxy repositories and upstreams |
| Which URL do clients pull through? | Registry endpoint or group |
| Which image does a tag point to? | Manifest/tag resolution |
| Are contents byte-exact? | Digests and checksums |
| Who can push/pull? | Authentication, roles, and privileges |
| How long are artifacts retained? | Configured retention/cleanup |
| Does the registry still have space? | Blob store/storage monitoring |

Nexus is a controlled artifact distribution point; a registry is not a server that runs containers.

## 3. Functions Outside the Registry

| Need | Component Performing It | Relationship to Nexus |
| --- | --- | --- |
| Write Dockerfiles, build images | BuildKit, Buildah, Kaniko, or chosen builder | Supplies base images and receives resulting images |
| Run containers | Docker Engine, containerd, or other runtimes | Runtime pulls images from Nexus |
| Orchestrate workloads | Kubernetes, OpenShift, or orchestrator | Nodes pull images via registry |
| Networking/service discovery | CNI, service mesh, platform networking | Does not replace runtime networking |
| Persistent storage | CSI and storage platforms | Does not replace runtime volumes |
| Vulnerability scanning | Trivy, Grype, or approved scanners | Stores images; scan results belong to scanner/workflow |
| Image signing, attestations | Cosign/Sigstore or other solutions | Can distribute signature data if workflow supports it |
| Admission policies | Admission controller/policy engine | Does not independently decide which workloads deploy |
| Runtime detection | Runtime security platform/agents | Does not monitor running processes |
| Logs, traces, metrics | Observability stack | Does not replace application monitoring |
| Workload secrets | Secret manager/orchestrator | Does not inject secrets automatically |

Integrating with other tools does not mean those functions reside inside the registry. Architectures must specify which system builds, scans/signs, stores images, and authorizes deployments.

## 4. Hosted, Proxy, and Group for Container Images

### 4.1. Hosted

Hosted repositories receive images pushed by CI or internal publishers. For example, `docker-releases` for official release images and `docker-development` for dev images if the organization needs lifecycle separation. Hosted is an authenticated push target; restrict namespaces, push permissions, tag overwrite policies, retention, and storage capacity.

### 4.2. Proxy

Proxy repositories fetch images from upstreams such as Docker Hub or vendor registries and cache them per Nexus capabilities—for example, `dockerhub-proxy` or `vendor-images-proxy`. Proxies centralize endpoints, caching, and source control, but do not automatically prove an image is safe. Consider upstream auth, token exchange, rate limits, TLS, quotas, and terms of use.

### 4.3. Group

Groups combine same-format repositories into a shared read endpoint when supported by the Nexus version. Example:

```text
docker-public (group)
  - docker-releases (hosted)
  - approved-base-images (hosted or proxy)
  - dockerhub-proxy (proxy)
```

Consumers pull through the group; CI publishes to hosted. Member order, permissions, and tag/manifest resolution behavior must be verified per Docker/OCI implementation. Do not assume Docker groups behave identically to Maven groups in every respect.

```mermaid
flowchart TD
    SRC["Source + Dockerfile"] --> CI["CI image builder"]
    CI --> SCAN["Scanner / policy gate"]
    SCAN --> SIGN["Signer / provenance"]
    SIGN --> HOST["Nexus hosted"]
    EXT["External registry"] --> PROXY["Nexus proxy"]
    HOST --> GROUP["Nexus group / pull endpoint"]
    PROXY --> GROUP
    GROUP --> NODE["Container runtime on node"]
    NODE --> RUN["Running workload"]
```

Illustrative diagram; scanning/signing can occur before or after pushing depending on tooling. Only the orchestrator/runtime actually pulls and runs workloads.

## 5. Images, Tags, Digests, Manifests, and Layers

Images are typically referenced as follows:

```text
registry.example.org/team/payments-api:2.7.1
```

Hostname/port identifies the registry, path identifies the namespace/image name, and tag is a label used to locate a manifest. Manifests describe config and layer blobs; OCI also provides image indexes for multi-platform images.

### 5.1. Tags and Digests

Tags like `2.7.1`, `stable`, or `latest` can be updated to point to different manifests. Tags are convenient, not always immutable identifiers. Digests typically take the form `sha256:...` and identify manifest content by hash. Pulling by digest targets an exact verified manifest:

```bash
docker pull registry.example.org/team/payments-api@sha256:REPLACE_WITH_DIGEST
```

Replace the placeholder with a digest obtained from the registry or a trusted release record. For multi-platform images, the image index digest can differ from each platform's manifest digest; record the digest type explicitly in release records.

### 5.2. Manifests and Layers

Manifests contain descriptors referencing config/layers. Layers hold filesystem contents transferred to clients. Multiple images can share layers with the same digest, so each tag does not necessarily require a full independent physical copy.

Pulls can fail during manifest retrieval, blob authentication, redirects/object storage, layer transfer, timeouts, or incompatible media types. A tag appearing in the UI does not prove runtimes can download all layers.

### 5.3. Docker Schemas and OCI Media Types

Docker and OCI have differing media types and manifest representations. When building multi-platform images or converting formats, verify which manifests/indexes the builder emits, whether the Nexus version supports them, whether proxy upstreams return compatible media types, which OS/architectures the runtime supports, and whether the digest belongs to an index or platform manifest. Never manually edit internal manifests/blobs to fix format mismatches.

## 6. Endpoints, DNS, TLS, and Reverse Proxies

Docker clients require a registry endpoint. Nexus can use connector ports or reverse proxy endpoints depending on deployment. Illustrative example:

```text
Registry endpoint: registry.example.org
Hosted repository: docker-releases
Reverse proxy: HTTPS :443
Nexus connector: administrator-configured port
```

Obtain hostnames/ports from actual Nexus and DNS configurations. Do not construct URLs using the Maven `/repository/<name>/` pattern because Docker Registry API has its own routing and authentication challenges.

Production deployments should use stable DNS, HTTPS with valid certificates, reverse proxies configured per Nexus Docker connector guidance, preserved headers needed for Registry API/Bearer token challenges, timeouts/body-sizes suited to layer uploads/downloads, and verified redirects/chunked uploads. Never expose Nexus administrative ports to the Internet as a substitute for registry endpoints.

### 6.1. TLS Trust

```bash
docker login registry.example.org
```

Clients may prompt interactively for credentials or use a credential helper. If using a private CA, install the CA via the Docker client/runtime trust mechanism. Never use insecure registries or disable TLS verification in production.

When Kubernetes pulls images, the node runtime is the client connecting to the registry. A developer laptop trusting the CA does not prove worker nodes trust the CA; configure trust on the actual nodes/runtimes or managed platform.

### 6.2. Authentication Challenges

Docker Registry V2 typically uses challenges so clients obtain tokens based on `realm`, `service`, and `scope`. In Nexus, Docker Bearer Token Realm or related auth mechanisms must align with connectors/reverse proxies. Realm names and enabling steps depend on version. When login returns 401, inspect challenge headers, hostnames, HTTPS, realms, credential helpers, and permissions; never embed tokens in URLs.

## 7. Pushing and Pulling Images Through Nexus

Suppose CI builds a local image:

```bash
docker build -t payments-api:2.7.1 .
```

Attach the registry path:

```bash
docker tag payments-api:2.7.1 registry.example.org/team/payments-api:2.7.1
```

Log in and push:

```bash
docker login registry.example.org
docker push registry.example.org/team/payments-api:2.7.1
```

The image path must match the connector/hosted repository. Routing methods vary by connector and reverse proxy; verify the exact endpoint instead of copying examples.

Pull by tag:

```bash
docker pull registry.example.org/team/payments-api:2.7.1
```

Or pull by digest:

```bash
docker pull registry.example.org/team/payments-api@sha256:REPLACE_WITH_DIGEST
```

A successful pull only proves the client can retrieve the image in that context. It does not prove the image was scanned, signed, or approved for deployment. Those checks must be bound to the digest. After pushing, store image name, tag, manifest digest, platform, Git SHA, CI run, builder/base-image version, scan result, signature/attestation reference, repository, and push timestamp.

## 8. Build, Scan, Sign, and Runtime Boundaries

### 8.1. Build

Builders read Dockerfiles/contexts, pull base images, execute build stages, and produce layers/manifests. Nexus can supply base images via proxy or receive built images, but it does not execute Dockerfile instructions, construct layers from source, or replace BuildKit/Buildah/Kaniko.

When builds fail, distinguish failing to pull base images, failing Dockerfile commands, runners running out of disk/cache, incompatible platforms, or succeeding locally while pushing to Nexus fails.

### 8.2. Scan

Scanners analyze OS packages, language libraries, and components inside images. Scanners maintain their own vulnerability feeds, policies, exceptions, and thresholds. Never assume an image is automatically safe simply because it is stored in Nexus. Bind scan results to digests and scan timestamps; if a tag moves to another digest, old image results do not apply to the new image.

### 8.3. Signing and Provenance

Signing/attestation tools generate signatures, certificates, provenance, or SBOMs. The registry can distribute related artifacts if workflows and formats support it, but Nexus does not inherently verify signatures or prove an image was produced by a trusted builder.

Admission/deployment policies must check signatures/provenance: digest signed by a trusted identity, approved source repository/commit, valid builder identity/workflow, SBOM/attestation bound to the exact digest, and exceptions carrying an owner/reason/expiration.

### 8.4. Runtime and Orchestration

Kubernetes/container runtimes pull, unpack layers, create containers, and run processes. Scheduling, probes, network policies, volumes, resource limits, secret injection, and autoscaling belong to the cluster/platform. Nexus only needs to remain available as a registry endpoint accessible to authorized nodes.

`ImagePullBackOff` is a Kubernetes state indicating the node failed to pull an image and is retrying; it is not a Nexus-specific error code. Read Pod events/runtime logs to uncover root causes like unauthorized, not found, x509, DNS timeouts, or unsupported manifests.

## 9. Traceable CI/CD and Releases

```mermaid
flowchart TD
    G["Protected source commit/tag"] --> B["Build image"]
    B --> I["Record digest"]
    I --> S["Scan + policy"]
    S --> Q{"Gate passes?"}
    Q -- No --> F["Stop release"]
    Q -- Yes --> A["Sign / provenance"]
    A --> P["Push/promote in Nexus hosted"]
    P --> V["Pull by digest and verify"]
    V --> R["Release approval"]
    R --> D["Deploy using digest"]
    D --> O["Runtime monitoring"]
```

The exact order of push/scan/sign depends on tooling; some scanners require images in the registry while others analyze locally before push. What matters is that scans/signatures bind to the **same digest** that is promoted and deployed.

| Job | Recommended Endpoint/Permissions |
| --- | --- |
| Build from untrusted pull requests | Pull base images; no release push permissions |
| Development publish | Push to dev hosted, scoped namespace |
| Release publish | Push/promote to release hosted via protected jobs |
| Production deploy | Pull-only via approved endpoint |
| Nexus administration | Dedicated admin, audited/change-controlled |

Do not grant admin credentials to build runners or push secrets to untrusted forks. Separate read/write when architecture allows.

Example Kubernetes deployment using a digest:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      containers:
        - name: app
          image: registry.example.org/team/payments-api@sha256:REPLACE_WITH_DIGEST
```

This is an illustrative image reference only; replace the digest with a value verified by the release pipeline. The cluster deploys manifests; Nexus does not deploy workloads.

## 10. Namespace Security, Permissions, and Tags

Segregate roles: developers pull images; development CI pushes to dev namespaces; release CI pushes/promotes through gates; production runtimes are pull-only; Nexus administrators manage connectors/repositories/groups/realms. Verify effective permissions, anonymous access, token scopes, and reverse proxy auth. Readers should not push to hosted; runtime pull identities do not need delete/edit.

Use clear namespaces such as `team-a/payments-api`. Avoid ambiguous internal/public image names behind the same endpoint. With public proxies, evaluate namespace collisions and actual group resolution sources. Member order alone does not verify sources or signatures.

Tags like `latest`, `stable`, or `prod` can mutate. Release workflows should use versioned tags, restrict release tag overwrites per Nexus version capabilities/policies, record digests after pushing, promote the exact same digest across environments, deploy by digest when reproducibility is needed, and audit retag/delete/policy changes.

Do not assume Docker hosted deployment policies match Maven's. Verify actual behavior for the Docker format/version.

## 11. Retention, Cleanup, and Storage

Images consist of manifests, configs, and blobs; multiple images can share layers. Deleting a tag does not necessarily free physical bytes immediately if layers remain referenced by other manifests or the backend requires cleanup/compaction.

Retention must consider how many releases to keep for rollback, dev tags cleanable sooner, images actively used by QA/clusters, shared layers, digests in deployment records, audit/incident/legal holds, backups, and blob store growth rates.

Use Nexus-supported cleanup policies/tasks. Never delete blob files or modify internal metadata directly. Test cleanup in a sandbox and confirm required digests remain pullable. Backup/restore must keep metadata/database, blob store, and config consistent; after restore, verify manifests, configs, layers, tags, digests, and end-to-end pulls.

## 12. Troubleshooting Runbook

| Symptom | Layer to Check | Investigation Direction |
| --- | --- | --- |
| `docker login` 401 | Auth/realm/token | Bearer challenge, credential helper, realm, roles |
| Login succeeds but push fails | Hosted/write/upload route | Connector, path, token scope, body size, timeouts |
| Large layer times out | Proxy/network/storage | Timeouts, upload buffering, disk/blob store |
| Pull 404 | Tag/path/member | Image path, tag, group members, upstream |
| Pull 403 | Read privilege/token scope | Runtime identity, anonymous policy, roles |
| TLS certificate error | Client/node trust | Hostname, CA chain, connecting host's trust store |
| Manifest media type error | Client/format | Docker/OCI schema, multi-platform index, versions |
| Manifest works but blob fails | Layer transfer/storage | Blob URLs, redirects, range requests, disk, logs |
| `ImagePullBackOff` | Kubernetes/node runtime | Events, `imagePullSecrets`, DNS/TLS, architecture |
| New tag yet workload runs old image | Runtime cache/pull policy | Digest, rollout, `imagePullPolicy`, node cache |
| Wrong image despite right tag | Mutable tag/source | Digest, manifest, hosted/proxy/group, provenance |
| Upstream rate limited | Proxy/upstream | Credentials, quotas, caching, retries |

For `ImagePullBackOff`, investigate:
1. Does the Pod's image reference have the right registry/namespace/tag/digest?
2. Does the Pod/ServiceAccount have an `imagePullSecret` in the right namespace?
3. Can worker nodes resolve DNS and connect via HTTPS to the registry?
4. Do node runtimes trust the CA and have valid credentials?
5. Does the manifest have a platform matching the node?
6. Do Nexus logs show the request?
7. If yes, check repositories, members, privileges, upstream, and blob store.

Do not assume Nexus is at fault simply because the image reference points to Nexus; requests may never be reaching the registry.

Sample incident record:

```text
Incident ID / timestamp:
Nexus version / repository / group:
Registry hostname / connector / reverse proxy:
Client and runtime versions:
Image reference (tag and digest):
Git commit / CI run / builder:
Push/pull request ID and HTTP error:
Manifest/media type / OS-architecture:
Authentication principal (do not record token):
TLS/DNS/network observations:
Blob store and capacity:
Scan/sign/provenance reference:
Actions, impact, and verification results:
```

Never include tokens, passwords, private keys, or raw authorization headers in reports.

## 13. Pre-Production Acceptance Testing

1. Create a small test image containing a build ID.
2. Log in with a publisher having write permission on the right hosted repository.
3. Push a test tag.
4. Retrieve the manifest digest from a supported client/UI/API.
5. Pull using a read-only account from the intended consumer endpoint.
6. Verify the digest and run a test container in a sandbox.
7. Pull by digest, not solely by tag.
8. Verify the upstream proxy with an approved public image.
9. Confirm readers cannot push; publishers cannot edit repository configs.
10. Verify TLS/DNS from representative developer, CI runner, and worker node hosts.
11. Test cleanup in a sandbox; verify retained digests.
12. Document Nexus/client/runtime/reverse proxy versions and evidence.

Duplicate tags, unauthorized pushes, missing manifests, and upstream outages should be tested in sandbox repositories, never in production.

## 14. Practice Scenarios

**Scenario A.** Image build succeeds, but push fails.

**Answer:** Building and registry storage are separate steps. Check endpoints/connectors, login, token scope, paths, write privileges, TLS, and reverse proxies. Do not modify the Dockerfile when local builds succeed but pushes are rejected.

**Scenario B.** Developer push succeeds, Kubernetes reports `ImagePullBackOff`.

**Answer:** The node runtime is the pull client. Check the image reference, `imagePullSecrets`, DNS/TLS trust on nodes, networking, read permissions, manifest architecture, and Pod events. Logging in from a laptop does not prove nodes have access.

**Scenario C.** The `stable` tag was updated, yet production still runs the old image.

**Answer:** Tags are mutable and runtimes have caches/pull policies. Compare digests, rollouts, `imagePullPolicy`, and node caches; for reproducible releases, deploy approved digests.

**Scenario D.** Login succeeds, but large layer uploads time out.

**Answer:** Check the reverse proxy, body size/upload buffering, timeouts, connectors, and blob store. Auth succeeding does not prove uploads complete cleanly.

**Scenario E.** Scanner flags critical CVEs even though the image is stored in Nexus.

**Answer:** Storage does not equate to scanned/safe. Bind scans to digests and enforce release/admission gates; scanners/policy engines perform the analysis.

**Scenario F.** A team wants to use Nexus instead of Kubernetes.

**Answer:** Nexus distributes image artifacts; Kubernetes orchestrates workloads and runtimes execute containers. The two systems integrate via image references and pull permissions, but do not replace each other.

**Scenario G.** After cleanup, inventory still lists a tag, yet pulling layers fails.

**Answer:** Check cleanup tasks, manifest/blob consistency, shared layers, storage, and logs. Verify backup/restore; never modify blobs manually.

## 15. Acceptance Checklist

- [ ] Nexus version/edition supports the needed Docker/OCI formats.
- [ ] Hosted, proxy, and group have clear roles, members, and endpoints.
- [ ] CI publishes to hosted; developers/runtimes pull from approved endpoints.
- [ ] DNS, HTTPS, CA trust, connectors, and reverse proxies verified from real clients.
- [ ] Bearer Token Realm/auth flows and read/write roles verified.
- [ ] Internal namespaces cannot be served erroneously by public proxies; tag overwrites controlled.
- [ ] Releases record tags and digests; production can pin digests.
- [ ] Build, scan, sign, provenance, and admission gates have clear owners.
- [ ] Scan/sign results bound to exact digests.
- [ ] Runtimes/nodes have pull access, DNS, TLS, and matching architectures.
- [ ] Retention accounts for shared layers, rollbacks, audits, and storage.
- [ ] Backup/restore covers consistent metadata and blob store.
- [ ] Runbooks exist for 401/403/404, TLS, timeouts, media types, and `ImagePullBackOff`.
- [ ] Push/pull/duplicate/unauthorized tests executed in sandbox.

## 16. Conclusion

Nexus container registries manage **image artifacts and distribution flows**: hosted receives internal images, proxy caches upstreams, and group provides a consolidated pull endpoint when supported. The registry stores manifests/configs/layers and serves tags/digests; it does not build images, run containers, orchestrate Kubernetes, scan every image, sign artifacts, or monitor runtimes.

A reliable architecture connects each specialized component properly: builders produce images; scanners/signers verify and record provenance; Nexus stores/distributes artifacts; clusters/runtimes pull by digest and enforce deployment policies. With clear endpoints, permissions, TLS, digests, retention, and responsibility boundaries, organizations can use Nexus safely in CI/CD without mistaking a registry for the entire container platform.
