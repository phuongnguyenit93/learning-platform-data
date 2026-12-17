# Configuring a Private Registry with Least Privilege

> **Chapter:** Integrated Exercises  
> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Topic:** Designing, configuring, and operating a private OCI container registry under the principle of least privilege; separating administrative, push, pull, scan, sign, promote, and deploy permissions; securing TLS, credentials, artifacts, auditing, and Kubernetes/CI/CD integration.

A private registry is a critical control point in the container supply chain. It stores image manifests, layers, and artifacts; authenticates principals; enforces repository access; issues or serves tokens; records audit logs; manages retention/replication; and can integrate vulnerability scanning, SBOMs, signatures, or policy enforcement. If a registry shares one admin account across developers, CI, and every cluster, a single leaked credential can allow overwriting images, reading internal images, deleting artifacts, or tampering with releases.

**The goal of this lesson is not merely "logging into the registry."** A sound configuration must prove that:

- Administrators can configure the registry without using that credential inside pipelines or workloads.
- CI builds can push only to their assigned repository; they cannot manage projects, create users, delete repositories, or read unrelated data.
- Scanners, SBOM generators, signers, and promoters use separate identities scoped strictly to their roles.
- Kubernetes workloads hold only pull permissions for needed images; Pods never receive push tokens or registry-admin credentials.
- TLS validates the exact endpoint; secrets never appear in Git, image layers, logs, or command history.
- Images are identified by digest; tags and promotion rules maintain immutability/auditability.
- Auditing, retention, backups, replication, quotas, and incident response are verifiable.
- Every step includes evidence, an owner, policy versions, and negative tests; missing data is explicitly documented rather than self-declared PASS.

A private registry does not automatically guarantee safe images. A successfully pushed image can still contain CVEs, secrets, malware, or untrusted provenance. Conversely, a clean scan does not prove principals have least-privilege permissions. This lesson connects **registry access control** with image design, SBOMs, signing, vulnerability remediation, Kubernetes runtime, and incident response across the `DEVSECOPS_CONTAINER_SECURITY` module.

**Safe Practice Scope:** Examples use sandbox registries and synthetic data; all tokens/URLs/passwords in code are placeholders. Never use production registries, guess passwords, upload real images holding sensitive data, expose a lab registry to the Internet, or enable unencrypted HTTP on real networks. Never put tokens into Git, command-line arguments, screenshots, or chat.

## Learning Objectives

After this lesson, learners can:

1. Explain OCI registries, repositories, manifests, layers, tags, digests, artifacts, and token authentication.
2. Distinguish authentication (who the principal is) from authorization (what the principal may do on a project/repository).
3. Design project/repository boundaries by application, team, environment, and data classification.
4. Separate human admins, platform operators, CI pushers, scanners, signers, promotion bots, and Kubernetes pull identities.
5. Configure least-privilege permissions for push/pull/list/scan/sign/delete/retention based on specific registry capabilities.
6. Distinguish registry permissions from Kubernetes RBAC, ServiceAccounts, and cloud IAM/workload identities.
7. Set up TLS certificate trust, private CAs, DNS, reverse proxies, and credential rotation.
8. Store registry credentials using appropriate secret managers/credential helpers/Kubernetes Secrets, avoiding plaintext.
9. Provision dedicated robot/service accounts per project/repository with expiries and lifecycles.
10. Apply immutable tags, digest pinning, retention/quarantine, and cross-environment promotion.
11. Integrate image scanning, SBOMs, signatures, provenance, and policy gates.
12. Configure Kubernetes image pulls using pull-only credentials scoped by namespace/workload.
13. Design audit logging, monitoring, quotas, backups, replication, and recovery.
14. Write CI workflows with bounded push rights, without granting admin or shared tokens.
15. Execute positive/negative authorization tests in a sandbox.
16. Diagnose common errors: unauthorized, denied, TLS trust, scope, tag overwrites, token expiry, pull secret mismatches.
17. Build an incident response procedure for leaked robot tokens, signing keys, or compromised registry projects.
18. Produce evidence reports with expected/observed/verdict/owner, separating `PASS_CONFIG`, `PASS_AUTHZ`, `PASS_ARTIFACT`, and `PASS_RUNTIME`.

## 1. OCI Registries and Trust Boundaries

### 1.1. What Does a Registry Store?

The OCI Distribution Specification defines the protocol for distributing artifacts through registries. For container images, a registry typically stores:

- **Repository:** Named image namespace, e.g., `team-a/orders-api`.
- **Manifest:** Describes an image's config and layers; may be an image manifest or a multi-architecture index/manifest list.
- **Config blob:** Metadata such as OS, architecture, entrypoint, environment, and image user.
- **Layer blobs:** Image filesystem contents.
- **Tag:** Mutable reference name, e.g., `1.4.2`, `stable`, `latest`.
- **Digest:** Content-addressable hash, typically displayed as `sha256:...`; suited for pinning exact artifacts.
- **Related artifacts:** SBOMs, signatures, provenance/attestations, or scan reports depending on the registry/tool ecosystem.

Registries can store non-image OCI artifacts; do not assume all artifact types share identical authorization or retention behaviors across products.

### 1.2. Components in the Authentication Flow

```mermaid
flowchart LR
  C["Client: CI / Docker / containerd / kubelet"]
  R["Private Registry"]
  A["Authentication / Token Service"]
  Z["Authorization Policy"]
  S["Storage: manifests + blobs"]
  L["Audit / Metrics"]
  C -->|"TLS request"| R
  R -->|"challenge / token request"| A
  A -->|"principal + scope"| Z
  Z -->|"allow / deny"| R
  R -->|"authorized blob/manifest"| S
  R --> L
  A --> L
```

This diagram is conceptual. Specific products integrate identity providers, token services, databases, object storage, reverse proxies, or policy engines according to their own architecture. Never assume a given registry runs a standalone token service.

### 1.3. Authentication vs. Authorization

**Authentication** answers: Which principal is calling? E.g., human SSO user, robot account, CI workload identity, Kubernetes node/pull identity.

**Authorization** answers: Which actions may that principal perform on which resource? For example:

- Pull manifests and blobs for `team-a/orders-api`.
- Push a new image into `team-a/orders-api`.
- List repositories inside a project.
- Delete tags or artifacts.
- Manage users, robot accounts, webhooks, retention, or project policies.
- Read scan reports/SBOMs/signature metadata.

A valid token does not mean every request is allowed. `unauthorized` generally relates to authentication/challenge/token issues; `denied` typically indicates policy rejected the request, though exact messages depend on implementation. Always inspect HTTP status codes, registry responses, requested actions/scopes, and audit events rather than relying on a single error string.

### 1.4. Trust Boundaries to Separate

| Boundary | Asset | Control |
|---|---|---|
| Human → Registry | Internal projects/images | SSO/MFA, named accounts, role scopes |
| CI → Registry | Build outputs | Push-only robot/workload identities, short-lived credentials |
| Scanner → Registry | Image manifests/layers | Pull/read scope, no delete/push |
| Signer → Artifact | Signing keys/identities | Key isolation, workload identity, signing authorization |
| Promotion bot → Registry | Approved digest/tag movement | Scoped promote/write rights, immutable evidence |
| Kubernetes node → Registry | Runtime image pulls | Pull-only identity, namespace/cluster separation |
| Registry → Storage | Image blobs/metadata | Service identity, encryption, backup, and access control |
| Registry admin → Platform | Users/policies/secrets/config | Separate admin identity, auditing, and break-glass |

### 1.5. Baseline Threat Model

Scenarios to defend against:

- Leaked CI token allows an attacker to push a replacement image into a trusted repository.
- Overly broad pull credentials extracted from a Pod, node, or `imagePullSecrets` are used to read another team's images.
- A developer holds permission to delete/overwrite critical tags or alter retention policies.
- Registry uses an invalid/untrusted certificate, prompting clients to disable TLS verification.
- Non-expiring robot tokens shared across pipelines/clusters hinder accurate revocation.
- Registry audit logs are unretained or actors can delete logs.
- Mutable tags cause deployments to pull different bytes than what was scanned/signed.
- Pull secrets committed to Git or printed in CI logs lead to credential exposure.
- Staging-to-production promotion fails to preserve digests or skips signature/provenance verification.
- Broadly configured storage/backups/replication allow image data or metadata to cross tenant boundaries.

### 1.6. What a Registry Does Not Replace

A registry does not replace vulnerability remediation, secure Dockerfiles, runtime privilege restrictions, Pod Security Admission, network policies, secret management, or incident response. A registry can verify/sign artifacts, yet cannot prove an app lacks RCE or that a process lacks excessive privileges.

## 2. Designing a Private Registry by Workload and Environment

### 2.1. Choosing a Deployment Model

| Model | Advantages | Operational Risks/Work |
|---|---|---|
| Managed cloud registry | Identity/IAM, TLS, HA/replication typically integrated | Provider, region, quota, and private networking dependencies |
| Self-hosted registry (e.g., Harbor) | Control over projects/robots/policies and internal integrations | Must manage DB, storage, upgrades, TLS, backups, availability |
| Simple Distribution registry | Basic OCI distribution, small footprint | Authorization/robot/scan/sign features usually require add-ons |
| Air-gapped registry | Limits egress for isolated environments | Harder artifact syncing, trust roots, patches, and incident updates |
| Pull-through cache | Reduces upstream load and controls pull sources | Cache poisoning/staleness, upstream trust, token scopes |

No single option fits every organization. Choose based on data residency, availability, isolation, identity provider, network reachability, audit/retention, compliance, and operational capacity. This lesson uses **Harbor as a concrete implementation example** for projects/robot accounts while keeping the permission model general enough for other OCI registries.

### 2.2. Project/Repository Boundaries

Organize by:

- **Team/project:** `orders`, `payments`, `platform`, `data`.
- **Environment:** Separate `orders-dev`, `orders-staging`, `orders-prod` projects when permissions and lifecycles differ.
- **Sensitivity:** Public/internal/confidential/regulated artifacts.
- **Artifact purpose:** Application images, base images, build tools, signed release artifacts.

Avoid lumping every image into a single project accessed by one robot account with global push/pull/delete rights. Conversely, slicing projects too finely makes policies/secrets/audits hard to manage. Optimize around trust boundaries, ownership, and distinct permission sets.

### 2.3. Example Layout

```text
registry.corp.example/
  platform-base/
    python-runtime
    node-runtime
  orders-dev/
    orders-api
    orders-worker
  orders-prod/
    orders-api
    orders-worker
  payments-prod/
    payment-api
  security-tools/
    scanner
    policy-agent
```

`registry.corp.example` is a placeholder. In practice, use internal DNS, valid TLS certificates, restricted network paths, and owned project names.

### 2.4. Separating Registry Endpoints and Environments

You can separate projects within one registry or operate multiple registry instances/regions. A separate production registry is useful when:

- Production has different admin groups/approvals than staging.
- CI building untrusted pull requests must never reach production push paths.
- Production registry sits in a separate private network/region.
- Retention/replication/data classifications differ.
- A strong trust boundary is needed between development and deployment.

Separating endpoints does not create isolation if credentials, admins, storage, or signing keys remain shared.

### 2.5. Managing Project Ownership

Every project requires:

- Owner team and service owner.
- Data classification and intended consumers.
- Inventory of robot/human principals.
- Push/pull/delete/scan/sign permissions.
- Retention, immutability, and quarantine rules.
- Audit/alert routing and incident contacts.
- Expiry/review cycles for exceptions and unused identities.

A project lacking an owner or visibility into who pulls its images is a governance gap.

### 2.6. Availability and Storage

Registries sit in the deployment path and need capacity, object storage, DB consistency, HA, health checks, backup/restore, replication, and recovery objectives. Distinguish:

- **Registry metadata:** Projects, repositories, tags, permissions, scan/sign references, configs.
- **Image content:** Manifests, configs, layers/blobs, and OCI artifacts.
- **Secrets/keys:** TLS private keys, robot credentials, signing material, DB credentials.
- **Audit/telemetry:** Authentication, authorization, push/pull/delete, admin changes.

Back up both the database and object storage consistently. Backing up only blobs without metadata—or only the DB without layers—can render artifacts unrecoverable. Encrypt backups and test restores in a sandbox.

### 2.7. Network Exposure

A "private registry" is not private merely because its hostname includes `internal`. Check DNS, routing, firewalls/security groups, ingress/reverse proxies, load balancers, VPN/private endpoints, admin UIs, API endpoints, storage endpoints, and node egress. Separate access paths for admin, CI, scanners, and runtime pulls if the threat model calls for it.

Never open public ingress just to test a pull. Use a sandbox/private network and synthetic images.

## 3. Least Privilege: Starting from a Principal × Action × Resource Matrix

### 3.1. Separating Principals by Role

| Principal | Responsibility | Recommended Minimal Registry Rights | Excluded by Default |
|---|---|---|---|
| Registry platform admin | Configure system, SSO, storage, certs | System/project admin within role scope | Using this credential in CI/Pods |
| Project owner | Manage assigned project | Project config and member management if needed | System admin, other projects |
| Developer | Pull images, view metadata/scan reports | Pull/read, possibly list repos in project | Push/delete unless designated publisher |
| CI builder | Push build outputs | Push/pull exact assigned repo; read needed base images | Project admin, delete, retention, user management |
| Scanner | Read images and write scan results if integration requires | Pull/read and write scan metadata via dedicated API | Push images, delete, project admin |
| SBOM generator | Read images/build outputs, publish SBOMs | Pull/read; publish OCI artifact or report in scope | Image overwrite/delete |
| Signer | Sign digests/attestations | Signing identity/key access, publish signature artifacts | Registry admin, generic push across repos |
| Promotion bot | Promote digests across environments | Read source + write/promote exact destination | Delete, arbitrary tag overwrites outside release flow |
| Kubernetes pull identity | Pull images when nodes start Pods | Pull/read required runtime repos | Push, scan config, delete |
| Auditor | View required audits/reports/configs | Read-only reporting | Push/pull image data if unneeded, admin |

