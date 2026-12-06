# Controlled Image Registries and Distribution

## Role-Based Read and Write Permissions for Repositories

Registries store images and expose APIs for clients to push, pull, or inspect manifests and layers. Within an organization, not every user or pipeline needs the same permissions: production deployers generally only need read access to released images; build pipelines need write access to their application's repository; registry operators may need to manage projects, retention, or membership. Role-based access control restricts actions to the right repositories and responsibilities.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles. Repository authorization is part of the container supply chain: controlling who can read images, who can publish new artifacts, and who administers access permissions reduces the risk of leaking source code, overwriting images, or introducing unauthorized images into runtime environments.

### 1. Authentication and Authorization Are Two Distinct Steps

When a client accesses a registry, distinguish two questions:

- **Authentication:** who is the client? The registry or identity system verifies login credentials, tokens, certificates, or workload identity.
- **Authorization:** what is that identity allowed to do on a specific repository/project? The system evaluates roles, policies, and action scopes.

A successful login does not mean a user can push to every repository. A token can be valid yet permitted only to pull from specific repositories. Likewise, network reachability to a registry host does not automatically grant read or write access to every image.

High-level flow:

```mermaid
flowchart TD
    C[Docker client / CI workload] --> A[Authentication]
    A -->|Valid identity| I[Identity and group membership]
    I --> Z[Authorization policy / RBAC]
    Z -->|Permitted repository + action| T[Token or access grant]
    T --> R[Registry API]
    Z -->|Insufficient permissions| D[403 DENIED]
    A -->|Invalid credentials| U[401 UNAUTHORIZED]
```

An `unauthorized` response typically relates to authentication or an invalid/missing-scope token; `denied` typically means the identity was recognized but lacks permission for the requested action. How registries format errors may vary, so inspect HTTP status codes, response bodies, and registry-side logs.

### 2. Common Repository Actions

Permissions should be split by real actions rather than lumped into a single "registry access" grant.

| Action | Meaning | Example scenario |
|---|---|---|
| Pull/read | Read manifests, download config and layers | Production deployment nodes downloading released images |
| Push/write | Upload manifests/layers and create or update tags | CI builds publishing new images |
| Delete | Remove tags, manifests, or artifacts per registry capability | Administrators cleaning up images per retention policy |
| List/catalog | List projects or repositories | Inventory tools auditing images within granted scope |
| Manage repository | Create repositories, configure policies or metadata | Maintainers managing their team's repositories |
| Manage members/roles | Grant or revoke user and robot account permissions | Project administrators managing membership |

Not every registry exposes every permission as an individual action. Some platforms combine delete with write or permit deletion only via admin roles. Verify the exact permission model of the registry in use.

### 3. Role-Based Access Control (RBAC) Principles

Role-Based Access Control (RBAC) assigns permissions to roles, then assigns users or workloads to appropriate roles. Rather than granting individual permissions per person, organizations define standard roles and apply them at the project, namespace, or repository scope.

A reference role matrix:

| Role | Pull | Push | Delete | Manage members/policies |
|---|---:|---:|---:|---:|
| Consumer / Runtime | Yes | No | No | No |
| Developer | Yes | Yes, in assigned repositories | Not by default | No |
| CI Publisher | May need | Yes, target repository only | No | No |
| Maintainer | Yes | Yes | Per policy | Can manage repository settings |
| Registry/Project Admin | Yes | Yes | Yes | Yes |

This is a reference design model, not universal role names across all registries. For example, one platform might name roles `Reader`, `Developer`, `Maintainer`, and `Project Admin`; another uses IAM policies or package permissions. Map operational needs to the real capabilities of the product.

### 4. At Which Scope Should Permissions Be Granted?

Registries can organize permissions at multiple levels:

- **Registry instance:** administrative control over the entire registry, storage config, authentication providers, or replication.
- **Project/namespace:** a group of repositories sharing an owner, environment, or development unit.
- **Repository:** a single specific image or repository path.
- **Artifact/tag:** some platforms support fine-grained policies by artifact, tag pattern, or immutable tags.

