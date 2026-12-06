# Creating Appropriate Hosted, Proxy, and Group Container Repositories

## 1. Objectives and Usage Flows

Sonatype Nexus Repository can store and distribute container images using Docker/OCI Registry protocols. In CI/CD, three flows are typically required: **hosted** receives images published by the organization; **proxy** caches images from upstream; **group** provides a consolidated pull endpoint across compatible members when supported by the Nexus version and exposure method.

This lesson belongs to the **Container** chapter of the Nexus Repository operations module. The objective is to design an appropriate topology, configure endpoints properly, distinguish push/pull paths, and verify consumers receive images from the intended source.

After this lesson, you will be able to:

1. Distinguish Docker hosted, proxy, and group repositories.
2. Choose how to expose the registry via connector port or reverse proxy/subdomain.
3. Design consistent image paths, namespaces, tags, and registry hosts.
4. Configure Docker client login, pull, tag, and push.
5. Understand proxy caching, upstream credentials, manifests, and layer blobs.
6. Verify access permissions, TLS, storage, cleanup, and backup.
7. Diagnose 401/403, 404, manifest unknown, blob upload, TLS, and wrong image source errors.

> **Principle:** CI pushes internal images to Docker hosted. Developers and deployments pull through group if the topology supports it. Docker proxy caches upstream images. Do not use proxy/group as the default push target.

## 2. Distinguishing Hosted, Proxy, and Group

| Type | Role | Data Source | Typical Clients |
|---|---|---|---|
| Docker hosted | Stores images published by the organization | CI/CD push | CI push; consumer pull if granted permission |
| Docker proxy | Caches images from remote registries | Upstream on demand | Consumers pulling external images through Nexus |
| Docker group | Consolidates Docker repository members | Hosted/proxy per group config | Developers, build runners, Kubernetes pull |

### 2.1. Hosted: Where Internal Images Are Published

Suppose Nexus has a repository `docker-hosted`. CI pushes:

~~~text
registry.example.org:18443/team-a/billing:1.4.0
registry.example.org:18443/team-a/billing:git-a1b2c3d
~~~

`registry.example.org:18443` is an illustrative host/connector; `team-a/billing` is the image path; `1.4.0` and `git-a1b2c3d` are tags. One hosted repository can hold many image paths, so a separate repository is usually unnecessary for each microservice. Use namespaces/paths to group images and appropriate RBAC/content selectors for access control when supported by the format/version.

### 2.2. Proxy: Caching Images from Upstream

For example, `dockerhub-proxy` points to Docker Hub or an approved external registry. Clients pull through Nexus:

~~~text
registry.example.org:18444/library/nginx:1.27
~~~

Nexus checks its cache; only when content is missing or needs refreshing does the proxy reach out to the configured upstream. A proxy helps control access paths, reduce redundant downloads, and provide a central point of visibility. It does not turn upstream images into organization-published images; provenance remains with the original publisher.

With Docker Hub, understand the default namespace. Official images may use the `library/nginx` path, while organization-published images have their own namespace. Verify the remote URL and client image name against the exact upstream registry.

### 2.3. Group: One Pull Endpoint for Multiple Members

~~~text
docker-all (group)
  1. docker-hosted
  2. dockerhub-proxy
~~~

A group creates a consolidated pull URL, but only use it when the recipe, connector, and Nexus deployment support it. Member order affects which source is searched first. If the same path/tag exists in multiple members, avoid differing contents or strictly control member order.

**A group is a consolidated read path, not a default publish target.** If the version or topology does not support Docker groups in the needed way, use direct pull endpoints for each repository or design separate proxies/hostnames.

## 3. Reference Topology

~~~mermaid
flowchart LR
  CI["CI build + tests"] -->|push| H["docker-hosted"]
  U["External registry"] -->|remote| P["dockerhub-proxy"]
  H --> G["docker-all group"]
  P --> G
  G -->|pull| DEV["Developer"]
  G -->|pull| RUN["Build / deploy runners"]
  G -->|pull| K8S["Kubernetes nodes"]
