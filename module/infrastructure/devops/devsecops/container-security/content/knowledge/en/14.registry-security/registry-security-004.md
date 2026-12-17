# Machine Accounts, Short-Lived Tokens, and Credential Lifecycle

> **Chapter:** Protecting the Registry  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Focus:** Designing machine identities for CI/CD, builders, clusters, and workloads; granting registry access under least privilege; preferring workload identity/OIDC and time-bound tokens; and securely managing credential storage, distribution, rotation, revocation, and auditing.

## Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish human identities, service accounts, robot accounts, deploy tokens, workload identities, and registry access tokens.
2. Design dedicated identities per pipeline, repository, environment, and action (`pull`, `push`, `delete`, `admin`).
3. Explain how OIDC/workload federation exchanges an identity token for a scoped, time-bound registry credential.
4. Use short-lived tokens and credential helpers safely; avoid hardcoding tokens in Dockerfiles, source code, shell history, CI logs, or image layers.
5. Configure Kubernetes `imagePullSecrets`/ServiceAccounts in the proper namespace while distinguishing image pull credentials from application runtime secrets.
6. Establish procedures to create, distribute, inventory, rotate, revoke, and expire credentials; know how to rotate without disrupting workloads.
7. Respond when a token leaks, determine blast radius, and verify the old token is invalidated.
8. Set up audits, alerts, and CI/CD gates for machine identities, token lifetimes, permission drift, and sensitive registry activities.
9. Run safe labs using mock data without real credentials or destructive operations on production registries.

## 1. Why Does a Registry Need Dedicated Machine Identities?

Container registries store and distribute images, manifests, layers, artifacts, SBOMs, and sometimes build caches. A registry credential can permit pulling images, pushing new images, deleting tags, modifying permissions, or accessing multiple repositories. If a pipeline uses a personal account or a shared admin token, exposing a single job's credential can impact the entire supply chain.

In a typical DevSecOps container workflow, multiple machines/processes access the registry:

- CI runners need to pull base images and push candidate images.
- Release jobs need to pull built artifacts, push signed images, or promote digests.
- Kubernetes nodes/kubelets need to pull images to create containers.
- Scanners need to pull images or read manifests/layers.
- Build workers need to access caches or private repositories.
- Cleanup automation may need tag deletion rights under retention policies.

These actions differ in purpose, timing, and scope. Using one credential for all of them destroys actor attribution, widens blast radius, and prevents revoking a single stream cleanly.

### 1.1. Design Principles

1. **One workload, one identity:** Every pipeline/runner/service gets a dedicated machine identity for traceability and isolated revocation.
2. **Least privilege:** Grant only the necessary repository, namespace, action, and environment.
3. **Short-lived credentials:** Prefer OIDC/workload federation and short-TTL tokens; avoid indefinite static secrets.
4. **No cross-trust-domain reuse:** Tokens from untrusted PRs must never write to release/production registries.
5. **Never turn secrets into artifacts:** Credentials must never appear in Git, Dockerfiles, build args, image layers, SBOMs, logs, or caches.
6. **Revocable:** Every credential must have an owner, issuer, scope, expiry, revocation procedure, and verification of invalidation.
7. **Auditable:** Logs must identify identity, repository, action, timestamp, source workload, and outcome.
8. **Automated lifecycle:** Provisioning, rotation, expiration, and cleanup should operate through controlled identity/secret management systems.

### 1.2. Registry Access Model

```mermaid
flowchart LR
  CI["CI runner / build job"]
  IDP["OIDC Identity Provider"]
  STS["Token exchange / registry auth"]
  REG["Container registry"]
  KUBE["Kubernetes node / kubelet"]
  SECRET["Secret manager / workload identity"]
  AUDIT["Registry audit + SIEM"]
  CI -->|"OIDC assertion"| IDP
  IDP -->|"signed identity token"| STS
  STS -->|"scoped short-lived token"| REG
  KUBE -->|"pull identity / image credential"| SECRET
  SECRET -->|"short-lived or rotated credential"| REG
  CI -->|"push/pull request"| REG
  KUBE -->|"pull request"| REG
  REG -->|"actor/action/result"| AUDIT
```

This is a conceptual model. Different registries support OIDC exchange, token services, robot accounts, cloud IAM integrations, or credential helpers in different ways. Always use the provider-supported flow and scopes; never assume every registry accepts OIDC tokens directly.

## 2. Distinguishing Identity and Credential Types

### 2.1. Human Identities vs. Machine Identities

| Type | Subject | Example | Management Approach |
|---|---|---|---|
| Human user | An individual | Developer logging into registry UI | SSO/MFA, user lifecycle; never use for CI |
| Service account | A workload/automation | Scanner service reading images | Dedicated identity, narrow scope, clear owner |
| Robot account | Registry-managed machine account | `robot-ci-api` | Repository permissions, expiry/rotation |
| Deploy token | Purpose-scoped deployment token | Pull-only token for one project | Scope, TTL, project-level revocation |
| Workload identity | Runtime-derived identity | CI OIDC subject, Kubernetes/cloud identity | Federation, trust conditions, short-lived |
| Access token | Bearer/proof credential for registry/API calls | Registry token | TTL, audience, scope, and revocation |
| Refresh token | Credential exchanged for new access tokens | OAuth/OIDC provider token | Strict protection, rotation/reuse detection |

Provider terminology varies. What matters is identifying the **root identity**, the **issued credential**, **effective permissions**, and **lifetime**. A robot account may use a static password or be exchanged for short-lived tokens; an account name alone does not guarantee security.

### 2.2. An Access Token Is Not an Identity

An access token is a bearer proof or credential accepted by the registry's auth mechanism. Anyone possessing a valid bearer token can exercise the permissions bound to that token within its audience/scope/TTL limits.

Therefore:

- Never write access tokens into tickets, chat, source code, or logs.
- Never place tokens in `ARG`, `ENV`, `LABEL`, `Dockerfile COPY`, or build contexts.
- Never assume `docker logout` revokes a token on the server.
- Never treat a single token as a long-term identity shared across jobs/clusters.
- Never assume a token labeled "read-only" is harmless if it can read sensitive repositories.

### 2.3. Separating Registry Actions

| Action | Purpose | Typical Identity Needed |
|---|---|---|
| `pull` | Download images/base images/manifests | Runtime nodes, scanners, build jobs |
| `push` | Upload new manifests/layers | CI builds or release publishers |
| `list/read metadata` | View tags, digests, manifests | Inventory/scanners |
| `delete` | Delete tags/artifacts per retention | Dedicated cleanup automation |
| `admin` | Manage repositories/users/permissions | Human admins via SSO/MFA, audited break-glass |
| `sign/attest` | Sign or attach provenance | Dedicated signing identity, ideally via KMS/service |

Many registries bundle actions into roles like read, write, maintain, or admin; verify the real mapping. Write permission may include overwriting tags or deleting artifacts depending on the vendor. Verify via tests on a lab repository and audit logs rather than guessing from role names.

### 2.4. Do Not Use Personal Access Tokens for Long-Lived CI

Personal access tokens tied to individuals:

- Can stop working when an employee changes roles or leaves the organization.
- Often carry broader permissions than a pipeline needs.
- Make it difficult to attribute which specific job performed an action.
- Tend to sit in CI variables long-term without rotation when owners change.

If a registry lacks workload identity support yet, use a dedicated robot/service account with minimal scope and managed expiry. Document this explicitly as a **temporary compatibility measure** with an owner and a migration plan to federation when feasible.

## 3. Designing Least Privilege per Flow

### 3.1. Separation by Repository and Environment

Suppose an organization has:

- `team/api`: API images.
- `team/worker`: worker images.
- `base/runtime`: vetted base images.
- `release/prod`: repository or namespace for release artifacts.

Reference permission matrix:

| Identity | Base Image | `team/api` | `team/worker` | `release/prod` |
|---|---|---|---|---|
| PR build API | Pull | Pull | No | No |
| Trusted API build | Pull | Push candidate | No | No |
| Trusted worker build | Pull | No | Push candidate | No |
| Release promoter | Pull | Read | Read | Push approved digest |
| Runtime API node | Not needed | Pull approved tags/digests | No | Pull if images reside here |
| Scanner | Read | Read | Read | Read |
| Cleanup bot | No | Scoped delete | Scoped delete | No or separate approval |

This is an example, not a default policy for every registry. Separate candidate and release repositories if your workflow demands strict promotion control; never allow PR forks to push into the same namespace as production artifacts.

### 3.2. Separate Push Rights from Deploy Rights

A build pipeline produces candidate images, yet should not automatically hold rights to modify production deployments simply because it can push. Separate:

1. Build identity: pushes candidates into a dedicated repository/namespace.
2. Verification identity: reads candidates, runs tests, SBOMs, scans, and policies.
3. Signing/promote identity: releases only digests that passed gates.
4. Deployment identity: updates workloads per approvals/GitOps.
5. Runtime pull identity: reads only the images required to run.

