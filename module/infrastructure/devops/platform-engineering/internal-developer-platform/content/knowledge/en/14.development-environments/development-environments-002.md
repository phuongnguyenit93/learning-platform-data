# Providing Local Development or Remote Workspace Options

## Learning Objectives

After this lesson, you can:

1. Distinguish **local development**, **local containerized development**, and **remote/cloud development workspaces**; recognize the strengths, limitations, and operational requirements of each model.
2. Select the right development model based on **project type, device specs, latency, offline capability, sensitive data, network requirements, and budget** rather than forcing a single choice on every developer.
3. Design self-service journeys to **create, connect, suspend, resume, rebuild, and delete** workspaces with quotas, lifecycle policies, and error handling.
4. Identify what must be standardized across local and remote environments: toolchains, repositories, lockfiles, environment configs, secrets, supporting services, policies, and test results.
5. Establish guardrails for **authentication, authorization, tenant isolation, networking, data, supply chain, and workspace lifecycle** in an Internal Developer Platform (IDP).
6. Propose metrics reflecting real-world experience such as **time-to-first-productive-task, bootstrap success, connect latency, reliability, utilization, and cost**.

## 1. The Problem: Developers Need the Right Place to Work, Not Just a VM

A new member of the Commerce team needs to modify **checkout-api**. They have a laptop powerful enough to run the API and PostgreSQL locally, but the corporate network only allows registry access after SSO login. Another colleague has an underpowered machine where running the frontend, worker, database, and test suite simultaneously overwhelms the system. An engineer working in a restricted data environment may not be allowed to download sensitive data to a personal device. Meanwhile, someone who travels frequently needs to run tests even with unstable Internet connectivity.

No single environment option fits everyone:

- **Local native:** install and run the toolchain directly on the user's machine.
- **Local container:** run tools and dev services inside containers on the local machine, with an editor or CLI attached.
- **Remote workspace:** provision a development environment on organizational or provider infrastructure, accessed by developers via browser/IDE/SSH under policy.

The platform's goal is to offer **selectable experiences that still comply with technical and security standards**. In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the Internal Developer Platform is built as an **internal product** where developers can create services, provision resources, and deploy via golden paths; the service catalog, templates, self-service APIs, guardrails, platform operations, and Developer Experience metrics work together as interconnected components. Development environment choice is a product decision that directly shapes delivery speed and quality.

**Principle:** standardize **input preconditions and expected outcomes**, rather than forcing everyone to use the same editor UI or the same server. Both a good local environment and a good remote workspace must enable a developer to **clone/open source, run tests, debug, submit pull requests, and reach supporting services** within their authorized scope.

## 2. Concepts to Distinguish Before Designing

| Concept | Essence | Example | Do Not Equate With |
|---|---|---|---|
| **Development environment** | Set of toolchains, configs, dependencies, and services to edit/test code | JDK, Gradle, test PostgreSQL | An isolated VM or container alone |
| **Workspace** | Active working session with source code, access rights, and state | Checkout workspace on branch feature-X | A repository or production service |
| **Workspace image** | Packaged toolset with a version | Image with Node, Java, and CLIs | Production application artifact |
| **Workspace instance** | Compute/storage resources allocated for a working session | Pod, container, or VM with CPU/RAM/disk | A component in the service catalog |
| **Persistent state** | Data that must survive restart/recreate | Unpushed source changes, policy-governed caches | Everything inside a container |
| **Ephemeral state** | State that can be recreated | Container processes, test DBs without real data | Project backups |
| **Preview environment** | Running application instance for review/testing | PR preview URL | An IDE/workspace for writing code |
| **Development sandbox** | Supporting resources provisioned with boundaries | Dev database, test queue, sandbox cloud account | Production or production access |

A remote workspace is **not automatically a preview environment**. A workspace is where developers edit and build code; a preview environment is where the application is deployed for others to inspect or test. The two can integrate, but they require separate lifecycles, permissions, quotas, and cleanup.

### 2.1. Control Plane and Data Plane

When building a remote workspace service, it helps to separate:

- **Control plane:** APIs and workflows that receive requests, authenticate, select profiles, enforce quotas/policies, provision and deprovision workspaces, and manage the state machine and audit trail.
- **Workspace data plane:** VMs/Pods/containers running the editor server, compilers, tests, and developer processes.
- **Data services:** source repos, registries, object storage, persistent volumes, secret brokers, and development databases or queues.
- **Connectivity plane:** IDE/browser/SSH access paths routed through a gateway with SSO, authorization, and session protection.

Not every layer must be a separate system. However, separating responsibilities prevents granting cluster admin permissions to a workspace running untrusted code across many repositories and users.

## 3. Choosing Local or Remote Based on Real Conditions

### 3.1. Decision Matrix

| Criterion | Local Native | Local Container | Remote Workspace |
|---|---|---|---|
| **Offline capability** | Good once dependency cache exists | Possible if images/deps are cached | Usually requires stable connectivity |
| **Hardware requirements** | Depends on toolchain and services | Needs RAM/CPU for container engine | Works with lower-spec client devices |
| **Editing speed / latency** | Direct on machine | Near-native; volumes/file watchers can lag | Depends on latency, IDE protocol, and region |
| **Toolchain consistency** | Needs version managers and scripts | Images provide stronger control | Centralized images/profiles, easier to govern |
| **Sensitive data** | Must manage endpoints and local storage | Still stored on user's machine | Data stays in controlled zones; must govern egress/clipboard/downloads |
| **Direct platform cost** | Mainly dev/endpoint support | Image registry/cache and support | Compute, disk, network, gateway, observability |
| **Cross-OS support** | High variance | Reduces variance, though ARM, filesystem, WSL remain | Centralized runtime; client/IDE still needs compatibility |
| **GPU or heavy workloads** | Limited by laptop | Limited by container host/GPU | Can provision high-spec profiles on demand |
| **Project isolation** | Processes / virtualenvs | Containers / networks / volumes | VMs / Pods / namespaces and isolation policies |
| **Idle cost** | Power and local resources | Minimal once containers stop | Can accrue if workspaces/storage are not suspended/deleted |
| **Central service dependency** | Low after bootstrap | Depends on registry for pull/rebuild | Higher: gateway, scheduler, storage, identity |

**Remote is not inherently more secure than local.** An over-privileged remote workspace mounting long-lived cloud credentials or exposing unauthenticated ports can be riskier than a well-managed local environment. Likewise, local is not inherently uncontrolled when laptops enforce disk encryption, endpoint management, short-lived credentials, and proper data policies.

### 3.2. Four Concrete Scenarios

**Scenario A — Lightweight Frontend and API:** a TypeScript frontend talking to a mock API or small sandbox runs efficiently locally via native tools or containers. Remote is mainly helpful when onboarding speed, policy, or hardware dictates it.

**Scenario B — Large Monorepo:** heavy builds, numerous supporting services, high RAM needs, or shared build caches. A remote workspace with clear resource profiles lowers personal hardware barriers, though you must measure clone times, warm caches, and editor latency.

**Scenario C — Restricted-Movement Data:** the organization restricts datasets to a specific network zone. A remote workspace placed inside the approved zone can satisfy this, provided egress, downloads, clipboard, logging, and dataset permissions are controlled. A workspace is never an automatic exemption from data security policies.