Role names and granularities vary across registry products. If a product only offers project-level roles (e.g., Guest/Developer/Maintainer/Project Admin), combine robot account scopes, project boundaries, and external controls to separate push/pull/delete. Never assume a role named `Developer` is push/pull-only; read the permission matrix for your exact product version.

### 3.2. Tabular Permission Model

| Action | Admin | Developer | CI Push | Scanner | K8s Pull |
|---|---:|---:|---:|---:|---:|
| Pull approved repo | Yes | Yes by project | Yes for bases if needed | Yes | Yes |
| Push build repo | During admin tasks | Per policy | Yes, scoped | No | No |
| Overwrite release tag | Yes with approval | No by default | Release workflow only | No | No |
| Delete artifact/repo | Yes with change control | No by default | No | No | No |
| Create project/robot | Yes | No by default | No | No | No |
| Change retention/immutability | Yes with approval | No | No | No | No |
| Read scan report | Yes | By project | Per pipeline need | Yes | No by default |
| Publish SBOM/signature | Dedicated role | No by default | Separate identity | Dedicated API | No |
| Read system audit | By role | No | No | No | No |

### 3.3. Push and Pull Must Be Separated

CI builds are producers; cluster runtimes are consumers. Sharing one push/pull token means a compromised Pod could overwrite trusted images in the registry if the token carries write rights. Standard layout:

1. Robot/identity A for CI pushing to `orders-dev/orders-api`.
2. Promotion identity B reading verified digests in dev/staging and writing to production upon approval.
3. Pull identity C reading only `orders-prod/orders-api`.
4. Signer identity D signing digests and publishing attestations; private keys live in KMS/HSM/isolated signing services where feasible.
5. Scanner identity E reading layers only and updating scan findings per integration.

A container runtime never needs push access just because CI built the image.

### 3.4. Avoid Shared Accounts Across Pipelines

A shared `ci-registry` token used by 30 repos undermines:

- Attribution: impossible to tell which pipeline pushed.
- Containment: rotating the token breaks every pipeline.
- Least privilege: one pipeline can push into another team's project.
- Expiry: hard to rotate around workload lifecycles.
- Incident response: cannot determine blast radius from the credential alone.

Provision separate principals per pipeline or meaningful trust boundary, while avoiding thousands of unmanaged accounts. Choose granularity around project, release environment, workload identity, and rotation feasibility.

### 3.5. Scope Should Narrow to Repository/Project

Desired policy example:

```text
principal: ci-orders-build
allow:
  - pull: platform-base/python-runtime
  - push: orders-dev/orders-api
deny:
  - push: orders-prod/**
  - delete: **
  - manage_project: **
  - manage_users: **
  - manage_robot_accounts: **
  - change_retention: **
```

This is illustrative policy intent, not a specific registry's syntax. If a registry cannot express explicit `deny` or repo-level scopes, use project boundaries, robot accounts, and pipeline separation to achieve the same effect.

### 3.6. Metadata Read vs. Image Read

A principal needing only scan report visibility may not need to pull full image layers; conversely, scanners need layer reads without push rights. Some registries bundle list/read/artifact access. Test each API operation, inspect the real permission model, and document limitations if fine-grained separation is unsupported.

### 3.7. Delete and Retention Are Separate High-Risk Privileges

Deleting images/tags/repositories can break rollbacks, forensics, and recovery. Restrict delete rights to platform/project owners with change approvals, retention locks/immutability where supported, and auditing. Never grant delete rights to a CI push identity merely so a pipeline can "clean up."

## 4. Harbor and Robot Accounts: Project-Based Implementation Example

### 4.1. Harbor Project Roles

Harbor organizes repositories into **projects** and provides project members/roles alongside robot accounts. Exact role names/permission sets depend on Harbor release—often Guest, Developer, Maintainer, and Project Admin—so verify against the matrix for your exact version. Robot accounts can be scoped to projects and permission sets with configurable expiration.

Reference design:

```text
Project: orders-dev
  Human group: orders-developers -> pull/read, limited project actions
  Robot: robot$orders-ci -> push/pull for build and cache requirements
  Robot: robot$orders-scan -> pull/read, scan integration permissions only

Project: orders-prod
  Human group: release-operators -> read + approved release actions
  Robot: robot$orders-promote -> source/destination promotion scope
  Robot: robot$orders-k8s-pull -> pull only

System:
  harbor-admins -> named accounts + MFA/SSO + break-glass
```

This is a **role assignment pattern**, not a guarantee that every action can be split identically via robot permissions across all versions. Where scan/sign/promote actions lack independent registry roles, enforce external service integrations/permission boundaries and test API scopes.

### 4.2. Robot Account Lifecycle

Every robot account needs:

- Name reflecting owner and purpose; never a generic `robot$admin`.
- Bounded project/repository scope.
- Task-specific permission set.
- Expiration/rotation schedule; avoid indefinite credentials without documented justification.
- One-time secret retrieval per product behavior, stored directly in a secret manager.
- Auditing of last-used/last-rotation timestamps and owner.
- Revocation procedure, replacement overlap window, and tests.

### 4.3. Separating Push and Pull Robots

In Harbor, robot account permissions select repository actions depending on release/product. Grant CI builders push rights only on assigned projects/repos plus pull rights on needed base images/caches. For Kubernetes pulls, create a dedicated pull/read-only robot. If Harbor role mapping lacks the needed granularity, separate project boundaries or use an external credential provider/IAM integration.

### 4.4. Never Put Robot Secrets in Source

Never commit files containing robot secrets into:

- Git repositories, even private ones.
- Dockerfile `ARG`/`ENV`, build contexts, or image layers.
- Helm values, Kustomize overlays, or ConfigMaps.
- CI command echoes/debug output.
- Issue trackers, screenshots, chat, or public artifacts.

Use secret stores/CI masked variables or workload identities, deliver over secure channels, and rotate if potentially logged. CI masking is just one defensive layer—it does not replace least privilege or prevent encoded/substring leaks.

### 4.5. Harbor Robot Naming and Project Design

Example:

| Robot | Project | Intended Actions |
|---|---|---|
| `robot$orders-ci-dev` | `orders-dev` | Push app builds, pull approved bases |
| `robot$orders-scan` | `orders-dev` | Pull images, publish scan metadata if supported |
| `robot$orders-promote` | `orders-dev` + `orders-prod` | Read source digests, write destination releases |
| `robot$orders-k8s-pull` | `orders-prod` | Pull only |

Names are illustrative; the `$` prefix in Harbor robot names does not apply to every registry. Never paste real secret values into exercises.

### 4.6. Governing Project Membership

Human access should flow through SSO/IdP groups when supported, enforcing MFA and deprovisioning when staff change roles. Avoid shared accounts. Project Admins should not automatically become System Admins. Audit:

- Who adds members/robot accounts?
- Who modifies roles or permissions?
- Who enables public repository visibility?
- Who alters retention/immutability rules?
- Who pushes/deletes images?
- Who alters replication/webhook/scan policies?

### 4.7. Checking Harbor by Version

Before deployment, verify official docs for your Harbor version:

1. Robot account permission scopes/actions.
2. Expiration, rotation, and disable/revoke behaviors.
3. Project roles and repository-level authorization.
4. Tag immutability rules and retention policy precedence.
5. Scanner integration and scan report permissions.
6. Replication filters, destination credentials, and audit coverage.
7. OIDC/LDAP/SSO, TLS termination, and trusted proxy settings.

Never rely on screenshots/menus from another version to assert permissions are properly configured.

## 5. Authentication: SSO, Robot Accounts, Tokens, and Workload Identity

### 5.1. Common Authentication Mechanisms

| Mechanism | Use Case | Notes |
|---|---|---|
| Human SSO/OIDC/SAML | Admins/developers/operators | MFA, group mapping, session lifecycle |
| Robot/service account | CI/scanner/promotion | Scoped permissions, rotation, expiry |
| Short-lived token | Automation/runtime pull | TTL, audience, issuer/trust policy |
| Cloud workload identity | Cloud CI/clusters | OIDC federation, IAM role scoping |
| Kubernetes `imagePullSecret` | Kubelet/container runtime pulls | Namespace-scoped Secret, credential lifecycle |
| Client certificate/mTLS | Service-to-service or registry access if supported | Cert issuance, trust, rotation, identity mapping |
| Basic auth | Simple sandboxes/compatibility | Provides no inherent RBAC; protect passwords/TLS and scope |

### 5.2. OIDC/Workload Identity for CI

When the CI platform and registry/cloud provider support federation, pipelines obtain short-lived identity tokens instead of long-lived passwords. Trust policies must constrain:

- Exact issuer.
- Audience dedicated to the specific registry/service.
- Repository/project/branch/tag/environment or workflow identity claims.
- Approved protected branches/environments.
- Short TTL, rejecting tokens from forks/untrusted pull requests.
- Role scope pushing solely to the matching project/repository.

Never trust a `branch=main` claim alone if an attacker can forge workflow identities or edit trust policies. Audit workflow permissions and CI runner isolation alongside identity federation.

### 5.3. Robot Accounts When Federation Is Unavailable

If robot credentials must be used:

1. Provision one per pipeline/trust boundary.
2. Restrict project/repository/actions.
3. Set expiration matching the rotation schedule.
4. Store in a secret manager/CI secret vault.
5. Mask output and avoid shell tracing/echoing.
6. Rotate/revoke on schedule and whenever suspicious activity arises.
7. Monitor last-used timestamps, push/pull anomalies, and expiry.

### 5.4. Token Scopes

OCI Registry token authentication can use challenges specifying scopes with registry resource, repository, and actions like `pull`/`push` per Distribution API semantics. Clients receive tokens scoped only to what the authorization service grants. However, registries/token services vary in how they encode scopes/permissions; never forge JWTs or modify tokens to probe bypasses.

### 5.5. Token Audience and Issuer

A token issued for one audience/service must never be accepted at a different registry. Federation trust must verify issuer signature, audience, subject/claims, and expiry. If a token works across multiple unintended services or repos, its scope is too broad. Record issuer/audience/subject metadata, never raw tokens.

### 5.6. Admin and Break-Glass Accounts

Admin credentials:

- Named identities, MFA, SSO, and privileged access management where available.
- Never used by CI, scanners, or Kubernetes nodes.
- Break-glass accounts secured, inventoried, and alerted on every use.
- Changes to permissions, project visibility, TLS, storage, and retention require approval/audit.
- Revocation workflow ready when admins leave or compromise is suspected.

### 5.7. Authentication Does Not Equal Pull/Push Authorization

A principal that logs in successfully may still receive `denied` when accessing an ungranted repository. Positive and negative tests must use **real sandbox principals** and record operations/scopes. Never assume authorization works merely because `/v2/` responds as expected; `/v2/` may allow anonymous version pings while rejecting private image pulls.

## 6. TLS, DNS, CA, and Endpoint Trust

### 6.1. HTTPS Is the Baseline

Registry credentials and image contents must travel over TLS. TLS provides channel confidentiality/integrity and authenticates the server via certificate chain/hostname when clients validate properly. If clients pass `--insecure`, disable certificate verification, or configure an insecure registry endpoint, an on-path attacker can impersonate the registry or intercept/steal credentials.

Never recommend unencrypted HTTP for real deployments. If an isolated sandbox demonstrates HTTP solely to inspect protocol mechanics, use dummy data, zero real credentials, non-routable networks, and shut it down immediately after the lab.

### 6.2. Certificates and Hostnames

Verify:

- The registry hostname in image references matches the server certificate's SAN.
- The certificate is unexpired and chains to a trusted root/intermediate CA.
- Client/node trust stores contain the exact private CA if internal PKI is used.
- Reverse proxies/load balancers preserve TLS identity and route the right host.
- Certificate rotation uses an overlap/rollout plan; never leave old nodes trusting a compromised CA.
- DNS records/private endpoints resolve accurately and cannot be modified by arbitrary tenants.

A certificate signed by an internal CA can still mismatch hostnames or expire. Never check `issuer` alone and assume validity.

### 6.3. Private CAs on Clients and Kubernetes Nodes

For Docker Engine, registry CA trust is configured on the Docker host per Docker documentation. For containerd/CRI-O, registry host config and CA trust vary by distro/version. Kubernetes Pod pulls happen via kubelet/container runtime on the node; adding a CA inside an application container image **does not make the node trust the registry**.

Some cloud managed node pools use provider-managed node images/credential providers. Follow the platform owner's workflow to install CAs or configure credential providers; never SSH onto production nodes to patch them manually as in a lab.

### 6.4. Reverse Proxies and Forwarded Headers

If the registry sits behind an ingress/reverse proxy:

- Accept forwarded headers only from trusted proxies.
- Keep external URL/hostname aligned with the token service realm.
- Protect both the registry API and token service at equivalent TLS levels.
- Avoid proxies rewriting paths/scopes or mis-caching authenticated responses.
- Configure body-size/timeouts suitable for layer uploads; monitor partial uploads.
- Keep admin consoles and metrics endpoints off public exposure unless permitted by policy.

Proxy misconfigurations can trigger `401`s, redirect loops, wrong token realms, blob upload failures, or clients hitting wrong endpoints. Never "solve" them by disabling TLS verification.

### 6.5. Certificate Rotation

A CA/certificate replacement plan:

1. Inventory all registry endpoints, proxies, clusters, CI runners, and scanner clients.
2. Distribute the new CA alongside the old CA during an overlap window.
3. Install the new leaf certificate with accurate SANs and valid chain.
4. Verify client trust across all node pools/runner classes.
5. Revoke/remove the old certificate/CA on schedule.
6. Audit handshake failures and client versions; never retain retired CAs indefinitely.