This reduces the chance that a compromised build job can both fabricate an image and deploy it straight to production.

### 3.3. Separation by Trust Domain

| Trust Domain | Can Read | Can Write | Must Not Do |
|---|---|---|---|
| Fork/untrusted PR | Public/approved bases and dependencies | Isolated cache if permitted | Push releases, sign, access prod secrets |
| Trusted branch | Bases and team repositories | Team candidate namespace | Registry admin or unnecessary signing keys |
| Release | Reviewed candidates | Approved release repository | Build arbitrary PR code with signing rights |
| Production runtime | Deployed images | No | Push, delete, alter policies |
| Cleanup | Metadata needing cleanup | Delete within specific namespace/window | Delete repositories or release tags without approval |

### 3.4. Scopes Must Be Specific and Auditable

When issuing a credential, document:

- Registry hostname/tenant/project/repository.
- Actions: pull, push, metadata read, delete, or admin.
- Environment: dev, staging, production.
- Audience/resource the token is issued for.
- Subject/workload permitted to request the token.
- TTL, issuance time, and expiry.
- Owner, approver, ticket/change reference.
- How to revoke and how to verify revocation succeeded.

Avoid vague descriptions like "registry access" or "CI token" lacking repository/action details. If a provider only offers coarse roles, consider separating projects/registry instances to contain blast radius.

## 4. Short-Lived Tokens and Workload Identity / OIDC

### 4.1. Model for Exchanging an Identity Token for a Registry Token

OIDC/workload federation typically follows these steps:

1. A CI runner or workload receives a signed identity assertion/token from an Identity Provider.
2. The token conveys issuer (`iss`), subject (`sub`), audience (`aud`), lifetime, and optionally claims for repository, branch, environment, or service account.
3. The registry or a Security Token Service verifies signature, issuer, audience, lifetime, and trust conditions.
4. The system exchanges the identity assertion for a scoped, short-TTL registry access token.
5. The job uses the access token to pull/push within its granted window.
6. The token expires; the job requests a new one via federation if still authorized.

**Identity tokens and registry access tokens serve different purposes.** Do not send an OIDC assertion to a registry as a password unless the vendor explicitly documents that flow. Usually a token exchange step or integrated helper/plugin is required.

### 4.2. Trust Policies Must Constrain the Subject

A federation policy should restrict:

- Exact issuer of the CI/cloud identity provider.
- Audience dedicated to the registry/token exchange.
- Subject matching permitted repository/project and workflow/service account.
- Specific branch/tag/environment, not arbitrary branches/forks.
- Appropriate event/workflow identity; never trust repository name alone.
- Short token lifetime and reasonable clock skew.
- Registry permissions matching that specific job.

Never use broad wildcard subjects like "any repository in the organization" when only one project needs access. On GitHub Actions or similar CI platforms, claims vary by event, reusable workflow, and environment; inspect real token claim schemas in provider docs when configuring trust.

### 4.3. Conceptual Policy Example

```yaml
# PSEUDOCONFIG: not valid syntax for any specific cloud/registry provider.
federation:
  issuer: "https://identity.example.invalid"
  audience: "registry-token-exchange"
  subject:
    repository: "org/api-service"
    branch: "main"
    workflow: "release.yml"
    environment: "production"
registry_permission:
  repository: "team/api"
  actions: ["pull", "push"]
token:
  ttl: "10m"
  refresh: "new_federated_exchange"
```

Issuer, subject, workflow, and TTL values are illustrative. In production, use real claims, exact issuer URLs, provider-mandated audiences, and tested role mappings. If branch protection/environment approvals are required, bind them into the identity/trust flow rather than only documenting them on paper.

### 4.4. Benefits and Limits of Short-Lived Tokens

**Benefits:**

- Shrinks the window in which a stolen token remains usable.
- Reduces storing static secrets in CI settings.
- Enables issuing distinct tokens per job/run.
- Ties registry actions clearly to workload identities.
- Scopes audience, permissions, and expiry tightly.

**Limitations:**

- Tokens can still be stolen and abused while within their active TTL.
- If trust policies are too broad, attackers can run unauthorized workflows to mint new tokens.
- A compromised token exchange service/IdP can mint arbitrary credentials.
- Not every registry supports federation natively.
- Short-lived tokens still require logging, revocation, and least privilege; TTL does not replace scoping.

### 4.5. Choosing TTL by Task

TTLs should be as short as possible while sufficient for legitimate operations, factoring in build/push duration, retries, and provider refresh behavior.

| Task | Design |
|---|---|
| CI pull base image | Read-only token issued per job, expires post-build |
| CI push candidate | Push token scoped only to candidate repo, issued when publish step runs |
| Release promotion | Separate token issued only after policy/approval |
| Kubernetes image pull | Use platform-supported integration/workload identity; otherwise scoped credentials with rotation |
| Scanner pull | Dedicated read-only token scoped only to repos needing scan |
| Cleanup | Dedicated delete token, short TTL, operating under allowlist/retention approval |

Do not pick a flat "10 minutes" TTL for every job without checking refresh support and long layer uploads. If pushes exceed token TTL, use a provider-supported refresh flow or split tasks rather than extending token lifetimes indefinitely.

### 4.6. Never Log Identity Tokens or Access Tokens

In CI:

- Disable shell tracing (`set -x`) around secret handling.
- Never `echo`, `cat`, dump env, or print HTTP `Authorization` headers.
- Never pass tokens via command-line arguments if runners/process monitors can inspect arguments.
- Use masked secrets and ephemeral environments; masking is not the sole safeguard.
- Never upload workspaces containing credential files as build artifacts.
- Clean up local sessions/configs post-job appropriately; revoke server-side when necessary.

## 5. When Federation Is Unavailable: Controlled Static Robot Tokens

### 5.1. Static Tokens Are a Constrained Fallback

Some on-premise registries or older clusters do not support OIDC exchange yet. When static tokens are unavoidable:

1. Create a **dedicated robot/service account** per pipeline or cluster/namespace.
2. Grant only minimal repositories and actions.
3. Enforce mandatory expiration; never issue non-expiring tokens.
4. Store in a secret manager or CI secret store with RBAC/auditing.
5. Never copy tokens into Git, Dockerfiles, images, caches, or logs.
6. Rotate on schedule and upon personnel/infrastructure changes or incidents.
7. Test revocation before relying on it during an incident.
8. Assign an owner and target retirement date to migrate onto federation.

### 5.2. One Identity per Purpose

Example:

| Machine Account | Purpose | Scope |
|---|---|---|
| `robot-api-ci` | Push API candidates | Write `team/api-candidate` |
| `robot-api-pull` | Lab cluster nodes pulling API | Read `team/api-release` |
| `robot-scan` | Scanner reading images | Read approved repositories |
| `robot-cleanup-api` | Delete expired candidate tags | Delete `team/api-candidate` per policy |

Account names only aid recognition. Permissions must be verified in the registry. Never grant admin to a robot "for easy setup".

### 5.3. Using Docker CLI with `--password-stdin`

When a token is injected via an approved secret manager/CI variable:

```bash
# REGISTRY_HOST, REGISTRY_USER, and REGISTRY_TOKEN
# are injected from an approved identity/secret integration.
# Never print variable values and never enable set -x here.
printf '%s' "$REGISTRY_TOKEN" \
  | docker login "$REGISTRY_HOST" \
      --username "$REGISTRY_USER" \
      --password-stdin
```

`--password-stdin` avoids exposing passwords in command arguments and reduces shell history leakage. It does **not** automatically protect environment variables, CI logs, process environments, Docker configs, or runner hosts. Prefer credential helpers or OIDC plugins where available.

After completion, remove client credentials via `docker logout` per environment guidelines. Logout removes client-side credentials in that configuration; it **does not replace server-side token revocation** if a token leaked.

### 5.4. Never Put Tokens in a Dockerfile

```dockerfile
# WRONG: credentials can persist in metadata/layers/history/caches.
ARG REGISTRY_TOKEN
ENV REGISTRY_TOKEN=example-secret
RUN docker login registry.example.invalid -u robot -p "$REGISTRY_TOKEN"
```

Application image Dockerfiles should not log into registries using embedded secrets. Authenticate **at the build client/runner** before pulling base images or pushing outputs, via credential helpers or federation. BuildKit secret mounts exist only when a build step truly requires credentials to fetch dependencies—never as an excuse to bake registry admin tokens into images.

### 5.5. Distinguish Docker Config from a Secret Store

Docker CLI can store credentials via:

- A credential store/OS keychain via `credsStore`.
- Per-registry credential helpers via `credHelpers`.
- `config.json` when no helper is configured; depending on mechanism, `auth` may simply be Base64-encoded rather than **securely encrypted**.

Base64 is encoding, not encryption. Protect config files via filesystem permissions, ephemeral runners, isolated home directories, and never uploading them to artifacts/caches. On shared runners, configure and verify credential helpers so credentials are never shared across jobs/tenants.

### 5.6. Example Helper Configuration Without Secrets