**Scenario D — Traveling / Offline Work:** users need to edit code, run unit tests, or review docs without continuous connectivity. A local workflow with dependency caching and synthetic data fits better than remote-only, while syncing source and secrets when back online.

### 3.3. Decide by Capability, Not Job Title

Instead of assigning "seniors use local, juniors use remote," the portal should explain **constraints and consequences**: how much CPU/RAM the project needs, whether restricted data boundaries apply, whether test suites are long-running, whether offline work is needed, and which profiles the organization offers.

For the same repo, both modes can be supported if they share a toolchain contract and test acceptance criteria. When remote-only is mandated for data reasons, explain clearly why local is restricted and provide a genuinely usable remote experience.

## 4. The Local Development Path: Minimal Yet Reproducible

A **local golden path** should let developers start without guessing versions, ports, databases, or permissions.

### 4.1. Minimum Contract Set

1. **Toolchain:** runtime, build tool, package manager, version policy, and install/verification paths.
2. **Dependencies:** manifest and lockfile or equivalent locking mechanism, supported registries, binary checksums.
3. **Scripts:** setup/doctor/run/test/build/reset with consistent semantics.
4. **Local services:** PostgreSQL, Redis, Kafka, mock servers, or test containers when needed.
5. **Configuration:** environment variables, non-sensitive sample values, schema validation.
6. **Identity:** SSO, dev-only credentials, and docs for requesting access to internal services.
7. **Host support:** Linux/macOS/Windows-WSL and x86_64/ARM64 explicitly marked as supported, best effort, or unsupported.
8. **Acceptance test:** clear criteria confirming the environment works: unit tests, an endpoint test, fixtures, or an integration smoke test.

**Key distinction:** local native may require installing compilers/SDKs on the host, while local containers run tools inside an image. In either model, source and dependencies must be reproducible rather than relying on mysterious global libraries on one engineer's laptop.

### 4.2. Example Environment Definition Using Dev Containers

A TypeScript API repository might include `.devcontainer/devcontainer.json`:

~~~json
{
  "name": "checkout-api-local",
  "image": "mcr.microsoft.com/devcontainers/typescript-node:1-22-bookworm",
  "postCreateCommand": "corepack enable && pnpm install --frozen-lockfile",
  "forwardPorts": [3000],
  "customizations": {
    "vscode": {
      "extensions": [
        "dbaeumer.vscode-eslint"
      ]
    }
  }
}
~~~

This is an **example configuration** showing how images, initialization commands, and IDE extensions are wired. Before real use, verify that the image exists, package manager/runtime match `package.json` and the lockfile, workspace paths are correct, and permissions and registry policies align. Tags can mutate; tightly governed environments can pin approved digests and use a dedicated upgrade process.

**Do not** embed production tokens in `postCreateCommand` or treat automatic dependency installation as safe without reviewing package sources and install scripts.

### 4.3. Supporting Services on the Developer Machine

If the API requires PostgreSQL for integration tests, a local Compose file can be used:

~~~yaml
services:
  postgres:
    image: postgres:16.6
    environment:
      POSTGRES_DB: app_local
      POSTGRES_USER: app_local
      POSTGRES_PASSWORD: local-example-only
    ports:
      - "127.0.0.1:55432:5432"
    volumes:
      - postgres_dev:/var/lib/postgresql/data

volumes:
  postgres_dev:
~~~

Version numbers and passwords illustrate a **personal development environment** only—never use them in production or shared services. Verify the image, control its source, and note that `docker compose down` normally preserves named volumes unless an explicit flag is passed. Data reset commands should require scope confirmation; never delete developer data volumes by default.

If the developer runs the app inside another Dev Container, `localhost` and port mappings must be explained per actual network topology. Never assume host addresses, service names, or networks behave identically across all execution modes.

### 4.4. Consistent Toolchains and Configuration Values

A project can support developers using different editors, but must prevent:

- Host Node runtime on one major version, container on a second, and CI on a third.
- Local installing packages with npm while CI checks a pnpm lockfile.
- Local pointing to a shared database while CI uses a different schema and docs omit the difference.
- Editor extensions silently formatting code differently from the CI formatter.

Pick one primary version source and add CI consistency checks whenever values must appear in multiple files. "Single source of truth" must be a **verifiable operational rule**, not just a slogan.

## 5. Remote Workspaces: Where Code Runs as a Self-Service Product

Remote workspaces can run on **dedicated VMs, containers/Pods on Kubernetes, or a managed remote development service**. Every option requires a **control plane** to provision and operate the lifecycle instead of manually creating machines and emailing connection details.

### 5.1. Reference Architecture

~~~mermaid
flowchart LR
    Dev["Developer / IDE / Browser"] --> GW["Access Gateway + SSO"]
    Portal["IDP Portal / Self-service API"] --> CP["Workspace Control Plane"]
    CP --> Policy["Policy + Quota + Image registry"]
    CP --> Sched["Scheduler / Provisioner"]
    Sched --> W1["Workspace instance A"]
    Sched --> W2["Workspace instance B"]
    GW --> W1
    GW --> W2
    W1 --> SCM["Git / Artifact registry"]
    W1 --> ST["Volume / Backup policy"]
    W1 --> Sandbox["Dev DB / Mock / Sandbox services"]
    W2 --> SCM
    CP --> Obs["Audit / Usage / Reliability telemetry"]
~~~

A real system may split or merge different blocks. The diagram **does not imply** every workspace can connect directly to every registry, dataset, or sandbox; each connection must follow appropriate identity, network, and policy rules.

### 5.2. Layers That Must Be Designed

| Layer | Key Decisions |
|---|---|
| **Workspace API** | Who can create workspaces, from which profiles/repos, quotas, TTLs, and idempotency |
| **Scheduling** | Regions, node pools, architectures, resource requests/limits, capacity |
| **Image/profile** | Toolchains, editor server, image provenance, patch cadence |
| **Storage** | Persistent home/workspace volumes, encryption, retention, backups, quotas |
| **Identity** | SSO, short-lived sessions, per-user/workspace identity, token revocation |
| **Network** | Gateway, HTTPS/SSH, DNS, egress, private service access, port forwarding |
| **Security isolation** | Process permissions, filesystem, container/VM boundaries, tenant separation |
| **Observability** | Workspace state, startup errors, resource usage, connection latency |
| **Operations** | Suspend/resume, resize, restart, rebuild, delete, incident handling |

### 5.3. VM, Pod, or Managed Workspace?

**VM-per-workspace** provides a stronger OS/kernel boundary under the VM model and can suit strict isolation requirements; startup time, image management, patching, and idle resource costs may be higher. **Container/Pod-per-workspace** typically provisions faster and uses resources efficiently when well managed, but requires careful runtime security, filesystem, network policy, admission, and tenant-boundary design. A **managed workspace service** reduces control-plane operational effort in exchange for vendor dependency, data-export constraints, storage geography, policy limits, and licensing cost.

No technology guarantees compliance on its own. Selection criteria should stem from your organization's threat model and data constraints, not just provisioning speed in a demo.