Protect TLS server private keys with strict read limits, store in secret managers/HSMs where available, back up safely, and rotate upon compromise.

### 6.6. TLS Does Not Replace Authorization

TLS authenticates endpoints and secures transport; it does not verify whether a user may push images. An attacker holding a valid token can still push if registry authorization is overly permissive. Verify TLS and RBAC with separate controls.

## 7. Managing Registry Credentials and Secrets

### 7.1. Secret Lifecycle

```mermaid
flowchart LR
  I["Identity/robot provisioned"]
  G["Scoped permissions + expiry"]
  S["Secret manager / federation"]
  U["CI or node consumes credential"]
  A["Audit usage + alerts"]
  R["Rotate / revoke"]
  I --> G --> S --> U --> A --> R
  R --> G
```

Every secret requires an owner, purpose, scope, issuer, creation time, expiry, last-used timestamp, storage location, consumer list, rotation procedure, and revocation procedure. Without knowing which workloads use a token, revoking it can unexpectedly break deployments.

### 7.2. Secure Storage Options

Preference order:

1. Federated short-lived identities where supported by the platform.
2. CI secret store/enterprise secret manager with per-pipeline access policies.
3. KMS/HSM-backed secrets or signing services for high-value keys.
4. Kubernetes Secrets provisioned via controlled deployment/external secret integrations where needed for image pulls.
5. Local credential helpers on developer workstations instead of plaintext storage.

Never commit credentials to Git, Helm values, ConfigMaps, Dockerfiles, build args, or `.env` files in image contexts. Never pass secrets via shell history or command arguments. `--password-stdin` keeps passwords off command lines, yet **does not** protect credential store files, CI logs, environments, or process memory.

### 7.3. Docker Login and Credential Stores

Example in a provisioned developer sandbox:

```bash
# Password/token phải được lấy từ secret manager và đưa qua stdin an toàn.
# Không thay PLACEHOLDER bằng token trong tài liệu hoặc Git.
read -s REGISTRY_TOKEN
printf '%s' "$REGISTRY_TOKEN" | docker login registry.corp.example \
  --username "$REGISTRY_USER" --password-stdin
unset REGISTRY_TOKEN
```

This illustrates the workflow; shell/process environments and credential storage behavior vary by platform. Docker may store credentials in config files or credential helpers; inspect the configured helper and file permissions. Never use an admin account.

### 7.4. CI Secret Masking Is Not a Secret Manager

Masked variables help, yet can still leak via:

- `set -x`, verbose/debug logs, command echoing.
- Encoding/substrings/JSON serialization.
- Build args/`ENV`/layers or artifact caches.
- Job artifacts, test reports, crash dumps.
- Forked/untrusted workflows and compromised runners.

Disable shell tracing on secret-handling steps, scope secrets to protected environments, isolate runners, restrict workflow permissions, and never run untrusted PRs with production credentials.

### 7.5. Kubernetes Secrets for Image Pulls

If a cluster lacks integrated node credential providers/workload identity, a `kubernetes.io/dockerconfigjson` Secret can serve as an `imagePullSecret`. The Secret:

- Must reside in the **same namespace** as the referencing Pod.
- Must hold pull-only credentials.
- Must be bound only to workloads/ServiceAccounts that need it.
- Must be created/rotated via secure deployment/secret managers.
- Must have encryption at rest in the Kubernetes control plane and least-privilege RBAC.
- Must never be printed via `kubectl get secret -o yaml` in logs/labs.

Base64 encoding in Kubernetes Secrets is not encryption. Enforce encryption at rest, KMS integration where available, RBAC, auditing, backup protection, and rotation.

### 7.6. Image Pull Secrets Are Not Application Secrets

Image pull credentials are used by kubelet/container runtimes to fetch images; never mount them into app containers. Applications do not need registry passwords to execute. Separate `imagePullSecrets` on Pod specs/ServiceAccounts from application `volumes`/`env`.

### 7.7. Credential Providers and Managed Identities

Some Kubernetes/cloud platforms support kubelet credential provider plugins or cloud workload identities to supply credentials per image/registry/node/workload. This avoids storing long-lived pull secrets inside namespaces, though trust policies/node permissions must still be audited. Never assume every cluster shares identical plugin or OIDC federation support.

### 7.8. Controlled Rotation

Execute rotation in order:

1. Issue a new identity/token with equal or narrower scope.
2. Update secret manager/CI/Kubernetes references.
3. Verify push/pull succeeds for the intended consumer.
4. Revoke the old credential.
5. Check audit logs to confirm the old token no longer works.
6. Update inventory, expiry, and incident playbooks.

If a credential is compromised, prioritize revocation based on incident severity—emergency containment may be required before replacement finishes. Never leave old tokens active indefinitely just to avoid downtime.

### 7.9. Secrets in the Build Process

Never use Dockerfile `ARG REGISTRY_PASSWORD` or `ENV REGISTRY_TOKEN=...` to pass secrets. BuildKit secret mounts or CI-native secret integrations can supply secrets to a build step without persisting them into image layers under intended behavior; nonetheless, build scripts/processes can still log or copy secrets to outputs. Supply only the exact secret, on the exact step, for the exact duration, and audit build runners.

### 7.10. Checking for Credential Leaks

Audit Git history, build logs, artifacts, image layers, caches, Helm release metadata, and Kubernetes audits within granted permissions. If a token is discovered, treat it as compromised: revoke/rotate, check last-used/scope, review push/pull/delete activity, and inspect downstream images. Deleting a file in a newer commit does not revoke credentials already exposed in history/caches.

## 8. Configuring Registry Permissions: An Auditable Workflow

### 8.1. Preparation Before Creating Robots

- Select project/repository and owner.
- List consumers/producers and image lifecycles.
- Define push/pull/list/delete/scan/sign/promote operations.
- Determine whether base images must be pulled from another project.
- Check permission granularity in your registry version.
- Choose human SSO groups and robot/workload identities.
- Record expiration, rotation, audit, and incident owners.

### 8.2. Reference Workflow for Harbor

1. Platform admin creates a private project per team/environment.
2. Assigns owner group and human members with matching roles.
3. Creates a robot account in that project with minimal CI actions.
4. Creates a separate pull-only robot for production clusters/workloads.
5. If scanners/SBOM/signing need separate identities, configure integrations per the exact version's permission matrix; never reuse CI push tokens.
6. Set expiration and capture the one-time secret per UI/API behavior.
7. Store the secret in a vault/CI secret store.
8. Run positive/negative requests in a sandbox.
9. Enable auditing/alerts and review last-used metrics.
10. Document exceptions/owners and schedule rotation.

Menu/API names change across Harbor versions. Never execute admin or mutating API commands in production solely from these general steps; follow platform change management.

### 8.3. Simple Distribution Registries

Docker Distribution Registry can run with TLS and token authentication; out of the box, the basic registry lacks full project/robot/RBAC features found in enterprise registry managers. With htpasswd/basic auth, understand the auth layer's limits and never mistake a user/password list for granular authorization. Achieving least privilege typically requires an external token authorization service or verified gateway/policy layer.

Never enable public read/write or share one global credential as a temporary workaround. If a registry cannot express granular permissions, consider another product/architecture rather than claiming least privilege with a configuration incapable of enforcing it.

### 8.4. Access Matrix Testing

| Principal | Target | Operation | Expected |
|---|---|---|---|
| `ci-orders-build` | `orders-dev/orders-api` | Push unique test tag | ALLOW |
| `ci-orders-build` | `orders-prod/orders-api` | Push | DENY |
| `ci-orders-build` | `payments-prod/payment-api` | Push | DENY |
| `ci-orders-build` | `orders-dev/orders-api` | Delete repository | DENY |
| `orders-k8s-pull` | `orders-prod/orders-api` | Pull known digest | ALLOW |
| `orders-k8s-pull` | `orders-prod/orders-api` | Push | DENY |
| `orders-k8s-pull` | `payments-prod/payment-api` | Pull | DENY |
| `orders-scan` | `orders-dev/orders-api` | Pull/read layers | ALLOW |
| `orders-scan` | `orders-dev/orders-api` | Push image | DENY |
| `orders-developer` | Project settings/users | Admin change | DENY unless owner role |

Deny tests must run in a sandbox with synthetic data. Never run destructive operations against a production registry just to prove permissions are blocked.

### 8.5. Notes on Harbor Roles

If the Developer role can both push and pull without delete, it may fit CI builders yet be too broad for read-only scanners. If a role fails to separate push and pull, use robot scopes/project boundaries or token service policies. Never grant Project Admin to CI just to clear a permission error.

### 8.6. Separating Admin Plane and Data Plane

Restrict the Admin UI/API to separate networks/user groups from the registry data plane where supported. A client pulling blobs never needs access to system settings. Metrics, database consoles, storage consoles, and backup endpoints are also sensitive administrative surfaces.

### 8.7. Naming and Ownership Rules

Principal names should clearly express intent, such as `robot-orders-ci-dev`, `robot-orders-prod-pull`, `robot-orders-scan`. Naming does not enforce permission scope; every identity still needs an owner, expiry, consumer inventory, and audit trail.

## 9. CI Image Build and Push: Properly Scoped Producer Identity

### 9.1. Reference Build Flow

```mermaid
flowchart TD
  SRC["Trusted source commit"]
  CI["Isolated CI runner"]
  BUILD["Build image"]
  TEST["Unit / config / secret checks"]
  SCAN["Scan image + generate SBOM"]
  SIGN["Sign digest / provenance"]
  PUSH["Push to dev registry project"]
  GATE{"Policy and approval"}
  PROMOTE["Promote same digest"]
  PROD["Production registry project"]
  SRC --> CI --> BUILD --> TEST --> SCAN --> SIGN --> PUSH --> GATE
  GATE -->|"Approved"| PROMOTE --> PROD
  GATE -->|"Rejected"| HOLD["Quarantine / remediation"]
```

Scan/sign/push ordering can vary by toolchain. Some pipelines must push first so scanners/attestors can read the artifact; in that case, push initially into a quarantine/staging project with separate promotion rights. What matters is keeping artifact identity (digest) and evidence linked end-to-end.

### 9.2. CI Identity

CI runners receive credentials only for trusted workflows:

- Protected branches/tags/environments and reviewer approvals.
- Bounded job permissions; untrusted pull requests receive no production secrets.
- Ephemeral/isolated runners, workspace cleanup, and network egress policies.
- Robot/workload identity pushes solely to the build project.
- Base images pulled solely from allowlisted repositories.
- No registry admin, delete, retention, or project management rights.

If CI builds a project needing base images from `platform-base`, grant pull-only access on that project. Never grant push access to the base-image project just to build an app.

### 9.3. Pipeline Pseudo-YAML Example

```yaml
# PSEUDOCODE — syntax phải điều chỉnh theo CI platform.
jobs:
  build:
    permissions:
      source_read: true
      registry_push: "orders-dev/orders-api"
    secrets:
      registry_credential: "injected-at-runtime-from-secret-store"
    steps:
      - checkout_protected_commit
      - validate_dockerfile_and_manifests
      - build_image_without_embedding_secrets
      - scan_image_and_generate_sbom
      - push_unique_build_reference
      - record_digest_and_build_provenance
      - request_signing_attestation
      - publish_release_evidence
```

This represents workflow logic, not a directly runnable file. Never declare literal secret values. CI syntax and permission models vary across GitHub Actions/GitLab/Jenkins/Buildkite/cloud pipelines.

### 9.4. Pushing Unique Tags

Build outputs should use collision-free tags such as commit SHA or build ID, yet tags remain mutable unless the registry enforces immutability. Capture the digest returned by push and use that digest as the artifact identity for scanning/signing/promotion.

Never use `latest` as a release identifier. Tags assist human navigation, whereas digests pinpoint exact bytes.

### 9.5. Never Push Straight to Production from Untrusted Builds

Pull requests from forks/untrusted branches may build/test without receiving production push/signing credentials. Build artifacts can stay unpushed or remain in an ephemeral/quarantine project. Protected release workflows verify reviewed digests and evidence, then promote under a separate identity.

### 9.6. Push vs. Delete

CI needs to push layers/manifests, not delete repositories. Cleanup belongs in a separate lifecycle job governed by retention policies, owners, and audits. If a registry API/role bundles push and delete, enforce scope/project boundaries or external authorization; if unresolvable, document the limitation rather than claiming delete access was eliminated.

### 9.7. Multi-Architecture Images

A single tag can reference an OCI index/manifest list spanning multiple architecture manifests. Scanning/signing/promotion must cover both the index and platform-specific child manifests per toolchain. Record the index digest and child digests where needed; never assume scanning one platform covers all variants.

### 9.8. Build Cache

Build caches can retain source-derived artifacts and sensitive metadata. Segregate caches by trust boundary; untrusted PRs must not write to caches imported by protected releases without integrity controls. Cache push/pull permissions do not necessarily mirror image repository permissions; audit storage backends and CI cache access separately.

## 10. Kubernetes Pull-Only: Scoping Credentials by Namespace

### 10.1. Principle

Kubernetes needs registry credentials so nodes/container runtimes can pull private images. **Application containers do not need registry passwords.** Credentials operate in the image pull path; Pods should never mount them as env vars or files.

Preference order:

1. Node/cloud workload credential provider if supported and well-scoped.
2. Kubelet credential provider plugin/managed identity per platform.
3. Pull-only `imagePullSecrets` with a Secret in the same namespace.

Select based on cluster support and security model; never assume `imagePullSecrets` is the only mechanism.

### 10.2. Example Pod Referencing a Pull Secret

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: private-image-example
  namespace: orders-prod