```json
{
  "credsStore": "osxkeychain",
  "credHelpers": {
    "registry.example.invalid": "secretservice"
  }
}
```

This is an **illustrative example**. Available helpers depend on OS and Docker installation; `osxkeychain`/`secretservice` are not suitable for every Windows/Linux runner. Never copy configs blindly across platforms. Verify helper binaries, OS keychains, access permissions, and `docker login/logout` behavior on your target platform.

## 6. Kubernetes: Image Pull Credentials and Secret Boundaries

### 6.1. Who Authenticates to the Registry?

When a Pod is created, the kubelet/container runtime on the node authenticates to pull private images. Depending on cluster and registry, credentials may come from:

- Node or cluster cloud IAM/workload identity integration.
- Kubelet credential provider plugins.
- Kubernetes Secrets of type `dockerconfigjson` referenced via `imagePullSecrets`.
- ServiceAccounts with attached `imagePullSecrets` used by Pods by default in a namespace.

Not every cloud/registry supports the same mechanisms. Prefer platform-managed identity integrations where available; when using Secrets, restrict namespaces, RBAC, and credential lifecycles.

### 6.2. `imagePullSecrets` Are Pull Credentials, Not Application Secrets

Distinguish:

| Secret | Used By? | Purpose | Should It Be Mounted in the App Container? |
|---|---|---|---|
| Registry pull credential | Kubelet/runtime | Authenticate before pulling the image | No need |
| Database/API runtime secret | Process inside container | App connects to services | Mount/env only per app need |
| CI push credential | Build/release runner | Push/promote images | No |
| Signing key | Signing service | Sign artifacts | Never put into app Pods |

Kubelet uses the image pull credential to fetch the image. The container application does not need the registry password. Never mount Docker config files into the app filesystem "just in case".

### 6.3. Secret Type `kubernetes.io/dockerconfigjson`

Typical Secret structure:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: registry-pull
  namespace: app-team
type: kubernetes.io/dockerconfigjson
data:
  .dockerconfigjson: <BASE64_ENCODED_DOCKER_CONFIG>
```

This is a **skeleton**; placeholder values are not deployable. The `data` field is Base64-encoded, not encrypted. Kubernetes expects valid Docker JSON config under the `.dockerconfigjson` key.

Rules:

- Never commit Secrets holding real credentials to Git, even if Base64-encoded.
- Never paste tokens into terminal commands or manifests inside tickets/chats.
- Enable encryption at rest for Kubernetes Secrets per cluster policy; restrict `get/list/watch` permissions via RBAC.
- Consider an approved secret manager/external secret controller or CSI integration to fetch credentials.
- Restrict who can create Pods/Deployments able to reference Secrets in a namespace.
- Avoid reusing one pull secret across all namespaces/clusters unnecessarily.

### 6.4. Referencing `imagePullSecrets` in a Pod

Fragment example:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-example
  namespace: app-team
spec:
  imagePullSecrets:
    - name: registry-pull
  containers:
    - name: api
      image: registry.example.invalid/team/api@sha256:REPLACE_WITH_REAL_DIGEST
```

This fragment illustrates field placement; replace the digest placeholder with a real digest. Secret `registry-pull` must exist **in the same `app-team` namespace** with valid type/format. For Deployments, place `imagePullSecrets` inside the Pod template spec.

### 6.5. Attaching `imagePullSecrets` to a ServiceAccount

If all Pods using a ServiceAccount in a namespace need the same registry credential, attach the reference to the ServiceAccount:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: api-runtime
  namespace: app-team
imagePullSecrets:
  - name: registry-pull
```

Pods then reference that ServiceAccount. Verify cluster admission/defaulting behavior and permissions. The admission controller attaching `imagePullSecrets` from a ServiceAccount usually runs at Pod creation; updating the ServiceAccount does not automatically modify existing Pods. ServiceAccount `imagePullSecrets` avoids repetitive declarations, yet **does not** scope Secrets per container—any Pod allowed to use that ServiceAccount inherits the pull credential.

### 6.6. Namespace Is a Critical Boundary

Kubernetes Secrets are namespaced. A Pod in another namespace cannot directly reference a Secret in `app-team`. When multiple namespaces need to pull:

1. Create separate identities/tokens per namespace or workload group.
2. Distribute via a secret manager/controller per policy.
3. Audit RBAC for who can read Secrets and who can create Pods using ServiceAccounts.
4. Verify tokens pull only the required repositories.
5. Maintain revocation/rotation procedures and verify rollouts/refreshes.

Never copy a cluster-wide admin token into every namespace just to clear `ImagePullBackOff`.

### 6.7. Kubelet Credential Providers

Credential provider plugins let kubelet obtain credentials dynamically per image registry/repository instead of storing static tokens in every namespace. Advantages include integrating cloud identities and refreshing credentials on demand. However:

- Plugin configs and Kubernetes versions must be compatible.
- Node identities must still be restricted by repository/action.
- Plugin credential caches have their own TTLs requiring configuration and control.
- Plugin binaries/configs are sensitive node components needing change management and updates.
- Audits must correlate node identities with repository/image pulls.

Never install plugins of unknown origin or grant node identities registry admin rights.

### 6.8. Base64 Secrets Are Not Encrypted Secrets

Base64 merely changes representation. Anyone authorized to read the Secret can decode the credential. Protect via:

- Encryption at rest for etcd/Secrets per your Kubernetes distribution guidance.
- Least-privilege RBAC; avoid cluster-wide list/watch on Secrets.
- Audit logging for Secret accesses and modifications.
- Never dumping Secrets via `kubectl get secret -o yaml` into logs/CI artifacts.
- Restricting exec/debug access into Pods able to read credential files if mounted.
- Scheduled and incident-driven rotation/revocation.

### 6.9. Updating a Secret May Not Refresh Cached Credentials

Credential provider plugins or integrations may cache image pull credentials; container runtimes also cache image contents separately. Never assume updating a Secret clears cached credentials or forces runtimes to re-pull images. When rotating:

- Update the Secret/identity source per procedure.
- Verify cache/refresh semantics for your Kubernetes version and plugin.
- Test pulling a fresh image in a lab namespace to verify the new credential.
- Verify the old credential is revoked at the registry, not merely swapped in the Secret.
- Never delete production Pods en masse without understanding impact; schedule rollouts/restarts per policy.

An image already pulled to a node can keep running even after its pull token expires; token expiration does not stop running containers. However, nodes need valid credentials when pulling new images, rescheduling, or restarting depending on cache state.

## 7. Credential Lifecycle: From Request to Revocation

### 7.1. States to Manage

```mermaid
stateDiagram-v2
  [*] --> Requested
  Requested --> Approved
  Approved --> Provisioned
  Provisioned --> Active
  Active --> Rotating
  Rotating --> Active
  Active --> Expiring
  Expiring --> Revoked
  Active --> Revoked
  Rotating --> Revoked
  Revoked --> Archived
  Archived --> [*]
