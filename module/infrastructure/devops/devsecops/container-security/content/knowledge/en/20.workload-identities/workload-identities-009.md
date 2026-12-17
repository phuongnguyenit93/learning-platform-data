# Least Privilege with Registry Credentials and `imagePullSecrets`

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Building container security thinking across build, distribution, and workload runtime, from image design, vulnerability scanning, SBOMs, and registries to Linux privileges, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response.  
> **Chapter:** Workload Identities.  
> **Focus:** Least privilege for **registry credentials** and Kubernetes **`imagePullSecrets`**, separating CI push, protected publisher, scanner, and kubelet pull identities.  
> **Lab note:** All `example.invalid` hosts, `<...>` digests, robot names, and hypothetical namespaces are illustrative data. Resource create/edit commands must run strictly inside authorized lab clusters.

## 1. Opening Scenario: Pod Needs Only Pull Yet Receives a Token With Push Rights

A team uses a private registry to publish images for a payment service. CI holds a robot token `release-bot` permitted to pull, push, update tags, and delete artifacts across multiple repositories. To let Kubernetes pull images, an engineer creates `imagePullSecrets` from that exact same robot token and attaches it to all production Pods.

One day, a copy of the Docker config holding the token surfaces in a debug artifact, or someone with Pod-creation permission in the namespace leverages Secret references to load private images. Once the raw credential leaks, an attacker can exercise **real registry rights**: not only reading image contents, yet also pushing, retagging, and deleting per ACLs. From a technical permission meant solely to fetch software, the system inadvertently granted the power to **replace the software source production runs**.

Questions to solve:

1. Which exact permissions does a Node need to pull images from a private registry?
2. Who should hold push, tag-update, delete, and admin permissions?
3. Do `imagePullSecrets` used by kubelet automatically appear inside the app container's filesystem?
4. Are a Kubernetes ServiceAccount token and a registry robot credential the same thing?
5. Why are Secret Base64 encoding and namespace-scoped references insufficient as security?
6. Can tokens be scoped by repository, environment, cluster, and lifetime?
7. When a token leaks or expires, how do we rotate it without breaking new nodes or rollouts?

**Core goal:** Every actor receives **only the permissions, repositories, environments, and lifetimes** required. A pull identity must never hold permission to modify images or release state.

## 2. Learning Outcomes and Practice Criteria

After this lesson, learners can:

- Distinguish registry authentication/authorization, image integrity/signing, and Kubernetes workload identity.
- Parse image references: hostname, repository, tag, and digest.
- Classify pull, push, retag/promote, delete, ACL-management, and admin permissions.
- Design a permission matrix separating builder, scanner, signer, publisher, and node.
- Explain the kubelet/CRI pull sequence and credential delivery sources.
- Understand Secret type `kubernetes.io/dockerconfigjson`, `imagePullSecrets`, and ServiceAccount defaulting.
- Inspect Secret metadata, Pod references, and RBAC without printing credentials.
- Separate registry permissions by namespace, environment, region, cluster, and workload.
- Compare long-lived robot tokens, short-lived scoped tokens, OIDC federation, and kubelet credential providers.
- Establish lifecycle processes for issuance, storage, rotation, revocation, and emergency access.
- Assess risks from Pod creation, Secret reads, node access, and CI logs.
- Troubleshoot `ErrImagePull`/`ImagePullBackOff` layer by layer rather than granting admin tokens.
- Write and verify policies, negative labs, audit/detection rules, and credential-compromise runbooks.

### 2.1. Scope Limitations of This Topic

Least-privilege pull credentials do not prove an image was built from approved source, do not replace signatures/provenance/SBOMs/CVE scans, and do not replace Pod runtime security. These layers cooperate while maintaining separate trust policies.

## 3. Supply Chain Diagram: Never Share Identities

```mermaid
flowchart LR
    Source["Protected source"]
    Builder["CI builder"]
    Candidate["Candidate registry"]
    Scan["Scanner / SBOM"]
    Publisher["Protected publisher + signer"]
    Release["Release registry"]
    Auth["Registry IAM / token service"]
    Node["Kubelet / CRI runtime"]
    App["Application process"]
    Source --> Builder
    Builder -->|"Scoped candidate push"| Candidate
    Candidate -->|"Scoped scan pull"| Scan
    Scan --> Publisher
    Publisher -->|"Protected release push / sign"| Release
    Auth -. "Authorizes each actor separately" .-> Release
    Release -->|"Scoped pull only"| Node
    Node --> App
```

- **Builder**: produces build outputs and writes to the candidate repository; never publishes directly to production.
- **Scanner**: reads artifacts; emits scan/SBOM evidence under a separate identity.
- **Signer/publisher**: enforces release gates and promotes/signs only approved digests.
- **Kubelet/CRI**: fetches manifests/blobs from approved registries; needs no push/delete.
- **Application process**: needs its own API/database identity; normally needs no registry pull credentials.
- **Registry administrator**: manages IAM, retention, and storage; never serves as a Pod runtime credential.

### 3.1. Trust Boundaries

| Boundary | Control |
|---|---|
| Source → builder | Protected branches, reviewed commits, builder identity |
| Builder → registry | Push only to candidate repo, no production publisher role |
| Scanner → registry | Pull/inspect only, no tag replacement |
| Publisher → release | Approvals, signed digests/provenance, dedicated permissions |
| Kubelet → registry | Scoped pull, TLS, exact hostname, short credential lifetime |
| API server → Secret | RBAC, encryption at rest, audit, admission |
| Pod → business services | Workload identity/service account, separate API authorization |
| Registry → node/runtime | Digest integrity, signatures/admission, runtime controls |

### 3.2. Why Is One Shared Robot Token Dangerous?

Sharing the same token across CI, scanners, Kubernetes, and developers obscures actor attribution and lets a leak in one place compromise every environment. Identity separation limits incident blast radius and allows revoking individual roles cleanly.

## 4. Understanding Registry, Repository, Tag, and Digest

An image reference can look like:

```text
registry.example.invalid/team/payments:release-2026-12
registry.example.invalid/team/payments@sha256:<verified-image-manifest-digest>
```

- **Registry**: service distributing OCI image artifacts.
- **Repository**: `team/payments`, typically the unit of ACL scoping.
- **Tag**: mutable reference name per policy.
- **Digest**: content hash of the manifest/index/blob, immutable by bytes.
- **Index**: descriptor pointing to multiple platform manifests; a tag may resolve to an index.

Knowing a digest does not grant permission to pull a private repository. Having pull rights likewise does not prove the digest came from a trusted publisher or lacks CVEs. Image signatures and admission must verify the **exact digest**.

### 4.1. Registry Operations and Appropriate Permissions

| Action | Meaning | Needed by runtime nodes? |
|---|---|---|
| Pull | Read manifests/indices/blobs of permitted repo | **Yes** for private images |
| Push | Upload blobs/manifests | No |
| Tag update | Assign/re-point a tag to a different digest | No |
| Promote | Move a digest into a release channel | No |
| Delete/retention | Remove artifacts per registry semantics | No |
| List/catalog | Enumerate repo/tag metadata | No by default |
| IAM/admin | Edit roles, robot accounts, policies | No |

Granularity varies by vendor: many registries bundle push with tag modifications. Where retag cannot be separated from push, use protected repositories and release pipelines to lock the boundary.

## 5. Registry Authentication Differs from Authorization

**Authentication** verifies the caller/credential. **Authorization** answers whether that caller may `pull` repo `team/payments`, or `push` to the release repo.

A Docker Registry / OCI Distribution registry can request tokens via a Bearer challenge:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="https://auth.example.invalid/token",service="registry.example.invalid",scope="repository:team/payments:pull"
```

This is an illustrative header. An initial unauthenticated `401` can be normal, not a system failure. The token service issues scopes by identity; the registry checks action/resource. Other setups may use Basic auth, IAM integration, or provider-specific flows.

### 5.1. Pull Sequence

```mermaid
sequenceDiagram
    participant K as Kubelet / CRI
    participant R as Registry API
    participant I as IAM / token service
    participant S as Storage / CDN
    K->>R: GET manifest over TLS
    R-->>K: Bearer challenge if required
    K->>I: Authenticate, request repo pull scope
    I-->>K: Scoped token / authorization
    K->>R: Request manifest and layers
    R->>S: Authorized blob access / possible redirect
    S-->>K: Blob bytes through verified channel
    K->>K: Check digests and unpack
```

Network paths may span the auth realm, object storage/CDN redirects, and internal mirrors. Enforce valid TLS/CA verification across every endpoint; never disable verification to work around pull errors.

### 5.2. What Does a Token Scope Limit?

A token carrying only `repository:team/payments:pull` is forbidden to push under the authorization contract. However, actual permissions are enforced by the registry/issuer, not by **token names** or a `readonly` label. Run negative tests: pulling the target repo succeeds; pulling another repo or pushing fails.

### 5.3. Short-Lived Credentials Do Not Cure Broken ACLs

Short-lived tokens shrink replay windows, yet if any PR job can mint a production push token, the issuer policy remains broken. Inspect issuer, subject, audience, repo, action, TTL, environment, and network conditions.

## 6. Six Dimensions of Least Privilege

1. **Identity** — which user, robot, node, or CI job receives it?
2. **Action** — pull, push, tag-change, delete, admin, or artifact scan?
3. **Resource** — which repository, namespace, or registry hostname?
4. **Environment** — dev/staging/prod, which region or cluster?
5. **Lifetime** — what TTL, renewal, rotation, and revocation?
6. **Exposure** — does it sit in secret managers, CI, etcd, node memory, or logs, and who can read it?

Add source IP, private networking, device trust, OIDC claims, and request conditions where supported by the product.

### 6.1. Reference Permission Matrix

| Actor | Pull | Push / tag | Delete / admin |
|---|---|---|---|
| Developer | Approved dev repos | No by default | No |
| Untrusted PR | Public/allowlisted dependencies | No release | No |
| Protected builder | Base images and candidates | Specific candidate repo | No |
| Scanner/SBOM job | Candidate artifacts to scan | Evidence repo only if needed | No |
| Release publisher | Approved candidates | Protected release repo | No by default |
| Signer | Target image subjects/evidence | Signature artifacts if needed | No |
| Production node | Workload's release repo | **No** | **No** |
| Registry admin | Per operational duties | Per operational duties | JIT/MFA/change control |

### 6.2. Pull-Only Still Requires Protection

Private images can hold proprietary binaries, source code, configs, debug symbols, or accidentally baked secrets in image layers. Pulling every repo organization-wide remains broad read access. Segment at least by project, environment, and cluster.

### 6.3. Never Equate Registry Path with Kubernetes Namespace

`team/payments` in a registry does not automatically correspond to namespace `payments` in Kubernetes. Both registry ACLs and Kubernetes RBAC must be configured independently and accurately.

## 7. Separating CI/Publisher Credentials from Node Pull Credentials

- **CI builder** typically reads base images and writes candidate artifacts.
- **Scanner** reads images to produce SBOM/CVE evidence, without admin rights.
- **Protected publisher** promotes approved digests into release channels.
- **Signer** signs digests/attestations using a separate identity or key.
- **Node/kubelet** needs only read access to the release repository.
- **Runtime app** needs its own API/cloud identity, never registry push tokens.

Image pull credentials must never be casually reused from CI build secrets. If a pull token leaks, it should only read the exact repo—never grant write access to swap production images.

### 7.1. Can a ServiceAccount Token Replace a Docker Password?

A Kubernetes ServiceAccount JWT is minted for a specific audience/issuer. Registries accept it only through integrations designed to verify its claims and exchange it for registry authorization. Never blindly drop a Kubernetes API token into Docker config expecting a registry to accept it.

## 8. Image Pull in Kubernetes Occurs Before App Startup

Kubelet on the node coordinates with the CRI/container runtime to pull private images prior to starting containers. Credentials can come from:

- `imagePullSecrets` referenced in PodSpec.
- `imagePullSecrets` attached to a ServiceAccount and defaulted onto Pods at creation.
- Kubelet credential providers or node-level registry configurations.
- Cloud-managed registry integrations / node identities.
- Anonymous pull when repositories are public.

**Do not confuse:** `imagePullSecrets` is not automatically mounted as a Secret volume or env var into the app. It operates in the **node image pull path**, distinct from Pod ServiceAccount API tokens.

### 8.1. Why Can't Runtime CSI Mounts Pull the App Image Itself?

The image must be pulled before the app process and CSI-mounted runtime filesystem exist. External secret managers can help by **syncing a Kubernetes Secret** or via node credential providers, yet never expect an app to start first and supply credentials for its own preceding image pull.

### 8.2. Image Caching and Auth Testing

If an image is already cached on the node, `imagePullPolicy`/caches can let a Pod start without exercising registry auth as expected. Tests checking permissions or rotation must run against uncached images/nodes without disrupting production nodes.

### 8.3. Pull Policy Differs from Security Trust

`Always`, `IfNotPresent`, and `Never` dictate when kubelet resolves/pulls images; they do not replace registry ACLs or signature/provenance verification. Deploy pinned approved digests and enforce admission separately.

## 9. `imagePullSecrets`: A Secret Name, Not a New Process Permission

PodSpec includes `imagePullSecrets` referencing Kubernetes Secrets holding credentials kubelet uses when pulling private container images.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: payments-demo
  namespace: training
spec:
  serviceAccountName: payments-runtime
  imagePullSecrets:
    - name: payments-registry-pull
  containers:
    - name: app
      image: registry.example.invalid/release/payments@sha256:<verified-image-digest>
      securityContext:
        runAsNonRoot: true
        allowPrivilegeEscalation: false
```