spec:
  imagePullSecrets:
    - name: orders-registry-pull
  containers:
    - name: api
      image: registry.corp.example/orders-prod/orders-api@sha256:REPLACE_WITH_APPROVED_DIGEST
      imagePullPolicy: IfNotPresent
```

This manifest references an existing Secret in the same namespace and contains no credentials. The digest placeholder must be replaced with a verified digest in an approved environment before deployment.

### 10.3. Creating Secrets: Keep Tokens Off the Command Line

In labs, provision pull secrets via UI/secret managers/secure deployment workflows provided by the platform. Avoid putting passwords directly in:

- `kubectl create secret docker-registry ... --docker-password=...`
- shell history or process arguments.
- YAML manifests committed to Git.
- CI logs or terminal recordings.

If CLI usage is unavoidable, follow an organization-approved procedure passing credentials safely via stdin/secret stores, controlling files/terminals/logs, and keeping secrets out of command history. Never print the Secret afterward.

### 10.4. Attaching Pull Secrets to a ServiceAccount

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-runtime
  namespace: orders-prod
imagePullSecrets:
  - name: orders-registry-pull
```

Pods using this ServiceAccount can inherit `imagePullSecrets` per Kubernetes semantics if the Pod does not specify its own. Inspect persisted Pods and service accounts post-admission. Never attach pull credentials to the namespace's `default` ServiceAccount unless every workload legitimately needs that access.

### 10.5. Secret Scope

Kubernetes Secrets are namespace-scoped; a Pod can reference only Secrets in its own namespace. However, principals with Kubernetes API Secrets read access or node compromise can widen exposure. RBAC must restrict `get/list/watch secrets`, paired with encryption at rest, auditing, and access policies. Secret type `kubernetes.io/dockerconfigjson` specifies format only—it does not prove pull-only rights; actual permissions are enforced by the registry.

### 10.6. One Secret Can Hold Multiple Registry Auth Entries

Docker config JSON can bundle multiple auth entries/credential helpers; avoid combining multiple registries/projects into one Secret when workloads do not need them all. The more credentials packed into one object, the wider the blast radius upon exposure. Scope Secrets per trust boundary and audit consumers.

### 10.7. Image Pull Policy

`IfNotPresent`, `Always`, and `Never` govern how kubelet checks/pulls images; they do not replace digest pinning, signature verification, or registry auth. With digest-pinned images, content identity is explicit. Mutable tags combined with caching make behavior unpredictable; align rollout/pull policies with release strategy.

### 10.8. Debugging Image Pull Errors

Classification:

| Error | Inspect |
|---|---|
| `ImagePullBackOff` | Preceding events, auth/TLS/network/name/tag/digest |
| `unauthorized` | Credential source, token expiry, issuer/audience, registry endpoint |
| `denied` | Project/repository/action scope, pull permission |
| `x509: certificate signed by unknown authority` | Node runtime trust store/private CA |
| `certificate is valid for ...` | Hostname/SAN/DNS/proxy |
| `manifest unknown` | Repository/tag/digest/replication status |
| `no matching manifest` | OS/architecture and OCI index variants |
| timeout/DNS failure | Node egress, private DNS, firewall, endpoint health |

Never fix TLS errors with `insecureSkipVerify`; never grant admin to fix `denied`; never paste credentials into issues.

### 10.9. Node Pull Identity vs. Workload Identity

In some clusters, kubelet/container runtimes use node identities or credential providers; in others, Pod `imagePullSecrets` supply auth. Cloud workload identities assigned to **app processes after container start** are not necessarily used for image pulls before Pod startup. Verify exactly who performs the pull in your architecture.

### 10.10. Pull-Only Negative Tests

In a sandbox, verify:

- Pulling approved images/digests succeeds.
- Pushing to the same repository is denied.
- Pulling another team's repository is denied.
- Expired tokens are rejected post-expiry.
- Secret never appears inside app environment/volumes.
- Pods in another namespace cannot reference this namespace's Secret.

Never test push/delete against production; use fixture repositories/tags and dedicated principals.

## 11. Vulnerability Scanning, SBOMs, and Policy Gates

### 11.1. Scanner Identity

Scanners need to read image manifests/layers and may write scan reports back to the registry or an external vulnerability platform. Determine:

- Does it need layer pull/read access?
- Are scan reports stored in the registry, scanner DB, or CI artifacts?
- Does the scanner need permission to push SBOM artifacts?
- Can the scanner delete/tag/overwrite images?
- Which service account holds the credential and over which projects?
- How are scanner databases/feeds updated and scan results bound to digests?

Scanners normally never need image push or registry admin rights. If an integration forces broader permissions, document the limitation and isolate the service/project.

### 11.2. Scan by Digest, Not Only Tag

A tag can move between scan and deploy. Scan results must bind to image digest, scanner/version, vulnerability database timestamp, platform/architecture, and policy threshold. If the same tag later points to a different digest, old scan results no longer apply to the new image.

### 11.3. SBOMs Are Managed Artifacts

SBOMs describe artifact components/dependencies in formats like SPDX or CycloneDX. To use them effectively:

- Bind the SBOM to the exact image digest.
- Record tool/version, build source/commit, and timestamp.
- Store alongside the registry/project or in a protected evidence store.
- Verify completeness (OS packages, language deps, vendored components, multi-arch).
- Exclude unnecessary proprietary source paths/secrets from metadata.
- Grant read access to scanners/security teams; never grant delete rights to all consumers.

An SBOM does not prove an artifact is safe or free of exploitable dependencies. It enables inventorying and triage when vulnerabilities emerge.

### 11.4. Policy Gate Example

```yaml
# Policy intent only; actual schema depends on scanner/CI platform.
image_policy:
  subject: "sha256:APPROVED_DIGEST_PLACEHOLDER"
  require:
    - vulnerability_scan_complete
    - sbom_attached
    - source_provenance_present
    - signature_verified
  block_if:
    critical_vulnerabilities_unmitigated: true
    high_vulnerability_overdue: true
    unknown_source: true
    unsigned_artifact: true
  exceptions:
    owner_required: true
    reason_required: true
    expires_at_required: true
```

Thresholds must reflect risk appetite, exploitability, exposure, compensating controls, and remediation SLAs. Never set one static CVE cutoff across all base images/workloads without context.

### 11.5. Multi-Point Scanning Over Time

An image scanning clean at build time may acquire new CVEs weeks later. Scanning schedules need:

- Scans at build/push or pre-promotion.
- Periodic re-scans across registry inventory/digests.
- Triggered scans when vulnerability feeds/databases update.
- Re-scans when base images/dependencies change.
- Tracking of exception expiries/remediation SLAs.

Never treat old scan results as permanent.

### 11.6. Registry Scan Results vs. External Reports

Some registries like Harbor integrate scanners; auto-scan behavior, report access, and policy gates vary by release/configuration. External scanners (Trivy/Grype/Clair or other services) can be used provided reports bind to digests, result stores are protected, and scanner credentials stay separate from push identities. Never assume a registry enforces every scan threshold automatically.

### 11.7. Quarantine

Unscanned, unsigned, or policy-violating artifacts can reside in a quarantine/staging project, blocked from promotion. Quarantine requires:

- Separate read/write identities.
- No automatic production replication.
- Approval-gated retention/cleanup.
- Auditing of all moves/tag changes.
- Re-release workflow after remediation/re-scanning.

Never delete artifacts prematurely when forensics or build provenance verification is needed.

## 12. Signing, Provenance, and Artifact Verification

### 12.1. Signatures Bind to Digests

Image signatures authenticate artifact digests under a trust model/signing system. If a tag moves without changing the digest, the digest signature remains valid for those bytes; if the tag points to a new digest, the old signature does not validate the new image. Always verify signatures against the exact deployed digest.

### 12.2. Separating Signing Identities

Signing keys/identities carry higher sensitivity than robot push tokens. Best practices:

- Store keys in KMS/HSM or signing services where suitable.
- Restrict which actors/CI workflows may request signatures.
- Bind claims/provenance to source repo, commit, builder identity, and workflow.
- Record to transparency/audit logs where supported.
- Rotate/revoke trust roots per incident procedures.
- Never place private signing keys in Docker images, source repos, or shared CI runners.

A signer needs no registry admin privileges; it needs only permission to sign/attest and publish signature artifacts per mechanism.

### 12.3. Provenance

Build provenance records origin, builder, invocation, materials/dependencies, and how the artifact was produced. Verify:

- Trusted source repository/commit.
- Builder identity matching a protected workflow.
- Accurately pinned materials/base image digests.
- Recorded build parameters and external inputs.
- Provenance bound to the pushed digest.
- Verifier policy trusting only the exact issuer/subject/workflow.

Provenance may be produced by builders or attestors; never trust self-asserted metadata from untrusted actors lacking cryptographic signatures/trust chains.

### 12.4. Verifying Before Promotion and Admission

Policy can require signatures/provenance/SBOMs before:

1. Promoting artifacts to a production project.
2. Updating GitOps release manifests.
3. Admitting new Pods or image updates.

Admission verifiers must check actual digests, issuers/identities/claims, trust roots, signatures, policy versions, and failure behavior. Decide, test, and audit fail-open vs. fail-closed behavior upfront when the verifier is unavailable; never silently skip checks.

### 12.5. SBOM, Signature, and Scan Are Three Distinct Pieces of Evidence

| Evidence | Answers | Does Not Prove |
|---|---|---|
| SBOM | Which components are listed? | Zero vulnerabilities or 100% completeness |
| Vulnerability scan | Which findings match current DB/tool/version? | No exploits or runtime compromises |
| Signature | Was the digest signed by a trusted identity? | Completely safe source/build |
| Provenance | Where and by which builder was the artifact made? | Uncompromised builder/inputs |
| Registry audit | Who pushed/pulled/deleted/administered? | All activity logged if audit coverage has gaps |

Combine multiple forms of evidence and record limitations.

## 13. Tag Immutability, Digest Pinning, and Cross-Environment Promotion

### 13.1. Mutable Tags Are a Security Risk

Tags like `latest`, `stable`, or `release-1` can be moved to point to different digests if the registry permits it. A deployment manifest referencing a tag cannot guarantee which bytes ran at all times. Attackers with push rights can overwrite tags depending on registry capabilities and policy.

### 13.2. Digest Pinning

```yaml
containers:
  - name: api
    image: registry.corp.example/orders-prod/orders-api@sha256:APPROVED_DIGEST_PLACEHOLDER
```

Replace digest placeholders with verified digests. Pinning digests references exact content, yet does not itself verify signatures or security scans.

### 13.3. Immutable Tags

If the registry supports tag immutability, apply rules to release tag patterns (e.g., semver/release IDs) and restrict deletes/overwrites. Keep in mind:

- Define who can alter immutability policies.
- Mutable development tags may remain permitted.
- Tag immutability does not stop pushing new tags or deleting artifacts if an actor holds delete rights.
- Some products define precedence between retention and immutability rules; test explicitly.
- Digests remain stronger identifiers than tags.

### 13.4. Promoting the Same Digest

Sound workflow:

1. CI pushes image to dev/quarantine project.
2. Record digest, SBOM, scan results, provenance, signature.
3. Reviewer/automated policy verifies release criteria.
4. Promotion bot copies/promotes the **same digest** into staging/production projects per registry feature.
5. Verify destination digest after promotion.
6. Update GitOps manifest with the approved digest.
7. Admission verifies signatures/trust policy where configured.

Never rebuild the image during promotion when preserving verified artifact bytes. If rebuilding is required, it creates a new artifact requiring fresh scans/signing/provenance.

### 13.5. Replication Is Not Promotion

Replication syncs images/artifacts across registries/regions by rule; promotion is a release decision moving an artifact across trust environments. Replication does not imply approval. Scope and monitor destination registry credentials and replication filters.

### 13.6. Pull-Through Cache

Caches lower upstream load yet introduce risks:

- Mutable upstream tags and cache freshness.
- Cache credentials carrying upstream pull access.
- Namespace/project collisions.
- Unscanned/unsigned upstream source artifacts.
- Cache data retention and deletion semantics.

Cache only allowlisted upstreams, verify digests/signatures, and prevent untrusted workloads from poisoning trusted caches.

### 13.7. Rollback

Rollbacks require an earlier approved digest preserved by retention policies. If cleanup deletes old images, rollbacks can break. Balance retention storage costs against recovery/forensic needs; deployed production images generally require a defined minimum retention window.

## 14. Auditing, Monitoring, and Anomaly Detection

### 14.1. Events to Log

- Authentication successes/failures, token issuance/expiry/revocation.
- Authorization allow/deny by principal/resource/action.
- Manifest/blob pushes/pulls and digests/tags.
- Tag overwrites/deletes, artifact/repository/project deletions.
- Robot account creations/rotations/revocations.
- Human group/role/SSO mapping changes.
- Project visibility, retention/immutability/replication/webhook policy changes.
- TLS certificate/CA/proxy config changes.
- Scan/SBOM/signature/provenance publish/verify outcomes.
- Admin console/API access and break-glass usage.

Logs need principal, source, timestamp, project/repository, action, digest/tag, and result; never log tokens/passwords/secret payloads.

### 14.2. Alert Examples

| Signal | Severity | Response |
|---|---|---|
| CI push outside protected branches | High | Verify workflow/actor/digest |
| Pull from uninventoried principal | Medium/High | Verify owner/source/scope |
| Unusual multi-project pulls | High | Review token scope/potential exfiltration |
| Production tag overwrite | Critical | Quarantine digest, check consumers |
| Unexpected robot secret rotation/revocation | High | Check admin audit/change approval |
| Unusual admin login/break-glass | High | Verify MFA/session/source |
| Failed auth spike | Medium | Check token expiry/misconfig/abuse |
| Retention/immutability disabled | Critical | Restore policy and audit actor |
| Certificate nearing expiry | Operational | Rotate before outage |
| Registry storage/replication failures | Operational/Security | Validate integrity and availability |