## 6. Workspace Lifecycle: Fast Creation, Accurate Suspension, Safe Deletion

A managed workspace needs an explicit state machine because provisioning operations are usually **asynchronous**. For example:

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating
    Validating --> Rejected: Missing permissions/quota/policy
    Validating --> Provisioning: Eligible
    Provisioning --> Starting
    Starting --> Ready: Smoke checks + gateway
    Starting --> Failed: Image/bootstrap/network error
    Failed --> Provisioning: Controlled retry
    Ready --> Idle: Inactive per policy
    Idle --> Suspended: Autosuspend
    Suspended --> Resuming: Developer reopens
    Resuming --> Ready: Restore + checks
    Ready --> Rebuilding: Change image/profile
    Rebuilding --> Ready: Verify environment
    Ready --> Deleting: Delete requested
    Suspended --> Deleting: TTL/owner request
    Deleting --> Deleted: Cleanup verified
    Deleted --> [*]
    Rejected --> [*]
~~~

These states and transitions are a **proposed model for an IDP**, not a default API of any vendor. In practice, extra states like `WAITING_FOR_CAPACITY`, `AUTH_EXPIRED`, `DEGRADED`, `MANUAL_REVIEW`, and `DELETE_FAILED` may be needed depending on architecture. Never report `READY` the moment the scheduler creates a Pod if the editor, source, permissions, and health checks are not yet usable.

### 6.1. Acceptance Criteria per Action

| Action | Success Condition | Errors to Distinguish |
|---|---|---|
| **Create** | Workspace has an ID, is provisioned and bootstrapped enough to connect | Invalid image, quota exhausted, out of capacity, registry timeout |
| **Connect** | Authenticated user can open an authorized editor/terminal | SSO, gateway, DNS, session, or network |
| **Suspend** | Processes stopped cleanly, persisted data handled | Failed to flush state, active jobs running, session policy |
| **Resume** | Workspace has usable editor and toolchain; key state preserved | Volume mount failure, image mismatch, expired secrets |
| **Rebuild** | New profile initializes cleanly; code/state per policy remains intact | Image build failure, dependency incompatibility |
| **Resize** | Resource allocation updated and recorded | Insufficient capacity, quota exceeded, restart required |
| **Delete** | Compute/network/credentials revoked and data handled per retention | Partial cleanup, pending volume/backup/legal hold |

### 6.2. Autosuspend and TTLs Must Be Transparent to Developers

A common pattern is **autosuspend after an inactivity window** and **deleting workspaces after prolonged disuse**. However, "idle" cannot rely solely on absence of keyboard activity, as a developer may be waiting on a long test suite or background build.

Idle detection can combine active IDE sessions, registered terminal processes, running jobs, resource utilization, and profile policies. Avoid falsely promising that "all running processes will stay intact" across a suspend or rebuild.

The portal should display expected suspend/delete times, which data is preserved, how to adjust policy legitimately, and where to request recovery. Choose cost-saving defaults while supporting valid exceptions for long-running tasks and preventing abuse.

### 6.3. Deleting a Workspace Does Not Delete the Repository

Deleting a workspace reclaims the development environment and non-retained data; the remote repository, service catalog Component, CI/CD pipelines, and production deployments are separate entities. The UI must clearly distinguish **Delete workspace** from **Delete repository**, **Remove catalog entity**, and **Deprovision resources** to prevent accidental destructive actions.

## 7. State Persistence, Caching, and Workspace Recovery

A remote workspace holds several distinct data layers:

| Layer | Examples | Sensible Policy |
|---|---|---|
| **Pushed source** | Git commits and branches on SCM | Git is the primary source of truth; backup/retention per SCM |
| **Unpushed source** | Modified files, local commits | Needs persistence or clear warnings before recreate/delete |
| **IDE settings** | Extensions, editor config, shell history | Explicitly choose what persists across rebuilds vs. regenerates |
| **Dependency caches** | npm/pnpm, Maven, Gradle, uv, Go caches | Scoped caching with quotas and refresh policies |
| **Build/test artifacts** | Binaries, coverage reports, logs | Can be ephemeral; export required artifacts |
| **Test data** | Sandbox DB, fixtures, object-store data | Dedicated data policy and TTL; do not assume backed up |
| **Credentials** | SSO tokens, cloud sessions, git credentials | Never persist long-term in images/volumes; rotate/revoke |
| **Audit/usage logs** | Operation events, resource usage | Retain per policy; avoid unnecessary collection of source/secrets |

### 7.1. Immutable, Regenerable, and Preserved Zones

A useful design pattern:

- **Image profile:** regenerable from approved versions/digests; never bake user state into images.
- **Workspace source volume:** stores the repo and unpushed state per policy; protected with encryption, access controls, and quotas.
- **Caches:** safe to clear/rebuild to reclaim space; limit cache poisoning and cross-tenant sharing.
- **External dev resources:** sandbox databases/queues managed separately with IDs and cleanup; never assume deleting a workspace cleans up external resources without explicit mapping.

**A persistent volume does not automatically equal a backup.** Decide RPO/RTO, snapshots, recovery options, and acceptable data loss per workspace type. If workspaces are designed as ephemeral, state clearly that developers must push commits or export state before deletion.

### 7.2. Safety During Rebuilds

Rebuilds happen when base images update, toolchains change, or environments break. You should:

1. Check branches for unpushed commits, unsaved state, and running processes.
2. Specify what will be wiped versus preserved; present appropriate choices.
3. Record the prior profile revision/image digest and a rollback path.
4. Provision new resources or update with checkpoints; never overwrite the wrong workspace volume.
5. Run smoke tests and verify editor, source, and credentials work.
6. On failure, report the true state and retry/rollback options; never display `READY` merely because a Pod started.

## 8. Identity, Access Control, and Protecting Remote Workspaces

This is non-negotiable: a remote workspace can execute code, access source, and sometimes reach internal resources. It must never be treated as a "dev-only" container granted blanket privileges.

### 8.1. Identity and Access Sessions

- **SSO/MFA** per organizational policy; authenticate users before provisioning workspaces or opening sessions.
- **Authorization** by user, project, repository, team, environment, and profile type—not just verifying a successful login.
- **Short-lived credentials** for Git, registries, and dev sandboxes; avoid mounting long-lived admin tokens into every workspace.
- **Revocation / session expiration** when an employee's account is disabled, group memberships change, a workspace is suspended/deleted, or a session is revoked.
- **Per-workspace identity** with narrow scope instead of one broad service account shared by all developers.
- **Audit** create/connect/resize/delete actions without arbitrarily logging clipboard/terminal contents or secrets.

Having read access to a Component in the catalog **does not automatically grant** permission to connect to its database, open private source, or deploy to production. Source systems must continue enforcing authorization.

### 8.2. Networking, Port Forwarding, and Egress

- Access gateways must use secure protocols, validate origins/sessions, and defend against unauthorized access.
- Preview ports for dev apps should be **private by default**, time-bound, tied to user identity, and revocable.
- Egress to registries/SCMs and internal APIs should follow allowlists or appropriate policies; block workspaces from accidentally hitting metadata services or control-plane credentials.
- DNS, proxies, private connectivity, and certificates need clear docs and doctor checks.
- For restricted data, control downloads, copy-paste, artifact exports, and storage policies per organizational rules; a single proxy does not close every data-exfiltration path.
- Isolation must account for boundaries **between different users' workspaces**, across projects/tenants, and between workspaces and the control plane.