This is an **educational sample**, do not apply verbatim: the digest placeholder is invalid, Pod/ServiceAccount/Secret may not exist, and `securityContext` must align with the image and Pod Security Standards.

### 9.1. Secret Must Reside in the Same Namespace as the Pod

A Pod in namespace `training` can reference Secret `training/payments-registry-pull` via `imagePullSecrets`; it cannot reference a Secret in namespace `production` using a namespace-qualified name.

However, **namespace isolation does not shrink the privileges of a replicated token**. If the same credential is copied into 20 namespaces, leaking one copy exposes everything that token can access at the registry.

### 9.2. Listing Multiple Secrets

A Pod may pull app, init container, and sidecar images from different registries, requiring multiple image pull credentials. Each extra Secret requires an owner, scope, rotation, and risk assessment. Never bundle all production registries into one giant secret just for convenience.

### 9.3. Does Not Automatically Create Volume Mounts

`imagePullSecrets` does not automatically expose raw passwords inside the application container's environment or filesystem. However, actors holding Pod-creation or Pod-template modification permissions may have indirect paths via **Secret volumes**, ServiceAccount selection, and Pod creation. Guarding PodSpecs and admission is thus as vital as guarding Secret read permissions.

## 10. Docker Registry Secret Type and Data Structure

Kubernetes supports type `kubernetes.io/dockerconfigjson`, with key `.dockerconfigjson` containing Docker registry config JSON. A **mock** structure:

```json
{
  "auths": {
    "registry.example.invalid": {
      "username": "<robot-readonly>",
      "password": "<DO_NOT_USE_A_REAL_PASSWORD>"
    }
  }
}
```

Real Docker configs may also carry an `auth` field containing Base64 of `username:password`, additional credentials, or credential helpers. Kubernetes validates type/key presence and basic JSON syntax; it **does not** verify whether the token is actually read-only, unexpired, or authorized for the repo.

### 10.1. Base64 Is Not Encryption

Kubernetes Secret `data` fields are simply Base64-encoded in YAML/JSON. Anyone permitted to read them can decode them; never treat `data` as encrypted.

Required protective layers:

- TLS between clients, API server, and etcd per configuration.
- Secrets encryption at rest with managed KMS/keys/backups.
- RBAC restricting `get/list/watch` Secrets.
- Auditing `get`/`update`/`patch` and Secret lifecycles.
- Namespace-level access controls and admission.
- Token rotation/revocation at the registry issuer.

### 10.2. `stringData` Is Unsafe to Commit

`stringData` accepts plaintext input at the Kubernetes API without creating encrypted secrets in Git or pull requests. Never store real credentials in `stringData`, Helm values, Kustomize patches, CI outputs, or support tickets.

### 10.3. Personal Docker Configs Can Hold Broad Credentials

A personal `~/.docker/config.json` after multiple `docker login` commands can store credentials for many registries or point to OS credential helpers. Copying that file directly into a Kubernetes Secret may both fail kubelet auth and inadvertently ship credentials for unrelated registries.

## 11. Creating a Pull Secret Properly in a Lab Environment

Assume a secret manager provisioned a Docker config JSON file containing only read-only registry credentials for a lab project at `/secure-lab/pull-only-config.json`. Protect the file with strict ACLs and delete/rotate per process.

```bash
# Run ONLY in an authorized lab cluster and namespace.
# File pre-created by a trusted secret provisioning workflow.
kubectl -n training create secret generic payments-registry-pull \
  --type=kubernetes.io/dockerconfigjson \
  --from-file=.dockerconfigjson=/secure-lab/pull-only-config.json
```

This is a **Secret-writing** command. Never run if the file is missing, the credential unapproved, or the namespace outside lab scope.

### 11.1. Why Avoid `--docker-password` on the Command Line?

Flags like `kubectl create secret docker-registry ... --docker-password=<plaintext>` expose credentials in process arguments, shell histories, CI command traces, and terminal recordings. Use secure file/stdin/provisioning workflows instead of pasting passwords into argv.

### 11.2. Verify Metadata Without Printing Data

```bash
kubectl -n training get secret payments-registry-pull \
  -o jsonpath='{.type}{"\n"}'

kubectl -n training get pod payments-demo \
  -o jsonpath='{.spec.imagePullSecrets[*].name}{"\n"}'
```

Never run `kubectl get secret -o yaml` or `-o json` for reports, or decode `.dockerconfigjson`. Secret name, type, and Pod reference verify part of the Kubernetes wiring, **without proving registry-side permissions**.

### 11.3. Keep Plaintext Secrets Out of Test Automation Logs

For negative pull-credential tests, use dedicated test bots/tokens scoped to a test repo with short TTLs. CI should output only `pull allowed / push denied`—never Authorization headers, cookies, tokens, or full JSON configs.

### 11.4. Deleting a Secret Differs from Revoking a Registry Token

Deleting a Kubernetes Secret removes one API resource copy; the raw token may still exist in CI, the registry issuer, backups, node credential caches, or logs if leaked. Revoke/rotate at the issuer and clean up all copies across the lifecycle.

## 12. How Do ServiceAccounts and Image Pull Credentials Relate?

A Kubernetes ServiceAccount represents workload identity toward the API server and integrations. ServiceAccounts also carry an `imagePullSecrets` field referencing pull Secrets for Pods running under that SA.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: payments-runtime
  namespace: training
imagePullSecrets:
  - name: payments-registry-pull
```

### 12.1. When Are References Injected Into Pods?

In standard clusters, ServiceAccount admission normally appends `imagePullSecrets` from the ServiceAccount onto the Pod at **Pod creation**, when the Pod omits `imagePullSecrets`. Do not assume editing the ServiceAccount later automatically updates existing running Pods.

### 12.2. What If the Pod Sets the Field Explicitly?

If PodSpec already declares `imagePullSecrets` explicitly, do not expect entries from the ServiceAccount to merge automatically. Inspect the post-admission PodSpec to confirm the exact persisted list.

### 12.3. Never Patch the `default` ServiceAccount with Shared Tokens

Many workloads in a namespace fall back to `default` SA if unspecified. Placing a broad registry-reading credential onto `default` exposes it to every Pod there, expanding blast radius. Split SAs per workload or trust tier where needed.

### 12.4. `automountServiceAccountToken: false` Does Not Disable Image Pulling

That option governs mounting the Kubernetes API token into containers per Pod/ServiceAccount semantics. It does not remove `imagePullSecrets` and does not block kubelet from using registry credentials.

### 12.5. An SA JWT Is Not Automatically a Docker Registry Password

ServiceAccount tokens carry specific audiences and issuers. Registries accept them only when an integration explicitly validates claims and exchanges them for registry authorization. Never stuff a Kubernetes API token into Docker config assuming a registry will accept it without an authentication contract.

## 13. Kubernetes RBAC: Protecting Data and Secret-Referencing Rights

### 13.1. Observing Pods Needs No `secrets get`

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: payments-observer
  namespace: training
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
```

An observer needs zero `get/list/watch secrets` access to inspect Pod status. Even so, logs can leak PII/secrets, so log reading permissions also require separate scoping.

### 13.2. Separating Provisioning Rights from Usage Rights

| Actor | Should be permitted to | Should not need by default |
|---|---|---|
| Secret provisioner | Create/rotate specific pull Secrets | Cluster admin |
| Service owner | Specify registry repo/workload needing pulls | Read raw Secrets |
| Deployment controller | Apply PodSpec/SA references per policy | Registry push |
| Operator observer | View Pods, events, redacted logs | `get Secrets` |
| Node runtime | Use credentials to pull | Modify release repos |
| Security auditor | Read audits/roles, verify policies | Read passwords/tokens |
| CI publisher | Push releases via protected workflow | Kubernetes pull secrets |

### 13.3. Critical Risk: Pod Creators Can Leverage Secrets Indirectly

Someone holding `create pods` in a namespace can often create a Pod referencing a known Secret name without holding direct `get secret` rights. Using **Secret volumes or env vars** in a Pod they control can expose Secret data inside the container's process/filesystem unless admission/policy or platform controls block it. That risk is far more severe than kubelet merely using `imagePullSecrets` to pull images.

Therefore, never assume "hiding Secrets with RBAC" suffices while untrusted actors can freely create Pods mounting arbitrary Secrets.

### 13.4. Restricting Pod/ServiceAccount Creation