Tune alert thresholds to workloads, time zones, normal CI patterns, and incident severity; never include raw credentials in alerts.

### 14.3. Audit Retention and Tamper Resistance

Forward audit logs to a centralized log platform with access controls, retention, integrity protections, and alerts if collectors stop. Registry admins should not be able to silently erase independent audit history. Monitor source health, dropped events, and clock sync.

### 14.4. Registry Metrics

Track:

- Request rates, latency, error codes.
- Storage capacity, blob growth, garbage collection health.
- Upload/download bandwidth, partial uploads.
- Token/authentication service availability.
- Replication lag/failures.
- Scanner queues and database/feed freshness.
- Certificate expiry and TLS handshake errors.
- Inactive robot accounts, credential age/expiry.

Never expose metrics endpoints publicly without justification and controls.

### 14.5. A Pull Anomaly Does Not Automatically Prove Data Theft

Pulling images is normal behavior for nodes/scanners/CI. Pull bursts may stem from scale-outs, cache misses, or rollouts. Correlate principals, source IPs/nodes/runners, repositories/digests, volume/time, change events, and business context. Never declare exfiltration from byte counts alone.

### 14.6. Auditing and Privacy

Image names, project names, build metadata, internal hostnames, and user IDs can be sensitive. Restrict log viewing, retention, and exports; developer reports should show only project-relevant findings without exposing credentials or other teams' audits.

## 15. Retention, Garbage Collection, Backup, and Recovery

### 15.1. Retention Policies

Retention rules purge untagged images, stale tags, or old artifacts. Policy design must account for:

- Production images still referenced by active workloads.
- Digests needed for rollbacks and disaster recovery.
- SBOM/signature/provenance evidence.
- Quarantine/forensic artifacts.
- Compliance retention and data residency.
- Multi-arch manifest/index relationships.
- Replication destinations and retention differences.

Never run destructive cleanup or garbage collection as a lab experiment. Test retention rules in a sandbox on synthetic data using dry-run/preview modes where supported.

### 15.2. Garbage Collection

Garbage collection reclaims blobs no longer referenced by manifests/tags; implementations and online/offline constraints vary. Running out of sequence or mid-upload/pull can disrupt the registry. Follow registry version runbooks and back up before major maintenance.

### 15.3. Backups

A backup plan includes:

- Database/metadata and configurations.
- Object storage/blobs/manifests/artifacts.
- TLS certificate references/CA configs (protect private keys separately).
- Robot/identity mappings and project policies (exclude secrets from unencrypted backups).
- Audit logs/scan results if recovery is required.
- Signing trust roots/public keys; private signing keys follow KMS/HSM policy.

Encrypt backups, restrict restore privileges, test restores, and document RPO/RTO. A backup holding data without matching keys/metadata may fail to restore the registry.

### 15.4. Replication and Disaster Recovery

Replication syncs content, yet may not sync all project policies, users, robot secrets, or retention settings. Verify destination authorization, digest parity, signature/SBOM presence, policy config, and network isolation. After failover, validate client endpoints, certificates, DNS, and credential trust.

### 15.5. Quotas and Abuse Resistance

Project quotas, upload size limits, rate limits, request timeouts, and resource limits stop a single team or attacker from exhausting storage or overloading the registry. Limits must not block valid releases; test in staging and monitor rejection metrics.

### 15.6. Restores Must Verify Integrity

Post-restore:

1. Verify registry health/DB consistency.
2. Check manifest/blob availability for known digests.
3. Compare digests against backup inventories.
4. Verify signature/SBOM/provenance references.
5. Check project roles/robot scopes/expiries.
6. Verify TLS and private CA trust from representative clients.
7. Test pull-only and push-only identities.
8. Confirm audit collectors and retention policies.

Never declare DR passed merely because the web UI loads.

## 16. Integrating the Registry Across the DevSecOps Chain

### 16.1. End-to-End Lifecycle

```mermaid
flowchart TD
  A["Source commit + review"]
  B["Isolated build + base-image pull"]
  C["Image config / Dockerfile / secret scan"]
  D["Push to quarantine project"]
  E["Scan digest + SBOM"]
  F["Provenance + signature verification"]
  G{"Release policy"}
  H["Remediate / hold"]
  I["Promote same digest"]
  J["Deploy by digest to Kubernetes"]
  K["Pull-only node identity"]
  L["Runtime security / monitoring"]
  M["Drift, audit and incident response"]
  A --> B --> C --> D --> E --> F --> G
  G -->|"Reject"| H
  G -->|"Approve"| I --> J --> K --> L --> M
```

### 16.2. Build Stage

- CI identity restricted to pushing into build/quarantine projects.
- Base images pulled from allowlisted projects/upstreams.
- Build secrets supplied via secret mounts/CI secret stores, never embedded in layers.
- Image config/user/capabilities and Dockerfile scanned.
- Build provenance links source commit, builder identity, and materials.
- Artifact digest recorded.

### 16.3. Validate Stage

- Vulnerability scan and risk-based policy thresholds.
- SBOM per digest/architecture.
- License/policy checks where required by the organization.
- Signature/provenance verification.
- Registry tag/immutability/quarantine policies.
- Exception owners/expiries for accepted risks.

### 16.4. Promotion Stage

- Promotion identity separate from CI builder.
- Approvals before writing into production projects.
- Same digest preserved across environments.
- Destination digest, signature, and attached artifacts verified.
- Never copy/paste robot credentials across environments.

### 16.5. Deployment Stage

- GitOps manifests pin digests.
- Kubernetes pull identity holds read/pull only.
- Secret scoped to same namespace or proper credential provider.
- Node/runtime TLS CA trust configured.
- Admission verifies signatures/policies where configured.
- Pod security controls and runtime monitoring remain separately required.

### 16.6. Operate Stage

- Audit push/pull/delete/admin/identity events.
- Monitor registry availability/storage/quotas/certificates.
- Re-scan images when vulnerability feeds update.
- Monitor tag immutability and image digest drift.
- Rotate/revoke unused or expired credentials.
- Run backup/restore/replication tests.
- Maintain incident response for compromised tokens/keys and artifact tampering.

### 16.7. Why Push and Pull on the Same Registry Do Not Share One Credential

A registry is a shared distribution service whose clients perform distinct actions. CI is a producer, Kubernetes nodes are consumers, scanners are readers, and signers are trust services. Least privilege assigns credentials by action, not by hostname. Sharing a single registry endpoint does not mean sharing a single identity.

## 17. Lab A — Designing Registry, Projects, and Permission Matrix

### 17.1. Objective

Lab A runs offline. Learners design a private registry for three teams (`orders`, `payments`, `platform`) across `dev`/`staging`/`prod` environments; no registry server required.

### 17.2. Synthetic Inputs

```text
Registry endpoint: registry.lab.example.invalid
Teams: orders, payments, platform
Environments: dev, staging, prod
Workloads:
  orders-api
  orders-worker
  payments-api
Base images:
  python-runtime
  distroless-runtime
Security services:
  scanner
  sbom-publisher
  signer
  promotion-bot
Clusters:
  orders-dev
  orders-prod
  payments-prod
```

### 17.3. Step A1 — Draw Project Layout

Design project names and repository placements, for example:

```text
platform-base/python-runtime
platform-base/distroless-runtime
orders-dev/orders-api
orders-dev/orders-worker
orders-staging/orders-api
orders-prod/orders-api
orders-prod/orders-worker
payments-prod/payments-api
security-tools/scanner
security-tools/policy-agent
```

If choosing a single project, prove equivalent project/repository permission separation is enforceable. If choosing a separate production registry instance, specify network/admin/storage/trust boundaries.

### 17.4. Step A2 — Identify Principals

Create an inventory:

- Human groups: `registry-admins`, `orders-developers`, `release-operators`.
- CI robots: `orders-ci-dev`, `payments-ci`.
- Scanners: `orders-scan`, `payments-scan`.
- Signer: `release-signer`.
- Promotion: `orders-promote`.
- Pull: `orders-prod-pull`, `payments-prod-pull`.
- Auditor: `registry-audit-reader`.

Every principal needs an owner, purpose, resource scope, actions, expiry, and storage location.

### 17.5. Step A3 — Write Allow/Deny Rules

Example:

| Principal | Allow | Deny |
|---|---|---|
| `orders-ci-dev` | Pull `platform-base`, push `orders-dev` | Push `payments`/`prod`, delete, admin |
| `orders-scan` | Pull `orders-dev` | Push/delete/project admin |
| `orders-promote` | Read `orders-staging`, promote to `orders-prod` | Change global settings, manage users |
| `orders-prod-pull` | Pull `orders-prod` | Push, delete, scan policy changes |
| `registry-audit-reader` | Read audit/config metadata | Push/pull image content/admin |

### 17.6. Step A4 — Threat Review

Answer:

1. If `orders-ci-dev` leaks, which images can be altered?
2. If `orders-prod-pull` leaks, which data can be read?
3. If a `registry-admins` account is compromised, which trust boundaries collapse?
4. If the signer is compromised while push tokens stay safe, what can an attacker do?
5. If the promotion bot holds delete access, why does blast radius expand?
6. Can one principal be revoked without halting all teams?

### 17.7. Deliverables

- Project/repository diagram.
- Principal × action × resource matrix.
- Exception list with owners/expiries.
- Positive/negative test cases.
- Credential lifecycle table.
- Assumptions regarding registry feature limitations.

### 17.8. Passing Criteria

No shared admin tokens, CI and pull identities separated, production receives no pushes from untrusted builds, delete privileges restricted, all principals assigned owners, and deny tests touch zero real data.

## 18. Lab B — Access-Control Tests on a Sandbox Registry

### 18.1. Preconditions

Lab B runs solely against a platform-provisioned sandbox registry whose projects/repositories hold synthetic images. If lacking a lab registry, use the synthetic result table in Section 18.6. Never run destructive tests or guess credentials.

### 18.2. Setup

Platform owner provisions:

- Private `orders-dev` and `orders-prod` projects.
- Robot `orders-ci-lab` with push access to `orders-dev`.
- Robot `orders-pull-lab` with pull-only access to `orders-prod`.
- Repository `orders-api` holding a synthetic image.
- Valid TLS certificate and CA trust on the lab client.
- Audit logging enabled and test window recorded.

Credentials pass through secret managers/secure channels; never paste them into lab files.

### 18.3. Positive Tests

With the CI robot in the sandbox:

1. Pull an approved base image from the allowlisted project if needed.
2. Push a unique test tag to `orders-dev`.
3. Read the manifest/digest of the pushed image.
4. Confirm registry audit logs the exact principal, repository, action, and result.

With the pull robot:

1. Pull a known digest from `orders-prod`.
2. Confirm the token grants read access only.
3. Confirm audit events record the principal and lab client source.

### 18.4. Negative Tests

With the CI robot:

- Push to `orders-prod` must be denied.
- Push to `payments-prod` must be denied.
- Delete repository/tag must be denied if out of scope.
- Create project/robot account must be denied.

With the pull robot:

- Push image must be denied.
- Pull `payments-prod` must be denied.
- Modify retention/immutability must be denied.
- Access admin UI/API must be denied.

Test denials against fixture repositories; never delete real images or overwrite release tags.

### 18.5. TLS Tests

Inside the client sandbox only, verify:

- Certificate chain and hostname are valid.
- Untrusted CA causes a handshake failure.
- Expired/wrong-SAN certificates are detected using simulated/test endpoints.
- Pulling works without disabling verification.
- Registry/token realm URLs use the exact hostname.

Never swap production certificates or stage man-in-the-middle attacks as part of the lab.

### 18.6. Expected Result Fixture

```text
Principal: orders-ci-lab
  push orders-dev/orders-api: ALLOW
  pull platform-base/python-runtime: ALLOW
  push orders-prod/orders-api: DENY
  push payments-prod/payments-api: DENY
  delete orders-dev/orders-api: DENY
  create project: DENY

Principal: orders-pull-lab
  pull orders-prod/orders-api@sha256:...: ALLOW
  push orders-prod/orders-api: DENY
  pull payments-prod/payments-api: DENY
  edit retention policy: DENY

TLS:
  trusted CA + correct SAN: PASS
  untrusted CA: REJECTED
  wrong hostname: REJECTED
```

This is an **expected fixture**, not output from a live registry. If the actual registry cannot separate a given action, record `NOT_SUPPORTED_BY_PRODUCT` and propose an alternate architectural/policy boundary.

### 18.7. Evidence to Store

- Registry product/version/config reference.
- Principal ID (no secret), scope, and permission snapshot.
- Test timestamp/client source.
- Operation/repository/digest and HTTP/registry outcome.
- Audit event ID.
- TLS certificate fingerprint/hostname/expiry (never the private key).
- Policy version and test owner.

### 18.8. Passing Criteria

Positive tests succeed only on the authorized project, negative tests are denied, TLS errors are caught, audit principal/action records correlate cleanly, zero credentials leak, and zero destructive tests occur outside the sandbox.

## 19. Lab C — Kubernetes Pull-Only Identity and Namespace Boundaries

### 19.1. Objective

Lab C demonstrates that Kubernetes pull credentials are narrowly scoped, consumed by kubelet/container runtime, and never mounted inside the app. Run solely within an owner-assigned sandbox namespace. Without a cluster, use fixtures and expected result tables.

### 19.2. Assumed Setup

```text
Registry: registry.lab.example.invalid
Project: orders-lab
Repository: orders-api
Robot: orders-pull-lab (pull/read only)
Kubernetes namespace: orders-lab
Secret name: orders-registry-pull
ServiceAccount: orders-runtime
Image: orders-api@sha256:SYNTHETIC_DIGEST
```

The robot secret must be provisioned and delivered through the lab's secret manager/secure channel. This document provides no token values or literal-password commands.