```

States may vary across secret managers, IdPs, and registries. What matters is clear events and ownership; deleting a credential from a CI variable without revoking it at the registry can leave it valid.

### 7.2. Requests and Approvals

A credential request should document:

| Field | Question |
|---|---|
| Requester/workload | Which job, cluster, namespace, or service needs access? |
| Business/technical owner | Who is accountable if the credential is abused? |
| Registry target | Specific host, tenant, project, repository? |
| Actions | Pull, push, metadata read, delete? |
| Environment | Dev, staging, production? |
| Identity source | OIDC issuer/subject, node identity, or robot account? |
| TTL/expiry | How long should the credential live? |
| Secret destination | Secret manager, CI store, or Kubernetes controller? |
| Rotation/revocation | Who performs it, using what tools, and how is it verified? |
| Approval | Who is authorized to approve sensitive scopes? |

Never mint a token first and look for an owner later. Without an identified workload/owner, a request is not ready for provisioning.

### 7.3. Safe Provisioning

1. Create the identity at the IdP/registry via audited API/IaC.
2. Apply minimal repository/action scope.
3. Configure TTL/expiry and audience/subject if federated.
4. Store credentials in a secret manager/CI store over a secure channel.
5. Allow only authenticated target workloads to read/exchange credentials.
6. Verify effective permissions with read-only tests first; test push/delete only in lab repositories.
7. Record metadata (never secret values): identity ID, owner, scope, issue time, expiry, secret reference, rotation method.

### 7.4. Credential Inventory

Registries and secret managers should maintain an inventory answering:

- How many robot accounts/service identities exist?
- Which credentials lack owners or are past expiration?
- Which tokens hold unnecessary admin/delete/push permissions?
- Which tokens have gone unused past policy thresholds?
- Which credentials belong to decommissioned clusters/jobs?
- Which tokens are expiring soon or use deprecated issuers?
- Are duplicate tokens stored across multiple CI projects/namespaces?

Never put secret values in the inventory. Store IDs/references, safe hashes/fingerprints if permitted by policy, scope metadata, and lifecycle events.

### 7.5. Expiry and Decommissioning

When a workload is deleted or migrated:

1. Identify all places referencing the credential.
2. Migrate any remaining consumers to a new identity if needed.
3. Revoke the old credential at the issuer/registry.
4. Remove references in CI stores/Kubernetes/secret managers per retention.
5. Verify no further pull/push events occur under the old identity.
6. Record timestamp and verifier.

Never merely delete a secret file from a repo or CI variable. Issued tokens remain valid until expiry/revocation.

## 8. Rotation: Changing Credentials Without Disruption

### 8.1. Rotation and Revocation Are Distinct Operations

- **Rotation:** Issue a new credential, migrate consumers to it, verify operation, then revoke the old credential.
- **Revocation:** Invalidate an active credential, typically upon suspected leak or invalid owner.
- **Expiry:** Credential automatically becomes invalid at its lifetime limit.
- **Deletion:** Removing a stored record/reference in one system; does not necessarily invalidate the server-side credential.

Planned rotation can happen smoothly; during compromise, prioritize rapid revocation/containment and follow controlled emergency credential provisioning.

### 8.2. Two-Credential Overlap Model

When the registry allows two concurrent credentials:

1. Create the new credential with proper scope/TTL.
2. Update the secret manager/CI/Kubernetes reference.
3. Run pull/push tests on a lab repository or canary.
4. Watch audit logs to confirm workloads use the new identity.
5. Revoke the old credential.
6. Verify the old credential is rejected while the new one continues working.

If a provider permits only one token or password at a time, use staged rotation via a second robot account or an appropriate maintenance window. Never assume all registries support overlap.

### 8.3. Example Rotation Timeline

| Time | Action | Evidence |
|---|---|---|
| T-7 days | Create credential B and record metadata | Identity B, scope, expiry, owner |
| T-1 day | Update secret reference in CI/lab cluster | Pull/push tests succeed |
| T0 | Switch production workloads/runners to B | Audit events show B |
| T+1 hour | Verify old consumers migrated | No legitimate usage of A |
| T+1 day | Revoke credential A | Registry rejects A |
| T+2 days | Close rotation record | Evidence, timestamps, approver |

Milestones are illustrative. Real timing depends on TTL, consumer count, rollouts, caches, and availability requirements.

### 8.4. Rotation for CI

- With OIDC federation, static registry secrets rarely need rotation; manage trust policies, issuer keys, audiences, and permission mappings instead.
- If CI secret stores hold static robot tokens, update secret references after issuing the new credential.
- Supply tokens only to jobs needing registry access; never export them workflow-wide.
- Restrict token rights by repository/environment and job context.
- Disable log tracing and never upload auth files.
- Revoke old tokens at the registry/IdP once new consumers are verified active.

### 8.5. Rotation for Kubernetes

Reference sequence:

1. Issue new credentials for the namespace/ServiceAccount/credential provider.
2. Update the Secret or external secret reference via an approved controller.
3. Verify new Pods can pull images from a lab repository or canary artifact.
4. Check node/credential provider caches and refresh semantics.
5. Revoke the old credential at the registry.
6. Monitor `ImagePullBackOff` and audit events post-rotation.

Never mount pull credentials into app containers, and do not restart all workloads unnecessarily. Pull credentials are used when kubelet/container runtime fetches images; rotating them does not require apps to re-read passwords.

### 8.6. When Rotation Fails

- Retain the old credential briefly only if no compromise is suspected and policy permits.
- Never extend expiry indefinitely due to automation errors.
- Inspect secret references, registry hostnames, permissions, token audiences, clock skew, helpers, and caches.
- Hold off revoking the old credential until the new one is verified working, unless an active incident demands immediate revocation.
- If exposure is suspected, revoke immediately per incident plan and follow a controlled emergency path.
- Document which consumers haven't migrated and a firm remediation deadline.

## 9. Revocation and Handling Exposed Credentials

### 9.1. Signs of Compromise

- Token appears in a public repository, ticket, chat, logs, or build artifact.
- Registry shows pushes/deletes from unusual IPs, runners, or times.
- Robot account accesses repositories outside its expected scope.
- Token is used after its job/workload ended or from an unfamiliar identity.
- Secret manager audits show unauthorized reads.
- CI workflows are altered to run from forks/untrusted branches with release permissions.
- Docker configs or Kubernetes Secrets are read by unauthorized principals.

### 9.2. Response Runbook

1. **Identify token/identity:** ID, issuer, scope, audience, TTL, owner, consumers, and suspected leak time. Never paste token values into incident tickets.
2. **Contain:** Disable/revoke affected tokens or trust relationships per severity; stop compromised jobs/runners.
3. **Protect the registry:** Block unauthorized pushes/deletes, lock tags/repositories per procedure, protect known-good digests.
4. **Audit:** Enumerate pulls/pushes/deletes, repos, tags, digests, actors, IPs, timestamps, and request outcomes.
5. **Assess artifacts:** Compare manifests/digests/signatures/provenance; identify overwritten or injected images/tags.
6. **Inspect consumers:** Identify every cluster, CI job, scanner, mirror, and user relying on the token.
7. **Re-issue identity:** Create fresh credentials or restore federation trust after removing root causes.
8. **Verify:** Old token rejected, new token properly scoped, deployed images free of unplanned changes.
9. **Preserve evidence:** Retain audit logs and incident timelines per retention; never put secret values in reports.
10. **Fix root causes:** Secret scanning, permission cleanup, CI isolation, OIDC claim constraints, and rotation automation.

### 9.3. A Leaked Token Is Not Just a Registry Problem

If the token had push permissions:

- Identify which images/layers or tags the attacker could have pushed or altered.
- Verify image digests, manifests, signatures, attestations, and deployment history.
- Never trust tag names; verify signed digests and valid provenance.
- If tampering is suspected, block promotion/deployment, quarantine digests, and rebuild from trusted sources.

If the token was pull-only:

- Evaluate whether repositories contain proprietary code, customer data, or internal artifacts.
- Check whether the token could read SBOMs/build caches/metadata beyond images.
- Determine what data was downloaded and any notification obligations per policy.

### 9.4. Revocation May Not Erase Already-Copied Credentials

Revocation stops an old token from being accepted in systems enforcing revocation. However:

- It does not delete token copies from logs, shell history, backups, or attacker storage.
- It does not delete already-downloaded images/layers.
- It does not automatically clear cached credentials across every client.
- It does not guarantee instant propagation across all registry replicas/authorization caches if a provider has propagation delay.

Therefore, combine revocation, auditing, artifact/data remediation, and monitoring for subsequent attempts to use the old token.

## 10. Auditing, Monitoring, and Detecting Anomalous Credential Usage

### 10.1. Registry Events to Collect

| Event Group | Required Fields | Investigative Question |
|---|---|---|
| Authentication | Identity ID, auth method, issuer, result, timestamp | Who logged in? Unusual failure bursts? |
| Token exchange | Subject, audience, issuer, scope, TTL, result | Which workload requested a token, and did it match trust policy? |
| Pull | Repository, digest/tag, actor, source IP/node, timestamp | Is this identity reading expected repositories? |
| Push | Repository, tag/digest, actor, CI run/commit if available | Who published the image, and does it have provenance? |
| Delete/retention | Artifact/tag, actor, policy/job, approval | Accidental or unauthorized deletion? |
| Permission change | Principal, role, repository, before/after | Were permissions widened outside approved changes? |
| Identity lifecycle | Create/rotate/revoke/expire, owner, approver | Was the old token genuinely revoked? |
| Registry admin | User/robot/service account, action, result | Unusual config or user changes? |

Never write raw bearer tokens, refresh tokens, passwords, `Authorization` headers, or Docker configs into audit logs. Log identity IDs, safe token IDs/fingerprints if supported by the provider, and scope/expiry metadata.

### 10.2. Anomaly Signals Worth Alerting On

- A push-only robot account starts issuing delete/admin calls.
- Pulls from unfamiliar countries/IPs/runners/nodes outside deployment schedules.
- A token accesses more repositories than its declared scope.
- Pushes originate from fork PRs, unprotected branches, or unapproved jobs.
- Release tag pushes lack provenance/signatures or mismatch release digest records.
- A token continues seeing use after job/identity revocation or decommissioning.
- Sudden spikes in token exchanges or unfamiliar subjects/audiences.
- Credentials nearing expiration without a rotation request/owner.
- A human PAT used regularly from a CI runner.
- Secrets read from namespaces/clusters outside registered consumers.

Alerts require context. For example, a new node may pull many images during autoscaling; correlate with deployment events and node identity before declaring compromise.

### 10.3. Governance Metrics

| Metric | Meaning | Usage |
|---|---|---|
| Active machine identities | Count of active machine identities | Track inventory and ownership |
| Static credential ratio | Share of workloads still using static tokens | Build roadmap toward federation |
| Expired credential usage | Attempts to use expired/revoked tokens | Detect unmigrated consumers |
| Over-scoped identities | Identities holding broader rights than needed | Prioritize least-privilege reviews |
| Rotation success rate | Share of rotations adopted cleanly by consumers | Track automation quality |
| Orphaned identities | Identities lacking valid owner/consumer/last-used | Controlled decommissioning |
| OIDC exchange failures | Failed exchange rate by issuer/subject/audience | Catch trust policy drift |
| Registry push provenance coverage | Share of pushes with commit/build identity/evidence | Monitor supply-chain integrity |
| Unusual pull/push/delete | Activity outside baseline | Detect token abuse |

Do not measure quality solely by number of tokens rotated. Mis-scoped rotations cause outages; measure consumer validation, revocation verification, and elimination of stale credentials.

### 10.4. Audit Trails Must Link to Builds and Deployments

A push event should connect:

- Identity/workflow run ID.
- Source repository, commit, branch, environment.
- Build provenance and builder identity.
- Image digest/platform and SBOM reference.
- Scan/policy decisions and approver.
- Registry push/promotion event.
- Deployment change and runtime `imageID`.

If a registry logs only "robot-ci pushed tag stable", supplement it with build provenance in your pipeline/release system. Never rely on tag names to prove who published an artifact.

### 10.5. Alerts Must Never Contain Secrets

SIEM/ticket notifications should contain only:

- Identity name/ID, repo, action, timestamp, source IP/workload.
- Token ID or safe fingerprint if supported by the provider.
- Scope, TTL, auth method, error code.
- Link to access-controlled audit events.

Never send token values, secret payloads, auth-bearing JSON configs, or HTTP headers to Slack/email/tickets. Redaction must happen before logs leave the process.

## 11. CI/CD Integration: Request Tokens Just in Time, for the Right Job

### 11.1. Reference Pipeline

```mermaid
flowchart TD
  PR["PR / source review"]
  BUILD["Build candidate"]
  OIDC["Request workload identity"]
  EX["Exchange for scoped registry token"]
  PUSH["Push candidate repo"]
  VERIFY["SBOM + scan + tests + policy"]
  PROMOTE["Release identity / approval"]
  PROD["Promote digest to release repo"]
  DEPLOY["GitOps / deployment identity"]
  PULL["Runtime node pull identity"]
  PR --> BUILD --> OIDC --> EX --> PUSH --> VERIFY
  VERIFY -->|"pass"| PROMOTE --> PROD --> DEPLOY --> PULL
  VERIFY -->|"fail"| PR