- Let only deployment controllers or trusted developers create/modify production workloads.
- Enforce admission allowlisting permitted ServiceAccounts and Secret references/mounts per workload owner.
- Enforce Pod Security Standards blocking `privileged`, `hostPath`, host namespaces, and unneeded capabilities.
- Restrict `exec` into sensitive Pods and viewing sensitive logs.
- Audit `create/patch` on Pods, ServiceAccounts, Secrets, and RoleBindings.
- Audit `impersonate` and SA token-creation permissions separately.
- Review effective permissions accounting for additive RBAC and ClusterRoleBindings.

### 13.5. `resourceNames` Does Not Solve Every Case

RBAC `resourceNames` helps for certain resource-specific calls, yet cannot easily stop a Pod creator from referencing another Secret inside a new PodSpec. Policies/admission and architecture must close that gap.

## 14. Mapping Namespaces, Clusters, and Registry Repos by Trust Tier

Kubernetes namespaces and registry repositories are two distinct authorization domains. Map them deliberately instead of sharing one credential simply because Pods share a cluster.

| Workload scope | ServiceAccount | Pull credential | Registry repo |
|---|---|---|---|
| `dev/payments` | `payments-dev` | Read-only dev | `dev/payments` |
| `stage/payments` | `payments-stage` | Read-only staging | `stage/payments` |
| `prod/payments` | `payments-prod` | Read-only production | `release/payments` |
| `prod/orders` | `orders-prod` | Read-only production | `release/orders` |
| `ci/payments` | Separate CI identity | Candidate push | `candidate/payments` |

### 14.1. Replicating One Token Does Not Create Separate Boundaries

If a single token reading `release/*` is copied across many namespaces, leaking any copy exposes every repo in that scope. Partition tokens by project, environment, and cluster where the registry supports it.

### 14.2. Clusters and Regions

Across clusters/regions, distinct pull identities aid auditing, revocation, and incident containment. Ensure registry/issuer HA alongside this; DR must never fall back to registry admin credentials or unapproved public images.

### 14.3. Secret Name Does Not Prove Privileges

`team-payments-readonly` is only a metadata name. Actual permissions live in registry IAM/ACLs; run **negative authorization tests** using a test identity: pulling its target repo passes while pulling other repos or pushing fails.

### 14.4. Multi-Tenant Policies

A single Kubernetes node can run Pods from multiple namespaces. If the node IAM identity can pull the entire registry, a workload permitted to schedule Pods on that node could abuse **shared node pull rights** within platform policy limits. Namespace RBAC and node IAM scope are not equivalent; isolate high-trust tiers with dedicated node pools, taints/tolerations, and admission.

## 15. Threats When Secrets Leak: Read vs. Write Consequences Differ

| Exposed credential | Potential consequence |
|---|---|
| Pull one private repo | Leaks images, binaries, configs, and secrets baked in layers |
| Pull all private repos | Cross-team intellectual property and secret leakage |
| Push candidate | Uploads untrusted artifacts into build distribution |
| Push release or retag | Replaces images resolved by mutable tags in production |
| Delete/retention | Purges release/rollback artifacts, causing outages |
| IAM/admin | Mints new tokens, opens permissions, alters policies |

### 15.1. Secrets in Image Layers

If a Dockerfile copies a token into one layer and removes it in a later layer, the file persists in the earlier layer blob. Even pull-only access to that image exposes the token. Use BuildKit build secrets, scan layers, and rotate any exposed credentials.

### 15.2. Common Leakage Paths

- Kubernetes API/etcd/backups.
- CI build logs/artifacts and Git history.
- Personal Docker configs, developer workstations, or unprotected kubeconfigs.
- Helm values/templates and deployment manifests containing `stringData`.
- Debug sessions, support tickets, terminal recordings, and shell histories.
- Workloads created with Secret volume/env references inside the namespace.
- Node/CRI access, credential caches, and registry bearer token logs.
- HTTP Authorization headers and presigned URLs captured in traces or proxy logs.

### 15.3. Distinguish "Pull Used the Secret" from "Raw Token Exposed"

Kubelet can pull using a Secret without the app process ever reading the raw token. Incident response must distinguish **indirect credential abuse via image pulls** from evidence the **raw token was actually extracted**, avoiding blanket assumptions.

## 16. Node Identity, Registry Credential Providers, and Cloud IAM Integration

Managed registries often let kubelet/nodes obtain pull credentials via node IAM identities, kubelet credential providers, cloud integrations, or short-lived token brokers instead of storing static passwords in Kubernetes Secrets.

### 16.1. Potential Benefits

- Fewer static passwords stored in etcd.
- Short-lived tokens with automatic refresh.
- Cleaner binding to node-pool/cluster identities.
- IAM-level auditing of token issuance and repository actions.
- Eliminates copying the same Secret across dozens of namespaces.

### 16.2. Safety Conditions

- Node roles are **pull-only**, never push/delete/admin.
- Scope to exact needed repositories; never default to `*`.
- Check whether node pools co-locate workloads from different trust tiers.
- Protect node metadata/credential endpoints from unneeded Pod access.
- Verify refresh, expiry, revocation, and provider high availability.
- Confirm logs contain no raw access tokens.
- Test fresh-node/empty-cache pulls, registry failovers, and credential-provider outages.

### 16.3. Node Roles Are Often Broader Than Per-Pod Scope

A node-wide pull credential provider may grant every Pod on that node pull access across the same scope. Never assume it isolates permissions per namespace simply because Pods have distinct ServiceAccounts. Verify provider version, Pod/ServiceAccount identity propagation, audience, and active policies.

### 16.4. App ServiceAccount Tokens Differ from Kubelet Credentials

A Pod's SA token is normally projected for the app to call the Kubernetes API per audience when enabled. Kubelet credential providers use separate identity/token exchange flows depending on version. Never repurpose app tokens as registry credentials without a verified issuer/audience/claims integration.

## 17. Static Robot Tokens, Short-Lived Tokens, and OIDC Federation

| Credential type | Advantages | Risks / trade-offs |
|---|---|---|
| Long-lived robot password | Simple, broadly compatible | Long exposure window, manual rotation, often copied |
| Repo-scoped robot access token | Restricts actions/resources, optional expiry | Still requires secure provisioning and storage |
| Short-lived token exchange | Shrinks abuse window | Issuer policy and renewal must be solid |
| OIDC federated workload identity | Avoids static shared passwords where supported | Issuer, audience, subject, branch, and broker must be guarded |
| Kubelet node credential provider | Auto-provisions and refreshes pull auth | IAM scope spans node/provider and depends on HA |
| Anonymous registry pull | No credential management | Zero confidentiality; still demands strict image trust |
| Internal mirror | Limits upstream network exposure | Mirror source, cache permissions, and identity need governance |

### 17.1. Choose by Threat Model, Not Hype

Where the provider supports well-scoped dynamic pull tokens cleanly, prefer them. When limited to robot tokens, enforce read-only repo scope, reasonable TTLs, explicit owners, rotation, and tight distribution. A misconfigured federation policy granting any PR a release push token is far worse than a tightly scoped robot token.

### 17.2. Identity Trust Must Be Tightly Bound

OIDC is not automatically secure: verify issuer, audience, subject, workflow identity, branch protection, cluster workload identity, token expiry, and role mapping. Only protected builders/publishers may push releases per policy; runtime apps never receive write rights.

### 17.3. Never Escalate to Admin When Pulls Fail

`401`, `403`, `manifest unknown`, or `TLS handshake` errors demand root-cause diagnosis. Switching to a registry admin token just to "make the Pod start" destroys separation of duties.

## 18. Least-Privilege `imagePullSecrets` Does Not Replace Image Verification

Being authorized to pull an image does not make that image trustworthy. Preserve all supply-chain gates:

1. Registry/repository allowlist.
2. Exact image digest pinning.
3. Image signature + allowed signer identity.
4. Provenance: protected source/builder/workflow.
5. SBOM, vulnerability scanning, VEX, and time-bounded exceptions.
6. Kubernetes admission/GitOps policies.
7. Runtime non-root/capabilities/seccomp/LSM/NetworkPolicy.
8. Runtime inventory verifying running image digests.

A valid signature does not mean an image lacks CVEs. A pull-only token does not prove the publisher is trusted. **Registry authorization** and **artifact authenticity** remain two distinct questions.

## 19. Protecting Credentials on Developer Workstations and Docker CLI

Docker CLI stores registry auth in credential helpers, OS keychains, or config files depending on platform. Never assume `~/.docker/config.json` is safe; it can store Base64-encoded `auth` strings, not encryption.

### 19.1. Never Pass Passwords in argv

Pattern using `--password-stdin`, reading credentials delivered by a secret manager into a tightly secured file/FD:

```bash
# Registry host is a placeholder.
# /secure-runtime/registry-token has strict ACLs and short lifecycle.
docker login registry.example.invalid \
  --username "$ROBOT_USER" \
  --password-stdin < /secure-runtime/registry-token
```

This example assumes an authorized environment; `ROBOT_USER` and that file do not exist by default. Never capture tokens in Git, terminal transcripts, CI output, tracing, or command arguments.

### 19.2. `docker logout` Does Not Revoke Server Tokens

Logout typically deletes only the local credential entry without revoking leaked tokens at the registry issuer. When compromise is suspected, revoke/rotate at the token issuer and audit access logs and copies.

### 19.3. Never Turn Personal Docker Configs Into Pull Secrets

A developer may be logged into multiple registries or hold push rights. Kubernetes should receive only dedicated read-only pull credentials for specific repositories, provisioned without sending raw values through chat or Git.

### 19.4. Private CA Certificates

Kubelet/CRI must trust CAs for the registry, token realm, and mirrors in node configuration; trust stores on developer laptops do not apply to `containerd`. Never switch to `insecure-registries` or plaintext HTTP to bypass production CA errors.

## 20. Credential Lifecycle: Issuance, Deploy, Rotate, Revoke, Verify

Every credential needs an **owner** and a bounded lifecycle instead of living indefinitely.

```mermaid
flowchart LR
    Policy["Define identity, repo, action, and TTL"]
    Issue["Issue token via approved IAM/registry"]
    Store["Store in secret manager / approved Secret"]
    Deploy["Reference from SA/Pod or node provider"]
    Observe["Audit usage and expiry"]
    Rotate["Rotate without outage"]
    Revoke["Revoke old token at issuer"]
    Verify["Verify authorized pull and denied push"]
    Policy --> Issue --> Store --> Deploy --> Observe --> Rotate --> Revoke --> Verify
```

### 20.1. Issuance

Record registry, repositories, allowed actions, environment, token issuer, owner, issuance/expiry timestamps, secret store, and revocation method. Never paste raw tokens into change tickets.

### 20.2. Distribution

Deliver credentials strictly to intended namespaces or providers. Limit who/what automation may modify Secrets, SAs, or PodSpecs. Secret sync controllers need minimal RBAC, rarely `cluster-admin`.

### 20.3. Verified Rotation

For static tokens:

1. Mint a new token with equal or narrower scope.
2. Update the Kubernetes Secret/provider via secure workflows.
3. Verify Pod references, uncached/new-node pulls, and registry logs.
4. Confirm rollouts and scale-outs proceed unblocked.
5. Revoke the old token at the issuer.
6. Verify in a sandbox that the old token neither pulls nor pushes, and the new token cannot push.
7. Audit copies, expiries, and cleanup.