### 8.3. Container/VM Hardening

| Risk | Applicable Guardrail |
|---|---|
| Privileged containers or host sockets | Avoid default privileged configs; admission policies, runtime isolation |
| Excessive root privileges | Run non-root where feasible, restrict Linux capabilities and filesystem permissions |
| Cluster/namespace API access | Dedicated service identity, least-privilege RBAC, never inject cluster-admin tokens |
| Malicious/vulnerable images | Trusted registries, signed/provenance images, scanning, reviewed updates |
| Untrusted extensions/IDE servers | Extension source policies, patching, and permission limits |
| Untrusted source checkouts | Never run repo scripts with platform privileges; inspect post-create hooks |
| Secrets lingering in volumes post-delete | Revoke and manage credential/data lifecycles per policy |
| Abandoned workspaces | Idle timeouts, TTLs, owners, quotas, alerts, and verified cleanup |

In particular, **code from repositories or dependencies may be untrusted**. Workspace processes should only carry privileges appropriate for the user and development task; never use control-plane privileges to execute project scripts.

### 8.4. Remote Workspaces Do Not Grant Production Access

Actions with side effects—provisioning cloud resources, applying IaC, deploying, or rolling back—must still go through **self-service APIs/CI/CD/GitOps** with dedicated policies, approvals where needed, and audits. A workspace is solely an environment for **writing and testing code**; never leave a dev terminal with default production admin access "for troubleshooting convenience."

## 9. Data, Storage Regions, and Team Collaboration

### 9.1. Data Residency and Privacy

Placing a workspace in a region near the user lowers editor latency, but if data is bound to specific storage regions, region selection must obey policy. Determine:

1. Where source code, volumes, caches, images, and audit logs reside.
2. Which registries, backups, or artifact stores replicate data.
3. Whether the workspace may access datasets/clusters under their data classification.
4. Encryption in transit and at rest, key management, and egress controls.
5. Data retention and deletion policies after the workspace lifecycle ends.

Never cite "the workspace runs on an internal cloud" as sufficient proof of legal and security compliance; verify actual data flows.

### 9.2. Per-User or Shared Workspaces?

**Per-user workspaces** are simpler in ownership, source edits, and permissions; they make the best default. **Shared workspaces** can help for pairing or workshops, but require view/edit permissions, handling Git branch collisions, terminal session controls, auditing, secret isolation, and deletion rules. Absent a clear requirement, prefer per-user workspaces and support collaborative editing via tools with dedicated access controls.

In both cases, **workspace owner** and **service owner** are distinct concepts. A developer may own a working session without having approval rights over changes to the checkout-api system.

### 9.3. Preventing "Remote-Only" from Becoming Vendor Lock-in

If environments exist solely inside a managed service, ensure:

- Source code is still pushed to an organization-managed SCM.
- Development profiles are described as code and versioned.
- Editor settings, required tools, and authorized data can be exported/restored.
- Recovery plans exist for provider outages or migrating regions/providers.
- Approved fallback scenarios exist, especially for projects that disallow local source/data downloads.

The goal is **workflow portability**, not necessarily migrating live VMs byte-for-byte between two platforms.

## 10. Connecting Environment Selection to the Service Catalog and Golden Paths

A repository may have a **Component entity** in the service catalog. The IDP uses Component metadata to suggest workspace profiles, but should not treat the Component name as a workspace identifier.

For example:

| Catalog / Project Data | What Can It Suggest? | What Still Needs Verification? |
|---|---|---|
| Component type and runtime | Node API, Java API, Python worker profiles | Does the profile support the project and local/remote targets? |
| Repository and module path | Branch/source to open the environment | Git permissions, canonical repo ID, token scope |
| Owner Group | Team policies and support contacts | Active group, user allowed to create team workspaces |
| Tags / service dependencies | Required dev DB, queue, mocks | Need real sandbox or mocks only? |
| Data classification | Local allowed or forced remote in restricted region | Data policy, approvals, and networking |
| CI/build contract | Run/test/build commands and toolchain | Lockfiles, image digests, CI parity |
| Environment health | Dashboard link for debugging | Runtime state timestamps and permissions |

### 10.1. Developer Journey with Two Options

~~~mermaid
flowchart TD
    Start["Open Component or select template in IDP"] --> C{"Is local allowed and feasible?"}
    C -->|Yes| Pick["Choose Local or Remote"]
    C -->|No| Reason["Show policy/device constraints and reason"]
    Reason --> Remote["Remote workspace profile"]
    Pick --> Local["Local setup / Dev Container"]
    Pick --> Remote
    Local --> Doctor["Doctor + Bootstrap + Smoke test"]
    Remote --> Provision["Create + Policy + Bootstrap"]
    Provision --> Doctor
    Doctor --> Ready{"Ready to work?"}
    Ready -->|Yes| Dev["Code / Test / Debug / PR"]
    Ready -->|No| Support["Specific error / Retry / Support"]
    Dev --> Pipeline["CI + Guardrails + Deploy workflow"]
~~~

If local is disallowed due to data residency, the portal must **explain the constraint and route the user to a supported remote profile** rather than showing a disabled button. If remote quota is exhausted, clearly show limits, queue options, or valid alternatives.

### 10.2. Creating a New Service from a Template

1. The developer chooses a project type (API, worker, frontend, IaC), repository, and owner.
2. The template generates descriptors, toolchain/lockfiles, scripts, tests, and docs.
3. The portal publishes supported development profiles; where appropriate, profiles are selected by risk and resource needs.
4. The developer can open the local setup guide or click **Create workspace**.
5. The control plane verifies identity, policy/quotas, repo access, and image sources.
6. Local/remote bootstrap runs smoke checks per project contract.
7. The portal shows links to the workspace, repo, docs, service catalog, CI, sandbox resources, and support.
8. When the developer opens a PR, CI applies the same toolchain contract; production deployment goes through a separate authorized workflow.

**Successful workspace creation** does not mean **successful service catalog registration**, nor does it mean **deployed**. These are three distinct lifecycles requiring separate statuses and error states.

## 11. Workspace Profile: Shared Contract for Local and Remote

Define a **development profile** for each project type, clear enough for local setup, remote images, and CI to run equivalent checks. A profile does not have to be a CRD or product API; it can start as YAML managed by the platform team.

### 11.1. Internal Profile Example

~~~yaml
# Custom schema for an IDP; not a built-in Backstage/Kubernetes API.
apiVersion: platform.example/v1
kind: DevelopmentProfile
metadata:
  name: node-api
  version: "2026.12"