Grant permissions at the narrowest scope sufficient for the job. If a developer only maintains `payments/api`, do not grant write access to all of `platform/*` by default. If production nodes only need `orders-api`, pull credentials should be limited to that repository or required repository set.

Some registries only support RBAC at the project level rather than per repository. In that case, organizations can partition projects by trust boundary or layer additional policies if supported. Never assume every registry shares identical permission granularity.

### 5. Pull Permissions: Who May Read Images?

Pull allows a client to read manifests and download image layers. This permission is typically required for:

- Developers downloading images for local testing or debugging.
- CI jobs pulling base images and dependency images.
- Kubernetes nodes or container runtimes pulling images when starting Pods.
- Production servers pulling published images.
- Scanners downloading images for vulnerability analysis.

Read access also carries risk: anyone with pull access can download layers and inspect image contents. If an image accidentally contains source code, config files, certificates, or secrets, readers can extract them. Thus, a private repository does not replace controlling image contents and keeping secrets out of build contexts and layers.

For example, a runtime account needs only pull:

```text
registry.example.com/payments/orders-api
    actions: pull
```

Runtime credentials should not hold push or delete permissions. If credentials leak from a node or deployment manifest, an attacker remains limited to reading granted repositories rather than replacing deployed images.

### 6. Push Permissions: Who May Publish Images?

Push allows a client to upload layers to a registry and create/update manifests or tags per policy. This permission is typically required for CI/CD pipelines, release bots, or developers authorized to publish.

Push access has higher impact than pull because writers can publish new content. If tags like `stable` or `production` can move, someone with push rights can alter the artifact downstream consumers fetch under that tag. A malicious or broken build could enter deployment environments.

Recommended practices:

- Only approved pipelines or release teams may push to production repositories.
- Separate push permissions from delete permissions if the registry supports it.
- Use protected/immutable tags for published releases when supported by the platform.
- Record digests after pushing and deploy by digest in environments needing immutability.
- Require scans, tests, signatures, or approvals before updating release tags.
- Never use registry-wide admin credentials in routine build pipelines.

Example scope for a publisher:

```text
repository: payments/orders-api
actions: pull, push
```

Some registries require `pull` alongside `push` because clients check whether blobs already exist or read manifests during a push. That does not mean the pipeline needs write access to any other repository.

### 7. Delete and Repository Management Should Be Separate Permissions

Deleting an image or tag can break deployments/rollbacks, disrupt incident investigations, or remove artifacts referenced in older deployment manifests. Do not bundle delete with push if the platform allows separating them.

Delete permissions are usually restricted to maintainers or controlled cleanup automation. Before deleting, establish a retention policy, verify whether any deployments still reference the tag/digest, and ensure backups or recovery procedures exist.

Other administrative operations—creating repositories, changing visibility, configuring replication, scan policies, retention, immutable tags, or managing members—should be limited to project/registry admins. Developers publishing images do not generally need membership or policy administration rights.

### 8. Token Scope Mechanism in OCI/Docker Registries

Some registries implement the Bearer token model defined by the Docker Registry authentication flow. A client sends a request to the registry; the registry may reply with `401` and a `WWW-Authenticate` header specifying the token service and required scope. The client retrieves a token from the authorization service using its credentials, then retries the request with the bearer token.

Scopes typically describe resource and actions. Examples:

```text
repository:payments/orders-api:pull
repository:payments/orders-api:pull,push
```

The first scope permits reading repository `payments/orders-api`; the second permits pulling and pushing to that repository. Registries may use different syntax, token services, and policies; these examples follow the Docker Registry token authentication pattern.

Simplified flow:

1. Client requests a manifest or layer from the registry.
2. Registry returns a challenge specifying realm, service, and required scope.
3. Client authenticates with the token service using configured credentials.
4. Token service checks identity and authorization policy.
5. Token is issued with the permitted scope set.
6. Client calls the registry API with the bearer token.

If a user requests `push` while policy grants only `pull`, the push fails. Tokens can be short-lived; clients must fetch a fresh token upon expiration. Login credentials and bearer tokens are two distinct objects: credentials are used to acquire tokens, while tokens restrict actions for a time window.