**Never** revoke an old credential before confirming the new token works unless severity demands immediate revocation; during active compromises, revoke immediately and execute pre-designed emergency registry recovery.

### 20.4. Running Pods Do Not Prove Credentials Still Work

Pods using cached local images stay healthy even after registry credentials expire. Verify with planned scale-outs or fresh nodes rather than trusting existing Pod health alone.

### 20.5. Rotation Does Not Force Running Pods to Re-Pull

Updating a Secret does not automatically restart running Pods or force re-pulls. Monitor rollouts, restarts, and new Pods against real pull events instead of declaring success merely because the Secret `resourceVersion` incremented.

## 21. Distributing Secrets Across Namespaces and Clusters

### 21.1. Risks of Manual Secret Copying

- Easily copying push tokens instead of pull-only tokens.
- Losing track of which namespaces hold copies.
- Dev namespaces accidentally holding production tokens.
- Rotations missing stale copies, leaving old credentials valid.
- Secrets leaking in Git, support tickets, or CLI outputs.
- Difficult ownership attribution and provisioning audits.

### 21.2. Centralized Governance Model

An external secret manager paired with a secret sync controller/Operator can provision namespace-scoped Kubernetes Secrets under policy. Because that controller reads upstream secrets and writes into the cluster, enforce strict IAM/RBAC, reconciliation logs, and namespace/resource mapping controls.

### 21.3. CSI Secret Store Does Not Automatically Pull Images for Kubelet

CSI secret mounts execute during runtime volume lifecycle, not the preceding image pull phase. To supply external secrets for `imagePullSecrets`, **sync them into Kubernetes Secrets** or use kubelet-supported node credential providers. Test ordering, lifecycles, and sync-service outages.

### 21.4. Namespace Deletion

Deleting a namespace removes Secrets inside the cluster without revoking credentials at the registry issuer or deleting upstream secrets in central managers. Reconcile orphaned identities and revoke tokens belonging to decommissioned workloads.

## 22. Multi-Registry, Mirrors, and Credential Matching

A Pod can pull init, app, and sidecar images from distinct registries. Docker auth configs can list multiple `auths` entries; kubelet/CRI matches credentials to image registries per exact syntax and implementation.

### 22.1. Wrong Hostname or URL

`registry.example.invalid`, `registry.example.invalid:5000`, and a mirror hostname may match differently. If credentials sit under a key not matching the image reference, pulls fail with `401`/`403` despite valid tokens. Verify configs for your exact kubelet, runtime, and provider.

### 22.2. Mirror Tokens Differ from Upstream

Nodes may pull through an approved internal mirror. Mirror access controls, storage auth, token realms, and upstream replication identities are distinct roles. Never hand upstream admin credentials to every node just because a mirror exists.

### 22.3. CDN Redirects Are Network Paths, Not New Permissions

Registries often redirect blob downloads to signed storage URLs. The registry must grant blob read access only to authorized callers, enforcing proper TLS and short signed-URL TTLs. Keep signed query parameters out of logs and traces.

### 22.4. Digests and Multi-Platform Images

A tag may resolve to an OCI index from which kubelet pulls the matching architecture child manifest. Pull credentials only authorize reading artifacts; if policy enforces image verification, confirm index/child scans and signature coverage separately rather than assuming one-platform scans cover all nodes.

## 23. CI/CD Secrets Must Never Be Reused as `imagePullSecrets`

CI builds and production nodes operate in distinct trust boundaries.

### 23.1. Protected CI Publisher

The release publisher pushes images and artifacts/attestations post-approval. Keep its token strictly inside protected workflows—never available to untrusted PR/fork jobs or arbitrary build scripts.

### 23.2. Node Puller

Nodes only fetch approved images and never create release tags. Give up the convenience of "reusing CI credentials" to prevent push-permission leaks upon Pod/namespace compromise.

### 23.3. Build Caches Differ from Release Repositories

Registry build cache import/export uses separate write/read scopes. An untrusted cache producer can poison builds if caches lack trust boundaries. Never inject cache-write tokens into production runtimes.

### 23.4. Scanners and Signing Tokens

Scanners read artifacts and publish scan attestations under dedicated roles; signers hold separate signing keys/identities and trust policies. Holding image `push` does not grant signing rights; conversely, "signed" does not guarantee the image was reviewed or CVE-free.

## 24. `imagePullSecrets` for Ephemeral/Debug Images and Init Containers

Before a Pod starts, the runtime may pull images for init containers, sidecars, and the main app. Each private image requires matching pull credentials per Pod/node policy.

### 24.1. Debugging Must Not Widen Credential Scope

Pulling a debug image from a private tooling registry into a production namespace can tempt operators to add a broad tooling-registry token. Prefer signed/digest-pinned approved debug images, separate narrowly scoped read-only tokens, and formal approvals for privileged ephemeral containers.

### 24.2. Never Treat `imagePullSecrets` as Runtime Debugger Secrets

Adding a debug container to a Pod does not automatically expose raw pull tokens merely because kubelet used them to pull the debug image. However, a debug container can reach Pod processes, networks, or volumes depending on config, impacting **other secrets**. Govern `pods/ephemeralcontainers` RBAC, image allowlists, privileged flags, and filesystem mounts.

### 24.3. Keep Debug Artifacts Available for DR

During a registry/token-issuer outage, new nodes might fail to pull debug images. DR plans require approved mirrors/credential providers—never wildcard admin tokens or untrusted image sources.

## 25. Admission Policy and GitOps: Controlling Where to Pull, Not Only Who Pulls

Read-only registry credentials limit actions at the registry, yet anyone permitted to edit PodSpecs can still select images from any repo that token reads. Production releases need parallel policies:

- Allowed registry hosts/repositories per namespace/service.
- Image references pinned by digest or deterministically resolved/mutated.
- Signature/provenance signer enforcement for release artifacts.
- Only approved ServiceAccounts and `imagePullSecrets` references.
- Block production Pods from attaching CI/publisher secrets.
- Restrict `secrets` volume/env mounts per Pod/service owner for data isolation.
- Restrict Pod/Deployment creation while letting trusted GitOps controllers apply changes.
- Enforce Pod Security Standards and runtime policies.

### 25.1. Policy Intent Sample (Not Directly Runnable YAML)

```yaml
# PSEUDOCODE: translate to concrete policy syntax for your chosen engine.
production_image_pull_policy:
  allowed_registries:
    - registry.example.invalid
  allowed_repositories:
    - release/payments
  require_digest_pinning: true
  require_signature_verification: true
  allowed_pull_secret_names:
    - payments-registry-pull
  allowed_service_accounts:
    - payments-runtime
  deny_ci_publisher_credentials: true
  deny_unapproved_secret_volume_references: true
  deny_insecure_registry_transport: true
  audit_policy_version: true
```

This expresses requirements, not a validated Kubernetes/OPA/Kyverno schema. Feasibility of inspecting registry repos, Docker auth scopes, and Secret refs depends on the engine/controller; never assume every policy engine safely parses raw registry ACLs.

### 25.2. Pod Creation Policy Does Not Replace Limiting Secret Reads

Even if PodSpecs restrict image sources, an untrusted actor holding `get secrets` or Secret-edit rights can still extract raw tokens. Conversely, blocking `get secrets` via RBAC does not block arbitrary Secret mounts if an actor can create Pods. Secure both **data paths** and **execution/control-plane paths**.

### 25.3. Digest Pinning Mitigates Tag Races, Not Repository ACLs

Signed/approved images must still be pulled from permitted repos. Kubelet can pull private images by digest; tokens should allow pull, not publisher push. If mirrors/copies alter digests during transforms, verify source/destination identities and attestation mappings.

### 25.4. GitOps Drift

If a ServiceAccount or `imagePullSecrets` is manually edited to attach an admin token, GitOps controllers and security monitors must detect drift. Protect write permissions on GitOps repos, controller identities, and API mutation audits rather than checking Git YAML alone.

## 26. Combining Linux/Pod Security to Limit Impact of Abused Pull Credentials

### 26.1. Why Runtime Restrictions Remain Necessary

An actor permitted to create Pods and mount Secrets can run a process reading raw credentials. If the Pod is also `privileged` or mounts `hostPath`, runtime sockets, or cloud metadata, blast radius grows further.

Useful controls:

- Pod Security Restricted/Baseline per workload.
- `runAsNonRoot`, `allowPrivilegeEscalation: false`, drop capabilities.
- `readOnlyRootFilesystem` where supported by the app.
- `RuntimeDefault` seccomp, AppArmor/SELinux per node support.
- Never mount Docker/containerd sockets into Pods.
- Restrict ServiceAccount API permissions and token automount.
- NetworkPolicy/egress controls and metadata endpoint protection.
- Admission constraining Secret volumes/env, service account usage, and workload image policies.

### 26.2. Do Not Confuse Secret Read Protection with Runtime Protection

An app process with a mounted Secret volume can read it if filesystem permissions allow, even as non-root. `readOnlyRootFilesystem` blocks writes, **not Secret reads**. Restrict Secret mounts directly in PodSpecs and separate workload identities.

### 26.3. Debug/Exec Can Leak Secrets Even When `imagePullSecrets` Are Not Mounted

Anyone able to `exec` into a Pod can read **other runtime Secrets**, ServiceAccount tokens, configs, or data. Never grant broad `pods/exec` to troubleshoot image pull errors. Check read-only events/logs and registry audits first.

## 27. Auditing: Linking Actors to Credentials, Repositories, and Pods

Access control operates reliably when you can answer:

- Which token was issued/rotated/revoked, when, and by whom?
- Which subject/role used the token to pull/push which repository?
- Which Kubernetes Secret holds the credential reference, in which namespace?
- Which ServiceAccount/Pod references that Secret?
- Which node performed the pull, and for which image digest?
- Was any token used outside expected nodes/clusters or outside normal hours?
- Were there any tag updates, unexpected pushes, or delete events?
- Is there a change/ticket for every Secret, SA, RBAC, or PodSpec edit?

### 27.1. Audit Sources Matrix

| Source | Useful evidence |
|---|---|
| Registry API | Auth successes/denials, actor, repo, operation, tag/digest |
| Token service / IAM | Issuance, issuer, subject, audience, scopes, expiry/revocation |
| Kubernetes API audit | Secret create/update/get/delete, SA/Pod edits, RBAC bindings |
| Kubelet/CRI events | Pull attempts, auth errors, image digest, node |
| Admission/GitOps logs | Image source, Secret references, policy allows/denies |
| CI/CD logs | Build/publish job IDs, protected workflows, release digests |
| Node/host telemetry | Runtime socket access, suspicious processes, credential stores |
| Network flow / DNS | Registry, token realm, blob storage/CDN endpoints |

### 27.2. Never Log Raw Tokens