```

The diagram highlights **separated identities**. Fork PRs receive no release/promotion tokens; building candidates does not imply permission to deploy to production.

### 11.2. Scoping OIDC Permissions per Job

Conceptual pipeline policy example:

```yaml
# PSEUDOCONFIG: map to real CI provider syntax.
jobs:
  build_candidate:
    permissions:
      source_read: true
      oidc_token: true
    identity:
      subject: "org/api-service:branch:main:workflow:build"
      audience: "registry-token-exchange"
    registry:
      repository: "team/api-candidate"
      actions: ["pull", "push"]
      ttl: "job-scoped"
  verify_candidate:
    permissions:
      registry_read: ["team/api-candidate"]
  release:
    requires:
      - verify_candidate
      - approved_environment
    identity:
      subject: "org/api-service:environment:production:workflow:release"
    registry:
      repository: "team/api-release"
      actions: ["pull", "push"]
      ttl: "job-scoped"
```

This is not GitHub Actions/GitLab/Azure/GCP/AWS syntax. CI platforms use different permission names and claims. Consult provider docs, inspect token claims safely in a lab (without printing full tokens), and verify exact subject/audience/branch/environment matching.

### 11.3. Request Tokens Only at the Registry Step

Job design:

1. Check out source with only needed permissions.
2. Build/test without holding registry push tokens.
3. When pushing, request the workload identity or scoped token.
4. Use the token via a provider-supported helper/login mechanism.
5. Push only to the candidate repository.
6. Clear client sessions per policy; let tokens expire or revoke per flow.
7. Separate release jobs receive promotion permissions only after approval.

If a build job runs scripts from untrusted dependencies, avoid minting tokens before those scripts execute. Code inside the job can read tokens in memory/env even if never written to disk.

### 11.4. GitHub Actions: Minimal Workflow Permission Example

In GitHub Actions, a workflow using OIDC typically needs `id-token` permission to request an OIDC token. Minimal example:

```yaml
permissions:
  contents: read
  id-token: write