### 9. `docker login` Does Not Grant Registry Admin Rights

`docker login` saves or uses credentials so the client can interact with a registry:

```bash
docker login registry.example.com
```

After logging in, the client can attempt pulls or pushes. The registry still checks permissions per repository and action. A user who logs in successfully without push permission can pull images, yet pushes will be denied.

For CI, use scoped tokens or robot accounts and pass secrets via the CI secret store:

```bash
printf '%s' "$REGISTRY_TOKEN" | \
  docker login registry.example.com \
    --username "$REGISTRY_USER" \
    --password-stdin

docker pull registry.example.com/payments/orders-api:2.4.0
```

Avoid putting tokens directly into scripts, Dockerfiles, command history, or logs. After a job finishes, purge credentials from shared runners if the runner does not isolate or clean up login state automatically.

### 10. Example: Project-Based Permissions in Harbor

Harbor supports projects and role-based permissions. Exact role names, capabilities, and granular permissions may differ by version/configuration, yet common models include:

| Harbor Role (reference) | Intended use | Typical permissions |
|---|---|---|
| Guest | Users who need to download project images | Pull/read |
| Developer | Developers/publishers | Pull and push |
| Maintainer | Repository/project maintainers | Pull, push, and selected management/deletion operations depending on version |
| Project Admin | Project administrators | Manage members, roles, and project configuration |

Example organization:

- Project `payments`: developer team has push/pull; production runtime group has pull only.
- Project `platform-base`: platform team has push; application teams have pull only to consume approved base images.
- Project `sandbox`: developers have broader permissions for experimentation, but cannot write to production release projects.

Never grant `Project Admin` to pipelines that only need to push. Create dedicated robot accounts or CI credentials with minimal project permissions. Before deploying, check the role matrix of the running Harbor version and verify permissions with a test account.

### 11. Example: GitHub Container Registry (GHCR)

GHCR integrates with GitHub's package permissions model. Package read/write access can be inherited from a linked repository or managed independently per package settings. Tokens and workflows need matching package permissions.

In GitHub Actions, workflows normally declare least-privilege permissions:

```yaml
permissions:
  contents: read
  packages: write

steps:
  - name: Log in to GHCR
    uses: docker/login-action@v3
    with:
      registry: ghcr.io
      username: ${{ github.actor }}
      password: ${{ secrets.GITHUB_TOKEN }}

  - name: Build and push
    uses: docker/build-push-action@v6
    with:
      context: .
      push: true
      tags: ghcr.io/${{ github.repository }}:${{ github.sha }}
```

`packages: write` permits the workflow to write packages per configured permissions and repository links; `contents: read` allows checking out source when needed. Workflows that only pull packages can typically use `packages: read`. For private packages belonging to another repository or packages with independent permissions, grant package access to the appropriate repository/workflow; declaring token scopes alone does not bypass package ACLs.

Avoid broad personal PATs when `GITHUB_TOKEN` or a narrower bot identity suffices. Verify package permissions, visibility, and repository linkage under current GHCR configuration.

### 12. Example: Amazon ECR and IAM

Amazon ECR uses IAM to control registry APIs. A pull-only workload typically needs read actions such as fetching an authorization token and downloading manifests/layers. A push pipeline adds layer upload and manifest creation actions.

Common IAM actions:

| Purpose | Example actions |
|---|---|
| Obtain auth token | `ecr:GetAuthorizationToken` |
| Check layers or read images | `ecr:BatchCheckLayerAvailability`, `ecr:BatchGetImage`, `ecr:GetDownloadUrlForLayer` |
| Initiate and upload layers | `ecr:InitiateLayerUpload`, `ecr:UploadLayerPart`, `ecr:CompleteLayerUpload` |
| Write manifest/tag | `ecr:PutImage` |
| Delete images | `ecr:BatchDeleteImage` |

Policies should restrict repository ARN resources for actions supporting resource-level permissions. `ecr:GetAuthorizationToken` generally requires resource `*`, whereas many repository actions can be scoped to specific repository ARNs. Consult ECR's IAM Service Authorization Reference for exact actions, resources, and conditions per region and operation.