~~~

### 3.1. When Is a New Repository Needed?

| Need | Choice | Reason |
|---|---|---|
| Multiple teams publishing images with shared policies and read permissions | One hosted, separate namespaces/paths | Avoids one repo per service |
| Sensitive images with independent ACL/retention/SLA | Separate hosted | Provides administrative boundary |
| Caching Docker Hub | Separate proxy | Distinct upstream/cache policy |
| Caching partner registry | Separate proxy | Different remote and credentials |
| Consumers needing a shared set of members | Group | Stable pull URL |
| Consumers needing different sources/permissions | Separate group | Different member set |
| Dev/staging/prod environments differing only by tag | Usually same repo/path and tags/digests | Environments do not inherently require storage boundaries |

Do not create a repository just because there is a new branch, pipeline, tag, or microservice. Create one when differences in permissions, upstreams, version policies, retention, data classification, or SLAs require an isolated boundary.

## 4. Docker Connectors: Ports and Reverse Proxies

The Docker Registry API uses registry-host endpoints, unlike Maven URLs that have `/repository/<name>/` paths. Nexus needs to expose Docker repositories through a connector or reverse proxy in a supported manner.

### 4.1. Port Connectors

Example:

~~~text
docker-hosted       -> registry.example.org:18443
dockerhub-proxy     -> registry.example.org:18444
docker-all          -> registry.example.org:18445
~~~

The ports are illustrative. Verify actual ports, HTTPS listeners, firewalls, load balancers, and TLS certificates.

~~~bash
docker login registry.example.org:18443
docker tag billing:1.4.0 registry.example.org:18443/team-a/billing:1.4.0
docker push registry.example.org:18443/team-a/billing:1.4.0
docker pull registry.example.org:18445/team-a/billing:1.4.0
~~~

A connector endpoint must be mapped to the exact Docker repository. Do not share ports arbitrarily across independent registries if the Nexus/reverse proxy configuration does not route accurately.

### 4.2. Reverse Proxy with Subdomains

Instead of exposing multiple ports, organizations can use dedicated hostnames:

~~~text
docker-hosted.registry.example.org
docker-proxy.registry.example.org
docker-all.registry.example.org
~~~

The reverse proxy forwards each hostname to the corresponding Nexus connector. DNS, TLS, Host/forwarded headers, Registry API paths, HTTP methods, body size limits, and timeouts must be properly configured, without path rewrites that break the API.

Example client usage:

~~~bash
docker login docker-hosted.registry.example.org
docker tag billing:1.4.0 docker-hosted.registry.example.org/team-a/billing:1.4.0
docker push docker-hosted.registry.example.org/team-a/billing:1.4.0
~~~

Subdomains are not created automatically by Nexus; the infrastructure team configures DNS, certificates, and routes.

### 4.3. Choosing an Exposure Method

| Criterion | Connector port | Reverse proxy/subdomain |
|---|---|---|
| Repository distinction | Port | Hostname |
| Infrastructure | Open multiple ports | DNS and routing |
| TLS | Certificate matching endpoint | Can be centrally managed at the proxy |
| Client | Host:port | Hostname |
| Configuration risk | Wrong port/mapping | Wrong Host, forwarded headers, path, body limit |

Choose one URL standard for developers, CI, and clusters. Document push and pull endpoints clearly in operational runbooks so each pipeline does not use a different address.

## 5. Creating a Docker Hosted Repository

In the Nexus UI (menu labels may vary by version):

1. Open **Settings → Repositories → Create repository**.
2. Select the Docker **hosted** recipe.
3. Set a name, e.g., `docker-hosted`.
4. Configure the connector port or reverse proxy per topology.
5. Select the deployment policy and related options per version.
6. Save the repository, verify its status and endpoint.
7. Create publisher and consumer roles, and confirm storage has sufficient capacity.

### 5.1. Release Rules