spec:
  description: TypeScript API with PostgreSQL sandbox
  projectType: backend-api
  support:
    ownerGroup: group:default/platform-developer-experience
    documentation: https://example.org/platform/profiles/node-api
  toolchain:
    runtime: node
    versionPolicy: organization-approved-node-lts
    packageManager: pnpm
    requireCommittedLockfile: true
  commands:
    doctor: ./scripts/dev-doctor.sh
    setup: pnpm install --frozen-lockfile
    test: pnpm test
    build: pnpm build
  local:
    enabled: true
    supportedHosts:
      - linux-x86_64
      - macos-arm64
      - windows-wsl2
  remote:
    enabled: true
    imageRef: approved-node-api-image-digest-from-registry
    allowedResourceClasses:
      - small
      - medium
    defaultIdleSuspendMinutes: 30
    maxLifetimeHours: 168
  sandboxDependencies:
    - postgres
  policies:
    onlyApprovedRegistries: true
    productionCredentialsForbidden: true
    classifyDataBeforeProvision: true
~~~

Values for `imageRef`, `allowedResourceClasses`, `maxLifetimeHours`, and version numbers are **examples that must map to real policies**. `supportedHosts` should only be published after testing on those machines/OSes. If a project needs Kafka, GPUs, or a dedicated data region, profiles can extend under control rather than adding every dependency to every project.

### 11.2. Invariants to Verify

| Invariant | How to Verify |
|---|---|
| Environment matches source revision | Verified Git ref and module path; user authorized |
| Runtime and build tool supported | Doctor/CI checks against policy version |
| Dependencies resolved under control | Lockfile, approved registries, integrity checks |
| No hardcoded secrets | Scan images, repos, and credential-delivery paths |
| Test/build commands yield meaningful results | Run profile smoke tests |
| Supporting services match environment | Sandbox ID, network scope, fixtures, TTL |
| Remote image has provenance | Registry, digest, build attestations per policy |
| Profile has an operational owner | Contacts, docs, issue channel, upgrade support |

The goal is not forcing every developer onto the same editor. One person may use VS Code while another uses JetBrains or a terminal, yet **the same toolchain contract and build/test quality** still hold. If a remote IDE option is not yet supported by the platform, announce that clearly instead of assuming compatibility.

## 12. Designing Self-Service APIs for Remote Workspaces

When a developer clicks **Create workspace**, the action usually involves scheduling and image pulls, so design an **asynchronous API**. Accepting the request must never be confused with the workspace being ready.

### 12.1. Example Creation Request

This is a **hypothetical HTTP contract built by an IDP**, not a standard endpoint of Backstage or a remote IDE vendor:

~~~http
POST /platform/v1/workspaces
Authorization: Bearer <short-lived-user-token>
Idempotency-Key: workspace-request-unique-id
Content-Type: application/json

{
  "catalogRef": "component:default/checkout-api",
  "repository": {
    "provider": "company-scm",
    "repositoryId": "repository-415",
    "ref": "refs/heads/feature/checkout-validation",
    "modulePath": "services/checkout"
  },
  "profile": {
    "name": "node-api",
    "version": "2026.12"
  },
  "resourceClass": "medium",
  "region": "approved-region-a",
  "mode": "remote",
  "requestedLifetimeHours": 24
}
~~~

The backend must verify that **the user is authorized for the repository, team, profile, region, and resource class**, alongside quotas and data classification. Never trust a client-supplied `catalogRef` to infer Git or infrastructure permissions. `Idempotency-Key` prevents accidental duplicate workspace creation on retries, while server-side concurrency/quota logic remains necessary.

### 12.2. Asynchronous Response

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operationId": "op-workspace-217",
  "workspaceId": "workspace-983",
  "state": "PROVISIONING",
  "statusUrl": "/platform/v1/workspaces/workspace-983",
  "message": "Workspace accepted for provisioning; not yet ready to connect"
}
~~~

A subsequent status query might return:

~~~json
{
  "workspaceId": "workspace-983",
  "ownerPrincipal": "user:default/developer-example",
  "catalogRef": "component:default/checkout-api",
  "profile": "node-api@2026.12",
  "state": "READY",
  "resourceClass": "medium",
  "region": "approved-region-a",
  "createdAt": "2026-12-01T08:00:00Z",
  "readyAt": "2026-12-01T08:03:20Z",
  "idleSuspendAt": "2026-12-01T10:30:00Z",
  "expiresAt": "2026-12-02T08:00:00Z",
  "connect": {
    "method": "browser-ide",
    "url": "https://workspace.example.org/w/workspace-983"
  }
}
~~~

**Data and timestamps are illustrative only.** The URL must be protected by authentication and authorization checks at connection time—not treated as a "secret URL" anyone with the link can enter. Never return long-lived access tokens in the JSON response. If a workspace is suspended or deleted, the connection endpoint must reject stale sessions.

### 12.3. Subsequent Actions

An API design might include:

| Action | Example Method | Required Checks |
|---|---|---|
| Create | `POST /workspaces` | Auth, repo, profile, quota, network/data policy |
| Get status | `GET /workspaces/{id}` | Caller authorized to view workspace |
| Suspend | `POST /workspaces/{id}:suspend` | Owner/policy, running job and data state |
| Resume | `POST /workspaces/{id}:resume` | Auth, quota/capacity, image, volume, secrets |
| Rebuild | `POST /workspaces/{id}:rebuild` | Profile version, unpushed data, rollback |
| Resize | `POST /workspaces/{id}:resize` | Permissions, quota, cost, and platform limits |
| Delete | `DELETE /workspaces/{id}` | Identity, retention, legal hold, cleanup plan |

These are **illustrative routes**, not guaranteed in any specific product. All significant side effects must include an **operation ID, step-by-step state, idempotency or equivalent deduplication, and audit logging**. Require confirmation when deleting a workspace that contains unpushed files.

### 12.4. Clear User Error Paths

Example of a creation request rejected due to quota:

~~~json
{
  "error": {
    "code": "WORKSPACE_QUOTA_EXCEEDED",
    "message": "You are using all allowed concurrent workspaces",
    "retryable": false,
    "remediation": "Suspend or delete an unused workspace, or request an appropriate quota increase"
  }
}
~~~

Do not return generic `500 Internal Error` responses for policy denials, quota exhaustion, image pull failures, or registry outages. Distinguish **user-fixable errors**, **platform-actionable errors**, and **transient retryable errors**. Never expose unauthorized secret resource names in error messages.

## 13. Resource Profiles, Quotas, and Provisioning Schedules

Remote workspaces carry **real costs and capacity limits**. Without limits, one team can spin up hundreds of idle workspaces; with overly tight limits, developers cannot run tests.

### 13.1. Reference Resource Classes

| Class | CPU | RAM | Target Storage | Suitable For |
|---|---:|---:|---|---|
| **Small** | 2 vCPU | 4 GiB | 15 GiB workspace | Lightweight frontend/API |
| **Medium** | 4 vCPU | 8 GiB | 30 GiB workspace | Backend, basic integration tests |
| **Large** | 8 vCPU | 16 GiB | 60 GiB workspace | Monorepos or heavy builds |
| **Specialized** | Per GPU/compute need | Per profile | Per dataset policy | Data/ML or specialized native builds |

Numbers **only illustrate a tiered model**; they are not minimum specs for all applications. CPU requests/limits, persistent storage, bursting, and overcommit must account for host capabilities, test workloads, contention, and target SLOs. The allocator and scheduler may not always fulfill new requests immediately.

### 13.2. Recommended Limits