Never write Authorization headers, Basic auth passwords, Docker `auth` values, Secret `data` fields, or signed blob URLs into audit SIEMs. Use issuer-provided token IDs/key IDs for correlation instead of hashing tokens in recoverable/guessable ways.

### 27.3. Kubernetes Events Are Not Complete Forensic Records

`kubectl describe pod` reveals `Failed to pull image`/`ImagePullBackOff` and reasons. Events vary in retention, aggregation, and detail across clusters; never treat them as complete evidence of token values, request headers, or full auth histories.

## 28. Detecting Credential Abuse and Misconfiguration

| Signal | Possible meaning | Action |
|---|---|---|
| Node pull token appears in push request | Wrong scope / leaked token | Critical alert, revoke, inspect tag history |
| Pulling many private repos outside baseline | Token reused or over-scoped | Check node/role, narrow repo scope |
| Token from dev environment accesses release repo | Boundary violation | Block in IAM, investigate copies |
| Unusual `secrets get/list` | Possible raw credential read | Audit user/Pod creation |
| `.dockerconfigjson` Secret edited outside window | Tampering/bad rotation | Verify issuer and approver |
| `default` SA newly receives shared pull secret | Token spreading to many Pods | Review mappings, clean up |
| New RoleBinding grants broad `secrets get` | Escalation or mistake | Revoke/review effective permissions |
| Registry 401/403 spike post-rotation | Expired credential / wrong scope | Check issuer/config; no admin workaround |
| New node hits `ImagePullBackOff` while old Pods stay healthy | Cache masking auth outage | Test provider/registry path |
| Pull secret contains multiple `auths` hosts | Excess exposure | Split credentials by registry |
| Unapproved public registry image | Supply-chain bypass | Admission deny; check image signer/digest |
| CA verification disabled | Loss of transport trust | Restore TLS trust, remove insecure bypass |

### 28.1. What Should Alerts Include?

Actor/token identifier (never token value), operation, registry/repo, cluster/namespace, expected baseline, timestamp, Pod UID/digest, and dashboard link. Never push full Kubernetes Secrets or private Docker configs into chat notifications.

### 28.2. Separate Availability Errors from Security Incidents

A burst of 401s may simply mean an expired token; a single 401 does not prove intrusion. A successful push by a pull-only robot role is clearly abnormal. Correlate issuer logs, registry ACLs, and Kubernetes admission before concluding.

## 29. Troubleshooting: `ErrImagePull` and `ImagePullBackOff` Are Not Always Missing Secrets

Pull failures span multiple layers:

| Symptom | Common cause | Safe check |
|---|---|---|
| `401 Unauthorized` | Unauthenticated, wrong/expired credential, wrong token audience | Bearer challenge, token issuer logs |
| `403 Forbidden` | Insufficient repo pull scope or policy deny | IAM/ACL role and repo/action |
| `manifest unknown` | Missing tag/digest or wrong repository | Exact image reference and registry metadata |
| `no basic auth credentials` | Docker auth host mismatch or missing credential | Secret type/reference/key, node provider |
| `ErrImagePull` | Pull phase failed | Pod events and node logs |
| `ImagePullBackOff` | Kubelet backing off retries after pull failures | Root cause from events, not just backoff |
| `x509 unknown authority` | Bad CA/trust store | Node/`containerd`/kubelet, auth realm, mirror CA |
| `x509 hostname mismatch` | Bad DNS/cert SAN | Hostname/cert chain; never disable verify |
| `connection refused/timeout` | Network/proxy/firewall/registry outage | DNS, egress, token realm, storage redirect |
| `429` | Registry rate limit/quota | Throttling/caching/quotas; avoid token sharing |
| `blob unknown` | Storage/replication/GC inconsistency | Registry backend health, manifest→blob refs |
| Old Pods run, new node fails | Cache masking token expiry/provider outage | Test authorized cold pull |
| Only ARM64 nodes fail | Missing platform manifest or divergent auth path | Inspect OCI index/platforms and children |
| Mirror pull fails | Mirror auth/source/host mismatch | Node mirror config and registry logs |

### 29.1. Disciplined Diagnostic Order

1. Identify Pod/namespace/container/image reference/host.
2. Read Pod events and failure status without printing Secrets.
3. Identify credential source: Pod Secret, SA default, node provider, anonymous.
4. Verify Secret exists in the right namespace with right type/reference—never dump `data`.
5. Check registry auth, token audience/TTL, and **repo pull scope**.
6. Check TLS/CA for registry, auth realm, mirrors, and storage redirects.
7. Confirm image tag/digest exists and has a matching platform manifest.
8. Check networking, rate limits, backend availability, and node cache state.
9. Fix the failing layer; verify via controlled cold pull and push-denied test.
10. Document owner, action, affected clusters/Pods, and follow-up.

### 29.2. Why Never Choose "Insecure Registry"?

Disabling TLS or certificate verification eliminates server authentication and exposes credentials/image contents in transit. Fix CA trusts, certificate chains, proxies, and endpoint allowlists directly where kubelet/CRI runs.

### 29.3. Why Never Use a Registry Admin Token to Fix 403?

403 may reflect a properly configured repo policy blocking an unauthorized caller. Granting admin breaks least privilege and magnifies leak damage. Identify the repo/action required for the image and provision a proper pull-only identity.

## 30. Runbook for Suspected Registry Credential Compromise

### 30.1. Triage

Record token ID, issuer, subject, role/action scopes, repository list, TTL, storage locations/copies, and exposure evidence. Never paste token values into tickets.

### 30.2. Containment

1. Halt new token issuance from the compromised identity if appropriate.
2. Revoke/disable the token at the registry issuer, prioritizing tokens with push/admin rights.
3. Lock down release tags/digests/permissions if push tampering is suspected.
4. Temporarily restrict anomalous pull requests/exfiltration per incident policy.
5. Check cluster/new-Pod readiness; prepare replacement pull credentials.
6. Preserve audit logs, CI traces, Secret metadata, Pod specs, and registry events.
7. Isolate compromised runners/Pods/nodes if unintended code execution is indicated.

### 30.3. Investigation

- From which IPs/nodes/CI jobs was the token used?
- Were repositories outside baseline pulled?
- Did any pushes, tag updates, or deletes occur?
- Which images may have been exposed; do image layers hold baked secrets?
- Was the Secret copied across namespaces, Git, backups, or developer laptops?
- Were any Pods created mounting the Secret via env/volumes?
- Was there node runtime access or metadata credential exposure?
- Were signed releases/provenance affected via a publisher key?

### 30.4. Recovery

- Provision a new least-privilege pull-only identity.
- Update Secrets/credential providers across affected namespaces/clusters.
- Verify cold pulls, push-denied tests, node scale-outs, and DR paths.
- Revoke old tokens if still active; verify they fail authentication.
- Rebuild/republish suspect artifacts if integrity is in doubt.
- Rotate exposed secrets baked into images and deploy patched digests.
- Tighten RBAC/admission/CI controls, audit alerts, and write the postmortem.

### 30.5. Restarting Pods Does Not Revoke Tokens

Restarting neither revokes registry tokens at the issuer nor removes copies in logs/backups/CI. Conversely, revoking a token before staging its replacement can block new nodes from pulling. Coordinate recovery per severity and availability plans.

## 31. Case Study A — Mistakenly Using a Release Publisher Token as a Pull Secret

**Context:** A release bot holds push/tag-update rights on `release/payments`. Its token is copied into `prod/payments-pull` to fix `ImagePullBackOff`.

**Break:** The app needed `pull` yet received `push`/retag.

**Risk:** If read from another Secret volume, CI logs, or a developer laptop, an attacker can overwrite release tags pulled by newly scheduled production Pods. Admission allowing mutable tags may miss the swap.

**Remediation:**

1. Check actual token scopes; immediately replace with a pull-only credential scoped to that exact repo.
2. Revoke the old publisher token at the issuer and issue a new publisher credential strictly inside protected workflows.
3. Audit tag history/digests, signatures/provenance, and push events.
4. Check PodSpec/ServiceAccount references and running `imageID`s.
5. Separate publisher identity from kubelet/node identity.
6. Test pull allowed / push denied with test tokens without logging them.
7. Enable alerts if node-role credentials ever attempt pushes or tag changes.

**Lesson:** The scope error extends beyond Kubernetes Secrets; source-of-truth IAM and release policies must be corrected.

## 32. Case Study B — Same Robot Pull Token Across All Namespaces

**Context:** An `org-readall` robot token is synced into 40 namespaces to avoid managing separate accounts.

**Break:** Namespace isolation does not partition registry authorization; leaking one copy exposes every private image repo.

**Remediation:** Split tokens by project/trust tier, enforce appropriate token expirations/issuer lifecycles, use centralized secret sync with explicit namespace mappings, audit all copies, and rotate the old shared token. Ensure Pod creation policies block arbitrary Secret volumes/mounts.

**Lesson:** "Read-only" does not mean harmless when private images contain sensitive assets.

## 33. Case Study C — Static Token Expires During Cluster Scale-Out

**Context:** Existing Pods remain healthy; the node autoscaler launches new nodes after the registry token expires. New Pods fail with `ErrImagePull`.

**Break:** Cached images hid early warnings; rotations were never tested with cold pulls and lacked issuer failover.

**Remediation:**

- Use short-lived credentials with automatic renewal or scheduled pre-expiry rotation.
- Monitor issuer errors and token expiry timestamps.
- Test new-node/uncached image pulls per approved procedures.
- Maintain an approved DR registry/mirror with read-only credentials.
- Never fall back to anonymous/untrusted registries or admin tokens as workarounds.

**Lesson:** Least privilege must pair with reliability and lifecycle automation.

## 34. Case Study D — Pod Creation Permission Enables Indirect Secret Reads

**Context:** A group can create Pods in a shared namespace without `get secrets`. The namespace contains a registry pull Secret.

**Break:** If policies allow arbitrary Secret volume/env refs, they can launch a Pod they control mounting that Secret into its filesystem, depending on API/admission/permissions.

**Remediation:**

- Restrict Pod/Deployment creation rights to workload owners.
- Use dedicated namespaces and ServiceAccounts.
- Enforce admission restrictions on Secret volume/env refs and allowed SAs.
- Never store high-privilege registry tokens in multi-tenant namespaces.
- Enforce Pod Security, host mount limits, and egress controls.
- Audit Pod creation, Secret reads, and credential usage.
- Revoke/rotate tokens if extraction is suspected.

**Lesson:** RBAC denying `get secrets` does not stop all indirect Secret usage.

## 35. Case Study E — Registry Mirrors and Credential Host Mismatches

**Context:** Nodes specify an approved upstream image reference while the container runtime redirects pulls to an internal mirror. The Secret holds upstream host auth while the mirror requires a separate identity.

**Symptom:** `401`/`403` or pull timeouts on specific node pools only.

**Investigation steps:**

1. Inspect image references, mirror config, and actual runtime request routes.
2. Identify the token realm/host contacted by the runtime.
3. Verify Docker config auth hostname matching and credential provider mappings.
4. Check TLS CAs for mirrors, token services, and blob storage.
5. Verify the mirror enforces pull-only repo policies and source allowlists.
6. Never give nodes upstream admin tokens or disable TLS.
7. Verify image digests and signatures when pulling through mirrors.