- Use consistent image paths: `team-a/billing`, `team-b/catalog`.
- Release tags indicate versions; commit tags may be added for traceability.
- Restrict push/delete permissions by namespace when supported by privileges/format.
- Do not use `latest` as an immutable deployment identifier.
- Record the manifest digest after pushing; deployments prefer approved digests.
- Define who is permitted to overwrite tags and delete images.

**A tag is not a digest.** A tag can be updated to point to a different manifest; a digest identifies specific manifest/index content. Immutability must be protected by permissions, policies, and publish workflows.

## 6. Creating a Docker Proxy Repository

Proxy caches images from a remote. Example design:

~~~text
Name: dockerhub-proxy
Format: Docker
Type: proxy
Remote storage: approved upstream registry
Connector: dedicated endpoint or reverse proxy host
~~~

In the UI, select the Docker **proxy** recipe and enter the remote storage URL per the running Nexus version's documentation. For Docker Hub, verify the Sonatype-recommended remote URL; do not guess URLs from a web browser.

### 6.1. Upstream Authentication and Rate Limits

Some upstreams require authentication or limit pulls per account/IP. When configuring:

- Use a dedicated account/token if required by the upstream.
- Grant read-only, least-privilege scope.
- Do not write usernames/passwords in READMEs or logs.
- Monitor rate limits and 401/403 errors in outbound logs.
- Comply with the upstream's terms and usage policies.
- Maintain a rotation plan and re-test the proxy after rotation.

A proxy can serve cached images when the upstream is temporarily unavailable. However, a cache is not a long-term backup or a guarantee that every previously stored tag/digest remains available.

### 6.2. Caching and Refreshing Content

A proxy can cache manifests, metadata, and layers. Behavior depends on configuration, cache headers, media types, and version:

- Clients may continue receiving cached manifests while still valid.
- Tag/manifest requests differ from blob layer requests.
- Cached layers can be reused by digest.
- Cache misses require upstream connectivity; remote errors can cause requests to fail.
- Invalidating Cache does not fix a mis-published internal image.

Do not assume Maximum Metadata Age/Component Age behave identically across all Docker versions. Inspect actual configurations and request logs before making changes.

## 7. Creating a Docker Group Repository

A group provides a shared pull endpoint when multiple sources need to be combined. If the instance supports Docker groups:

1. Select the Docker **group** recipe.
2. Set a name, e.g., `docker-all`.
3. Select compatible Docker member repositories.
4. Order members intentionally.
5. Configure a dedicated connector/reverse proxy endpoint.
6. Grant read permissions on the group to consumers.
7. Test image paths from each member through the group.

Example:

~~~text
docker-all
  1. docker-hosted
  2. dockerhub-proxy
~~~

Hosted is typically placed first to prioritize internal images. Avoid having the same path/tag with different bytes in multiple members without clear rules.

**Verify by version/edition:** Docker group support, connector behavior, and reverse proxy configuration can vary by Nexus Repository version/edition and deployment mode. Check available recipes in the instance, read the exact version's documentation, then test login, manifest, config, and layer downloads. Do not assume a group can accept pushes just because a hosted member inside it accepts pushes.

## 8. Docker Client: Login, Tag, Push, and Pull

### 8.1. Hosted Login

~~~bash
docker login registry.example.org:18443
~~~

Enter username/token via prompt or CI secret, avoiding passing passwords directly on the command line. For pipelines:

~~~bash
printf '%s' "$NEXUS_DOCKER_PASSWORD" |
  docker login registry.example.org:18443 \
    --username "$NEXUS_DOCKER_USER" --password-stdin
~~~

Ensure shell tracing is disabled so variables are not exposed; CI masking must be configured. Developers can use a Docker credential helper.

### 8.2. Tag and Push

~~~bash
docker build -t billing:1.4.0 .
docker tag billing:1.4.0 \
  registry.example.org:18443/team-a/billing:1.4.0
docker push registry.example.org:18443/team-a/billing:1.4.0
~~~

The full image name includes the registry host/port, path, and tag. If the registry host is omitted, Docker may interpret it as Docker Hub and push to the wrong place.