A pull-only role for nodes/runtimes should not include `PutImage` or `BatchDeleteImage`. A CI publisher role should only be permitted to upload/publish to its application's repository. Separating roles by environment or repository limits impact if credentials leak.

### 13. Robot Accounts and Workload Identity

A robot account or service account is a technical identity used by pipelines, nodes, or automation instead of personal accounts. Technical credentials should have these properties:

- Created for a clear purpose, such as `ci-orders-publisher` or `prod-cluster-puller`.
- Scoped strictly to required projects/repositories.
- Configured with an appropriate expiration or rotation mechanism.
- Not shared across development, staging, and production when environments have distinct trust boundaries.
- Independently revocable when pipelines, clusters, or personnel change.
- Logged/audited to trace push, pull, delete, and permission changes.

Where platforms support workload identity or federated identity, prefer short-lived tokens derived from workload identity rather than static long-lived passwords. For instance, cloud runners can assume roles via OIDC federation; Kubernetes workloads can use cloud provider identity mechanisms to access registries without embedding static credentials in images.

Never put registry credentials in Dockerfiles via `ARG` or `ENV`. Once a secret is written to a layer or image metadata, deleting or unsetting the variable in a subsequent instruction does not ensure removal from earlier layers.

### 14. Permissions for Kubernetes Nodes and Workloads

When Kubernetes needs to pull private images, nodes/container runtimes must have credentials or workload identities accepted by the registry. Common patterns include:

- `imagePullSecrets` referencing a `kubernetes.io/dockerconfigjson` Secret in the Pod's namespace.
- Node identities or cloud IAM roles permitting pulls from integrated registries.
- Kubelet credential provider plugins fetching credentials per registry and workload policy.

Example `imagePullSecrets` declaration:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
spec:
  imagePullSecrets:
    - name: registry-pull-credentials
  containers:
    - name: api
      image: registry.example.com/payments/orders-api:2.4.0
```

The Secret must reside in the same namespace as the Pod and contain authentication configuration for the right registry. Credentials should have pull permissions only. Never grant push access to nodes just because they need to download images.

`imagePullSecrets` handles authentication during image pulling; it does not grant push rights to the running container process. If an application inside a Pod needs to push images, supply a separate workload identity via a secret manager or platform identity system and limit its scope to target repositories.

### 15. Registry Permissions vs. Docker Daemon Access

Repository pull/push rights are not equivalent to container host administration rights. The Docker daemon API holds extensive privileges on the host; anyone with access to the Docker socket can start containers with privileged mounts or capabilities, impacting the host deeply. Therefore:

- Do not mount `/var/run/docker.sock` into containers merely for convenience without explicit security design.
- Do not grant Docker daemon access to users who only need to pull images.
- Separate registry permissions from runtime host control permissions.
- Protect daemon endpoints with appropriate authentication, TLS/SSH, and authorization.
- Use dedicated runners or workload identities so pipelines access registries without unnecessary host-admin privileges.

Registry RBAC governs artifacts inside the registry; OS permissions, Docker daemon access, Kubernetes RBAC, and cloud IAM are distinct permission layers. Design each layer according to actual responsibilities.

### 16. Role-Based Permission Provisioning Process

A controlled provisioning process can follow these steps:

1. **Identify the principal:** user, group, robot account, CI runner, cluster node, or workload identity.
2. **Identify the repository:** exact registry host, project/namespace, and repository.
3. **Identify actions:** pull, push, delete, list, or project administration.
4. **Select the least-privilege role:** map tasks to registry roles; avoid granting admin when read/write suffices.
5. **Assign at the narrowest scope:** grant on specific repositories/projects rather than registry-wide unless justified.
6. **Test permissions:** test pull/push using that identity and confirm out-of-scope operations are denied.
7. **Record and audit:** log approver, purpose, repository, role, and expiration.
8. **Review periodically:** revoke unused credentials, transfer ownership, and reduce access when roles change.

Example requirements matrix:

| Identity | Repository | Permissions to grant | Do not grant by default |
|---|---|---|---|
| `orders-api` developer | `payments/orders-api` | Pull, push | Delete, project admin |
| `orders-api` CI build | `payments/orders-api` | Pull base images, push output | Write to all registry repositories |
| Production cluster | `payments/orders-api` | Pull | Push, delete |
| Security scanner | Scanned repositories | Pull/read | Push, delete |
| Registry project admin | Assigned project | Manage members/policies per duty | Registry-wide admin unless required |

### 17. Testing Permissions and Troubleshooting Errors

After provisioning permissions, test with the exact identity to be used in production:

```bash
# Authenticate with the registry
docker login registry.example.com