- Number of **active**, **suspended**, and total workspaces per user/team.
- CPU/RAM/storage quotas by resource class and project/team.
- **Maximum lifetime** and idle suspend timeouts per profile, with owner-backed exceptions.
- Cap on environments allowed to access sensitive datasets.
- Lifetime limits on public/private preview ports and network egress.
- Limits on concurrent builds, downloads, and artifact caches if they impact cluster stability.
- Correlation between workspaces and **sandbox resources** to avoid orphaned databases or queues.

**Quotas are not just about cost**: they also protect fair multi-team access to platform capacity. When capacity is exhausted, define queueing, rejection, or alternative-profile prompts; never spin up workspaces in disallowed data regions just to respond faster.

### 13.3. Illustrative Cost Estimate

Assume compute for a workspace costs **0.20 currency units/hour** (hypothetical figure, not vendor pricing):

~~~text
Workspace used 8 hours/day for 20 days:
  8 × 20 × 0.20 = 32 currency units

Workspace running continuously for 30 days:
  24 × 30 × 0.20 = 144 currency units
~~~

If autosuspend stops most compute when idle, the difference can be substantial. However, **storage, snapshots, egress, gateways, caches, licenses, idle reservations, and capacity provisioning** carry their own costs. Do not assume autosuspend reduces total cost strictly in the 144/32 ratio.

### 13.4. Cost Visibility and Fairness

The portal can show resource class, quota, and an **estimate based on an internal rate card** before creation, then track actual usage by team/project. Specialized profiles or long-running requests can require approval and offer guidance on adjusting settings.

Do not discourage developers from using tools via complex billing tables or hidden fees. Product value lies in **enabling productive work within a managed budget**, not simply driving compute spend to zero.

## 14. Development Performance: Measure Perceived Speed Properly

A remote environment might bootstrap fast yet feel sluggish while typing; local might edit instantly yet take hours to install dependencies. Measure across the **full journey**.

### 14.1. Latency Breakdown

| Stage | Signal to Measure | Common Causes |
|---|---|---|
| Request → allocation | Time until scheduler allocates resources | Insufficient capacity, quota, policy review |
| Allocation → bootstrap | Time to pull image, mount volume, clone repo | Large image, registry, DNS, storage |
| Bootstrap → ready | Time to install deps, run doctor, launch editor | Lockfile, package mirror, post-create script |
| Ready → connected | Time for user to connect and interact | Gateway, SSO, browser/IDE, network latency |
| File edit/save | Keystroke latency, file save, file watcher speed | Remote protocol, storage IOPS, CPU saturation |
| Build/test loop | Compile/test duration after a small edit | Cache, CPU/RAM, dependency services, CI parity |
| Resume → productive | Recovery time after suspend | Volumes, credential refresh, image pulls |

Do not optimize `time-to-pod-running` alone. A workspace with a running container that cannot open a terminal or reach a registry is not yet usable for work.

### 14.2. Prebuilds and Caching

To shorten creation time, the platform can **prebuild images** containing toolchains and safe profile dependencies. As the repo changes, prebuilds can rebuild from approved commits. Distinguish:

- **Base profile image:** runtime, compiler, IDE server, and common tools.
- **Project-specific layer/cache:** lockfile-matched dependencies, test tools, regenerable artifacts.
- **User-specific state:** repository branches, unpushed files, personal settings.

Never put secrets or personal data into shared base images/prebuilds. Never share writable caches across tenants without anti-leakage and cache-poisoning safeguards.

### 14.3. Editor Protocols and Connection Quality

Remote IDEs depend on the network, so account for:

- User region and round-trip latency to the workspace.
- Packet loss and reconnection resilience without losing unsaved edits.
- Stability of interactive terminals, debuggers, port forwarding, and file watchers.
- Handling laptop sleep or VPN network transitions.
- Automatic session credential refresh and revocation on logout.

A geographically distributed organization may need multiple workspace regions. **Selecting the nearest region for latency** must honor data residency rules and SCM/registry connectivity—never automatically fail over to a disallowed region.

## 15. Collaboration and Branch/PR-Scoped Environments

A developer workspace may be launched:

1. **From a Component in the service catalog:** opening the repository with its verified default profile.
2. **From a branch/PR:** convenient for reviewing and fixing a specific change.
3. **From a new template:** serving the service-creation golden path before catalog registration.
4. **From an issue or incident:** creating a reproduction environment with synthetic data, never copying production data directly.

### 15.1. Considerations for PR-Attached Workspaces

- Check out the exact authorized branch/ref or commit SHA; never execute untrusted PR code with broad privileges.
- If the PR updates while the workspace is open, let the developer choose pull/rebase; never overwrite uncommitted files.
- Preview environments and workspaces must not share production tokens; previews have their own TTLs and access rules.
- When a PR closes/merges, offer to archive/delete the workspace after checking for unpushed files and local commits.
- Reviewers do not gain repo write permissions or access to the author's secrets simply by viewing a PR.

### 15.2. "Open in Local" and "Open in Remote"

From the same Component page, the IDP can offer two paths:

**Open locally** provides bootstrap commands and instructions, toolchain requirements, and access steps, using canonical repo IDs/paths rather than unverified copy-pasted URLs.

**Open remote workspace** creates or opens a workspace for the user, project, branch, profile, resource class, and region. If a workspace already exists for the same branch, the portal can **suggest reusing it** instead of provisioning another; users should clearly understand the choice so active sessions are not overwritten.

Never promise "runs with one click" if the repo requires approval-gated dependencies or unprovisioned sandboxes. Show real status, remediation steps, and ownership per stage.

## 16. Observing and Operating the Workspace Service

Remote workspaces are a **continuously operated platform service**. Monitor both infrastructure health and developer outcomes.

### 16.1. Recommended Operational Signals

| Signal Group | Examples | Owner |
|---|---|---|
| **Control-plane health** | API error rate, create/status latency, queue backlog | Platform operations |
| **Provisioning** | Image pull failures, allocation wait times, bootstrap failures | Workspace platform |
| **Connectivity** | SSO/gateway errors, session drops, reconnects | Identity/network/platform |
| **Capacity** | CPU/RAM/storage pressure, quota rejections | Capacity owner |
| **Workspace lifecycle** | Suspended, failed resumes, stuck deletions, orphaned volumes | Workspace operations |
| **Security** | Policy denials, privilege escalation attempts, anomalous egress | Security/platform |
| **Data protection** | Backup/restore failures, retention violations | Storage/security |
| **Developer experience** | Setup time, task completion, support tickets | Platform product owner |

Never log full source code, terminal history, or keystrokes to "measure productivity." Telemetry should suffice for diagnosis while respecting data classification, retention limits, and access controls. Even queries containing private repository or branch names can be sensitive.

### 16.2. SLOs Should Align with User Actions

For example, an internal goal for a pilot profile might be: **95% of valid workspace creation requests reach READY within an agreed startup threshold**, measured per project type/region and separating cold starts from warm starts. This is an **example of how to structure an SLO**, not an industry benchmark; measure baselines before picking targets.

"Pod Running" rates can look high while a broken gateway prevents anyone from connecting. Track **ready-and-connectable** and **first test successful** alongside API/scheduler health.