### 8.3. Pulling via Group/Proxy

~~~bash
docker login registry.example.org:18445
docker pull registry.example.org:18445/team-a/billing:1.4.0
docker pull registry.example.org:18445/library/nginx:1.27
~~~

These two commands may be served by hosted or proxy depending on group configuration. To confirm the source, check member contents/logs and digests rather than just looking at the command.

### 8.4. Inspecting Images and Manifests

~~~bash
docker image inspect registry.example.org:18445/team-a/billing:1.4.0
docker buildx imagetools inspect registry.example.org:18445/team-a/billing:1.4.0
~~~

These commands display image config or manifest depending on tool version. Record the **digest returned by the registry**, specifying whether it is a manifest or index digest. The local image ID does not necessarily equal the registry manifest digest; these are identifiers at different layers.

## 9. Authentication, RBAC, and TLS

The Docker Registry API typically uses a challenge/auth flow: the client receives `401` with `WWW-Authenticate`, then obtains a bearer token from the realm returned by the registry. Therefore, a reverse proxy changing hostnames/HTTPS or rewriting headers can break the token flow even if UI login works.

| Principal | Target Permissions | Should Not Grant by Default |
|---|---|---|
| Developer | Pull from approved group/proxy | Push/delete all images |
| CI publisher | Push to assigned hosted/path | Nexus admin |
| Deployment node | Pull from group/hosted | Push |
| Security/audit | Read metadata/reports per scope | Edit/delete |
| Nexus admin | Administer repos, roles, connectors, storage | Admin tokens inside workloads |

RBAC, repository privileges, and content selectors can help segregate permissions; test Registry API scope including manifests, tags, and blobs. Group read permission may allow reading content through the group endpoint. Do not put confidential repositories into public groups.

TLS checklist:

- HTTPS on the Docker endpoint used by clients.
- Certificate chain has matching hostname/SAN and is trusted by Docker hosts.
- Reverse proxy passes `Host` and forwarded headers per Sonatype documentation.
- Body limits and timeouts sufficient for large layers.
- Do not use insecure registry to work around certificate errors.
- Control outbound TLS to proxy upstreams.

When x509 errors occur, fix the CA chain, SAN, and trust store; do not disable TLS verification.

## 10. Storage, Layers, Cleanup, and Backup

A Docker image consists of manifests, configs, and layer blobs. Multiple images can share layers; logical size summed across tags does not equal total unique bytes in the blob store.

| Component | Meaning |
|---|---|
| Manifest | Lists config and layers |
| Image config | Metadata, entrypoint, env, history |
| Layer blob | Filesystem layer content |
| Tag | Name that can point to a manifest |
| Digest | Hash of a manifest/index or blob |
| Blob store | Nexus-side storage for bytes |

### 10.1. Retention and Cleanup

Cleanup must account for running/rollback releases, temporary tags, multi-platform manifests, shared layers, proxy caches, and the possibility of upstreams deleting or mutating tags. Retention must align with SLA/backup/recovery requirements.

Nexus cleanup policies/tasks and space reclamation depend on format/version/edition. Use Sonatype-supported mechanisms; do not delete blobs/manifests directly via the filesystem or database. Before production cleanup, define the rollback window and test restores.

### 10.2. Backup and Restore

Nexus backups require consistency across the database, blob store, and configuration per supported methods. Snapshotting a blob store directory alone is not inherently sufficient to restore a registry. Test restores in an isolated environment and verify:

- Hosted manifests/configs/layers are accessible.
- Tags/digests still point to the right content.
- Consumers can pull using real permissions.
- Group members/connectors and proxy upstreams are accurate.
- Pipelines resolve the expected images.

## 11. Testing Matrix