### 19.3. Step C1 — Verify Namespace and Read Permissions

With the assigned kubeconfig, query only required permissions:

```bash
kubectl auth can-i get pods -n orders-lab
kubectl auth can-i get serviceaccounts -n orders-lab
kubectl auth can-i get secrets -n orders-lab
```

If lacking permissions, stop querying; never use `cluster-admin` or borrow kubeconfigs. `get secrets` is unnecessary just to confirm the `imagePullSecret` name; the platform owner can provide sanitized metadata.

### 19.4. Step C2 — Secret Reference

The manifest references only the Secret without embedding credentials:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-private-image
  namespace: orders-lab
spec:
  serviceAccountName: orders-runtime
  imagePullSecrets:
    - name: orders-registry-pull
  containers:
    - name: app
      image: registry.lab.example.invalid/orders-lab/orders-api@sha256:SYNTHETIC_DIGEST
```

This is a fixture; do not deploy. The Secret and Pod must share the same namespace. Robot credentials permit pull/read only inside project `orders-lab`.

### 19.5. Step C3 — Inspect ServiceAccount

ServiceAccounts can carry `imagePullSecrets` references per Kubernetes semantics. Verify the persisted Pod and ServiceAccount. Never dump the Secret object; inspect name/type/namespace metadata within permissions, or ask the owner to report results.

### 19.6. Step C4 — Positive/Negative Tests

| Test | Expected |
|---|---|
| Sandbox Pod pulls approved digest | ALLOW |
| Pull image from `payments` project | DENY |
| Use same identity to push into `orders-lab` | DENY |
| Read registry admin settings | DENY |
| Pod in another namespace references `orders-lab` Secret | Invalid API validation/namespace reference |
| App container reads registry token via env/volume | Not mounted; FAIL if present |

Never create workloads with real images without an approved sandbox and authorization.

### 19.7. Step C5 — Verify Secret Handling

Safe evidence:

- Secret name/namespace/type, with zero `data` values.
- Pod `imagePullSecrets` reference.
- ServiceAccount reference if used.
- Registry robot permission snapshot.
- Audit pull event and principal mapping.
- Proof the app container has no registry token env/volume.
- Encryption-at-rest/RBAC/audit control references.

### 19.8. Step C6 — Common Errors

- Secret placed in the wrong namespace.
- Registry hostname in `.dockerconfigjson` mismatches image reference.
- Token expired or revoked.
- Robot lacks pull/read action.
- Node does not trust the private CA.
- Image digest missing or replication incomplete.
- Pull secret mounted into an app volume instead of `imagePullSecrets`.
- Precedence between kubelet credential provider and `imagePullSecret` misunderstood.

### 19.9. Passing Criteria

Pulls succeed in the authorized project, push/cross-project/admin actions are rejected, Secret never leaks to the app process, TLS is valid, and evidence contains zero credential material.

## 20. Lab D — Integrating Scan, SBOM, Signing, and Promotion

### 20.1. Objective

Lab D ties registry permissions to artifact trust. Learners take a synthetic digest, build scan/SBOM/signature evidence fixtures, and design promotion from dev to prod. No need to build/push production images.

### 20.2. Scenario

```text
Source: orders-api, protected commit 9f00... (fixture)
Build identity: orders-ci-dev
Build project: orders-dev
Image digest: sha256:IMAGE_DIGEST_FIXTURE
Scanner identity: orders-scan
Signer identity: release-signer
Promotion identity: orders-promote
Destination: orders-prod
Pull identity: orders-prod-pull
```

### 20.3. Step D1 — Verify Producer Permissions

CI build principal:

- Can push to `orders-dev/orders-api`.
- Can pull base images from `platform-base` if needed.
- Cannot push to `orders-prod`.
- Cannot delete repositories/tags.
- Cannot alter project/robot/retention policies.

The scanner reads images only and publishes scan results if needed. The signer must never share its private key with build runners.

### 20.4. Step D2 — Scan and SBOM

Fixture report:

```yaml
image:
  digest: "sha256:IMAGE_DIGEST_FIXTURE"
scan:
  scanner: "scanner-v1"
  database_updated_at: "2026-12-14T08:00:00Z"
  critical: 0
  high: 1
  policy: "high-remediation-sla"
  verdict: NEEDS_REVIEW
sbom:
  format: SPDX
  digest: "sha256:SBOM_DIGEST_FIXTURE"
  subject_digest: "sha256:IMAGE_DIGEST_FIXTURE"
  completeness: NEEDS_REVIEW
```

Finding counts/metadata are synthetic. `NEEDS_REVIEW` applies because one High finding lacks remediation/exception evidence; never auto-promote just because Critical is 0.

### 20.5. Step D3 — Provenance and Signature

Fixture:

```yaml
subject: "sha256:IMAGE_DIGEST_FIXTURE"
provenance:
  source: "git.example.invalid/orders/orders-api"
  commit: "9f00...FIXTURE"
  builder: "trusted-ci-orders"
  protected_workflow: true
signature:
  signer_identity: "release-signer"
  verification: PASS
trust_policy: "approved-builders-v1"
```

Verification must inspect real signer identity, issuer/claims, digest, and trust policy. A `verification: PASS` field inside a fixture is not a real signature.

### 20.6. Step D4 — Promotion Decision

Promote only when:

- Scan policy passes or an approved exception is active.
- SBOM binds to the exact digest.
- Provenance comes from a trusted workflow.
- Signature verifies against an approved trust root.
- Destination write permission belongs solely to the promotion bot.
- Post-promotion digest matches source digest.

If bytes change or a rebuild occurs, produce a new digest and re-scan/re-sign.

### 20.7. Step D5 — Negative Tests

- CI identity cannot write to production.
- Scanner cannot push images.
- Signer cannot alter project settings.
- Promotion bot cannot delete source artifacts.
- Pull identity cannot promote/push.
- Unsigned or wrong-signer artifacts cannot be promoted.
- SBOM subject digest differing from image digest must FAIL.
- Stale scan database must trigger NEEDS_REVIEW/FAIL per policy.

### 20.8. Deliverables

- Access matrix.
- Scan/SBOM/provenance/signature evidence records.
- `APPROVE`, `HOLD`, or `REJECT` decision with rationale.
- Destination digest verification plan.
- Exception record if the High finding receives a time-bound acceptance.

### 20.9. Passing Criteria

Artifact identified by digest; scanner/signer/promotion identities separated; all evidence bound to the exact subject; negative tests defined; never promote solely on tags or stale scan reports.

## 21. Lab E — Tabletop When a Robot Token or Registry Is Compromised

### 21.1. Scenario

```text
08:00  CI robot orders-ci-dev pushes digest A to orders-dev.
08:10  Security alert: same robot pushes an unexpected tag from unknown runner.
08:12  Registry audit shows denied push to orders-prod.
08:15  A new digest B appears in orders-dev under a mutable tag.
08:20  One staging deployment references the mutable tag.
08:25  Production uses a separate pull-only identity and digest pinning.
08:30  Registry admin sees a new robot account created without a change ticket.
```

This is a simulated tabletop. No real registry or real credentials exist.

### 21.2. Investigative Questions

1. Which robot token is likely compromised?
2. Which digests A/B were pushed, by which actor, and from which runner/source?
3. Did production deny controls function properly?
4. When did staging pull the mutable tag, and which digest is actually running?
5. Who created the new robot account, and using which admin identity?
6. Can one token be revoked without disrupting pull-only cluster identities?
7. Do signatures/provenance exist for digest B?
8. Are registry audit logs preserved in an independent collector?
9. Which tags/digests must be quarantined and what evidence preserved?
10. Which CI, signer, admin, or pull credentials must be rotated?

### 21.3. Containment Plan

- Suspend/disable the suspect CI robot identity under incident authority.
- Preserve registry audits, token issue/use metadata, and push/pull digest histories.
- Quarantine suspect digests/tags per policy without deleting forensic evidence.
- Pause related promotion and release workflows.
- Verify live staging/production runtime image IDs/digests.
- Review the unauthorized robot account creation and admin sessions.
- Rotate/reissue credentials by scope; leave unaffected pull identities separate.
- Rebuild/sign artifacts from trusted sources if needed.
- Allow admission/deployment solely for verified digests/signatures.

Never blindly delete entire repositories, revoke every cluster credential indiscriminately, or force rollouts before identifying which digests are actually running.

### 21.4. Recovery

1. Verify runner isolation and protected workflows.
2. Revoke/rotate tokens and delete unauthorized robot accounts upon approval.
3. Reconcile registry digest history against signed release inventories.
4. Verify signatures/provenance/SBOMs of replacement artifacts.
5. Promote approved digests.
6. Roll out with canary/availability controls.
7. Confirm pull-only identities hold zero push rights.
8. Audit alerts, secret leak sources, and credential expiries.

### 21.5. Sample Incident Record

```yaml
incident_id: REGISTRY-LAB-005
status: INVESTIGATING
suspect_identity: orders-ci-dev
confirmed_actions:
  - unexpected_push_to_orders-dev
  - denied_push_to_orders-prod
unknowns:
  - whether_staging_pulled_digest_b
  - whether_digest_b_was_signed
  - scope_of_new_robot_account
containment:
  - suspend_suspect_robot
  - freeze_promotion
  - preserve_registry_audit
  - verify_runtime_digests