**Lesson:** Registry auth, DNS/endpoint routing, and image trust must be verified independently.

## 36. Lab A — Designing a Registry Permission Matrix for a Service

> **Lab type:** paper or policy-sandbox simulation; requires no real credentials.

**Given data:**

```text
Registries:
  registry.example.invalid/candidate/payments
  registry.example.invalid/release/payments
  registry.example.invalid/release/orders
Actors:
  untrusted-pr, protected-builder, scanner,
  release-publisher, payments-node, orders-node, registry-admin
Actions:
  pull, push, tag-update, delete, manage-IAM
```

### 36.1. Tasks

1. Build an `actor → repo → action` table.
2. Identify which identity may pull base images.
3. Identify which identity uploads candidates.
4. Identify which identity updates release tags and its approval gate.
5. Constrain `payments-node` to `release/payments`.
6. Ensure `orders-node` cannot pull private payments repos without justification.
7. Assign owner, TTL, issuer, and rotation for each identity.
8. Add an alert if a node token attempts a push request.

### 36.2. Sample Answer

| Actor | `candidate/payments` | `release/payments` | `release/orders` |
|---|---|---|---|
| Untrusted PR | No push; read approved sources only if needed | None | None |
| Protected builder | Push candidate, needed reads | No push | None |
| Scanner | Pull candidate | No push | None |
| Release publisher | Pull approved candidate | Push/tag per gate | None |
| Payments node | Not needed | Pull only | None |
| Orders node | Not needed | None | Pull only |
| Registry admin | Separately approved operations | Separately approved operations | Separately approved operations |

**Pass criteria:** node credentials hold zero write/admin rights; untrusted CI holds no production secrets; permissions are scoped by repo and environment; owners, TTLs, and negative tests exist.

### 36.3. Advanced Question

A registry bundles push with tag-update permissions. How do you isolate the publisher role? **Answer:** separate candidate and release repositories with a protected promotion pipeline, narrow IAM on release repos, and enforce admission policies; never grant production push rights to build jobs.

## 37. Lab B — Observing Pods, ServiceAccounts, and Pull Secrets Without Reading Data

> **Environment:** Kubernetes `training` namespace; read-only access. Never dump Secret YAML/JSON data.

```bash
# Inspect Pod and ServiceAccount references; never print Secret values.
kubectl -n training get pods -o wide
kubectl -n training get serviceaccounts

kubectl -n training get sa payments-runtime \
  -o jsonpath='{.imagePullSecrets[*].name}{"\n"}'

kubectl -n training get pod payments-demo \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}{.spec.imagePullSecrets[*].name}{"\n"}'

kubectl -n training get secret payments-registry-pull \
  -o jsonpath='{.type}{"\n"}'
```

**Note:** Commands assume resources exist; `NotFound` errors are normal if the lab is not provisioned.

### 37.1. Tasks

- Determine whether the image pull credential reference comes from the Pod or ServiceAccount.
- Check whether the live PodSpec holds expected post-admission references.
- Identify the Secret type (without reading `data`).
- Check from Pod config whether the app mounts a Kubernetes API token, **without printing the token**.
- Explain why matching type/reference still does not prove registry ACLs are read-only.
- If the SA is patched after Pod creation, predict whether existing Pods update references.

### 37.2. Answers

References may be defaulted at Pod creation. Inspect the persisted PodSpec rather than only the current ServiceAccount. Token scope must be verified via registry issuer/authorization tests. Secret type reveals nothing about actual permissions.

### 37.3. What Never to Do

Never run `kubectl get secret payments-registry-pull -o yaml` to paste into chat; never copy Kubernetes API tokens, registry tokens, or Docker config JSON into study reports.

## 38. Lab C — Checking RBAC and Finding Indirect Secret Read Paths

> **Environment:** read-only authorization queries in `training` namespace; never impersonate unless authorized.

```bash
kubectl auth can-i get secrets -n training
kubectl auth can-i list secrets -n training
kubectl auth can-i create pods -n training
kubectl auth can-i patch serviceaccounts -n training
kubectl auth can-i patch deployments.apps -n training
kubectl auth can-i create pods/exec -n training
kubectl auth can-i get pods/log -n training
```

### 38.1. Tasks

1. Identify which permissions directly return Secret data.
2. Identify which permissions can launch Pods referencing Secret volumes/env.
3. Explain why `get secrets=no` combined with `create pods=yes` still requires review.
4. Check whether `patch serviceaccounts` could widen credential references across many Pods.
5. Describe the roles of admission policies and Pod Security.
6. Identify which events to alert on in Kubernetes API audits.

### 38.2. Answers

`get/list/watch secrets` directly exposes data. `create pods` can permit mounting same-namespace Secret volumes/env per platform policies, so it does not automatically guarantee "cannot read secrets." `patch deployments` lets actors inject arbitrary images/commands into Pods. Admission must restrict Secret usage, SA selection, and workload security; audit both direct and indirect paths.

### 38.3. Admin-Only Impersonation Check

```bash
# Run ONLY when authorized to impersonate inside a lab cluster.
kubectl auth can-i get secrets \
  -n training --as=trainee@example.invalid
```

Impersonation is a sensitive permission; never grant it to ordinary users just for practice.

## 39. Lab D — Creating a Secret from File and Verifying Rotation Metadata in a Sandbox

> **Environment:** Authorized Kubernetes `training` namespace and non-production test robot token. This lab performs writes; execute conceptually if lacking a lab cluster.

### 39.1. Preparation

- Test registry holding a private image with an approved digest.
- Pull-only robot token scoped strictly to that lab repo.
- Docker config JSON pre-generated by a secret provisioner into a secure file.
- `training` namespace and dedicated SA, never `default` SA.
- No unauthorized users with Secret read rights.

### 39.2. Create the Secret (Without Printing Raw Credentials)

```bash
kubectl -n training create secret generic payments-registry-pull \
  --type=kubernetes.io/dockerconfigjson \
  --from-file=.dockerconfigjson=/secure-lab/pull-only-config.json

kubectl -n training get secret payments-registry-pull \
  -o jsonpath='{.metadata.name}{"\t"}{.type}{"\t"}{.metadata.resourceVersion}{"\n"}'
```

If the Secret exists, `create` returns `AlreadyExists`; never overwrite production Secrets. Updates/rotations must flow through owned, approved workflows/provisioners.

### 39.3. Verify Secret Usage

- SA/Pod points to the exact Secret name.
- New Pod pulls the approved private image successfully (test on an uncached node where feasible).
- Registry logs show the pull action under the expected role.
- Credential lacks push/delete permissions.
- Token expiry and renewal have monitoring.

### 39.4. Lab Cleanup

Revoke the test token at the issuer, clean up test Secrets/Pods per permissions, and confirm logs hold no credentials. If using ephemeral tokens, verify expiry; never equate deleting the Secret with revocation.

## 40. Lab E — Diagnosing `ImagePullBackOff` Without Blindly Widening Permissions

**Simulated scenario:** A Pod in namespace `training` fails to pull `registry.example.invalid/release/payments@sha256:<D>`. Events report `unauthorized` or `no basic auth credentials`.

### 40.1. Safe Observation Commands

```bash
kubectl -n training get pod payments-demo -o wide

kubectl -n training describe pod payments-demo

kubectl -n training get pod payments-demo \
  -o jsonpath='{.spec.containers[*].image}{"\n"}{.spec.imagePullSecrets[*].name}{"\n"}'
```

`describe` prints events; sanitize before sharing since annotations and error details can be sensitive. Never output raw Secret configs.

### 40.2. Tasks

Diagnose in sequence:

1. Are image reference, registry host, repo, and digest correct?
2. Does the Secret exist in the same namespace?
3. Is Secret type `kubernetes.io/dockerconfigjson` right?
4. Does the effective Pod reference the Secret post-defaulting?
5. Did the token issuer grant the right repository pull scope?
6. Is the token expired or revoked?
7. Does the runtime use a mirror/node provider with a different hostname?
8. Are registry/auth-realm TLS/CA and networking healthy?
9. Do the manifest and target architecture exist?
10. Is node caching masking errors on other Pods?

### 40.3. Answers

For missing auth, fix references or provision scoped pull credentials. For missing permissions, grant only exact repo pull scope—never admin. For CA errors, update node/runtime trust stores—never enable insecure registries. For missing images, fix the image reference; adding credentials will not fix a non-existent artifact.

## 41. Lab F — Simulating Token Rotation Without Breaking Scale-Out

**Fake inputs:**

```text
Old token T1:
  repository = release/payments
  action = pull
  expires = 2026-12-20
New token T2:
  repository = release/payments
  action = pull
  TTL = short
Cluster:
  2 node pools, one DR mirror
  production Pods currently healthy via cache
```

### 41.1. Tasks

- Build timeline: issue T2 → provision → verify → revoke T1.
- Inventory all locations holding T1: Secret objects, secret manager, CI, backups, nodes.
- Test pulls against **uncached nodes/images**, not just running Pods.
- Verify T2 lacks push permissions.
- Define rollback or DR steps if T2 has the wrong repo scope.
- Verify the DR mirror's token issuer/trust store works.
- Record revocation timestamp and audit denial of the old token.

### 41.2. Failure Injection

1. T2 carries the wrong repo.
2. Secret updates cleanly yet PodSpec points to a different Secret.
3. Mirror requires different credentials from upstream.
4. T1 is revoked right before a new-node scale-out.
5. T2 pulls arm64 manifest without blobs due to backend errors.
6. One namespace still retains T1.

### 41.3. Expected Outcome

Rotation PASSES when all required clusters/nodes pull uncached images cleanly, write operations are denied, old tokens cease working, and no stale copies remain in inventory. During active compromises, prioritize immediate revocation per incident policy alongside DR/approved contingencies.

## 42. Lab G — Multi-Tenant Threat Model: Shared Node Pull Credential

**Context:** One node pool hosts multiple namespaces. The node IAM role can pull `release/*`. Developers in a test namespace can create Pods.

### 42.1. Tasks

- Trace `actor → Pod creation → kubelet identity → registry repo → image content`.
- Identify private images belonging to other tenants.
- Evaluate whether per-node credential scope crosses namespace trust boundaries.
- List controls mitigating risk: dedicated node pools, taints/tolerations, namespace admission, image repo allowlists, per-workload creds where supported.
- Define IAM pull scopes and node/cluster identity audits.
- Check arbitrary Pod creation and Secret volume mounts.
- Design negative test: "tenant A cannot cause a node to run tenant B's image."

### 42.2. Answers

Namespace RBAC **does not** partition node IAM pull roles. If an actor can launch a Pod referencing repo B's image and the node role pulls B, private image contents can leak via the actor-controlled workload. Enforce admission restricting repositories/owners, node-pool isolation, or tighter credential scopes.

## 43. Lab H — Policy Negative Tests: Allowed Pull Yet Denied Push

**Objective:** Prove actual registry permissions are truly minimal.

### 43.1. Sandbox Test Matrix