| Test | Hosted | Proxy | Group |
|---|---|---|---|
| Login | Publisher/reader per permission | Reader per policy | Reader |
| Push new image | Valid publisher | Do not use as target | Do not use as target |
| Pull existing image | Yes | If in cache/remote | From appropriate member |
| Pull upstream image | Not the purpose | Yes if upstream permits | If proxy is a member |
| Verify digest | Compare to published digest | Compare to upstream/cache | Compare to member and response |
| Unauthorized | 401/403 per auth/RBAC | 401/403 or remote auth | Check group/member |

### 11.1. Lab Exercises

Illustrative lab endpoints:

~~~text
docker-hosted  -> registry.example.org:18443
docker-proxy   -> registry.example.org:18444
docker-group   -> registry.example.org:18445
~~~

**Exercise A — Hosted**

1. Create a Docker hosted repo and lab connector.
2. Create a least-privilege publisher account.
3. Log in, build, and push a dedicated image path/tag.
4. Pull it back using a read-only consumer.
5. Record the manifest digest.

**Exercise B — Proxy**

1. Create a Docker proxy pointing to an allowed upstream.
2. Configure credentials if required by the remote.
3. Pull an image/tag for the first time; observe outbound requests/cache.
4. Pull again to verify cache behavior.
5. Cross-check digests and logs.

**Exercise C — Group**

1. Create a group containing hosted and proxy if supported by the instance.
2. Set member order intentionally.
3. Expose the group via connector/reverse proxy.
4. Pull a hosted image and an upstream image through the group.
5. Cross-check the member repository, request logs, and digests.
6. Confirm a pull-only account cannot push to the group.

**Exercise D — Reverse Proxy/TLS**

1. Configure a dedicated lab hostname.
2. Check DNS/certificates from the Docker client machine.
3. Log in and pull/push per target.
4. On errors, capture `WWW-Authenticate`, HTTP status, `Host`/forwarded headers, and reverse proxy logs.
5. Restore standard configuration and test without using insecure registry.

### 11.2. Pass Criteria

- Hosted, proxy, and group accurately distinguished.
- Publishers only push to authorized hosted repositories.
- Consumers pull the right images via group/proxy.
- Connector port or reverse proxy route matches client URLs.
- TLS and bearer-token challenge work.
- Image paths, tags, and manifest digests accurately identified.
- Cache/upstream behavior verified.
- Cleanup/backup does not lose needed images.
- No secrets in source, logs, or image metadata.

## 12. Troubleshooting

| Symptom | Common Cause | Check |
|---|---|---|
| `unauthorized: authentication required` | Logged into wrong host/port, token realm URL unreachable | Docker login, `WWW-Authenticate`, reverse proxy |
| Persistent HTTP 401 | Wrong user/token, `Host` header or auth flow error | Auth challenge, TLS, and Nexus logs |
| HTTP 403 on push | User lacks upload privilege | Nexus role/privilege, hosted target |
| `denied: requested access to the resource is denied` | Wrong namespace/path or push permission | Registry host, image path, account |
| `manifest unknown` | Tag/manifest does not exist or wrong path | Check manifest/tag in members and remote |
| `blob unknown` or layer upload/download error | Blob cache/storage issue or truncated upload | Blob requests, logs, storage, proxy limits |
| `manifest invalid` | Unsupported or altered manifest/media type | Client/build version and media type |
| `x509: certificate signed by unknown authority` | Docker daemon does not trust CA/certificate | CA store, SAN, and TLS chain |
| Login succeeds but push fails | Auth succeeded but lacks permission or pushed to group/proxy by mistake | Hosted endpoint and RBAC |
| Pull via group yields unexpected image | Member order, same path/tag exists in multiple sources | Group order and digest per member |
| Upstream image updated but proxy serves old one | Cache/metadata age or upstream mutated tag | Cache policy, invalidate cache, outbound logs |
| Large image upload gets 413/timeout | Reverse proxy body limit, timeout, or storage pressure | Proxy limits, ingress logs, blob store |
| Nexus out of disk space | Blob store growing, insufficient cleanup/compact | Storage metrics, cleanup tasks, capacity plan |

### 12.1. Investigation Workflow