evidence_owner: registry-security
approval: incident-commander
```

### 21.6. Passing Criteria

Distinguish confirmed from unknown, preserve evidence, scope containment to the right token/repository, never delete artifacts prior to preservation, check running digests, and recover with signed artifacts.

## 22. Fourteen Real-World Operational Scenarios

### Scenario A — CI Can Push Dev Images Yet Cannot Push Production

**Symptom:** CI robot pushes successfully to `orders-dev`, yet receives `denied` pushing to `orders-prod`.

**Analysis:** Expected behavior if the identity is scoped to push only to dev. Never upgrade to Project Admin just to silence the error.

**Action:** Verify principal, requested repository/action, audit event, and promotion flow. To release, use an approved promotion identity.

### Scenario B — Kubernetes Pull Fails with `unauthorized`

**Symptom:** Pod enters `ImagePullBackOff`; registry reports `unauthorized`.

**Analysis:** Could be wrong/expired token, secret hostname mismatch, credential provider not running, wrong auth challenge/realm, or TLS/proxy issue. `unauthorized` itself does not specify which role is missing.

**Action:** Inspect Pod events and auth sources, Secret namespace, expiry/issuer/audience, node CA trust, and registry audit logs. Never dump Secret data or grant admin.

### Scenario C — Registry Returns `denied` Despite Successful Docker Login

**Symptom:** Login succeeds, yet pulling `payments-prod/payment-api` is denied.

**Analysis:** Authentication succeeded while authorization lacked the repository action. This can be the expected least-privilege result.

**Action:** Check project/repository scope and permission matrix. Request expanded access only with approved business need/owner sign-off; never switch to admin.

### Scenario D — Shared Robot Token Leaks

**Symptom:** One CI token shared by 20 repositories appears in a job artifact.

**Analysis:** Poor attribution and containment scope; multiple actors may have read it.

**Action:** Revoke/rotate the token per incident plan, audit activity since exposure, identify pushed images/tags/digests, provision dedicated identities per trust boundary, and purge secrets from sources post-rotation.

### Scenario E — Pull-Only Token Can Push

**Symptom:** Access testing reveals a Kubernetes pull robot can push an image.

**Analysis:** Least-privilege requirement FAILS. Robot permissions may be over-scoped or the registry role bundles actions.

**Action:** Restrict permission/project scope, rotate credentials, and rerun negative tests. If the product cannot separate them, enforce project/registry boundaries or a credential broker.

### Scenario F — Private CA Certificate Not Trusted by Nodes

**Symptom:** CI runners pull cleanly while Kubernetes nodes report unknown authority certificate errors.

**Analysis:** CI trust stores and node runtime trust stores are distinct; placing a CA inside the app image does not enable kubelet pulls.

**Action:** Have the platform owner deploy the CA per node/runtime guidance, canary test, and verify hostname/SANs. Never enable insecure registries.

### Scenario G — Secret Found Inside a Docker Image Layer

**Symptom:** Secret scanner detects a credential in an older layer even though the Dockerfile deleted the file in a later layer.

**Analysis:** Deleting a file in a new layer does not purge bytes from prior layers in image history.

**Action:** Treat the credential as compromised, revoke/rotate, rebuild from clean layers, quarantine old digests, and inspect pull audits. Never simply delete a tag and declare the secret revoked.

### Scenario H — Mutable Tag Overwritten

**Symptom:** `release-1.2` previously pointed to digest A, now points to digest B.

**Analysis:** Mutable tag or missing/misconfigured immutability policy. Tag-based deployments could pull different bytes.

**Action:** Compare registry audits, digest history, runtime image IDs, and GitOps revisions; quarantine B if unapproved; pin digests and enforce release tag immutability.

### Scenario I — Scanner Uses CI's Push Token

**Symptom:** Scanner integration failed to connect, so the team shared the CI robot credential.

**Analysis:** Scanners need only pull/read and optionally scan-metadata write; image push is excess privilege.

**Action:** Identify exact API actions, provision a dedicated scanner identity or external report store, and never reuse push tokens.

### Scenario J — SBOM Subject Digest Mismatches Image

**Symptom:** SBOM is attached, yet `subject_digest` differs from the promoted image digest.

**Analysis:** The SBOM does not attest to the current image's components.

**Action:** Block promotion, regenerate the SBOM for the exact digest, check index/child manifest resolution and artifact associations.

### Scenario K — Signer Identity Suspected Compromised

**Symptom:** An image digest not built by the release workflow carries a valid signature from a trusted signer identity.

**Analysis:** The trust anchor/attestation path may have been abused; a mathematically valid signature does not mean an authorized build.

**Action:** Suspend the signer/identity under incident authority, preserve transparency/audit logs, inspect issuer/subject/claims, rotate trust policies if needed, and audit all artifacts signed within the window.

### Scenario L — Registry Retention Purges an Image Needed for Rollback

**Symptom:** An old production tag can no longer be pulled due to retention/GC.

**Analysis:** Retention policy omitted deployed digests/rollback windows or lacked replication/backups.

**Action:** Restore the artifact from verified backups/replicas, update keep rules for deployed releases, and test recovery. Never disable GC permanently.

### Scenario M — Registry Replication Succeeds Yet Project Policies Are Missing

**Symptom:** Image digest exists in the DR registry, yet pull robots receive `denied` or signature metadata is missing.

**Analysis:** Content replication does not automatically sync users, robot credentials, policies, or all metadata.

**Action:** Audit destination identities/permissions, signatures/SBOMs, policy sync, and TLS; run full DR tests rather than checking blob presence alone.

### Scenario N — Registry Audit Logs a Pull Burst

**Symptom:** A pull-only principal downloads hundreds of images rapidly.

**Analysis:** Could be scale-out/scanning/cache warmup or credential misuse; byte volume alone does not prove data theft.

**Action:** Correlate source nodes/runners, rollout/scale events, repositories/digests, owners, and business context; if anomalous, scope tokens, preserve audits, and restrict/rotate per incident plan.

### 22.1. Lessons from the Scenarios

Never raise privileges to silence errors. First separate authentication, authorization, TLS, artifact integrity, runtime pull, and storage/retention. A failing negative test proves a policy works—not a bug to bypass.

## 23. Fifteen Self-Assessment Exercises

### Exercise 1 — Drawing Trust Boundaries

Design a private registry for `orders`, `payments`, `platform` across dev/staging/prod. Diagram human, CI, scanner, signer, promotion, and Kubernetes pull identities; mark network, storage, admin-plane, and audit boundaries.

### Exercise 2 — Permission Matrix

Build a principal × repository × action matrix. Include at least 8 negative tests and 5 positive tests. Ensure CI push cannot delete or alter production policies and pull identities cannot push.

### Exercise 3 — Harbor Robot Accounts

Design robot accounts for CI, scanner, and Kubernetes pulls. Specify project scope, permission actions, expiry, secret store, last-used tracking, rotation, and revocation plans. Verify roles against Harbor version docs rather than guessing from role names.

### Exercise 4 — Registry Lacking Granular RBAC

A basic Distribution registry supports only simple authentication. Analyze why username/password lists cannot express least privilege. Propose an external token authorization service, gateway, or alternative registry product; list evidence needed to prove scoping.

### Exercise 5 — OIDC Trust Policy

Design a trust policy for a protected CI workflow: issuer, audience, subject, repo, branch/environment, TTL, and role. Define how untrusted fork PRs are prevented from obtaining production push/signing identities.

### Exercise 6 — TLS and Private CAs

A runner trusts the registry CA while Kubernetes nodes do not. Diagram the certificate chain, SANs, DNS, proxy, and node trust store. Write a rollout/rotation plan plus negative tests for wrong hostname and untrusted CA; never enable insecure mode.

### Exercise 7 — Secrets Lifecycle

A robot token appears in CI logs and Git history. Write a revoke/rotate plan, identify consumers, audit scope, downstream images, and cleanup across builds/caches; explain why deleting a newer commit is insufficient.

### Exercise 8 — Kubernetes Pull-Only

Design `imagePullSecrets`/ServiceAccount or a credential provider for namespace `orders-prod`. Cover Secret namespace scope, RBAC, encryption at rest, node CA trust, and tests proving the app cannot read registry credentials.

### Exercise 9 — Digests and Immutable Tags

A release tag shifted from digest A to B. Identify which Pods may be running each digest, audit evidence to collect, how to pin digests, immutability patterns, and rollback retention.

### Exercise 10 — Scan/SBOM

Scanner reports 1 High, 0 Critical; SBOM subject digest differs from the image. Decide `APPROVE`/`HOLD`/`REJECT`, document remediation SLAs, exception owner/expiry, and evidence for rescanning.

### Exercise 11 — Signing/Provenance

A digest holds a valid signature yet provenance comes from an untrusted workflow. Explain why signature alone is insufficient, which trust policy claims must be checked, and how to separate signer identity from the CI push robot.

### Exercise 12 — Promotion/Replication

Design promoting the exact same digest from dev → staging → prod, including post-copy verification, permissions, and approvals. Distinguish content-syncing replication from release-approved promotion.

### Exercise 13 — Audit/Monitoring

Specify 10 audit events to capture, 5 alerts, and 5 metrics. Explain how to protect audits from admin tampering and enforce privacy controls so tokens/passwords are never logged.

### Exercise 14 — Backup/DR

One registry lost its database while object storage survived; another lost object storage while the DB survived. Analyze why neither alone suffices for recovery; specify backup sets, RPO/RTO, and restore verification.

### Exercise 15 — Integrated Exercise

A SaaS company runs 3 clusters, 2 registry regions, 20 CI pipelines, Harbor, scanners, signers, GitOps, and digest-pinned workloads. Complete:

1. Project/repository layout.
2. Principal inventory and role scopes.
3. TLS/CA/DNS/private endpoint design.
4. Separation of push, scan, sign, promote, and pull robots.
5. CI secret management/workload identity integration.
6. Digest pinning, tag immutability, and retention.
7. Attaching scans, SBOMs, provenance, and signatures.
8. Kubernetes pull-only identities per namespace/cluster.
9. Positive/negative tests across all principals.
10. Auditing, alerts, quotas, replication, and backups.
11. Robot token compromise and tag overwrite drills.
12. Incident containment/recovery plans.
13. Evidence report with `PASS`/`FAIL`/`NEEDS_REVIEW`/`NOT_TESTED`.
14. Product limitations and compensating controls.
15. Risk acceptance and owner sign-off.

**Passing criteria:** Auditable design; separated admin/push/pull rights; zero secret leaks; digests and trust evidence linked end-to-end; verified negative tests; owned recovery/rotation. Never use production registries/clusters in exercises.

## 24. Private Registry Least-Privilege Acceptance Checklist

### 24.1. Ownership and Architecture

- [ ] Registry product/version/endpoint/region/owner inventoried.
- [ ] Project/repository layout reflects teams, environments, sensitivity, and trust boundaries.
- [ ] Production trust boundaries separated from untrusted builds.
- [ ] Admin plane, data plane, storage, token service, and metrics endpoints reviewed.
- [ ] Network ingress/egress/private DNS/firewalls and client access paths checked.
- [ ] Registry HA, capacity, quotas, RPO/RTO, and support model have owners.
- [ ] Projects have owners, consumer lists, data classifications, and incident contacts.

### 24.2. Identity and Authorization

- [ ] Human accounts use named SSO/MFA where platform supports it.
- [ ] No shared admin credentials in CI/Pods.
- [ ] CI push identities separated by trust boundary.
- [ ] Scanner identity is pull/read, lacking image push/delete if unneeded.
- [ ] Signer identity/keys separated from builders and registry admins.
- [ ] Promotion bot holds only required source-read/destination-promote scope.
- [ ] Kubernetes pull identities can pull/read only needed runtime repositories.
- [ ] Auditors read only required metadata/audits.
- [ ] Robot/service identities have owners, purposes, scopes, expiries, and last-used tracking.
- [ ] Project/repository scope and action granularity empirically tested.
- [ ] Delete/retention/project/user-management rights restricted.
- [ ] RBAC/robot permissions periodically reviewed and updated on team changes.

### 24.3. TLS and Networking

- [ ] Registry endpoints enforce HTTPS/TLS with accurate hostnames/SANs.
- [ ] Clients/nodes trust private CAs per runtime/platform.
- [ ] Certificate verification/insecure modes never disabled in production.
- [ ] Reverse proxies/token realms/forwarded headers trust-restricted.
- [ ] TLS private keys protected with a rotation plan.
- [ ] Admin UI/API/metrics/storage endpoints not publicly exposed outside policy.
- [ ] CI, scanners, and Kubernetes nodes have required routes without overly broad access.
- [ ] DNS/private endpoint ownership controlled.

### 24.4. Secrets and Credentials

- [ ] Robot tokens absent from Git/history, Dockerfiles, image layers, Helm values, or logs.
- [ ] CI secret stores/workload identities used per trust boundary.
- [ ] Credential helpers or approved secret stores protect developer logins.
- [ ] Kubernetes pull credentials never mounted into app containers.
- [ ] Pull Secrets reside in the same namespace as Pods and hold pull-only rights.
- [ ] Kubernetes Secrets enforce encryption at rest/RBAC/auditing per platform.
- [ ] No tokens in command history/arguments/debug traces.
- [ ] Expiry/rotation/revocation tested and inventoried.
- [ ] Credential consumers and revocation blast radius mapped.
- [ ] Secrets in builds/caches/artifacts scanned and remediated when detected.

### 24.5. Artifact Trust

- [ ] Images identified by digest; mutable tags never serve as sole release identities.
- [ ] Release tag immutability configured/tested if supported by registry.
- [ ] Scan results bind to digest, scanner version, and database timestamp.
- [ ] SBOM subject digest matches image digest.
- [ ] Provenance source/builder/workflow claims verified.
- [ ] Signature issuer/identity/trust root verified pre-promotion/deploy.
- [ ] Multi-arch index/child manifests scanned/verified appropriately.
- [ ] Quarantine projects block unapproved artifacts from production.
- [ ] Promotion preserves digests or triggers fresh scans/signing if rebuilt.
- [ ] Retention preserves deployed/rollback/forensic artifacts per policy.

### 24.6. Kubernetes Deployment

- [ ] Pod image references pin approved digests.
- [ ] Node/runtime TLS trust verified.
- [ ] Pull identities have no push/delete/admin rights.
- [ ] `ImagePullSecrets`/credential providers scoped by namespace/cluster.
- [ ] Pod ServiceAccounts distinguished from registry pull identities.
- [ ] Admission signature/policy verification covered by positive/negative tests where applied.
- [ ] Registry credentials never mounted into application processes.
- [ ] Pull errors classified across auth, authz, TLS, DNS, digest, and architecture.

### 24.7. Auditing, Monitoring, and Recovery

- [ ] Push/pull/delete/tag overwrites/project/robot/admin changes audited.
- [ ] Audits never log passwords, raw tokens, or private keys.
- [ ] Independent audit collectors with appropriate retention and integrity controls.
- [ ] Alerts configured for unexpected pushes, token use, admin changes, and disabled policies.
- [ ] Storage/latency/quota/replication/scanner/certificate/expiry metrics monitored.
- [ ] Backups include metadata, blobs, policies, evidence, with secrets protected separately.
- [ ] Restore tests verify digests, signatures, roles, TLS, and pull/push matrices.
- [ ] Incident runbooks cover revoke, quarantine, audit preservation, digest inventory, and recovery.

### 24.8. Test Evidence and Release Gate

- [ ] Positive tests verify authorized principal operations/resources.
- [ ] Negative tests verify cross-project push/pull, delete, admin, and retention denials.
- [ ] TLS tests cover trusted CA, wrong hostname, and untrusted CA fixtures.
- [ ] Token expiry/revocation tested.
- [ ] Secret leakage tests scoped clearly without logging secret values.
- [ ] Policy exceptions include owner/reason/expiry/compensating controls.
- [ ] Every finding logs principal/resource/action/result/time/policy version.
- [ ] Never mark PASS if registry features cannot prove permission separation.
- [ ] `NOT_TESTED`/`NEEDS_REVIEW` items assigned next owners and deadlines.

### 24.9. Final Verdicts

| Verdict | Criteria |
|---|---|
| **BLOCK** | Shared CI/admin tokens, production push from untrusted build, TLS verification disabled, write-capable pull identity, unsigned/unapproved digest |
| **NEEDS_REVIEW** | Registry cannot split actions, missing owner/expiry, audit gaps, scan/SBOM/provenance mismatch, untested DR |
| **CONDITIONAL_APPROVAL** | Exception with owner/expiry, compensating controls, and approved risk |
| **PASS_CONFIG** | Projects/roles/TLS/retention policies configured per scope |
| **PASS_AUTHZ** | Positive/negative access tests prove action scoping |
| **PASS_ARTIFACT** | Digest/scan/SBOM/signature/provenance/promotion verified |
| **PASS_RUNTIME** | Kubernetes node/Pod pull identity, TLS trust, and deployed digest verified |
| **PASS_OPERATIONAL** | Auditing/monitoring/rotation/backup/restore/incident processes operational |

Never roll `PASS_CONFIG` into `PASS_AUTHZ` without testing the access matrix. Never roll `PASS_AUTHZ` into `PASS_ARTIFACT` without checking digests and trust evidence. A release stays `NEEDS_REVIEW` if a critical control goes unobserved even when everything else passes.

## 25. Frequently Asked Questions

**1. Does a private registry automatically make images safe?**

No. Registries manage distribution and access; images still require scanning, SBOMs, signing, provenance, secure builds, and runtime controls.

**2. How do authentication and authorization differ?**

Authentication identifies the principal; authorization determines which actions that principal may perform on a specific repository/project.

**3. What does a successful login followed by a denied pull mean?**

The principal authenticated yet lacks pull/read scope for that repository; check policies and audit logs rather than granting admin.

**4. Why shouldn't CI and Kubernetes share the same token?**

CI needs push; runtime needs only pull. Separating tokens limits a compromised Pod from pushing rogue images.

**5. Does CI need delete permissions?**

Not by default. Cleanup/retention should run in a separate lifecycle job with approvals and auditing.

**6. How narrowly should robot accounts be scoped?**

To the smallest possible project/repository and actions, paired with owner, expiry, consumer inventory, and rotation. Granularity depends on registry product/version.

**7. Are Harbor Guest/Developer/Maintainer identical across every version?**

Never assume so. Check the permission matrix for your Harbor release and test real actions.

**8. Can a Harbor robot account be pull-only?**

Depends on product capabilities/version; assign pull/read actions exclusively where supported, then run a negative push test.

**9. Does Docker Distribution have built-in project RBAC like Harbor?**

Not by default. Basic registries typically need an external token authorization service/gateway or an enterprise management layer for granular authorization.

**10. Is a password in htpasswd least privilege?**

Not automatically. It authenticates users; authorization scoping depends on an auth/token service or gateway.

**11. Should admin credentials be used in CI to fix `denied` errors?**

No. Identify the exact missing action/repository and grant narrow access, or fix project boundaries.

**12. Should robot tokens expire?**

Yes where supported; expiries/rotations must align with automation and incident response rather than leaving unowned long-lived tokens.

**13. Can OIDC/workload identity always replace robot accounts?**

No. The registry, CI, and cloud platform must support federation and trust policies; otherwise use tightly governed robot credentials.

**14. Why are audience and issuer needed in OIDC trust?**

They bind tokens to a specific issuer/service; verify subject/claims/expiry as well to reject tokens from untrusted workflows.

**15. Can tokens be placed in Dockerfile `ARG`?**

No. Build args can surface in build metadata/caches/layers/logs depending on builders; use secret mounts/secret stores.

**16. Does `--password-stdin` make tokens completely safe?**

No. It keeps them off command lines, yet credential stores, shell/process memory, CI logs, and runner compromise remain risks.

**17. Does a valid TLS certificate prove a user may push?**

No. TLS authenticates the server and protects the channel; authorization is a separate control.

**18. Does adding a private CA inside an application image help Kubernetes pull it?**

No. Kubelet/container runtimes on the node perform pulls; node trust stores/runtime configs must be updated.

**19. Can TLS verification be disabled to fix `x509` errors?**

Not in production. Fix SANs, chains, expiry, private CA trust, and proxies/DNS.

**20. Which namespace must a Kubernetes `imagePullSecret` live in?**

The same namespace as the Pod referencing it; Secret scope does not grant cross-namespace references.

**21. Must an image pull Secret be mounted into the app container?**

No. Kubelet/container runtimes use the credential during image pulls; the app needs no registry password.

**22. Does Secret type `dockerconfigjson` guarantee pull-only access?**

No. It describes the format only; registry-side permissions attached to the credential determine push/pull rights.

**23. Is Kubernetes Secret Base64 encryption?**

No. You need encryption at rest, KMS integration where available, RBAC, auditing, and secure backups.

**24. Is a node's workload identity automatically used for image pulls?**

Not necessarily. Verify the exact credential provider/runtime flow; app runtime identity differs from kubelet pull identity.

**25. Is the `latest` tag safe for production?**

Never use it as an artifact identity. Pin digests; tags can move over time.

**26. Does a digest prove an image was signed?**

No. Digests identify content; signature verification requires trust roots, signer identities, and policies.

**27. Does an image signature guarantee source code safety?**

No. Signatures prove the digest was signed by an identity per trust model; provenance, source review, and security scanning remain essential.

**28. Does an SBOM prove zero CVEs?**

No. SBOMs inventory components; scanners/databases and remediation workflows evaluate vulnerabilities.

**29. Can scan results be attached to a tag?**

They can be indexed by tag, yet should bind to an exact digest so mutable tags never misapply old results to new images.

**30. Does a scanner need push permissions?**

Usually no. Scanners need pull/read; grant separate report/artifact publish permissions only if the integration strictly requires it.

**31. Should promotion rebuild the image?**

To keep scanned/signed artifacts intact, promote the exact same digest. Rebuilding produces a new digest requiring fresh scan/sign/provenance.

**32. Is replication the same as promotion?**

No. Replication syncs content; promotion is a release decision governed by policy/approval.

**33. Does tag immutability prevent image deletion?**

Not necessarily. Check delete permissions, retention policies, and admin controls separately.

**34. Can retention delete a currently running image?**

Depends on policy/implementation. Protect deployed digests/rollback windows and test retention rules in a sandbox.

**35. Should garbage collection be run manually in labs?**

No. It is an operational procedure affecting artifact availability; inspect only dry-run/preview modes or runbooks in sandboxes.

**36. What should registry audit logs record?**

Principal, source, timestamp, project/repository, action, digest/tag, result, identity changes, and admin policy changes; never log tokens/passwords.

**37. Does a pull burst prove image exfiltration?**

No. Correlate rollouts, scaling, scanners, source nodes/runners, repositories/digests, and business context.

**38. If a token leaks, is deleting the robot account sufficient?**

No. Revoke/rotate tokens, audit prior usage, identify pushed/pulled/deleted artifacts, verify deployed digests, and handle downstream impacts.

**39. Does a registry backup need only object storage?**

No. Both consistent metadata/DB/config and blobs are required, alongside necessary policies/evidence; protect secrets/keys separately.

**40. When can registry least privilege be declared achieved?**

When the identity/action/resource matrix passes positive/negative tests, TLS and secret lifecycles hold, artifacts are verified, Kubernetes is pull-only, audit/retention/recovery have evidence, and exceptions are approved.

## 26. References, Glossary, and Decision Templates

These references help cross-check API/permission models and semantics. Match versions to your actual registry, Kubernetes, Docker/containerd, Harbor, and CI platforms. Role names, robot permissions, token scopes, retention/immutability, credential providers, and signature integrations vary by release/configuration.

### 26.1. OCI Registries and Image Artifacts

- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): Registry HTTP API, manifests, blobs, auth challenges, and distribution behavior.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): Image manifests, configs, layers, indexes, and content digests.
- [OCI Artifact Guidance](https://github.com/opencontainers/image-spec/blob/main/manifest.md): Artifact manifests/media types and representing OCI content.
- [Docker Registry documentation](https://docs.docker.com/registry/): Self-hosted registry, TLS, authentication, and operational considerations.
- [Docker Registry token authentication](https://distribution.github.io/distribution/spec/auth/token/): Bearer token challenges, scopes, and the authorization service model.
- [Docker Registry configuration](https://distribution.github.io/distribution/about/configuration/): Distribution registry configuration reference; check exact release before applying.

### 26.2. Harbor and Managed Registries

- [Harbor documentation](https://goharbor.io/docs/): Projects, members, robot accounts, scanning, replication, retention, tag immutability, and operations.
- [Harbor GitHub repository](https://github.com/goharbor/harbor): Release notes, API/version changes, and implementation references.
- [Amazon Elastic Container Registry](https://docs.aws.amazon.com/AmazonECR/latest/userguide/what-is-ecr.html): Repository policies, IAM authorization, image scanning, and replication.
- [Azure Container Registry](https://learn.microsoft.com/azure/container-registry/): Registry roles, tokens, scope maps, networking, and private endpoints.
- [Google Artifact Registry](https://cloud.google.com/artifact-registry/docs): Repository IAM, authentication, image storage, and regional controls.

Managed registries have distinct role/IAM semantics. Consult each provider's official permission reference rather than copying Harbor role names directly onto cloud registries.

### 26.3. Kubernetes Pull Credentials and Security

- [Kubernetes — Pull an Image from a Private Registry](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/): `imagePullSecrets`, Secret types, and namespaces.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): ServiceAccounts, token projection, and workload identity.
- [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): Pod/container identities and runtime security settings.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Roles/ClusterRoles/Bindings and authorization scope.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): API audit policies/stages and evidence.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): Network isolation and CNI enforcement.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret objects, encryption at rest, and access protection.
- [Kubernetes — Kubelet Credential Provider](https://kubernetes.io/docs/tasks/administer-cluster/kubelet-credential-provider/): Dynamic registry credential provider configuration, version/support details.

### 26.4. Vulnerability Scanning, SBOM, and Signing

Scanner outputs, SBOMs, and signatures must bind to exact digests and trust identities. Tool versions/feed timestamps are part of the evidence.

### 26.5. CI/CD, Secrets, and Incident Response

- [Docker Build secrets](https://docs.docker.com/build/building/secrets/): BuildKit secret mounts and avoiding secrets in image layers.
- [Docker credential stores](https://docs.docker.com/reference/cli/docker/login/#credential-stores): Credential helpers and storage behavior.
- [GitHub Actions — OpenID Connect](https://docs.github.com/actions/security-for-github-actions/security-hardening-your-deployments/about-security-hardening-with-openid-connect): Workload identity federation concepts for CI.
- [GitLab — OIDC authentication](https://docs.gitlab.com/ci/secrets/id_token_authentication/): ID tokens for external services and trust policies.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final): Application container security guidance.
- [NIST SP 800-61](https://csrc.nist.gov/pubs/sp/800/61/): Incident handling guidance.
- [OWASP Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html): Docker daemon, image, and runtime hardening.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html): Kubernetes security controls and operational practices.

### 26.6. Glossary

| Term | Meaning |
|---|---|
| **OCI** | Open Container Initiative; image/runtime/distribution standards |
| **Registry** | Service storing and distributing OCI artifacts |
| **Project** | Grouping of repositories/permissions/ownership in certain registry products |
| **Repository** | Logical namespace storing images/artifacts by name |
| **Manifest** | Metadata linking configs/layers or child manifests |
| **Layer/blob** | Content stored by digest in a registry |
| **Tag** | Mutable reference name |
| **Digest** | Content hash uniquely identifying artifact bytes |
| **Authentication** | Identifying a principal |
| **Authorization** | Determining actions a principal may perform on a resource |
| **Robot account** | Machine/service identity with scoped credentials and permissions |
| **Scope** | Resource/action boundary of a token or principal |
| **Pull-only** | Identity holding read/pull rights only for needed artifacts |
| **Push** | Uploading manifests/blobs or publishing images/artifacts |
| **Promotion** | Decision advancing an approved artifact to the next environment/project |
| **Replication** | Syncing artifacts across registry instances/regions |
| **Pull-through cache** | Registry/cache proxy fetching artifacts from upstream |
| **ImagePullSecret** | Kubernetes Secret referenced by Pods so kubelet can pull private images |
| **Credential provider** | Component supplying dynamic registry credentials to kubelet/runtime |
| **OIDC federation** | Identity token trust between an issuer and a service/provider |
| **SBOM** | Software Bill of Materials, component/dependency inventory |
| **Provenance** | Evidence of source, builder, and how an artifact was created |
| **Signature** | Cryptographic signature bound to an artifact digest per trust model |
| **Immutable tag** | Tag blocked from overwrite by policy per registry capabilities |
| **Quarantine** | Area holding artifacts failing policy or under investigation |
| **Retention** | Policy keeping/purging tags/artifacts by time/criteria |
| **Garbage collection** | Reclaiming unreferenced blobs per registry semantics |
| **RPO/RTO** | Recovery Point Objective / Recovery Time Objective |
| **PASS_CONFIG** | Configuration verified against policy |
| **PASS_AUTHZ** | Positive/negative authorization tests passed |
| **PASS_ARTIFACT** | Digest/scan/SBOM/signature/provenance verified |
| **PASS_RUNTIME** | Runtime pull/deployed digest/identity verified |
| **NEEDS_REVIEW** | Missing evidence or unclear product capability |

### 26.7. Release Decision Template

```yaml
# DOCUMENTATION FIXTURE — không phải output của registry thật.
release_id: ORDERS-RELEASE-LAB-005
registry: registry.lab.example.invalid
source_project: orders-dev
destination_project: orders-prod
image:
  repository: orders-api
  digest: "sha256:APPROVED_DIGEST_PLACEHOLDER"