# Test pulling an authorized repository
docker pull registry.example.com/payments/orders-api:2.4.0

# Test pushing to an authorized repository
docker tag orders-api:test \
  registry.example.com/payments/orders-api:permission-test
docker push registry.example.com/payments/orders-api:permission-test
```

Do not test pushing against an active production repository just to check permissions. Use a test repository or an agreed test tag, then clean it up through an approved process if permitted.

Common situations:

| Error | Possible cause | Resolution |
|---|---|---|
| `unauthorized: authentication required` | Not logged in, invalid/expired credentials, or token service failed to issue token | Check registry host, login, credential expiration, and token realm |
| `denied: requested access to the resource is denied` | Identity lacks required action/scope | Check role, project membership, and repository scope |
| Pull succeeds but push denied | Identity only has read/pull permission | Grant write/push on the target repository to approved publishers |
| Push succeeds but cannot delete tag | Delete is a separate permission or blocked by policy | Use admin/retention workflow; do not widen permissions casually |
| CI works but cluster pull fails | CI and cluster use two different identities | Inspect node or workload pull credentials/identities |
| `imagePullBackOff` | Kubernetes failed to pull due to auth, path, tag, network, or registry | Inspect Pod events, image reference, secret, and pull permissions |
| Token has permission yet repository not found | Wrong namespace/repository or repository not created | Verify path and project; distinguish permission errors from naming errors |
| Personal account losing access breaks pipeline | Pipeline depended on personal credentials | Migrate to robot/service account or workload identity |

### 18. Auditing, Rotation, and Revocation

Permissions remain effective over time only when monitored and reviewed. Log key events:

- Who pulled/pushed an image, to which repository, and when.
- Which tags or digests were created, moved, or deleted.
- Who altered roles, project memberships, or policies.
- Which credentials were created, rotated, revoked, or expired.
- Which pipeline/run published an artifact and its link to the corresponding source revision.

Credentials must be rotated per organizational policy and revoked when no longer needed. If token exposure is suspected, revoke or disable the token, identify any images/tags written, inspect audit logs and digests, and republish trusted artifacts if necessary.

Combining repository permissions with immutable tags, digest pinning, image scanning, signature verification, and provenance controls both who can write images and which artifacts may deploy. Push permissions should never be the sole gate deciding whether an image reaches production.

### 19. Principles for Designing Repository Permissions

- Distinguish authentication from authorization; successful login does not imply access to every repository.
- Grant pull to consumers/runtimes and scanners; grant push only to responsible developers/publishers.
- Separate delete and project admin from push permissions where supported by the registry.
- Apply project/repository RBAC and the principle of least privilege.
- Create dedicated robot accounts or workload identities per CI, node, and environment.
- Prefer short-lived, narrowly scoped tokens and independently revocable credentials.
- Never embed credentials in Dockerfiles, image layers, labels, or logs.
- Test both permitted actions and actions that must be denied.
- Protect registry ACLs, Docker daemon access, Kubernetes RBAC, and cloud IAM as independent permission boundaries.
- Combine auditing, rotation, immutable tags, digests, scanning, signatures, and provenance across the release pipeline.

Role-based repository permissions ensure every user and workload reads or writes only the images needed for its responsibilities. By separating pull, push, delete, and admin; scoping permissions narrowly; using dedicated technical identities; and reviewing activity via audit logs, organizations reduce artifact leakage or unauthorized image releases while keeping container distribution traceable and controlled.