```

This sets permissions only; it does not log into a registry. Use an official action/CLI or registry-supported integration to exchange the token. Restrict trust policies on the registry/cloud side by repository, ref, environment, workflow, and audience; never grant broad roles to every workflow merely because `id-token: write` is present.

### 11.5. Avoid Passing Tokens Through Outputs

- Never put tokens into CI job outputs, artifacts, cache keys, matrix values, or reusable workflow outputs.
- Never save tokens into dotenv artifacts or generated configs with long retention.
- Never echo tokens in debug steps or failure handlers.
- If a helper requires a credential file, use a narrowly permissioned ephemeral path and delete it post-job.
- Never share a Docker CLI home directory across jobs of different trust levels.

### 11.6. Runners and Docker Daemons

Client-side credentials do not reside solely inside the CLI process:

- Docker configs can persist in the runner's home directory.
- Docker daemon/`buildkitd` may retain cache/layer metadata and remote registry auth sessions.
- Shared runners can leave behind workspaces, process environments, or temporary files.
- Persistent self-hosted runners may be reused after untrusted jobs.

Prefer ephemeral runners or workers rebuilt after each job; isolate daemons/`buildkitd` by trust domain; clean up credentials/workspaces and check audits. Never run untrusted PRs on runners holding release privileges.

### 11.7. Registry Mirrors and Pull-Through Caches

When using mirrors:

- Nodes may authenticate only to the mirror, while the mirror holds separate upstream credentials.
- Separate mirror pull credentials from upstream push rights.
- Restrict which repositories the mirror can access and how long artifacts stay cached.
- Audit both client pulls and mirror-to-upstream pulls where supported.
- Check for cache poisoning, stale tags, and digest integrity.
- Never place upstream admin tokens onto every node just so mirroring works.

## 12. Lab: Building an Inventory and Simulating Rotation with Mock Data

### 12.1. Goal and Constraints

This lab uses **mock credential metadata** containing no real tokens/passwords and makes no real registry connections. Learners verify owners, scopes, expirations, static-token usage, and rotation readiness. Run using Python 3 standard library in a personal lab folder or complete in a spreadsheet.

Never create service accounts on production registries, modify real Kubernetes Secrets, revoke active tokens, or paste real credentials into examples.

### 12.2. Inventory Fixture

```csv
identity,kind,owner,registry,repository,actions,auth_method,expires,consumer,environment
robot-api-ci,robot,team-api,registry.example.invalid,team/api-candidate,pull|push,static-token,2027-01-15,ci-api,staging
robot-api-pull,robot,platform-team,registry.example.invalid,team/api-release,pull,static-token,2026-12-20,k8s-app-team,production
ci-release,workload,release-team,registry.example.invalid,team/api-release,pull|push,oidc,job-scoped,release-workflow,production
robot-old,robot,,registry.example.invalid,*,pull|push|delete,static-token,2026-10-01,unknown,production
scanner-read,service,security-team,registry.example.invalid,approved/*,pull,oidc,job-scoped,scanner,shared
```

Dates/identities/repositories are fixture values. `*` represents a wildcard permission in the example, not a recommendation. The `robot-old` row intentionally lacks an owner, uses a wildcard repository, and is expired for learners to catch.

### 12.3. Inventory Check Exercise

Produce a report:

| Identity | Issues | Recommended Actions |
|---|---|---|
| `robot-api-ci` | Static token; check expiry/rotation | Evaluate federation, candidate scope, owner, and last-used |
| `robot-api-pull` | Expiring soon relative to lab date | Confirm consumers, provision new credential, controlled rollout |
| `ci-release` | OIDC, release scope | Verify trust subject/audience/approval and audit |
| `robot-old` | Missing owner, wildcard, delete, expired, unknown consumer | Isolate/investigate then revoke; don't just delete the spreadsheet row |
| `scanner-read` | OIDC, read-only | Confirm `approved/*` is a real allowlist and doesn't grant excess scope |

### 12.4. Metadata Audit Script (Reads No Secrets)

Learners can save this snippet as `registry_inventory_lab.py` in a private practice directory. The script reads only the hardcoded metadata below without connecting to registries, secret managers, or Kubernetes:

```python
from datetime import date

TODAY = date(2026, 12, 14)  # Fixture date for reproducible lab results.

INVENTORY = [
    {
        "identity": "robot-api-ci",
        "owner": "team-api",
        "repository": "team/api-candidate",
        "actions": {"pull", "push"},
        "method": "static-token",
        "expires": "2027-01-15",
        "consumer": "ci-api",
    },
    {
        "identity": "robot-api-pull",
        "owner": "platform-team",
        "repository": "team/api-release",
        "actions": {"pull"},
        "method": "static-token",
        "expires": "2026-12-20",
        "consumer": "k8s-app-team",
    },
    {
        "identity": "ci-release",
        "owner": "release-team",
        "repository": "team/api-release",
        "actions": {"pull", "push"},
        "method": "oidc",
        "expires": None,
        "consumer": "release-workflow",
    },
    {
        "identity": "robot-old",
        "owner": "",
        "repository": "*",
        "actions": {"pull", "push", "delete"},
        "method": "static-token",
        "expires": "2026-10-01",
        "consumer": "unknown",
    },
    {
        "identity": "scanner-read",
        "owner": "security-team",
        "repository": "approved/*",
        "actions": {"pull"},
        "method": "oidc",
        "expires": None,
        "consumer": "scanner",
    },
]

def audit(item):
    issues = []
    if not item["owner"]:
        issues.append("MISSING_OWNER")
    if item["repository"] == "*":
        issues.append("WILDCARD_REPOSITORY")
    if "delete" in item["actions"]:
        issues.append("DELETE_PERMISSION_REVIEW")
    if item["consumer"] == "unknown":
        issues.append("UNKNOWN_CONSUMER")
    if item["method"] == "static-token":
        issues.append("STATIC_CREDENTIAL")
    if item["expires"]:
        expiry = date.fromisoformat(item["expires"])
        days = (expiry - TODAY).days
        if days < 0:
            issues.append("EXPIRED")
        elif days <= 14:
            issues.append("EXPIRING_SOON")
    return issues

for item in INVENTORY:
    findings = audit(item)
    print(item["identity"], "=>", ",".join(findings) or "REVIEWED")

assert "MISSING_OWNER" in audit(INVENTORY[3])
assert "WILDCARD_REPOSITORY" in audit(INVENTORY[3])
assert "EXPIRED" in audit(INVENTORY[3])
assert "EXPIRING_SOON" in audit(INVENTORY[1])
assert "STATIC_CREDENTIAL" in audit(INVENTORY[0])
print("LAB PASS")
```

### 12.5. Expected Results

- `robot-old` should trigger `MISSING_OWNER`, `WILDCARD_REPOSITORY`, `DELETE_PERMISSION_REVIEW`, `UNKNOWN_CONSUMER`, `STATIC_CREDENTIAL`, and `EXPIRED`.
- `robot-api-pull` is flagged `EXPIRING_SOON` relative to the 2026-12-14 fixture date.
- `robot-api-ci` is flagged `STATIC_CREDENTIAL` to schedule onto the federation roadmap.
- `ci-release` and `scanner-read` have no static tokens; still require reviewing trust policies, audiences, scopes, and consumers.
- The script finishes with `LAB PASS` if the fixture is unchanged.

This is a **metadata review**, not proof that real credentials exist or have been revoked. An inventory row never replaces server-side status checks.

### 12.6. Simulating Rotation for `robot-api-pull`

Write a secret-free plan:

1. Identify all Deployments/Pods/namespaces using `robot-api-pull`.
2. Create identity B with pull-only scope on `team/api-release`.
3. Provision credential B via secret manager/ExternalSecret or approved provider mechanism.
4. Update image pull configuration in a lab namespace.
5. Create a canary Pod using a valid digest and confirm pull succeeds.
6. Verify registry audits record identity B.
7. Revoke identity A after confirming consumers migrated.
8. Test authenticating as A in a test environment to verify rejection; use no real tokens in this lab.
9. Verify no remaining consumers use A and close the rotation record.

### 12.7. Discussion Questions

1. Why shouldn't `robot-old` simply be deleted from the spreadsheet?
2. Can one pull-only token be shared across all namespaces? What decides this?
3. Why doesn't replacing a Kubernetes Secret necessarily revoke the old token?
4. OIDC workload identity reduces static secrets, yet which trust policy flaws can still be exploited?
5. Does an expired token stop running containers automatically? When does kubelet need the token?
6. Which audit fields should be kept to prove credential B was used?

## 13. Troubleshooting: Registry Authentication and Token Lifecycle

### 13.1. Common Error Matrix

| Symptom | Possible Causes | How to Check |
|---|---|---|
| `docker login` returns unauthorized | Wrong username/token, expired, or wrong registry host | Verify hostname, issuer, expiry, token audience, and auth method |
| Login succeeds, push denied | Token is pull-only or repository scope mismatches | Check role/action and exact path |
| Token exchange returns invalid audience | OIDC token `aud` mismatches trust policy | Check required audience and IdP/registry config |
| Federation from `main` passes, PR fails | Different subject/ref/environment conditions | Inspect claims safely; check event/ref and branch protection |
| Pipeline uses a personal PAT | Missing machine identity or runner integration | Create service/robot identity or federation; plan migration |
| `docker login` leaks auth in logs | Shell tracing/debug or command-line password | Disable tracing, use `--password-stdin`/helper, rotate leaked token |
| Subsequent CI job uses previous job's token | Shared runner/home/daemon or missing cleanup | Isolate runners, Docker configs, and BuildKit sessions/caches |
| Kubelet `ImagePullBackOff` | Wrong Secret namespace/type/registry host or expired token | Check Pod events, `imagePullSecrets` reference, and auth audit |
| Secret updated, Pods still fail pulls | Controller hasn't synced, provider cache, or old token revoked too early | Check secret sync, credential provider TTL, and test canary |
| New Pods pull, old Pods keep running | Image already cached on node; token only needed on pull | Compare runtime `imageID`; don't assume running Pods used the new credential |
| ServiceAccount has `imagePullSecrets`, Pod ignores it | Pod uses different ServiceAccount or existed before SA update | Check `spec.serviceAccountName` and Pod template; roll out new Pods |
| Scanner cannot pull private image | Read credential lacks repo scope or scanner lacks auth | Check registry read permissions and integration |
| Credential helper not found | Helper binary missing or wrong helper name in config | Check OS, `PATH`, binary, and Docker config |
| After `docker logout`, token still works | Logout only clears client config | Revoke token server-side and re-test in lab |
| Token revoked, pulls still succeed | Pull cache, replica propagation lag, or another credential used | Check local digests, identity audit, token ID, and cache semantics |
| Robot account has more access than expected | Registry role mapping broader than role name | Test permissions in a lab repo and review effective grants |
| Push event lacks an owner | Shared token or audit omits workload context | Separate identities, attach run ID/provenance, update audit integration |
| Token expires mid-upload on large images | TTL shorter than push duration or refresh unsupported | Use official refresh flow, split steps, size token TTL appropriately |
| Token rotation causes an outage | Old credential revoked before all consumers migrated | Restore valid credential per incident/change plan; run staged rotation |
| Old token appears post-decommission | Missed consumer/runner/secret reference | Inventory references, audit last-used, revoke at issuer/registry |

### 13.2. Layered Diagnostic Workflow

```mermaid
flowchart TD
  A["Registry auth/pull/push failure"]
  B{"Authentication succeeded?"}
  C["Check identity, token, issuer, audience, expiry"]
  D{"Authorization has sufficient scope?"}
  E["Check repository/action/role mapping"]
  F{"Consumer received new credential?"}
  G["Check secret reference, helper, cache, namespace"]
  H["Check registry/network/TLS/clock/audit"]
  A --> B
  B -->|"No"| C
  B -->|"Yes"| D
  D -->|"No"| E
  D -->|"Yes"| F
  F -->|"No"| G
  F -->|"Yes"| H
```

Distinguish **authentication** (who the principal is) from **authorization** (what the principal is allowed to do). A valid token can still be rejected for the wrong repository or action.

### 13.3. Evidence to Collect

| Evidence | Contents |
|---|---|
| Identity | ID/name, owner, issuer, subject, auth method |
| Token metadata | Token ID/safe fingerprint, audience, scope, issue/expiry; never store token values |
| Registry | Host, repository, action, tag/digest, status code |
| Consumer | CI run/runner, node, namespace, ServiceAccount, workload |
| Time | UTC timestamp, clock skew, job start/end, rotation time |
| Policy | Effective role, trust condition, permission change history |
| Client | Docker version/helper, kubelet/plugin version, credential cache TTL |
| Audit | Auth, exchange, pull/push/delete, revoke events |

Never collect raw `Authorization` headers or Secret YAML just to "debug". When sensitive evidence is unavoidable, use controlled incident channels and redaction.

## 14. Real-World Scenarios and Remediation

### Scenario A — CI Uses a Developer's Personal Token

A pipeline pushes images using a developer's PAT. The developer leaves the company, the token is revoked, and release builds break.

**Root cause:** A human identity was used as a machine identity; ownership and lifecycle were tied to an employee.

**Fix:** Create a dedicated service/robot identity or OIDC federation; scope push to the candidate repo, set team ownership, and define clear expiry/rotation. Never swap in someone else's PAT.

### Scenario B — Push Token Granted Admin Rights

A pipeline only needs to push to `team/api-candidate`, but its robot account holds registry-wide admin.

**Risk:** A leaked token can delete repositories, alter permissions, or read/push out-of-scope images.

**Fix:** Check effective permissions, narrow down to repository-scoped push/pull, separate release promotion and delete/admin. Re-test allowed and denied actions.

### Scenario C — Fork PR Token Used to Push Releases

A workflow shares the same secret across PRs and `main`. An untrusted PR can run scripts before the publish step.

**Root cause:** Trust domains and job permissions were not separated; untrusted code can read the secret.

**Fix:** Never provide release credentials to fork PRs; bind OIDC subject/ref/environment conditions; separate candidate/release jobs and require approvals for promotion.

### Scenario D — Valid OIDC Token Rejected by Registry

CI obtains an OIDC assertion, and token exchange reports audience mismatch.

**Root cause:** CI minted the token for one audience while registry trust policy expects another, or the workflow uses the wrong issuer/subject.

**Fix:** Inspect redacted claims, issuer/audience/subject, and policy mappings; update trust conditions through change review. Never open wildcard audiences/subjects as a "quick fix".

### Scenario E — One Robot Account Shared Across All Namespaces

Multiple namespaces share a pull secret able to read all repositories.

**Risk:** One compromised namespace can read other internal images, and tracing which workload pulled becomes difficult.

**Fix:** Separate identities/secrets per namespace or workload group, restrict repositories, and audit consumers. If using node-level identities, scope cleanly by node/cluster and needed repositories.

### Scenario F — Secret Changed, New Pods Fail to Pull

An external secret controller updated the Secret; new Pods still receive unauthorized errors.

**Possible causes:** Secret synced to wrong namespace, mismatched Docker config host, new token lacks pull scope, provider cache, wrong Secret type/key, or token revoked prematurely before rollout.

**Fix:** Check events, controller sync status, and metadata (without printing values); test pulling a lab image with the new credential, verify audit events and cache behavior, and only then roll out.

### Scenario G — `docker logout` Run, Leaked Token Still Works

A developer logs out locally, yet the token had previously been copied into shell logs.

**Root cause:** Logout clears local config; it does not revoke tokens on the registry.

**Fix:** Revoke the token at the registry/issuer, audit usage, rotate consumers, sanitize logs/backups, and watch for subsequent attempts to use the old token.

### Scenario H — Token Expires Mid-Push on Large Images

CI pushes multiple layers and receives unauthorized at the final step because the access token lifetime is shorter than the upload duration.

**Root cause:** TTL doesn't fit task/retry duration, or the client does not refresh tokens.

**Fix:** Use a token exchange/credential helper supporting refresh per provider docs, mint tokens just in time, or split push steps where supported. Never issue non-expiring tokens.

### Scenario I — Kubelet Pull Succeeds Despite Newly Expired Token

A Pod restarts on a node that already holds the local image; the team thinks rotation isn't working.

**Root cause:** The runtime has an image cache; tokens are only required for authenticated pulls. Running containers do not periodically call the registry to check tokens.

**Fix:** Test pulling a new digest in a lab namespace or uncached node; verify credential provider/audits and revoke the old token server-side. Never wipe production caches just to prove it.

### Scenario J — Robot Account Used After Decommissioning

A cluster was deleted, yet registry audits still show pulls from the old robot.

**Root cause:** The token remains stored in another node `imagePullSecret`, runner, mirror, or automation backup.

**Fix:** Locate all consumers via inventory/audits, revoke the identity, inspect source IPs and actors, and clean up references carefully. Do not delete only the single known Secret.

### Scenario K — Valid Image Push Lacking Provenance

A robot account can push release tags, yet audits show only the robot name; nobody knows which commit/workflow produced the image.

**Root cause:** The registry identity wasn't linked to CI runs/provenance; one token is shared across many jobs.

**Fix:** Bind identities per workflow/release, attach build provenance and signatures to digests, and audit run IDs/source commits. Admission should accept only policy-compliant artifacts.

### Scenario L — Rotation Disrupts Production Pulls

A team revokes the old robot token right after updating one Secret, before the controller finishes syncing another namespace.

**Root cause:** Incomplete consumer inventory and missing staged rotation/validation.

**Fix:** If not an active compromise, restore auth via emergency change, inventory all namespaces, provision scoped new credentials, canary roll out, check audits, then revoke. If compromised, prioritize containment and accept downtime per incident policy.

## 15. Exercises and Self-Assessment

### Exercise 1 — Diagram Identities for a Pipeline

A team has PR builds, trusted `main` builds, a release promoter, a scanner, and Kubernetes production. Diagram identity/token flows and specify:

- Which identities need `pull`, `push`, `delete`, or `sign`?
- Which identities must not reach production?
- When are tokens issued and what are their TTLs?
- Which audit events connect source commits to digests?
- How is one identity revoked without breaking unrelated identities?

### Exercise 2 — Design a Least-Privilege Matrix

Given repositories `base/runtime`, `team/api-candidate`, `team/api-release`, `team/worker-candidate`, complete a matrix for PR, trusted CI, release, scanner, production node, and cleanup bot. State clearly that real role mappings must be verified in the registry.

### Exercise 3 — Analyze OIDC Claims

A token has the right issuer, yet `subject` specifies only the repository name; every branch/fork can mint tokens. Propose trust conditions constraining `main` branch, release workflow, protected environment, audience, and permissions.

**Hint:** Never include full tokens in reports; document redacted claims only and keep secrets out.

### Exercise 4 — Two-Credential Rotation

A Kubernetes namespace uses robot token A. Write a plan to create token B, update the Secret, test pulls, verify audits, revoke A, and prove A is rejected. Describe what to do if the registry does not support overlap.

### Exercise 5 — Leaked Token Incident

A CI log accidentally contains a token with push access to `team/api-release`. Build a timeline for containment, revocation, digest/tag auditing, consumer discovery, artifact rebuilding if needed, and verifying the old token no longer works.

### Exercise 6 — Reviewing Docker Config

A runner keeps Docker config with Base64 auth in its workspace and uploads the workspace as a debug artifact. Describe the risks, where credentials may persist, helper/ephemeral runner mitigations, and response steps if the artifact was shared.

### Exercise 7 — Kubernetes Secret Scope

A Pod in namespace `team-a` references an `imagePullSecret` in `team-b`. Explain why this config fails, how to issue dedicated credentials, and how to bind them to a ServiceAccount. Identify which RBAC rights must be restricted.

### Exercise 8 — Anomalous Audit Activity

A pull-only robot account shows push/delete calls from an unfamiliar IP in registry logs. Identify required evidence, containment steps, and how to tell credential compromise apart from misconfigured role mappings.

### Exercise 9 — Inventory Lab

Run the script from Section 12 in a lab environment or evaluate manually. List all flags raised on `robot-old`, explain why `robot-api-pull` is expiring soon per the fixture date, and propose a remediation order.

### Exercise 10 — Separating Candidate from Release

One CI job currently builds, scans, signs, and deploys using a single token. Redesign into build identity, verification identity, release/signing identity, deployment identity, and runtime pull identity. What is each identity's scope?

### Exercise 11 — Static Token Migration Plan

An on-premise registry lacks OIDC support. Build a 90-day management plan for robot tokens: owners, expiries, secret stores, rotation, auditing, access reviews, and criteria for switching to federation. Include no token values.

### Exercise 12 — Token TTL and Long Uploads

Pushing a large image exceeds the token TTL. Propose using token exchange/refresh, splitting jobs, and handling retries. Explain why extending TTL indefinitely is not a sound default.

### Exercise 13 — Node Credential Provider Design

Design a kubelet credential provider model across multiple registries. Detail how to constrain node identities, repository matching, cache TTLs, auditing, version compatibility, and plugin update procedures.

### Exercise 14 — Post-Rotation Verification

Propose metrics and audit evidence proving:

- New consumers use the new credential.
- The old credential was revoked.
- No workloads/runners still use the old identity.
- Zero pull/push outages occurred.
- No over-scoped permissions slipped in during rotation.

### Exercise 15 — Tabletop Exercise: Registry Compromise

An admin robot token is found in a public repository alongside anomalous tag pushes. Coordinate incident response: revocation, locking down the registry, auditing, checking digests, verifying signatures/provenance, inspecting deployments, re-issuing identities, and reporting.

## 16. Machine Identity and Token Review Checklist

### 16.1. Identity and Scope

- [ ] Every pipeline/cluster/scanner/automation has its own dedicated identity.
- [ ] No personal access tokens serve as long-term CI credentials.
- [ ] Repository, action, environment, and audience are explicitly documented.
- [ ] Pull, push, delete, admin, sign, and deploy are separated where feasible.
- [ ] Untrusted PRs hold no release/promotion/signing credentials.
- [ ] Every robot/service account has a named owner and consumer.
- [ ] Effective permissions have been tested in a lab repository.
- [ ] No wildcard repository/admin scopes exist without justification and approval.

### 16.2. Tokens and Federation

- [ ] OIDC/workload identity is preferred where supported by registry/platform.
- [ ] Issuer, subject, audience, branch/workflow/environment conditions are enforced.
- [ ] Access tokens carry appropriate TTLs and minimal scopes.
- [ ] Refresh flows are provider-supported and tested.
- [ ] Tokens, `Authorization` headers, refresh tokens, and Docker auth configs are never logged.
- [ ] Tokens never pass through CI outputs/artifacts/caches.
- [ ] Static tokens have expiries, rotation owners, and migration plans.

### 16.3. Storage and Clients

- [ ] Credential helpers/OS keychains or secret managers are used where appropriate.
- [ ] Docker configs containing Base64 auth are never uploaded or shared.
- [ ] Runners/daemons/`buildkitd` are isolated by trust domain.
- [ ] Ephemeral runners are preferred for untrusted jobs.
- [ ] Secret files have tight permissions and policy-driven cleanup.
- [ ] Client-side logout is never mistaken for server-side revocation.

### 16.4. Kubernetes

- [ ] `imagePullSecrets` have valid types/formats and live in the Pod's namespace.
- [ ] Pull credentials are never mounted into app containers.
- [ ] ServiceAccounts bind only required Secrets.
- [ ] RBAC restricts reading/listing/watching Secrets and creating Pods with those ServiceAccounts.
- [ ] Secret encryption at rest and auditing are enabled per policy.
- [ ] External secret/credential providers have clear owners, versions, and cache TTLs.
- [ ] Rotations are verified via canary pulls, not solely by Secret updates.
- [ ] Pods/Deployments pin digests and verify rollouts.

### 16.5. Lifecycle, Auditing, and Incidents

- [ ] Inventory tracks identity ID, owner, scope, expiry, consumer, and last-used.
- [ ] Rotations follow overlap/staged plans where supported by providers.
- [ ] Revocations occur server-side and are verified by rejecting the old token.
- [ ] Decommissioning hunts down all remaining consumers and references.
- [ ] Pull/push/delete/permission/token exchange audits flow to monitoring systems.
- [ ] Alerts detect anomalous usage, over-scoped tokens, and upcoming expirations.
- [ ] Incident runbooks cover containment, artifact/digest auditing, and identity re-issuance.
- [ ] No secret values appear in logs, tickets, inventories, or evidence records.

## 17. Frequently Asked Questions

**1. Are robot accounts and service accounts different?**

Names vary by vendor. Robot accounts are usually machine accounts managed by a registry; service accounts are a broader workload concept. Both require owners, scopes, TTLs, and lifecycles.

**2. Can an OIDC token be used directly as a Docker password?**

Only if the registry/provider explicitly publishes support for that flow. Typically an OIDC assertion is exchanged via a token exchange service or credential helper for a registry access token.

**3. Do short-lived tokens eliminate theft risk?**

No. They narrow the window of abuse, yet tokens remain valid within their active TTL and scope. Least privilege, runner isolation, auditing, and revocation remain essential.

**4. Can one pull-only token serve all namespaces?**

It can work functionally, but increases blast radius and reduces traceability. Separate by namespace/team/cluster where supported by registries and workflows; if using node identities, scope repositories and node trust explicitly.

**5. Is Base64 in a Kubernetes Secret secure?**

Base64 is encoding only. You still need encryption at rest, RBAC, auditing, secret managers, and restrictions on Pod creation/Secret reads.

**6. Does changing an `imagePullSecret` force running containers to re-pull images?**

No. Pull credentials are used when kubelet/runtime needs to fetch an image. Already-running containers do not re-pull merely because a Secret changes; new Pods/reschedules or uncached images trigger fresh authentication.

**7. Does `docker logout` revoke a token?**

No. It deletes credentials from the local Docker client config. Revocation must happen at the registry/issuer/identity provider.

**8. Does an expired token stop running Pods?**

Normally no; tokens are used during pulls. However, nodes need valid credentials whenever pulling another image or re-pulling under runtime conditions.

**9. During rotation, should the old token be revoked immediately?**

In routine rotations, typically verify the new credential works and consumers have migrated before revoking the old one, if the provider supports overlap. On suspected compromise, prioritize immediate revocation/containment per incident plans.

**10. What if a registry only supports static tokens?**

Use dedicated robot/service identities with minimal scopes, expiries, secret managers, rotation, auditing, and a migration plan. Never use personal PATs or shared admin tokens.

**11. Why separate push tokens and deploy tokens?**

A compromised build job should not hold rights both to create artifacts and alter production deployments. Separating identities reduces blast radius and strengthens approval gates.

**12. Does a scanner need its own token?**

Yes. Scanners usually need read-only access; a separate token limits repository visibility, preserves auditability, and enables isolated revocation without disrupting builds/releases.

**13. Are kubelet credential providers always better than `imagePullSecrets`?**

Often, when supported by the cluster/registry and properly managed. They fetch credentials dynamically, though node identities, plugin configs, cache TTLs, and audits still require strict controls.

**14. Can a read-only token be shared broadly?**

No. Read access can expose proprietary images, source code, metadata, or internal artifacts. Scope access by operational need and trust boundaries.

**15. What proves a token rotation succeeded?**

Audit events showing the new credential in use, successful consumer pulls/pushes, server-side rejection of the old credential, zero remaining consumers on the old identity, and no unplanned outages.

## 18. References

These resources help verify protocol and version-specific behaviors. Registries, cloud IAMs, CI providers, and Kubernetes distributions differ; always consult docs for the exact products deployed.

### 18.1. Container Registries and Docker Credentials

- [Docker CLI — docker login](https://docs.docker.com/reference/cli/docker/login/): registry authentication, `password-stdin`, and credential stores.
- [Docker — Credential helpers](https://docs.docker.com/reference/cli/docker/login/#credential-stores): storing credentials via helpers/stores.
- [Docker — Configure Docker CLI](https://docs.docker.com/reference/cli/docker/): client configuration and Docker config.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): distribution protocol for artifacts/container images.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): manifests, digests, and image artifacts.

### 18.2. OIDC, OAuth, and Workload Identity

- [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html): claims, issuers, subjects, and the identity layer.
- [OAuth 2.0 Token Exchange — RFC 8693](https://www.rfc-editor.org/rfc/rfc8693): subject/actor token exchange model.
- [OAuth 2.0 Bearer Token Usage — RFC 6750](https://www.rfc-editor.org/rfc/rfc6750): using and protecting bearer tokens.
- [OAuth 2.0 Security Best Current Practice — RFC 9700](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security guidance.
- [GitHub Actions — OpenID Connect](https://docs.github.com/en/actions/security-for-github-actions/security-hardening-your-deployments/about-security-hardening-with-openid-connect): replacing long-lived secrets with OIDC.
- [GitLab — OIDC identity federation](https://docs.gitlab.com/ci/secrets/id_token_authentication/): ID tokens and authenticating to external clouds/services.

### 18.3. Kubernetes Image Pulls and Secrets

- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image references, pull policies, and private registry credentials.
- [Kubernetes — Pull an Image from a Private Registry](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/): `imagePullSecrets` and `dockerconfigjson`.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): workload identities and Pod configs.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret objects, protection, and encryption at rest.
- [Kubernetes — Kubelet Credential Provider](https://kubernetes.io/docs/tasks/administer-cluster/kubelet-credential-provider/): credential provider plugins.
- [Kubernetes — Encrypting Confidential Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/): encrypting sensitive data in etcd.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): controlling Secret reads and management.

### 18.4. Secret Management and Supply Chain

- [NIST SP 800-57 Part 1](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): key and credential lifecycle management.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): securing registries, images, runtimes, and hosts.
- [SLSA](https://slsa.dev/): provenance and build supply-chain assurance levels.
- [Sigstore](https://docs.sigstore.dev/): artifact signing and identity-based signing.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): storage, rotation, access, and incident handling.
- [OWASP CI/CD Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/CI_CD_Security_Cheat_Sheet.html): securing pipelines, runners, and credentials.

Examples in this lesson use `.invalid` hostnames and mock identities/tokens. They are not production configurations or recommendations for a specific provider. Before applying, verify registry APIs, token scopes, federation claims, TTLs, revocation behavior, and Kubernetes versions in an authorized environment.

## Summary

Machine accounts and registry tokens are part of **supply-chain identity**, not merely usernames/passwords for Docker login. Every pipeline, scanner, node, and automation job needs an identity with a clear owner, scope, audience, TTL, and audit trail. Prefer OIDC/workload federation to mint job- or workload-scoped tokens; where static robot tokens remain necessary, govern them via secret stores, expirations, rotations, and retirement plans.

**Rotation is more than swapping a secret string.** Provision the new credential, migrate every consumer, verify pulls/pushes and audits, revoke the old credential server-side, and confirm it is rejected. Upon compromise, contain immediately, audit digests/tags/artifacts and consumers, re-issue identities, and clean up leaked credential copies.

Finally, registry pull credentials, CI push credentials, signing identities, and runtime secrets serve distinct purposes. Separating them, minimizing permissions, protecting Docker/Kubernetes configs, monitoring behavior, and linking registry audits with provenance/deployments ensures tight control over who can read, publish, and deploy container images.