identities:
  builder: orders-ci-dev
  scanner: orders-scan
  signer: release-signer
  promoter: orders-promote
  runtime_pull: orders-prod-pull
authorization:
  ci_push_scope: PASS_AUTHZ
  ci_cannot_push_prod: PASS_AUTHZ
  pull_identity_cannot_push: PASS_AUTHZ
  scanner_cannot_push_image: PASS_AUTHZ
artifact:
  vulnerability_scan: NEEDS_REVIEW
  sbom_subject_matches_digest: PASS_ARTIFACT
  provenance: PASS_ARTIFACT
  signature: PASS_ARTIFACT
promotion:
  same_digest_verified: NOT_TESTED
deployment:
  kubernetes_pull_only: NOT_TESTED
decision: HOLD_PENDING_SCAN_AND_RUNTIME_EVIDENCE
owner: orders-release
```

Values are illustrative fixtures. `PASS_AUTHZ` does not grant live rights; `NOT_TESTED` items must be resolved prior to release if policy requires.

## Summary

**Configuring a private registry with least privilege means designing an identity and permission chain with clear boundaries.** Admins administer the registry; CI pushes to build projects; scanners read images; signers sign digests; promotion bots advance approved artifacts to production; Kubernetes nodes use pull-only identities. No single principal needs every privilege merely because components talk to the same registry hostname.

A trustworthy DevSecOps workflow progresses from **project/repository design → principal/action/resource scoping → SSO/robot/workload identities → TLS/private CAs → secret lifecycles → push/pull separation → scan/SBOM/signature/provenance → digest pinning/immutability → promotion → Kubernetes pull-only → auditing/retention/backup/incident response**. Each step demands positive/negative tests and evidence bound to digest/principal/version.

Success is not "Docker login worked" or "Pod pulled the image." Success means a CI token cannot push production; a pull token cannot push or read another project; a scanner cannot overwrite images; secrets never leak into apps; TLS is verified; deployed images match scanned/signed digests; audits are traceable; credentials rotate/revoke cleanly; and the registry recovers from backup. Where a registry product cannot express a boundary natively, document the limitation and implement compensating project/network/authorization layers instead of declaring least privilege without proof.