| Test | Credential | Action | Expected |
|---|---|---|---|
| A | Payments pull token | Pull `release/payments` | ALLOW |
| B | Payments pull token | Pull `release/orders` | DENY |
| C | Payments pull token | Push `candidate/payments` | DENY |
| D | Payments pull token | Retag `release/payments` | DENY |
| E | Payments pull token | Delete `release/payments` | DENY |
| F | CI builder token | Push `candidate/payments` | ALLOW |
| G | CI builder token | Push `release/payments` | DENY |
| H | Untrusted PR identity | Obtain release push token | DENY |
| I | Expired node pull token | Pull uncached image | DENY / RENEW via provider |
| J | Pod image from unapproved repo | Admission | DENY |

**Never** test pushes/deletes against production registries. Use mock authorization services, disposable test repos, or IAM policy simulators to run negative tests without touching critical artifacts.

### 43.2. Evaluation Conditions

A 401/403 response alone does not validate policy if the credential was malformed or the registry was down. Verify test setups use valid tokens, exact actions/repos, and healthy registries so denials genuinely stem from scope/action policy.

## 44. Lab I — Investigating Out-of-Scope Token Use and Incident Response

**Scenario:** Registry audits show a token labeled `payments-node-pull` attempting to push to `release/payments` outside any change window, from an IP outside approved nodes.

### 44.1. Tasks

1. Inspect token ID, issuer, actual ACL actions, and whether policy denied or allowed.
2. Preserve audit logs with source metadata and timestamps.
3. Locate every Kubernetes Secret, CI log, and backup storing the credential.
4. Revoke the token if compromise is suspected; provision replacement read-only pull credentials.
5. Audit tag history and signed/approved digests.
6. Identify which artifacts Pods/CRIs are running and on which clusters/nodes.
7. Check network/CI/registry events to see if write permissions were exploited.
8. Rotate exposed secrets; review Secret/RBAC/Pod-creation permissions.
9. Update alerts for node identities attempting write actions.
10. Summarize lessons learned, owners, and follow-up SLAs.

### 44.2. Answers

A push attempt may have been denied (403) or accepted if ACLs were misconfigured. Distinguish **attempts** from **successful mutations**, while investigating both. If a write succeeded, audit tag/digest integrity and signed provenance; swapping tokens alone does not undo image tampering.

## 45. Lab J — Image Trust Verification and Registry Least Privilege Are Two Separate Tests

**Context:** A production Pod runs `registry.example.invalid/release/payments@sha256:<D>`. Nodes hold read-only registry tokens; the release image carries a valid signature, yet scan policy fails to verify its SBOM.

### 45.1. Exercises

1. Verify the node token holds `pull` solely on the exact repo.
2. Verify whether the image reference is a digest or mutable tag.
3. Verify the image signature's signer identity and subject `D`.
4. Verify SBOM/scan attestations match subject `D` with full platform coverage.
5. If registry pull succeeds yet SBOM is missing, what should admission do?
6. If signature passes yet registry returns 403, should the node receive push rights?
7. If a Pod runs `D_old` while release approved `D_new`, what action is required?
8. If the token expired yet the image is cached, can rotation be declared successful?

### 45.2. Answers

- Passing registry least privilege does not replace image verification.
- A signature on `D` does not prove CVE cleanliness.
- Missing/stale scan evidence requires `HOLD/DENY` per policy, never silent allow.
- Registry 403 is an AuthZ issue; never grant push to "fix" it.
- Runtime image digests must reconcile against release-approved digests and child manifests.
- Cold-pull testing is required to verify new tokens.

**Lab outcome:** Learners separate two distinct layers: **authorization to download an image** vs. **sufficient evidence to trust and run an image**.

## 46. Deployment Testing Matrix and Acceptance Criteria

### 46.1. Identity and Permission Checks

| Test | Expected |
|---|---|
| Node pull token reads matching repo | PASS |
| Node pull token attempts push/delete/retag | DENY |
| Dev token pulls ungranted private production repo | DENY |
| Untrusted PR requests publisher token | DENY |
| Scanner reads candidate without altering release | PASS / DENY respectively |
| Valid Secret type yet expired token | Pull DENY; monitoring detects |
| Unknown registry hostname or mirror | DENY or handled via approved config |
| Image from allowed repo yet unsigned/unapproved | Admission DENY |

### 46.2. Kubernetes Checks

| Test | Expected |
|---|---|
| Pod references Secret in another namespace | Fails under `imagePullSecrets` semantics |
| Pod references Secret in same namespace | Pulls per actual token permissions |
| ServiceAccount patched after Pod creation | Existing Pods do not auto-update references |
| SA sets `automountServiceAccountToken: false` | Image pull continues working with valid pull auth |
| Observer has `get pods` without `get secrets` | Direct Secret reads restricted |
| Untrusted Pod creator tries mounting arbitrary Secret | Blocked by policy in sensitive namespaces |
| Prod Pod references CI publisher credential | Admission/guardrail DENY |
| Secrets encryption at rest disabled | Security review/block per policy |
| Old token revoked, fresh new node | Pull succeeds using new token |
| Runtime debug image from unapproved registry | Admission/policy DENY |

### 46.3. Release Hold Criteria When Evidence Is Missing

During registry outages, token issuance errors, CA mismatches, or Secret provisioning failures, clearly separate `ERROR` from `DENY`. Never treat a Pod running from cache as proof new image pulls work. Missing signer/SBOM/scan evidence is an image-trust failure, distinct from credential auth failures.

### 46.4. Operational Metrics Worth Tracking

- Registry tokens with push/admin permissions used on nodes: target **0**.
- Percentage of production workloads using dedicated SAs/pull credentials.
- Count of tokens missing owners, expiries, or rotation plans.
- Cold-pull test pass rate post-rotation.
- `ImagePullBackOff` counts broken down by AuthN/AuthZ vs. network/backend.
- Count of Kubernetes Secrets holding shared tokens or repository wildcards.
- Push requests originating from node identities.
- Mean time to detect and revoke compromised credentials.
- Percentage of deployed artifacts matching digest/signature/scan policies.

Define KPIs clearly without ever logging or collecting raw tokens for measurement.

## 47. Common Misconceptions and Corrections

| Misconception | Reality |
|---|---|
| "`imagePullSecrets` is the app's password." | Used by kubelet/runtime to pull; not automatically mounted to the app. |
| "A Kubernetes ServiceAccount is a Docker robot account." | Distinct identities; integration exists only when explicitly engineered. |
| "Base64 in Secrets is encryption." | Base64 is reversible encoding. |
| "A Secret in namespace A cannot affect B." | If the token is copied or broadly scoped, leaking A impacts B. |
| "Naming a Secret `readonly` ensures pull-only." | Registry IAM determines actual permissions. |
| "Pull-only requires no protection." | Private images can contain source code, binaries, and embedded secrets. |
| "`get secrets=no` means Secrets cannot be stolen." | Pod creation can mount Secrets via volumes/env if policy allows. |
| "Developer-created Pods cannot abuse node IAM." | Node pull roles may grant co-located Pods broad pull scope. |
| "A Secret of the right type holds a valid token." | Kubernetes does not check token expiry or repo ACLs. |
| "Patching an SA updates all existing Pods." | Defaulting normally runs at Pod creation; inspect current PodSpecs. |
| "`automountServiceAccountToken=false` blocks private image pulls." | It governs API token mounts, not image pulling. |
| "CSI Secret volumes supply tokens to pull the image itself." | Image pulls happen before app runtime mounts; sync Secrets or use node providers. |
| "`imagePullPolicy: Always` verifies signatures." | Pull policy does not replace signature/admission checks. |
| "An image with a digest is trustworthy." | Digests identify bytes; provenance/signer policies verify trust. |
| "A running Pod proves the new token works." | Local image caches mask broken credentials. |
| "Deleting the Kubernetes Secret revokes the token." | Tokens remain valid at the issuer until revoked there. |
| "`docker logout` revokes leaked tokens." | Logout clears local entries; revoke at the issuer. |
| "401 means the registry was hacked." | Can be normal Bearer challenges or expired tokens. |
| "403 should be fixed by granting admin." | ACLs may be working properly; diagnose repo/action scope. |
| "Registry mirrors share identical auth with upstream." | Hostnames, realms, node configs, and issuers can differ. |
| "One `read-all` token suffices for all teams." | Increases exfiltration risk and hinders per-team revocation. |
| "Restrict only node tokens; shared CI tokens are fine." | Compromising CI publishers lets attackers tamper with supply-chain artifacts. |
| "Pulled over HTTPS means zero CVEs." | TLS protects transport, not artifact contents. |
| "Annotations/labels grant read-only access." | Labels create no registry permissions. |
| "Rotation means just updating the Secret." | Requires cold-pull verification, revoking old tokens, and handling copies. |

## 48. Least-Privilege Checklist for Registry Credentials and `imagePullSecrets`

### Registry/IAM

- [ ] Every credential has an owner, issuer, purpose, repository scope, and expiry/rotation schedule.
- [ ] Kubelet/node identities hold **zero** push/tag-update/delete/admin permissions.
- [ ] Pull scope is restricted by service, repository, and environment.
- [ ] CI builder, scanner, signer, publisher, and registry admin roles are separated.
- [ ] Untrusted PRs never receive protected publisher credentials.
- [ ] Short-lived tokens, federation, or credential providers are used where appropriate.
- [ ] Negative tests verify wrong repo, push, delete, and expired-token denials.
- [ ] Token issuers, registries, and mirrors use proper TLS/CA and HA.
- [ ] Audits capture request actor, repo, operation, digest, and denials.
- [ ] No wildcard `read-all` tokens exist without reviewed exceptions.

### Kubernetes / Secrets

- [ ] `imagePullSecrets` match exact namespace and Secret type/key.
- [ ] Never copy personal Docker configs or CI publisher credentials.
- [ ] Dedicated ServiceAccounts isolate workloads and trust tiers.
- [ ] Broad registry-reading tokens are never attached to `default` SAs for convenience.
- [ ] Post-admission PodSpecs contain expected pull secret references.
- [ ] Secrets encryption at rest, KMS, and backups are protected per policy.
- [ ] RBAC `get/list/watch secrets` is strictly minimized.
- [ ] Pod creation and Secret volume/env usage have policy guardrails.
- [ ] ServiceAccount usage/patch permissions are reviewed.
- [ ] Plaintext tokens never enter Git, Helm, argv, or CI logs.
- [ ] External secret sync controllers hold minimal IAM/RBAC.
- [ ] Node credential providers are scoped, audited, and expiry-tested.
- [ ] Image pull credentials are not mounted into app filesystems unless explicitly configured and reviewed.
- [ ] Runtime sockets, sensitive `hostPath`, and high-privilege debug Pods are restricted.

### Release / Runtime