### 16.3. Ownership and Support

Clarify responsibilities:

- **Platform team** maintains the workspace control plane, gateway, base images, default profiles, lifecycle, monitoring, and service SLAs.
- **Service owner** maintains project-specific scripts, dependencies, run commands, source code, fixtures, and integration test logic.
- **Identity/security team** maintains SSO, data policies, IAM, access grants, and audits.
- **Infrastructure/storage owner** maintains capacity, backups, regions, and underlying infrastructure.

Developers should know **which layer owns an error** instead of being bounced across support teams without an incident code or context.

## 17. Runbooks for Common Failures

### 17.1. Cannot Create Workspace Due to Quota/Capacity

**Signal:** request returns `QUOTA_EXCEEDED` or workspace stays in `WAITING_FOR_CAPACITY`.

**Response:**

1. Check user/team quotas, active/suspended workspace counts, and resource class.
2. If quota is exhausted, suggest suspending/deleting unused workspaces or requesting an owner-approved quota increase.
3. If shared capacity is exhausted, show queue position and allowed alternative profiles/regions; never bypass data residency.
4. If the control plane is failing, log an incident and alert platform operations.
5. Verify retries with the same idempotency key do not create duplicate workspaces.

**Do not:** execute requests under admin credentials or spill over into a production cluster just to find capacity.

### 17.2. Workspace Running but IDE Cannot Connect

**Signal:** scheduler reports Pod/VM running, yet the portal cannot open the editor.

**Response:**

1. Distinguish gateway DNS/TLS, SSO/session, authorization, and IDE server startup issues.
2. Probe at the editor/terminal layer rather than relying solely on container status.
3. Inspect secret-redacted workspace logs, volume mount states, and network policies.
4. For recoverable errors, retry connection or restart the workspace per policy while preserving unpushed source.
5. Report `DEGRADED` or `NOT_CONNECTABLE`—never display a misleading READY state.

**Do not:** open an unauthenticated public IDE port as a quick fix.

### 17.3. Resume Succeeds but Source or Dependencies Are Missing

**Signal:** workspace restarts, but unpushed branches, extension configs, or caches disappeared.

**Response:**

1. Check the profile's persistence policy and confirm the volume attached matches the workspace ID.
2. Separate data **required to persist** (unpushed source per contract) from regenerable caches.
3. Check supported snapshots/backups without assuming every volume is backed up.
4. If recovery is needed, restore per storage procedures while verifying ownership and permissions.
5. Update UI messaging and docs on what is lost during suspend, rebuild, and delete.

**Do not:** overwrite another volume or re-clone over unpushed data without verification.

### 17.4. Dependency Install Fails Locally but Succeeds Remotely

**Signal:** devcontainer or remote image builds succeed, while local native setup fails.

**Response:**

1. Run `doctor` and collect profile/runtime/tool versions and OS/architecture (no secrets).
2. Compare lockfiles, registry mirrors/proxies, native dependencies, and certificates.
3. Check the supported host matrix; if the host is unsupported, recommend local container or remote profiles.
4. Update docs/scripts so future runs catch the mismatch clearly; avoid telling developers to install unmanaged global packages.
5. If an exception is required, attach an owner, expiration date, and regression test.

### 17.5. Workspace Deleted but Still Accruing Costs

**Signal:** control plane reports `DELETED`, yet cloud inventory still shows disks, load balancers, volumes, or sandbox databases.

**Response:**

1. Trace workspace ID to external resource IDs and operation audit logs.
2. Distinguish resources held under valid retention policies from **orphaned resources** left by failed cleanup.
3. Run reconciliation/garbage collection with dry-run, proper permissions, and identity verification.
4. Revoke active network routes and credentials; delete expired resources per policy.
5. Close the operation only after cleanup/retention is verified; alert if exceeding SLAs.

**Do not:** delete by matching similar name prefixes without verifying workspace–resource ownership; this risks wiping another team's data.

## 18. Metrics for Developer Experience and Resource Efficiency

| Metric | Suggested Definition | Question Answered |
|---|---|---|
| **Time to first productive task** | From choosing an environment to first passing test or code edit | How fast can developers start working? |
| **Local bootstrap success rate** | Local setups passing smoke test / valid setup attempts by project type & OS | Is local setup reliable? |
| **Remote ready-to-connect rate** | Workspaces created and successfully connected / valid requests | Is remote actually usable? |
| **Provisioning latency P50/P95** | From create accepted to READY | Is backend provisioning fast and predictable? |
| **Resume-to-productive latency** | From resume request to first runnable task | Is autosuspend disruptive? |
| **Workspace session reliability** | Sessions without unexpected connection drops in period | Are connections stable? |
| **Resource utilization** | Actual CPU/RAM/storage usage over time / provisioned capacity | Are we overprovisioning? |
| **Idle cost ratio** | Cost of idle workspaces / total workspace cost | Are suspend and cleanup effective? |
| **Orphaned resource rate** | Post-delete resources remaining against policy / resources due for cleanup | Is the lifecycle safe? |
| **Workspace support ticket rate** | Environment tickets / active developers or workspaces | Is support overloaded? |
| **Mode adoption** | Developer split across local/remote by segment | Do options fit real demand? |
| **Developer task completion** | Assigned usability test tasks completed / total tasks | Does the environment deliver real value? |
| **Security policy violations** | Violations detected in tests, reviews, or scoped alerts | Are guardrails working? |

### 18.1. Quantitative Example

In a hypothetical pilot, **50 valid remote workspace requests** are accepted. **43 sessions** reach READY and connect the IDE within the target threshold; **4 sessions** connect successfully after the threshold; **3 sessions** fail. Then:

~~~text
Ready + connect within target = 43 / 50 = 86%
Eventually connected         = 47 / 50 = 94%
Failed sessions              =  3 / 50 =  6%
~~~

These three metrics answer different questions. Measuring only "resources provisioned" can inflate reported success rates. Clearly document how **user cancellations**, policy denials, quota rejections, and system failures are classified in the denominator, and avoid changing definitions between reports.

### 18.2. Slice Before Drawing Conclusions

Break down metrics by **project type, local/remote, OS/architecture, profile version, region, resource class, network, and user group**. Average setup times can hide Windows/WSL users or remote regions experiencing multi-fold delays.

Beyond telemetry, run **task-based usability tests**: give a new developer a "clone → run tests → fix bug → open PR" task and observe whether they need help from the platform team. High command volume alone does not prove higher developer productivity.

### 18.3. Do Not Optimize Cost by Ruining Experience

A 5-minute autosuspend saves compute but forces users to wait for resume between code reviews. Undersized workspace classes save RAM while severely inflating build times. Track **cost per productive workspace hour** alongside **time-to-productive-task** and user feedback to find the right balance.

## 19. Roadmap for Implementing Local/Remote Options in an IDP

A platform team can follow this sequence:

1. **Study tasks and constraints:** categorize projects, device specs, OS support, offline needs, restricted data, and real onboarding errors.
2. **Pick a focused pilot:** one lightweight frontend/API for local and one heavy monorepo/backend for remote, or one repo supporting both modes.
3. **Build the development profile contract:** runtime, dependencies, commands, local services, acceptance tests, supported hosts, images, and owners.
4. **Establish the local baseline:** version managers or Dev Containers, lockfiles, scripts, docs, doctor, and non-production sandboxes.
5. **Build the remote control plane:** create/connect/suspend/resume/delete, idempotency, quotas, storage, image provenance, gateway, and auditing.
6. **Enforce security/data policies:** repo authorization, workspace identities, network egress, regions, data classification, and credential lifetimes.
7. **Integrate both options into the service catalog/templates:** publish policies, profiles, and states; only suggest genuinely supported modes.
8. **Test failure paths deliberately:** quota exhaustion, registry failures, IDE gateway outage, bad volume mounts, unpushed PR changes, and partial deletion cleanup.
9. **Measure pilot metrics:** bootstrap success, ready-to-connect, P95 latency, task completion, cost, and support tickets.
10. **Expand under control:** add regions/resource profiles, prebuilds/caches, more project types, and additional remote IDEs once demand is proven.

### 19.1. Distinguishing MVP from Maturity Phases

| Stage | Capabilities | What Must Not Be Skipped |
|---|---|---|
| **MVP** | One solid local profile, one remote profile, create/connect/delete, docs, and owner | SSO, repo authorization, quotas, audit, data safety |
| **Stabilize** | Resume/suspend, error alerts, cleanup verification, doctor, support playbooks | Idempotency and failure-path testing |
| **Scale** | Prebuilds, multiple resource classes/regions, autoscaling, project profiles | Data residency, capacity, version migrations |
| **Optimize** | Adaptive idle policies, cost visibility, task metrics, developer feedback | Never collect privacy-invasive telemetry or optimize a single metric |

A good MVP does not launch every IDE and GPU tier; it delivers a **reliable low-friction path with clear errors and automated handling of common scenarios**.

## 20. Hands-on Exercise: Designing Local and Remote Options for Commerce

**Context:** A company has 120 developers across multiple teams. Projects include a TypeScript frontend, Java APIs, and Python data workers. Developer laptops run Linux, macOS ARM64, and Windows/WSL2. Some projects use only synthetic data; others analyze sensitive data that policy confines to an approved region. A Java monorepo needs roughly 16 GiB RAM for integration tests. The company wants to offer **local or remote workspace options** in the portal to cut onboarding time and support engineers on lower-spec laptops.

The platform team plans:

- **Local native/container:** default for frontends and lightweight backends; includes doctor command and lockfiles.
- **Remote workspace:** medium profile for standard backends, large for the monorepo, specialized for restricted data.
- **IDP Portal:** launch from Component, repository/branch, profile, region, and resource class; supports create/connect/suspend/resume/delete.
- **Security:** SSO, repo/team permissions, approved registries, no production secrets, network/data restrictions.
- **Operations:** autosuspend, TTLs, policy-governed persistent source volumes, usage/cost dashboards, and incident runbooks.

### Requirements

1. **Selection matrix:** decide which projects default to local versus remote; give at least five criteria and define when exceptions apply.
2. **Development profiles:** design two profiles (e.g., `frontend-local` and `java-api-remote`) specifying runtime/toolchain, build/test commands, dependency services, host/region policies, and owners.
3. **State contract:** draw the remote workspace state machine, defining READY criteria, out-of-capacity behavior, and resume failure handling.
4. **Resource governance:** propose classes, CPU/RAM/storage quotas, autosuspend, TTLs, and handling for unpushed files.
5. **Security:** describe authentication and authorization; separate permissions for viewing the catalog, reading Git, accessing sandboxes, and deploying to production.
6. **Restricted data:** explain what must stay in the approved remote region, potential exfiltration paths, and mitigations.
7. **Cost model:** explain how compute/storage/egress are accounted for and how autosuspend lowers costs without overly hurting productivity.
8. **Runbook:** propose checks for Pod Running with an unreachable IDE, and for volumes lingering after workspace deletion.
9. **Telemetry:** pick at least three Developer Experience KPIs, two reliability KPIs, and two resource-efficiency KPIs, specifying denominators and slicing.
10. **Acceptance test:** write a new-developer scenario "open checkout-api → choose environment → run unit tests → edit a file → open PR" with completion criteria requiring zero manual intervention.

### Solution Hints

- Frontend and lightweight Java APIs can run locally; the Java monorepo and data-residency projects need explicit remote profiles. Never force remote on everyone if offline work is needed and local is permitted.
- Profiles must specify runtimes, lockfiles, dev services, OS/architecture, smoke tests, permissions, and infrastructure regions. One project type can offer both local and remote profiles sharing the same test commands.
- `READY` requires a connectable editor and passing bootstrap/doctor checks; Pod Running alone is insufficient. Queue or fail clearly when out of capacity—never fall back to a disallowed region.
- Persistent volumes protect unpushed work per contract, but do not replace backups. Separate suspend from delete, provide warnings, and verify resource cleanup.
- Workspace identities receive dev sandbox permissions, never default production IAM. Keep port forwarding private by default; enforce auditing and security policies on the backend.
- Measure time-to-productive-task, remote ready-to-connect, P95 startup, session drops, orphaned resources, and idle cost ratio; slice by region, profile, project, and OS.

## 21. Self-Check Questions

1. What are the core differences between local native, local container, and remote workspaces?
2. Why should you avoid forcing every project type and every developer onto remote workspaces?
3. How does a remote workspace differ from a preview environment?
4. Which development profile fields must stay consistent across local, remote, and CI?
5. Should a workspace with a Running Pod whose IDE cannot open be marked READY? Why or why not?
6. What bugs does an idempotency key prevent when a user clicks Create repeatedly or the network drops?
7. How do autosuspend and delete differ regarding compute, unpushed source, and retention?
8. Why does a persistent volume not automatically provide data backup?
9. When an image profile changes, what must be checked before rebuilding a workspace with unpushed code?
10. How does data residency affect remote workspace region selection?
11. What egress or data-export paths besides SSH/HTTPS into the IDE must be evaluated?
12. Why does permission to view a Component in the service catalog not automatically grant Git access or production deployment rights?
13. Why should a long-lived cloud admin token never be mounted into every workspace?
14. Can autosuspend reduce costs while worsening Developer Experience? Give an example.
15. What is the difference between bootstrap success, ready-to-connect rate, and task completion rate?
16. When a workspace is deleted but a cloud disk remains, which identifiers should guide diagnosis so you do not delete the wrong resource?
17. When local tests pass but remote tests fail, which drift sources should you check first?
18. What evidence proves a remote workspace is truly a reliable self-service product rather than a manually provisioned VM?

## Conclusion

**Offering local development and remote workspace options** is how an Internal Developer Platform meets diverse constraints across hardware, latency, cost, security, and data. Local shines when tools are lightweight, offline work is required, and machines are capable; remote excels for complex toolchains, lower-spec devices, heavy builds, or region-bound data. **Neither model is universally superior**.

A high-quality IDP connects environment selection with **the service catalog, templates, development profiles, self-service APIs, golden paths, guardrails, and platform operations**. Success is measured by developers **starting fast, building and testing reliably, protecting code and data, and troubleshooting easily**, while the platform keeps workspace lifecycles, resources, and costs under control.