1. Record endpoint host/port, image path/tag/digest, timestamp, and client version.
2. Identify whether the operation is login, push, pull, manifest, or blob.
3. Read the status, response body, and `WWW-Authenticate`.
4. Cross-reference Nexus request logs and reverse proxy logs.
5. Check repository type, connector, group order, roles, and path.
6. For proxy, check remote URL, outbound logs, cache, and rate limits.
7. For pulled images, compare manifest digests and platforms; do not compare tags alone.
8. Retry on a lab image after fixing endpoint/policy/permissions.
9. Do not delete blobs/caches manually and do not disable TLS verification.

## 13. Pre-Production Checklist

| Item | Question |
|---|---|
| Topology | Which images are hosted, which upstreams are proxied, which consumers use groups? |
| Namespace | Is there a naming convention per team/service? |
| Endpoint | Connector port or reverse proxy/subdomain; who manages DNS/TLS? |
| Authentication | Which accounts do publishers, developers, and cluster pulls use? |
| RBAC | Who pushes, pulls, deletes? How are sensitive images isolated? |
| Group order | Which member takes precedence? Are there path/tag collisions? |
| Upstream | Remote URL, credentials, rate limits, and routing rules? |
| Cache | Are metadata/component/negative caches properly tuned? |
| Storage | Blob capacity, growth, monitoring, and alerts? |
| Cleanup | How long are releases/rollbacks retained? |
| Backup | How are database/blob/config backed up and restore-tested? |
| Supply chain | Are there digest pinning, SBOMs, signatures/attestations, and scans? |
| Operations | Are dashboards, logs, runbooks, and owners in place? |

## 14. Self-Check Questions

1. **What is Docker hosted used for?** Receiving images built and published by the organization.
2. **What is Docker proxy used for?** Caching images from upstream on demand.
3. **What is Docker group used for?** A consolidated pull endpoint across members when supported by version/topology.
4. **Should you push to a group/proxy?** Publish to a specific hosted repository.
5. **What is the difference between a connector port and a reverse proxy?** One model distinguishes registries by port, the other by hostname/route.
6. **How do 401 and 403 differ?** 401 relates to auth/challenge; 403 usually means the identity is known but lacks permission for the operation, and reverse proxy rules should also be checked.
7. **Does tag `1.4.0` guarantee an immutable image?** No; record the digest and protect push permissions.
8. **What does an image consist of?** Manifest/index, config, and layer blobs.
9. **Why not delete blobs via the filesystem?** It can corrupt metadata/indexes and layer sharing; use supported cleanup/restore mechanisms.
10. **Why might login succeed but push return 403?** The account lacks write privilege or hit the wrong endpoint.
11. **What should be checked if a group pull returns an image from the wrong source?** Member order, member contents, path/tag, and digest.
12. **Does a proxy cache hit require calling upstream every time?** No, depending on cache validity/refresh policy.

## Official References

- [Sonatype – Docker Repositories](https://help.sonatype.com/en/docker-repositories.html): Docker hosted/proxy/group and repository properties.
- [Sonatype – Docker Registry Configuration](https://help.sonatype.com/en/docker-registry-configuration.html): connectors, reverse proxies, and Docker client endpoints.
- [Sonatype – Repository Types](https://help.sonatype.com/en/repository-types.html): hosted, proxy, and group.
- [Sonatype – Routing Rules](https://help.sonatype.com/en/routing-rules.html): restricting remote paths on proxies.
- [Sonatype – Repository Actions](https://help.sonatype.com/en/repository-actions.html): invalidate cache and repository actions.
- [Docker – Registry authentication](https://docs.docker.com/reference/api/registry/auth/): bearer token challenge/auth flow.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): registry API, manifests, and blobs.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): image manifest, config, layers, and digests.

*Repository names, hosts, connector ports, image paths, and tags are examples. Docker group support, connector/reverse proxy behavior, and caching vary by Nexus version/edition. Before applying to production, consult the documentation for the exact instance and test pull/push with an actual Docker client.*