- [ ] Pod images use approved registries/repositories and immutable digests.
- [ ] Signer/provenance/scan/SBOM policies enforce independently of registry ACLs.
- [ ] Init, sidecar, and debug images adhere to allowed source policies.
- [ ] Multi-platform indices/child manifests have verified coverage where needed.
- [ ] Runtime inventory verifies live image digests and flags drift.
- [ ] Fresh-node uncached pulls are tested post-rotation.
- [ ] Known-good DR mirrors enforce read-only auth/permissions.
- [ ] Zero fallback to insecure registries or unapproved public images.
- [ ] `ImagePullBackOff` monitoring separates auth, TLS, network, and artifact errors.
- [ ] Incident playbooks covering revocation, replacement, evidence, and rollback are drilled.

### Lifecycle

- [ ] Token issuers support revocation/rotation, auditing, and ownership tracking.
- [ ] Rotations account for all copies across namespaces, clusters, CI, and backups.
- [ ] Old credentials revoke cleanly post-cutover or immediately per incident severity.
- [ ] New tokens PASS pulls and DENY pushes in sandbox tests.
- [ ] Running Pods are never used as sole proof of rotation readiness.
- [ ] Namespace/cluster teardowns revoke tokens at issuers.
- [ ] Post-incident reviews produce postmortems and update IAM/admission/detection.

## 49. Traceability Record Template for Image Pull Permissions

```text
CONTROL-ID:
Service / owner:
Environment / cluster / node pool:
Namespace / Pod / ServiceAccount:
Image registry host:
Repository / artifact digest:
Manifest type / platform coverage:
Pull Secret name or node credential provider:
Credential issuer / subject / token ID (NO secret value):
Registry allowed scopes (repo + pull action):
Registry denied scopes (push/delete/admin):
Credential issuance / expiry / rotation owner:
ServiceAccount defaulting / explicit Pod references:
Secret type and namespace:
Secrets encryption at rest / access policy:
RBAC for direct Secret read:
Admission policy for Pod Secret refs:
Node identity / provider IAM scope:
Approved registry/mirror and CA trust:
Signer/provenance/SBOM/scan policy:
Cold-pull test environment and result:
Push-denied authorization test:
Audit event IDs:
Old token revocation / evidence:
DR / failover test:
Decision: PASS / FAIL / HOLD / INVESTIGATE
Follow-up owner / deadline:
```

Never store raw passwords, bearer tokens, Kubernetes Secret `data`, signing private keys, or Docker `auth` values in this record. If any critical condition is `unknown`, never flip it to PASS.

## 50. Self-Assessment Questions with Answers

**Question 1.** Does a Kubernetes node need `push` permission to pull a private image?  
**Answer:** No; the node needs only appropriate pull/read scope.

**Question 2.** Does `imagePullSecrets` automatically mount tokens into the app container?  
**Answer:** No; kubelet/runtime uses them for image pulling. Secrets mounted via volumes/env are a separate mechanism.

**Question 3.** Is Base64 Secret `data` encrypted?  
**Answer:** No. Encryption at rest/KMS/RBAC/audits are required.

**Question 4.** Can a Pod in namespace A directly reference `imagePullSecrets` in namespace B?  
**Answer:** Not via normal name-reference semantics; the Secret must reside in the same namespace.

**Question 5.** Does copying one `read-all` token into 20 namespaces create 20 separate ACL boundaries?  
**Answer:** No; every copy carries the exact same registry permissions.

**Question 6.** Do a ServiceAccount API token and a registry robot password share the same audience?  
**Answer:** Not by default; only integrations validating issuer/audience exchange them.

**Question 7.** Can someone with `create pods` yet without `get secrets` expose a Secret?  
**Answer:** Potentially yes, if permitted to create Pods mounting Secret volumes/env in the namespace without blocking admission controls.

**Question 8.** Why avoid patching the `default` ServiceAccount with a broad credential?  
**Answer:** Many Pods automatically inherit pull references, widening token exposure and complicating audits/rotations.

**Question 9.** Does `automountServiceAccountToken: false` stop kubelet from pulling private images?  
**Answer:** No; it governs projected API token mounts inside containers.

**Question 10.** Does an existing healthy Pod prove a new registry token works?  
**Answer:** No, the image may be cached; run a controlled cold-pull test.

**Question 11.** Should registry 401/403 errors be fixed using an admin token?  
**Answer:** No; inspect challenges, issuers, expiries, repo scopes, and TLS/networking.

**Question 12.** Does an image signature eliminate the need for registry ACL management?  
**Answer:** No; signatures verify source/integrity per trust policy, whereas ACLs enforce read/write authorization.

**Question 13.** Does deleting a Kubernetes Secret revoke the credential at the registry?  
**Answer:** No; revoke at the issuer/registry and clean up copies.

**Question 14.** Does using a node IAM role automatically isolate per namespace?  
**Answer:** No; nodes host multiple Pods that may share node pull scope depending on provider/admission.

**Question 15.** Why do static pull credentials still require TTLs?  
**Answer:** To limit abuse windows and enforce regular rotation/revocation.

**Question 16.** Where else can kubelet obtain credentials besides `imagePullSecrets`?  
**Answer:** Kubelet credential providers, node-level/cloud IAM integrations, or anonymous pull when permitted.

**Question 17.** If the Secret type is right yet pull fails with `manifest unknown`, is the cause definitely insufficient token scope?  
**Answer:** No; the image tag/digest/repo may be wrong or the artifact absent.

**Question 18.** Does using a registry mirror make every image automatically trusted?  
**Answer:** No; source allowlists, digests, signatures/provenance/SBOMs, and ACLs are still required.

**Question 19.** Can a pull-only token still leak critical secrets without push rights?  
**Answer:** Yes; private images can contain source code, binaries, and accidentally embedded secrets.

**Question 20.** What is the ideal acceptance outcome for least-privilege pull credentials?  
**Answer:** Authorized cold pull PASSES, unauthorized repos and push/delete DENY, Pod references/SAs are accurate, tokens have owners/TTLs/rotation/revocation, audits are complete, and independent image trust policies PASS.

## 51. Key Terminology

- **Registry:** service distributing OCI/container images.
- **Repository:** resource grouping image references/content under registry authorization.
- **Image reference:** hostname/repository paired with a tag or digest.
- **Tag:** mutable reference name.
- **Digest:** content hash of a manifest/index/blob.
- **OCI manifest/index:** descriptor for image components or multi-platform manifests.
- **Pull:** downloading image artifacts; read permission.
- **Push:** uploading/writing manifests/blobs; may include tag updates.
- **Robot account:** non-human identity dedicated to automation.
- **Scoped token:** token bounded by repository, action, audience, and lifetime.
- **Bearer token:** credential proving authority via issuer/auth flow.
- **OIDC federation:** exchanging identity claims under trust rules for access.
- **Workload identity:** identity of a process/service in infrastructure/cloud.
- **Node identity:** identity of a node/kubelet used for infrastructure tasks.
- **Kubelet:** node agent orchestrating containers.
- **CRI:** Container Runtime Interface.
- **`imagePullSecrets`:** PodSpec Secret references supporting kubelet registry auth during pulls.
- **`dockerconfigjson`:** Secret type storing Docker registry config JSON.
- **ServiceAccount:** Kubernetes workload identity, distinct from pull credentials unless specifically integrated.
- **RBAC:** Kubernetes Role-Based Access Control.
- **Admission:** control-plane validation/mutation at object creation/modification.
- **Least privilege:** granting only minimal permissions, resources, actors, and duration required.
- **Blast radius:** scope of impact when a credential leaks or is abused.
- **JIT:** Just-in-time credential/permission provisioning.
- **Credential provider:** plugin/integration supplying image pull auth.
- **Secret sync controller:** system syncing credentials from external managers into K8s Secrets.
- **KMS:** Key Management Service.
- **Cold pull:** pulling an uncached image or from a fresh node to verify auth paths.
- **`ImagePullBackOff`:** kubelet retry/backoff status following image pull failures.
- **Registry mirror:** proxy/cache/replica for image artifacts.

## 52. Official Technical Documentation for Cross-Checking

Verify against documentation matching your exact Kubernetes, CRI, registry vendor, and identity provider versions:

- Kubernetes — Pull an Image from a Private Registry: https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/
- Kubernetes — Images and imagePullPolicy: https://kubernetes.io/docs/concepts/containers/images/
- Kubernetes — Service Accounts: https://kubernetes.io/docs/concepts/security/service-accounts/
- Kubernetes — Configure Service Accounts for Pods: https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/
- Kubernetes — Secrets: https://kubernetes.io/docs/concepts/configuration/secret/
- Kubernetes — Good Practices for Kubernetes Secrets: https://kubernetes.io/docs/concepts/security/secrets-good-practices/
- Kubernetes — Encrypting Secret Data at Rest: https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/
- Kubernetes — RBAC: https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Kubernetes — Admission Controllers: https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — Kubelet Credential Provider: https://kubernetes.io/docs/tasks/administer-cluster/kubelet-credential-provider/
- Kubernetes — Audit: https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/
- Docker — docker login: https://docs.docker.com/reference/cli/docker/login/
- Docker — Docker Registry Token Authentication: https://docs.docker.com/reference/api/registry/auth/
- OCI Distribution Specification: https://github.com/opencontainers/distribution-spec
- OCI Image Specification: https://github.com/opencontainers/image-spec
- Sigstore/Cosign documentation: https://docs.sigstore.dev/
- SLSA provenance: https://slsa.dev/

Some integrations (node workload identities, per-Pod credential providers, referrers, auth scopes, mirror semantics) vary by vendor/version. Never treat YAML/pseudocode in this lesson as production-ready manifests without tool verification and negative denial testing.

## 53. Summary: Image Pull Identity Must Be Narrower Than Image Publishing Rights

Kubernetes needs to pull private images to start workloads; that is normal operations. Yet because image pulling sits directly on the software distribution path, misusing credentials holding **push/delete/admin** rights turns a Secret management mistake into a supply-chain compromise.

Eight points to remember:

1. **Separate actors:** builders, scanners, signers, publishers, nodes, and app runtimes never share one default credential.
2. **Constrain pulls:** nodes read only required repositories/environments, with zero push/tag/delete/admin rights.
3. **Understand `imagePullSecrets`:** same-namespace Secret references used by kubelet/runtime, not tokens mounted into the app.
4. **Guard both RBAC and Pod creation:** denying direct `get secrets` fails if users can create Pods mounting Secrets.
5. **Never treat Base64 as encryption:** enforce encryption at rest, TLS, RBAC, and audits, keeping credentials out of Git/argv/logs.
6. **Minimize static credentials:** prefer short-lived scoped tokens or properly trust-scoped node credential providers where available.
7. **Test real lifecycles:** rotations require cold-pull tests, push-denied tests, old-token revocations, full namespace/cluster coverage, and DR.
8. **Separate pull permission from image trust:** registry ACLs decide only who may download; signatures, provenance, SBOMs, vulnerability policies, admission, and runtime monitoring decide which images deserve to run.

**Core Message:** **Image pull** permissions must be treated as infrastructure identity rather than an excuse to distribute release publisher tokens to Pods. A sound design must always answer **who issues the credential, for which node/Pod, for which repository, for which actions only, for how long, how it is revoked, and what evidence proves every access path is properly constrained**.
