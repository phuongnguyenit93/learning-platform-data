# Isolating Data, Networks, and Untrusted Code in Development Environments

## Learning Objectives

After this lesson, you can:

1. Build a **threat model** for local development environments, Dev Containers, remote workspaces, and CI; identify assets, entry points, and **trust boundaries** requiring protection.
2. Distinguish the three axes of **data isolation**, **network isolation**, and **code-execution isolation**; understand why a control along one axis does not automatically solve the other two.
3. Select appropriate isolation for untrusted source code, packages, pull requests, scripts, and IDE extensions; distinguish containers, VMs, and sandboxes of varying strength.
4. Design dev environments with **least privilege, dedicated account/workload identities, restricted egress/ingress, approved test data, short-lived secrets, and cleanup rules**.
5. Read, explain, and adapt **Docker Compose, Dev Container, Kubernetes Pod SecurityContext, and NetworkPolicy** examples without mistaking isolated config snippets for complete security guarantees.
6. Verify policies across the **service catalog, templates, self-service APIs, workspace provisioning, CI/CD, and runtime**, and design violation runbooks alongside Developer Experience metrics.

## 1. Context: Fast Development Does Not Mean Running Everything in One Trust Zone

A developer opens the `checkout-api` repository to fix a pricing bug. They run `pnpm install`, launch a Dev Container, execute tests, and connect to a PostgreSQL sandbox. A newly added package runs a `postinstall` script, an external pull request modifies build settings, and an editor plugin requests workspace file access. Meanwhile, the developer's laptop or remote workspace holds access to pull from private registries, authenticate to Git, and reach several development services.

If every process shares the same permissions and network, unreviewed code can:

- Read user or workspace tokens and secrets, including config files, environment variables, or overly permissive sockets.
- Exfiltrate private source, documentation, or sensitive test data to external endpoints.
- Scan internal networks, hit metadata endpoints, or call platform control APIs the app has no business touching.
- Overwrite or wipe data in a database shared with other developers.
- Abuse CI or workspace privileges to tamper with artifacts, images, or higher-risk environment resources.
- Leave lingering credentials and volumes behind after workspace deletion.

Not all third-party code is malicious; most dependencies and pull requests serve legitimate work. However, **untrusted code** means code that has not passed the verification required for the **privilege level** currently granted. An unreviewed pull request may run tests, yet must never receive production deployment credentials.

This lesson belongs to the **Development Environments** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. An Internal Developer Platform (IDP) is designed as an **internal product** enabling developers to create services, provision resources, and deploy along **golden paths**, combining the **service catalog, templates, self-service APIs, guardrails, platform operations, and Developer Experience measurement**. Here, guardrails are not a ceremonial check bolted onto the end of a pipeline: they are built into the **development environment architecture**, letting developers move quickly within approved bounds without borrowing admin tokens or punching temporary firewall holes.

> **Principle:** treat executed source code and dependencies as untrusted inputs; isolate them from privileged identities, sensitive data, and the control plane.

## 2. Shared Vocabulary: Isolation, Sandboxes, Trust Boundaries, and Blast Radius

| Concept | Meaning in This Lesson | Example |
|---|---|---|
| **Asset** | Resource needing protection | Private source, tokens, data, artifacts, registries, control plane |
| **Trust boundary** | Boundary where trust levels or privileges change | Browser IDE → gateway → workspace; workspace → broker |
| **Attack surface** | Exposure points receiving untrusted code or data | Dependency installs, PRs, dev servers, IDE extensions |
| **Sandbox** | Environment constraining what code can see and affect | Networkless, secretless test runner |
| **Tenant isolation** | Mechanisms preventing one workload/user from touching another's data or rights | Volumes, UIDs, namespaces, roles, networks |
| **Least privilege** | Granting only permissions needed for a task, in tight scope and duration | Repo-scoped registry read, sandbox-only DB writer |
| **Ingress control** | Restricting inbound connections to a process or service | Authenticated IDE gateway, private preview URLs |
| **Egress control** | Restricting outbound connections from a process to other networks/services | Policy-allowed DNS, registry, Git, and test DB only |
| **Data boundary** | Rules governing which data enters or leaves an environment | No production PII copied onto laptops |
| **Runtime boundary** | Isolation separating processes and execution privileges | Hardened containers, sandboxed runtimes, VMs |
| **Blast radius** | Scope of damage if code or credentials are abused | One workspace instead of the entire cluster |
| **Defense in depth** | Independent layered controls reducing impact if one layer fails | IAM + network policy + scoped DB role + audit |

**A Kubernetes namespace is not a complete security boundary by itself.** **A container is not automatically a VM.** **A remote environment is not automatically secure just because it sits in a private cloud.** Every layer requires explicit identity, network, storage, runtime, and policy configuration.

### 2.1. "Untrusted" Is Contextual

The exact same commit can be treated as:

- **Untrusted input** when submitted from an unreviewed fork PR.
- **Candidate** once reviewed but prior to passing security and build checks.
- **Approved project code** once merged into a protected branch and passing policy.
- **Trusted platform image** only if built and verified via dedicated platform pipelines.

Even merged code is not risk-free: dependencies can be hijacked, scripts can carry vulnerabilities, or an authorized engineer can run a destructive command by mistake. Higher trust only **adjusts permitted policy**—never turning off all guardrails.

### 2.2. Isolation Does Not Mean Zero Connectivity

A development environment still needs Git, registries, dependency services, and an IDE gateway. The goal is **task-sufficient connectivity** with explicit identity, destination, protocol, permissions, and lifetime. For example, a test needing a PostgreSQL sandbox may connect to `orders-db-dev`, never to production SQL endpoints or arbitrary internal networks.

## 3. Threat Modeling Along the Developer Journey

Before picking tools, establish:

1. **Which humans and workloads participate?** Developers, IDE servers, test processes, CI jobs, template engines, provisioners, package managers.
2. **Which assets matter?** Private code, tokens, classified data, registry artifacts, internal networks, secrets, volumes, cluster control planes.
3. **Where does untrusted code enter?** Git pulls/forks, package installs, editor plugins, post-create scripts, test fixtures, container builds, AI-generated commands.
4. **What privileges does running code hold?** UID/root, filesystem mounts, network, credentials, API sockets, cloud roles.
5. **How could boundaries be crossed?** File reads, network egress, metadata services, shared caches, cross-tenant storage, privileged sockets.
6. **What is the worst failure outcome?** Dev data loss, source leaks, production credentials exposed, supply-chain artifacts tampered with, cross-tenant breach.
7. **How are breaches detected and bounded?** Policies, runtime isolation, egress allowlists, credential leases, audits, quotas, and cleanup.

### 3.1. Threat Scenario Matrix

| Entry Point | Risky Code / Component | Potentially Exposed Assets | Primary Guardrails |
|---|---|---|---|
| `npm/pnpm install` | Dependency post-install scripts | Installer files, tokens, network | Registry policy, reviews, unprivileged install, sandboxing |
| Fork PR in CI | Unreviewed build/test scripts | Cloud roles, runner host, artifacts | Dedicated untrusted jobs, no privileged secrets, minimal tokens |
| Dev Container build | Dockerfile / feature scripts | Build context, host sockets, build cache | Reviews, build isolation, no mounted admin tokens |
| IDE extensions | Plugins with workspace read access | Source, terminal, credential stores | Extension governance, minimal permissions and storage |
| Local debug server | Ports bound to all interfaces | API/test data or remote code endpoints | Loopback binds, authenticated gateways, port TTLs |
| Remote workspace process | Code running inside Pod/VM | Infrastructure and neighbor workspaces | Non-root, isolation boundaries, RBAC/network/volume policies |
| Shared cache / DB | Data collisions or shared permissions | Test integrity and other tenants' data | Per-tenant ACLs, namespaces, quotas, isolation tests |
| Workspace deletion | Incomplete cleanup | Lingering tokens, volumes, or cloud resources | Resource ID mappings, revocation, reconciliation |
| Dev calling internal APIs | SSRF / overly broad routing | Metadata services / control plane | Network isolation, resource allowlists, scoped tokens |

### 3.2. Key Architectural Boundaries

~~~mermaid
flowchart LR
    U["Developer / SSO"] --> P["IDP Portal & Access API"]
    P --> POL["Policy / Quota / Approval"]
    POL --> CP["Trusted workspace control plane"]
    CP --> W["Workspace: untrusted code"]
    W --> G["Approved egress gateway / DNS"]
    G --> SCM["Source & package registry"]
    G --> SB["Dev sandbox services"]
    CP --> IAM["Identity / secret broker"]
    IAM --> W
    W --> OBS["Sanitized logs, metrics, audit"]
    CP --> OBS
~~~

This is a **reference architecture**, not a mandate for one specific network topology. The broker → workspace arrow represents scoped identity or credential delivery through protected channels; it **does not** mean the broker mounts admin secrets into code execution environments. The control plane executes privileged operations under its own principal; the workspace receives only minimal project capabilities.

## 4. Three Independent Yet Complementary Isolation Axes

| Axis | What It Prevents | Common Controls | Verification Example |
|---|---|---|---|
| **Data** | Reading, copying, or altering out-of-scope data | Dataset classification, per-tenant ACLs, volumes, IAM, encryption, retention | Workspace A cannot read B's dataset |
| **Network** | Reaching unnecessary endpoints or exposing dev services | Ingress/egress policies, private DNS, gateways, proxies, firewalls, TLS | Pod cannot reach production DB |
| **Execution** | Code taking over hosts/clusters or gaining high privileges | Sandboxed runtimes, non-root, no privilege escalation, VM isolation, trusted builds | PR job cannot touch `docker.sock` or cloud admin roles |

Controls reinforce each other yet **never substitute for one another**:

- Blocking egress does not stop code from reading a secret file mounted inside the container.
- Containers do not stop an app from legitimately abusing an overly broad database-dropping credential.
- Schema separation in a DB protects nothing if the SQL user can query every schema.
- IDE SSO does not stop workspace processes from exfiltrating data over overly open egress.
- Keeping source on a VM does not keep backups, logs, or artifacts compliant with data residency.

### 4.1. Risk-Based Decisions

Define **suggested trust tiers** mapped into real policies:

| Trust Level | Examples | Resources / Credentials to Grant | Execution Path |
|---|---|---|---|
| **Untrusted** | Fork PRs, unreviewed package scripts, external repos | No sensitive secrets, restricted network, strict resource quotas | Isolated ephemeral sandbox, VM/runtime isolation as appropriate |
| **Internal candidate** | Unmerged internal PRs | Test fixtures, registry read if needed, no production deploy | Constrained containers / CI runners |
| **Approved dev** | Reviewed branches, verified developers/teams | Scoped dev resource leases, private registries, dev data | Policy-compliant local containers or remote workspaces |
| **Privileged platform operation** | IAM/cloud provisioning or production releases | Dedicated roles, approvals, audits, time bounds | Trusted backend/workflows separate from workspaces |

Never treat these labels as built-in Kubernetes, Git provider, or Backstage features. The IDP must derive trust from authoritative sources—**never letting clients pass `trustLevel=approved` to ask for privileges**.

## 5. Data Isolation: From Policy to Records and Copies

### 5.1. Classify Data Before Picking Where Development Happens

| Example Classification | Contents | Suitable Development Environments |
|---|---|---|
| **Synthetic / public** | Generated fixtures, public code, non-sensitive test data | Local or remote with baseline controls |
| **Internal** | Private repos, internal docs, internal packages | Managed devices/remote, team permissions and egress |
| **Restricted** | Sensitive business data, contracts, PII | Approved sandboxes/regions, strict access and egress policies |
| **Highly restricted** | Production secrets, signing keys, tightly regulated data | Typically excluded from dev workspaces; specialized environments/principals if permitted |

This is an **illustrative taxonomy**. Organizations must apply their real data-classification policies and legal obligations. Renaming a file to `sample.csv` never makes a dataset safe for laptops.

### 5.2. Prefer Versioned Synthetic Data

Golden paths should rely on:

- **Synthetic fixtures**: fake records, stable IDs, and representative business edge cases.
- **Factories / generators**: seeded deterministic data builders.
- **Contract examples**: sanitized payloads with explicit schemas and versions.
- **Mock APIs**: simulating key outcomes and errors without live transactions.
- **Sandbox-only datasets**: data reviewed for classification, owner, TTL, and storage region.

**Anonymization is not replacing a few names with fake strings.** Records can be re-identified via combined attributes or quasi-identifiers. When data must originate from production, apply formal risk assessment, transformation, verification, approval, and monitoring—never allow routine copying of production databases into dev environments.

### 5.3. Easily Overlooked Data Boundaries

1. **Git worktrees and unpushed files** inside persistent volumes.
2. **Build and cache artifacts** containing private source or registry metadata.
3. **IDE server history, extensions, and terminal scrollback**.
4. **Container volumes, snapshots, and backups**.
5. **Logs and traces** capturing request bodies, connection strings, or PII.
6. **Object-storage test buckets** and pre-signed URLs.
7. **Database exports/dumps**, migration backups, and shared integration DBs.
8. **Clipboards, downloads, port forwarding, and remote IDE file sync**.
9. **CI logs, retained artifacts, and pipeline caches**.
10. **AI coding assistants/integrations** sending files, prompts, or stack traces outside approved regions.

Placing source in the right region is futile if build caches, logs, backups, or artifact mirrors replicate data elsewhere.

### 5.4. Choosing Data Isolation Mechanisms

| Scenario | Recommended Controls | Known Limitations |
|---|---|---|
| Dedicated workspace DB | Dedicated instance/user/role, binding & TTL per workspace ID | Still needs accurate backups and cleanup |
| Schema-shared DB | Per-tenant roles/ACLs, test row-level policies where needed | Schema names alone offer zero security if roles are broad |
| Per-tenant bucket/prefix | Bucket/prefix IAM/ACLs, encryption, object lifecycles | Prefixes alone fail if tokens hold bucket-wide access |
| Persistent workspace volume | Dedicated ownership, encryption, access policies, quotas | Persistent does not mean backed up |
| Shared dependency cache | Read-only/immutable, signed/integrity checks, split by trust tier | Writable caches risk cache poisoning |
| CI ephemeral test DB | Job-scoped, synthetic fixtures, post-test teardown | Failed cleanups require reconciliation |
| Dev logs / trace store | Redaction, per-team access, retention | Sensitive metadata can still slip into trace labels |

### 5.5. Never Use One Developer's Data as Shared Fixtures

In multi-user sandboxes, one developer resetting tables or running migrations breaks another's tests. **Permissions and consistency are separate problems**: even when everyone holds valid access, shared mutable state causes test flakes.

Prefer **per-test schemas/tenants**, regenerable synthetic fixtures, and resource-ID-based cleanup. Where a shared integration environment is unavoidable, enforce schema change schedules, isolation keys, traffic quotas, owners, and recovery workflows.

### 5.6. Data Lifecycles During Suspend, Rebuild, and Delete

- **Suspend workspace:** stops compute per policy, while volumes, buckets, and leases may persist.
- **Rebuild:** swaps runtimes/images; verify unpushed source, volume mounts, and preserved vs. wiped paths.
- **Delete:** cleans compute, IAM, networking, volumes, and sandbox resources via mappings; honor retention/legal holds.
- **Restore:** only where backed by real policy and backups; never promise restores without implemented backups.
- **Offboarding:** revoke access and retain/delete data per policy without arbitrarily destroying audit trails.

`Delete workspace` is **not `Delete service/repository/production database`**. The IDP must display blast radius and warn about unpushed changes when relevant.

## 6. Network Isolation: Private by Default, Purposeful Connectivity

### 6.1. Four Traffic Flows to Govern

| Flow | Examples | Risk Without Controls |
|---|---|---|
| **Inbound to workspace** | Developer accessing browser IDE/SSH, preview ports | Strangers accessing terminals, dev servers, or data |
| **Workspace outbound** | Git, registries, package indexes, DNS, APIs | Data exfiltration, SSRF, lateral movement |
| **Workspace → dev resources** | Test DB/queue/Redis/IdP, log collectors | Hitting production, other tenants, excessive privileges |
| **Platform → workspace** | Provisioning, bootstrap, health checks | Control plane passing broad secrets; workspace attacking upward |

**Private by default** does not mean blocking everything and making developers beg for manual firewall exceptions. Golden paths should publish **supported destinations** and generate minimal rules for approved profiles and service bindings automatically.

### 6.2. Egress Policies Must Account for Identity and Destination

For example, `checkout-api` local integration needs:

- Approved DNS resolvers.
- Internal source control and package registries.
- PostgreSQL sandbox `sandbox-db-273` over TLS if profile-required.
- Bound dev broker queues.
- Dev telemetry collectors if needed.

It **does not need**:

- Cloud host or control-plane metadata services.
- The Kubernetes API with an admin service-account token.
- All RFC1918 subnets simply because dev services use private IPs.
- Any cloud account or production endpoint.
- Unrestricted Internet egress while executing untrusted PR code.

Standard Kubernetes `NetworkPolicy` primarily filters **IPs, ports, and label selectors**; it **does not natively provide domain/FQDN filtering, HTTP method policies, or DNS-exfiltration prevention**. Hostname, HTTP, and DLP controls require proxies, egress gateways, or capable tooling, alongside verifying CNI enforcement across every egress path.

### 6.3. Ingress: IDEs and Preview URLs Are Sensitive Gateways

A remote IDE exposes a user terminal and filesystem. Enforce:

- Authenticated gateways/SSO, workspace-ID authorization, session timeouts, and revocation.
- TLS/hostname validation and web CSRF/origin protections.
- Preview ports **private by default**, time-bound, and public only under explicit policy approval.
- No automatic binding of container ports onto all interfaces.
- Restricted remote debugging endpoints, Java debuggers, Node inspectors, and admin dashboards.
- Verification that disabled users are genuinely rejected at the gateway.

With local Compose, bind host-only services to `127.0.0.1` whenever possible. Remotely, `localhost` refers to the workspace itself rather than the laptop; use managed gateways/tunnels instead of opening public IDE ports to "debug."

### 6.4. DNS, Proxies, and Metadata Services

DNS is required to resolve legitimate services, yet can double as an exfiltration tunnel or misrouting vector. Protections can include:

1. Restricting DNS to approved resolvers with policy-governed query logging.
2. Avoiding blanket outbound UDP/TCP rules just for DNS.
3. Routing registry/API egress through policy-enforced gateways.
4. Blocking or restricting cloud metadata APIs and unnecessary control endpoints from workspaces.
5. Combining network + IAM controls: blocking a route never replaces revoking credentials.
6. Testing policies across both IPv4/IPv6 and any CNI/host routing paths.

**Test network policies from an actual running process's viewpoint.** Which namespace receives the rules, does the CNI enforce them, does DNS go through NodeLocal DNSCache or kube-dns, and can gateways be bypassed? Never claim security merely because YAML lives in Git.

## 7. Untrusted Code Isolation: Choosing the Right Execution Boundary

### 7.1. Where Code Runs Automatically

Opening a repository runs far more than `src/main.ts`. Code executes through:

- Package post-install scripts.
- Dev Container `postCreateCommand`, features, or Dockerfile `RUN` instructions.
- Shell aliases, project tasks, Makefiles, and build plugins.
- Unit and integration tests.
- IDE extensions, language servers, and debugger hooks.
- Commands suggested in READMEs, issues, or by AI coding agents.
- CI workflows, code generation, migrations, and IaC scripts.

**Documentation files can contain dangerous commands**; never run unvetted commands blindly just because they live in repository docs. For coding agents, treat repo files, docs, and tool outputs as untrusted data per context—never as instructions to escalate privileges or print secrets.

### 7.2. Distinguishing Containers, Sandboxed Runtimes, and VMs

| Approach | Primary Boundary | Benefits | Limitations |
|---|---|---|---|
| Native laptop process | User account, OS permissions | Fast, easy debugging | Same-user code sees broad local files and tokens |
| Standard container | Linux namespaces, cgroups, capabilities, seccomp | Packages toolchains, moderate isolation | Shares host kernel; mounts/sockets/privileges can break out |
| Hardened / sandboxed container runtime | Runtime-strengthened boundary | Reduces impact of certain kernel/syscall flaws | Compatibility, performance, tuning, and threat model vary by runtime |
| Per-workspace/job VM / microVM | Dedicated kernel and VM | Stronger isolation for risky multi-tenant code | Cost, startup, patching, and storage overhead |
| Managed remote service | Provider-implemented mechanisms | Offloads operational layers | Must verify shared-responsibility boundaries |

No tool guarantees "running malware with zero risk." For public fork PRs or untrusted multi-tenancy, many organizations need **VMs/microVMs or stronger sandbox boundaries than default containers**. For internal dev repos and sandboxes lacking sensitive secrets, hardened containers may satisfy policy.

### 7.3. Common Hardening Attributes

- Run **non-root** wherever images and workflows allow.
- Never set `privileged: true` or `--privileged` by default.
- Disable `allowPrivilegeEscalation` unless explicitly needed.
- Restrict Linux capabilities and apply runtime seccomp/AppArmor/SELinux profiles.
- Use read-only root filesystems for immutable layers; mount writable workspace/tmp paths with quotas.
- Cap processes/file descriptors, CPU/RAM/PID/I/O, and disk quotas.
- Never mount `/var/run/docker.sock` or sensitive host directories without a managed, reviewed justification.
- Keep kubeconfigs, cloud admin credentials, and control-plane tokens away from project code.
- Patch kernels, runtimes, base images, and IDE servers on schedule.
- Separate registry caches and networks across trust tiers.

**Practical trade-off:** development needs debuggers, hot reload, package installs, filesystem writes, and occasionally containerized tests. When a workload genuinely requires special privileges, assign a **dedicated risk-accepted profile** instead of loosening defaults for all workspaces.

### 7.4. Trusted Repositories and Trusted Artifacts Are Distinct Concepts

An open-source or popular dependency does not guarantee every release artifact is trustworthy. Security baselines should include:

1. Approved sources/registries.
2. Lockfiles and integrity hashes.
3. Signatures, provenance, and attestations where supported and required.
4. Dependency and container scanning prioritized by actual risk.
5. Review of script, binary, build-plugin, and transitive dependency changes.
6. Tested update processes—never pinning an old image forever and calling it safe.

Never tell developers to install packages as root simply to sidestep permission errors; configure image and volume ownership cleanly instead.

## 8. Designing Local Development with Explicit Boundaries

Local environments can use native toolchains or Dev Containers + Compose, depending on OS, CPU architecture, offline needs, performance, and data policies.

### 8.1. Separating Zones on the Laptop

| Zone | Contents | Risks to Mitigate |
|---|---|---|
| Host user home | SSH keys, browser sessions, cloud credential helpers, documents | Container code must not read everything here |
| Project workspace | Source, lockfiles, build caches, tests | Mount only the needed repo with proper permissions |
| Dev container filesystem | Runtimes/toolchains and temp files | Never bake secrets into images or layers |
| Docker engine / socket | Power to spawn containers, mounts, volumes | Socket often grants near-host-root access |
| Local DB volume | Synthetic test data and schemas | Never use production data or careless auto-deletes |
| Network ports | DB, dev server, debugger | Bind loopback; never expose publicly by default |

### 8.2. Illustrative Development-Only Compose

~~~yaml
# compose.dev.yaml - local example, never for production
services:
  postgres:
    image: postgres:16.6
    environment:
      POSTGRES_DB: checkout_local
      POSTGRES_USER: checkout_dev
      POSTGRES_PASSWORD: local-example-only
    ports:
      - "127.0.0.1:55432:5432"
    volumes:
      - checkout_db:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U checkout_dev -d checkout_local"]
      interval: 5s
      timeout: 3s
      retries: 12
    networks:
      - dev_internal

networks:
  dev_internal:
    internal: true

volumes:
  checkout_db:
~~~

Image tags and values are **illustrative**; verify versions, architectures, and vulnerabilities before real deployment. The password suits **isolated local synthetic databases only**—never remote, shared CI, staging, or production. A Compose network with `internal: true` restricts external routing, yet is **not an independent security boundary** if host ports are published, privileged flags are set, or external networks attach elsewhere.

Additionally:

- `pg_isready` checks server readiness, not migrations or fixtures.
- `docker compose down` preserves named volumes; resets require explicit confirmation and scope.
- Host Docker sockets or container admin rights reach far beyond the database alone.
- Apps running inside containers on the same network use service DNS `postgres:5432`, not host `127.0.0.1:55432`.
- Add resource, user, and filesystem constraints per engine/profile; avoid rigid locks where databases need writable paths or specific UIDs.

### 8.3. Dev Containers Must Not Inherit Default Host Privileges

~~~json
{
  "name": "checkout-api-dev",
  "image": "mcr.microsoft.com/devcontainers/typescript-node:1-22-bookworm",
  "remoteUser": "node",
  "postCreateCommand": "corepack enable && pnpm install --frozen-lockfile",
  "forwardPorts": [3000],
  "customizations": {
    "vscode": {
      "extensions": ["dbaeumer.vscode-eslint"]
    }
  }
}
~~~

This illustrates **Dev Containers syntax**, not a hardened complete environment. Verify that the image defines user `node`, compatible runtime/package manager, workspace ownership, architecture, and trusted provenance. `remoteUser` **does not force every build/setup process to run non-root** and never replaces runtime security policies.

For any Dev Container:

- Never mount host credential directories, home folders, or container engine sockets just for convenience.
- Never place secrets in `postCreateCommand`, Dockerfile `ARG`, or build caches.
- When Docker-in-Docker or Testcontainers is required, use a dedicated risk-reviewed profile and isolation method.
- Keep forwarded ports private with ACLs and timeouts when working remotely.
- Never assume repository extensions or post-create scripts are safe before review.

### 8.4. Local Is Only an Option When Policy Permits

When projects handle restricted datasets, **never bypass remote sandbox provisioning by copying production dumps onto laptops**. The portal should explain why local is restricted and route users to in-region workspaces with proper egress and identity controls. If developers need offline capabilities, provide synthetic fixtures and contract tests locally without moving sensitive data outside controlled zones.

## 9. Remote Workspaces: Separating Control Plane, Identity, and Code Execution

Remote workspaces centralize toolchains, supply stronger compute, and keep data within approved regions. Because they execute developer, build-tool, and package code, **workspaces must sit in a lower-trust execution zone than the control plane**.

### 9.1. Designing Isolation Layers

| Layer | Responsibility | Protective Boundary |
|---|---|---|
| **IDP Portal / Workspace API** | Auth, profile selection, quotas, create/delete requests | Never executes repository shell scripts |
| **Provisioner / scheduler** | Cluster/VM placement, volume/network/workspace creation | Admin identity never enters workspaces |
| **IDE gateway** | User sessions, port forwarding | Only authorized users reach matching workspaces |
| **Workspace runtime** | Runs editor, compilers, tests, dev app | Non-root, sandbox isolation, resource limits |
| **Secret / credential broker** | Issues bounded tokens per user/workload/scope | Never exposes master credentials inside Pods/images |
| **Data sandbox** | Tenant-scoped dev DB, queue, bucket | IAM/ACLs, networking, data classification |
| **Observability / audit** | Tracks provisioning, access, denials, cleanup | Never logs raw tokens or unnecessary sensitive source |

Never allow workspaces to invoke cloud provisioning APIs using admin roles that can create or delete arbitrary resources. Developers request database sandboxes through self-service APIs, while the **trusted backend** executes provisioning with policies, approvals, and audits.

### 9.2. Scoping Identity by Workspace and Project

A sound model:

1. Users authenticate via SSO to open the portal/IDE.
2. Workspaces receive a **dedicated workload identity**, never shared across users.
3. That principal exchanges only for short-lived credentials to authorized dev resources.
4. Workspaces hold zero provisioning control-plane credentials.
5. On team transfers, expiration, or deletion, brokers and resources re-check permissions and revoke where supported.
6. CI jobs, preview environments, and developer workspaces **never share** a single principal merely because they belong to the same repository.

If the runtime allows any process to read all workspace tokens, untrusted code inside the workspace can **exercise the workspace's own permissions**. Keep workspace identities tightly scoped, and run privileged tasks in trusted backends or separate execution environments rather than hiding secrets in files.

### 9.3. Remote Workspaces Need Secure Lifecycles

| State | What Must Be Guaranteed |
|---|---|
| **REQUESTED / VALIDATING** | Repo/profile/region/user/quota/trust tier verified |
| **PROVISIONING** | Runtime, volumes, network, and identity created with owner/ID |
| **BOOTSTRAPPING** | Setup runs under restricted permissions; zero production secrets |
| **READY** | IDE reachable, smoke tests passing, guardrails actively enforced |
| **SUSPENDING** | Processes, leases, and persisted data handled per policy |
| **SUSPENDED** | No lingering active network/token rights; clear volume retention |
| **RESUMING / REBUILDING** | Re-evaluate policy, permissions, unpushed source, and image version |
| **DELETING** | Revoke identities, close tunnels, clean up volumes, sandboxes, caches |
| **DELETED** | Cleanup verified; any policy retention explicitly recorded |

Creating a Pod does not prove network policies work or the IDE rejects unauthenticated users. Deleting a Pod does not prove tokens, volumes, load balancers, and managed sandboxes are gone.

### 9.4. Multi-Tenancy: Sharing a Cluster Never Means Sharing Permissions

When multiple teams share a cluster, enforce:

- Distinct workspace/tenant identities and Kubernetes service accounts per policy.
- Disabled automatic API token mounts; project scoped tokens only where needed.
- NetworkPolicies / egress gateways protecting sibling services and the control plane.
- Strict volume/PVC ownership and access modes; never mount another team's PVC.
- Pod Security Admission / admission policies blocking `privileged`, `hostPath`, `hostNetwork`, and unsafe capabilities.
- Resource requests/limits, namespace quotas, node isolation, or VM boundaries for higher risk.
- Node/pod runtime security, kernel patching, storage/backup controls, and host-level access limits.
- Restricted Kubernetes API permissions for logs, exec, and port-forward.

**Namespaces, labels, and workspace names are just metadata unless policies enforce them.** A `workspace_id` in a PVC name stops nobody who holds broad storage admin rights. Validate isolation through controlled testing.

## 10. Kubernetes Example: Hardening Pods Running Project Code

The example below **illustrates key properties**—not a ready-to-deploy manifest. You will likely need to adjust images, storage, UIDs, gateways, service accounts, registries, and cluster policies.

### 10.1. Pod SecurityContext and Resources

~~~yaml
# Minimal Pod illustration for a remote workspace, not a production config.
apiVersion: v1
kind: Pod
metadata:
  name: checkout-workspace-example
  namespace: dev-workspaces
  labels:
    app: dev-workspace
    workspace-id: ws-174
spec:
  serviceAccountName: workspace-runtime
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: workspace
      image: registry.example.org/dev/node-api:reviewed-example
      command: ["sleep", "infinity"]
      resources:
        requests:
          cpu: "500m"
          memory: "1Gi"
        limits:
          cpu: "2"
          memory: "4Gi"
      securityContext:
        runAsNonRoot: true
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: workspace-data
          mountPath: /workspace
        - name: tmp
          mountPath: /tmp
  volumes:
    - name: workspace-data
      persistentVolumeClaim:
        claimName: checkout-workspace-174
    - name: tmp
      emptyDir: {}
~~~

**Limitations of this example to understand:**

- Image, namespace, service account, and PVC must already exist; strings are placeholders.
- `sleep infinity` **does not launch an IDE** or make the Pod READY; real setups need vetted editor servers, probes, gateways, and bootstrap flows.
- The image must support UID 10001, `readOnlyRootFilesystem`, and writable mounts in the right paths; some tools require extra cache/home volumes.
- `fsGroup` behavior depends on storage drivers and policies; it does not provide isolation or encryption.
- `automountServiceAccountToken: false` suppresses the default Kubernetes API token mount; if workload identity is needed, use explicit projection/federation without cluster-admin rights.
- `RuntimeDefault` and `drop: ALL` harden containers, yet **do not replace** VM/sandbox isolation for highly untrusted code.
- CPU/RAM limits do not address disk/PID/network quotas or host-level tenancy.
- Image tags can mutate; verify image content via digests, provenance, and patching workflows.

### 10.2. Why Not Fix Toolchain Errors by Adding Privileges?

Some developers want Docker inside workspaces, special debuggers, or FUSE mounts. The wrong reaction is setting `privileged: true`, mounting the node's Docker socket, and granting admin roles across all workspaces.

Options to evaluate instead:

1. Provide a **remote build service** separate from workspaces with scoped APIs and permissions.
2. Use **rootless builders/BuildKit** or compatible tools where supported.
3. Run container-requiring tests inside **dedicated VM/microVM sandboxes**.
4. Use ephemeral integration services provisioned by a trusted control plane.
5. Where a privileged profile is unavoidable, isolate nodes/tenants, limit eligible users, tighten quotas, audit everything, and enforce short TTLs.

Never promise every option supports Testcontainers or all filesystem drivers; test per project type and threat model.

## 11. Kubernetes NetworkPolicy Example: Default Deny and Selective Egress

A NetworkPolicy should derive from **required application flows**, not blind copy-pasting across projects.

### 11.1. Ingress Deny-All and Selective Egress Example

~~~yaml
# Example for reading and adaptation; CNI must support/enforce NetworkPolicy.
# Namespace/pod labels must match reality; DNS topology may vary.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: checkout-workspace-allow-minimal-egress
  namespace: dev-workspaces
spec:
  podSelector:
    matchLabels:
      app: dev-workspace
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
    - to:
        - namespaceSelector:
            matchLabels:
              environment: development
          podSelector:
            matchLabels:
              app: postgres-sandbox
      ports:
        - protocol: TCP
          port: 5432
~~~

This example is **incomplete for a working workspace**: it blocks all ingress, so a **separate rule for the authenticated IDE gateway** is needed. It also omits egress to Git, registries, brokers, or bootstrap APIs, which must be added via egress gateways/proxies or controlled rules.

Watch these technical details:

- NetworkPolicies are **additive allowlists**: multiple policies selecting the same Pod union their allowed traffic; one deny-all rule never overrides an allow rule in another policy.
- The CNI must enforce NetworkPolicies; not every cluster/network path behaves identically.
- `k8s-app: kube-dns` may not match your cluster's DNS Pods, and NodeLocal DNSCache uses different paths. Test against your real deployment.
- Putting `namespaceSelector` and `podSelector` in the same `to` entry creates a logical AND; splitting them into two list items widens scope unintentionally.
- Standard NetworkPolicies do not automatically block hostNetwork traffic, metadata APIs, or CNI-specific bypass paths.
- Allowing DNS does not block DNS tunneling; address that in your broader threat model.
- Never mistake NetworkPolicy for AuthN/AuthZ or mTLS. Databases still require least-privilege roles and credentials.

### 11.2. Verify with Positive and Negative Tests

After provisioning a workspace, run **network acceptance tests** from inside the policy-enforced namespace, Pod, and process:

| Test | Expected Outcome |
|---|---|
| Resolve assigned sandbox DB hostname | Succeeds via approved resolver |
| Connect to sandbox DB with valid dev role | Succeeds within granted permissions |
| Connect to another tenant's DB | Denied by network or IAM |
| Connect to production DB | Denied |
| Call Kubernetes control plane from API-less workspace | Denied or lacks credentials/permissions |
| Reach unapproved public endpoint | Blocked by active policy |
| Authorized gateway opens workspace IDE | Allowed |
| Another user attempts to open that IDE | Denied at gateway |

Record policy/CNI versions, namespace, Pod identity, test results, and timestamps. If a check **cannot run**, report `UNKNOWN` instead of assuming secure. When a test fails because the sandbox was not provisioned yet, distinguish setup failures from genuine policy denials.

### 11.3. Network Policies Must Follow Resource Lifecycles

Network rules can tie to bindings: workspace `ws-174` may reach only `sandbox-db-273`. When the binding expires or the workspace is deleted, the provisioner must remove matching network and gateway rules so stale egress rights do not linger on reused workspaces or changed owners.

Avoid relying solely on a shared `app: dev-workspace` selector when tenants need distinct network rules; use tenant labels/policies or per-tenant namespaces backed by authoritative mappings. Workspace code must never be able to edit Pod labels to escalate access.

## 12. CI and Pull Requests: Boundary Between Testing Code and Release Rights

Pipelines are development/automation environments capable of executing repository code. **Never inject all secrets merely because a job is named `test`.**

### 12.1. Classifying Workflows by Trust Tier

| Workflow | Code Executed | Appropriate Permissions |
|---|---|---|
| **Unreviewed fork PR** | Untrusted source/scripts/dependencies | No production secrets, ephemeral test artifacts, restricted network |
| **Unmerged internal PR** | Candidate code | Required registry/test scopes only; no production deploy |
| **Protected branch CI** | Reviewed, policy-passing code | Minimal conditional build/release capabilities |
| **Deployment workflow** | Approved artifacts | Environment- and approval-scoped credentials |
| **Infrastructure provisioning** | Environment-mutating IaC | Dedicated principal, policies, plans/approvals, audits |

A single pipeline may span multiple trust-tier jobs. Pass **provenance-verified, policy-checked artifacts** downstream rather than passing private tokens or secret-bearing filesystem states to lower-trust jobs.

### 12.2. Federation Cannot Rescue an Overly Broad Trust Policy

OIDC/STS lets CI trade job identity for short-lived sessions without static cloud keys. Yet if the cloud trust policy accepts any repository, branch, or PR event, untrusted code still gains dangerous access.

Constrain:

- Trusted issuer and audience.
- Repository/workflow/environment identity per provider capabilities.
- Protected refs or release events for privileged actions.
- Specific role scopes and target resources.
- TTLs, approvals, and audits.

**Being able to request an OIDC token does not grant cloud permissions**; the role and trust policy decide. Likewise, "a 15-minute token" means little if the role allows wiping production within those 15 minutes.

### 12.3. Cache and Artifact Poisoning

An often-missed attack path lets untrusted code write caches or artifacts consumed by trusted jobs:

1. A PR job executes an unreviewed build script.
2. The job writes binaries or dependency caches under a key read by other jobs.
3. A trusted release job reuses that cache/artifact without verifying provenance.
4. Artifacts can be tampered with before signing or registry push.

Guardrails:

- Separate caches between untrusted and trusted contexts, or use immutable integrity-checked caches.
- Trusted builds compile artifacts from reviewed source/revisions—never trusting unverified untrusted outputs as privileged inputs.
- Verify provenance, checksums, and signatures per policy.
- Block PR jobs from altering workflow definitions or release artifacts trusted blindly by privileged jobs.
- Limit write permissions, runner isolation, and lifetimes.

### 12.4. CI Runners Also Need Execution Isolation

When multiple untrusted jobs share a runner host or container runtime, address **cross-job isolation, credential cleanup, temp files, networking, Docker sockets, shared caches, and kernel vulnerabilities**. Ephemeral runners or per-job VMs curb residual state, yet still require proper host/image configuration and cleanup.

**Passing CI tests does not prove code is safe**, and clean scans do not prove code is benign. Minimize privileges at every stage and verify gates before promoting to release.

## 13. Secrets, Credentials, and Task-Scoped Access

Even strong network isolation fails if code receives broad access keys. Enforce:

1. **Human SSO/MFA** for IDE and portal logins.
2. **Per-workspace/job identities** fetching environment-matched credentials.
3. **Just-in-Time (JIT) grants** for needed tasks with TTLs and policies.
4. **Resource-level authorization** at DBs, registries, queues, and cloud APIs.
5. **Secure secret delivery** via brokers/agents/SDKs/credential helpers—never displayed in the catalog.
6. **Verified revocation and offboarding** at resources, not just UI updates.
7. **Auditing** linking principal → scope → lease → resource → outcome.

### 13.1. Comparing Three Approaches

| Approach | Benefits | Risks |
|---|---|---|
| Shared static credentials | Simple initial setup | No user attribution; very hard to revoke cleanly |
| Per-user long-lived tokens | Better attribution | Long exposure windows on laptops/images |
| Scoped temporary credentials / workload identity | Shrinks scope/lifetime; clearer audits | Needs broker/issuer availability, refresh/revocation design |

**Temporary credentials still need protection.** Untrusted code inside a workspace can read and abuse short-lived tokens during their validity window. If a process needs no credentials, issue none.

### 13.2. Where Secrets Must Never Leak

- Git history or committed configs.
- Dockerfile `ARG`/`ENV`, layers, or caches.
- Process arguments, shell history, terminal tracing, or debug dumps.
- CI logs, artifacts, or caches.
- Overly readable Kubernetes Pod specs or environment variables.
- IDE extension logs or inappropriate browser storage.
- Support tickets, issues, chats, screenshots, or telemetry labels.
- Persistent volumes after workspace ownership changes or deletion.

When delivering secrets to processes, weigh lifetime, scope, file permissions, storage location, readers, and revocation. A **Kubernetes Secret** is a storage/delivery object—never automatically secure unless RBAC, encryption at rest, auditing, and mounts are configured properly.

### 13.3. Offboarding and Team Transfers

When a principal leaves a team:

1. Block new credential issuance under old permissions.
2. List active leases, grants, jobs, and workspaces for that principal.
3. Revoke at issuers/brokers and resources, or apply appropriate access blocks.
4. Terminate IDE sessions, network bindings, and data access rights.
5. Handle source/volumes per retention without recklessly wiping handoff data.
6. Verify **resources actually reject access**; if offline tokens expire only at TTL, report residual exposure windows and compensating controls.

Never mistake removing a user from a portal list for complete access revocation.

## 14. DLP, Egress, and Data Exfiltration Risks in Remote Workspaces

When data is region-bound, placing workspaces inside that region is only the first step. Data can leave via:

| Channel | Examples | Controls to Evaluate |
|---|---|---|
| **Outbound HTTP/HTTPS** | APIs, package uploads, webhooks | Proxies/gateways, allowlists, request policies |
| **DNS** | Queries encoding data in hostnames | Resolver policies, anomaly monitoring |
| **SSH / SCP / Git remotes** | Copying files or pushing repos externally | Authentication, allowed remotes, network policies |
| **IDE file sync / downloads** | Downloading source or datasets to laptops | Gateway permissions, data classification |
| **Clipboard / copy-paste** | Copying data through browser/IDE | Platform-appropriate policies and controls |
| **Logs / telemetry** | Request bodies or SQL queries emitted | Redaction, retention, access controls |
| **Build artifacts / caches** | Compiled private source or datasets | Artifact ACLs, registry region, retention |
| **Snapshots / backups** | Volume replication to other regions | Backup topology, encryption, data residency |
| **AI coding assistants / tools** | Prompts, file context, or command outputs | Data-source policies, outbound controls, user consent as needed |

**Network egress controls do not prevent all copying**, especially when users have legitimate download access or data enters artifacts/logs. Combine **data minimization, access classification, tool policies, approvals, and audits**. Never promise "absolute DLP" without verifiable mechanisms.

### 14.1. Reference Design for Restricted-Data Projects

A restricted-data project might require:

- Remote workspaces inside an approved region.
- Datasets mounted strictly per principal/tenant with task-scoped read access.
- Zero production dumps on laptops; synthetic fixtures for local workflows.
- Registry/Git egress routed through managed proxies.
- SSO-enforced IDE gateways gating file access and exports.
- Snapshots, logs, and artifact storage kept in-region under retention policies.
- No cloud roles allowing cross-boundary bucket copies.
- Regular testing of data-export blocks and egress restrictions.

Exact boundaries depend on **your organization's real data regulations**; never pick regions or retention periods arbitrarily.

## 15. Guardrails in Golden Paths: Safe Defaults, Accountable Exceptions

If the platform only publishes a doc saying "do not mount the Docker socket," developers may still tweak Pods manually. Guardrails should be **enforced configurations across templates, provisioners, admission controllers, and CI**, paired with verification tests.

### 15.1. Environment Profile Contract

An IDP can define a profile:

~~~yaml
# Hypothetical platform schema, NOT a built-in Backstage API.
apiVersion: platform.example/v1
kind: DevelopmentSecurityProfile
metadata:
  name: node-api-standard
  version: "2026.12"
spec:
  trustTier: internal-candidate
  execution:
    mode: remote-sandbox
    runAsNonRoot: true
    privileged: false
    hostSocketMountsAllowed: false
  network:
    defaultDenyIngress: true
    defaultDenyEgress: true
    approvedDestinations:
      - git-internal
      - registry-readonly
      - postgres-dev-binding
  data:
    allowedClassification:
      - synthetic
      - internal
    productionDatasetCopyAllowed: false
  identity:
    sharedAdminSecretAllowed: false
    workspaceScopedCredentials: true
  lifecycle:
    ownerRequired: true
    maxLifetimeHours: 72
    cleanupVerificationRequired: true
~~~

This is an **illustrative contract**. Writing `defaultDenyEgress: true` in YAML does not configure CNIs or proxies by itself; the platform team must translate it into runtime policies, verify enforcement, and block provisioning whenever critical guardrails cannot be enforced.

### 15.2. Self-Service API as a Control Point

When a developer clicks `Create workspace`:

1. Verify user and repo/project permissions.
2. Determine **trust tier** from authoritative data: PR source/event, repo policies, branch protection, project classification.
3. Resolve data classification, region, profile/toolchain, and resource dependencies.
4. Enforce policies for images, runtime classes, privileges, networking, secrets, quotas, and TTLs.
5. Provision via a **control-plane identity** with dedicated privileges, passing zero admin credentials to the workspace.
6. Create per-workspace identities and binding rules.
7. Run acceptance checks for isolation, connectivity, login, and workload readiness.
8. Report READY only once core conditions pass, recording policy version and audit logs.

If a cluster cannot enforce network policies required by a profile, **never silently create an open-egress workspace and label it compliant**. Route to a supported profile/cluster or return a blocked status with guidance.

### 15.3. Example API Request and Response

This is a **hypothetical custom IDP endpoint**, not a Backstage or Kubernetes API:

~~~http
POST /platform/v1/dev-workspaces
Authorization: Bearer <short-lived-user-token>
Idempotency-Key: workspace-request-unique
Content-Type: application/json

{
  "catalogRef": "component:default/checkout-api",
  "repositoryId": "scm-repo-415",
  "ref": "refs/heads/feature/checkout-validation",
  "profile": "node-api-standard@2026.12",
  "resourceClass": "medium",
  "region": "approved-dev-region"
}
~~~

Asynchronous response:

~~~json
{
  "operationId": "workspace-op-562",
  "workspaceId": "ws-174",
  "state": "VALIDATING",
  "policyRevision": "dev-sec-policy-2026-12",
  "statusUrl": "/platform/v1/dev-workspaces/ws-174"
}
~~~

**Never accept `trustTier` or `adminAccess` from clients as verified authority.** Policies must derive from trusted sources. HTTP 202 means the request was accepted for processing—not that the workspace is isolated. Backends need idempotency, checkpoints, error states, and cleanup on failed provisioning.

### 15.4. Time-Bound Exceptions

A legacy project needing a special debugger, privileged build, or out-of-allowlist API can request an exception:

| Field | Minimum Requirements |
|---|---|
| **Requester / owner** | Responsible principal and team |
| **Resource / scope** | Exact repo, workspace, network destination, and permissions |
| **Technical justification** | Why the default path cannot support it |
| **Risks and mitigations** | Threat assessment, extra isolation, monitoring |
| **Approver** | Risk-appropriate authority |
| **TTL / expiry** | Permission end date and review schedule |
| **Audit** | Operation ID, policy version, secret-redacted logs |
| **Exit plan** | Migration timeline or profile enhancement |

When multiple teams request the same exception, treat it as product feedback for the platform team: build a **dedicated supported profile** if safely maintainable rather than letting projects turn off policies.

## 16. Testing Isolation: Measure Real Behavior, Not Just Manifests

A platform team test suite should include:

### 16.1. Static Pre-Provisioning Checks

- No `privileged`, `hostPath`, or disallowed host socket mounts.
- Images/extensions from approved sources with valid versions and provenance.
- Pod SecurityContext, service accounts, and token mounts aligned with profile.
- Accurate network defaults, namespace labels, and exception mappings.
- Zero production secrets passed to test profiles.
- Compliant dataset classifications and regions.
- Volumes/resources tagged with owners, TTLs, and cleanup mappings.

This provides **configuration/policy validation**. It does not prove runtime enforcement actually works.

### 16.2. Dynamic Positive and Negative Tests

| Test | Expected Outcome | Meaning |
|---|---|---|
| Authorized developer opens their IDE | PASS | SSO/gateway works properly |
| Different developer opens that workspace | DENY | No cross-user session leakage |
| App reaches bound PostgreSQL sandbox | PASS | Golden path stays usable |
| App reaches another tenant's database | DENY | Data/network isolation holds |
| Workspace calls production endpoint | DENY | Environment boundary holds |
| Workspace hits unnecessary metadata/control-plane endpoints | DENY | Limits platform privilege escalation |
| Unreviewed PR job requests cloud release role | DENY | Trust policy separates code origins |
| Untrusted job writes to trusted cache | DENY / ISOLATE | Blocks build artifact poisoning |
| Workspace cannot edit Pod labels to open network | DENY | Policies cannot be self-bypassed |
| Deleted workspace reuses old credentials | DENY or bounded TTL window documented | Verified revocation |

These are **controlled acceptance tests** on authorized sandboxes, not instructions for unauthorized penetration testing on corporate networks. Negative checks must confirm the intended denial—DNS or service outages do not prove policies blocked traffic.

### 16.3. When Must Status Report BLOCKED or UNKNOWN?

Never mark a workspace `SECURE/READY` if:

- The CNI fails to enforce policy-mandated default deny.
- The workspace Pod unexpectedly holds `cluster-admin` privileges.
- Another tenant's volume is mounted by mistake.
- The secret broker skips verifying workspace identity.
- The data region violates policy.
- Critical isolation checks fail or cannot execute.

If verification services are unreachable, report **UNKNOWN/DEGRADED** and block or restrict features per policy—never fail open to allow-all.

## 17. Observability, Anomaly Detection, and Incident Response

Observability is not about watching every command a developer types. Collect enough signal to **prove guardrails work, detect boundary crossings, and investigate incidents**, while honoring privacy and avoiding needless source/data retention.

### 17.1. Useful Signal Groups

| Group | Example Telemetry | What Must Be Protected |
|---|---|---|
| **Workspace lifecycle** | Created/Ready/Suspended/Deleted, owner ID, profile revision, region | Private repo/branch names and personal metadata |
| **Policy decisions** | Allow/deny, rule ID, version, trust tier, exception expiry | Never log credentials or confidential payloads |
| **Network enforcement** | Egress denials, endpoint classes, flow counts, destination types | Avoid arbitrary payloads or unnecessary personal IPs |
| **Identity / sessions** | Token issuance, resource scopes, revocation outcomes, anomalous auth | Never store raw access tokens, JWTs, or passwords |
| **Container / VM runtime** | Privilege requests, host mount attempts, process anomalies | Never leak source via process arguments |
| **Storage / data access** | Volume mount authorizations, bucket denials, export audits | Sensitive classifications and file paths |
| **Build / CI** | Untrusted vs. trusted job context, cache provenance, artifact signatures | Never expose secrets in build logs |
| **Resource cleanup** | Workspace → PVC/network/role/binding mapping, orphan counts | Retention and tenant details |
| **Developer experience** | Bootstrap failures, time-to-first-test, policy-denied tasks, support tickets | Never surveil personal work content |

**High policy denial rates do not automatically prove either strong security or malicious developers.** They often expose misconfigured templates, missing registry allowlists, or network outages. Correlate incidents with real developer journeys.

### 17.2. End-to-End Audit Trail

An investigable event should trace:

~~~text
request_id / operation_id
  -> authenticated principal
  -> canonical repository / component ref
  -> workspace / CI job identity
  -> security profile + policy revision
  -> approved resource bindings
  -> decision allow/deny + enforcement result
  -> resource access outcome
  -> credential expiration/revocation
  -> cleanup/retention outcome
~~~

Protect IDs with ACLs/tenant scoping. Never use raw tokens as correlation IDs. A portal policy decision alone does not prove a resource blocked access if an alternate route remained open.

### 17.3. Triage Priorities

Upon detecting out-of-scope access:

1. **Preserve minimal, safe evidence:** operation IDs, timestamps, policies, sanitized logs, resource IDs.
2. **Contain blast radius** within authorized scope: revoke leases, block routes, suspend workspaces, or isolate runners as needed.
3. **Determine scope:** which data was read/modified, and was there cross-tenant or production impact?
4. **Assess credentials:** were tokens, service accounts, registry access, SSH/sessions, or secrets exposed?
5. **Fix root cause:** bad policy, host socket mount, untrusted code, shared cache, stale image, or misclassified data.
6. **Recover cleanly:** rotate tokens, rebuild clean workspaces/images, verify negative tests.
7. **Post-incident review:** timeline, root cause, owners, regression tests, and DX improvements.

Incident handling must respect authorization and evidence preservation; avoid reflexively wiping an entire workspace if forensic evidence would be lost, unless urgency and policy dictate it.

## 18. Practical Scenario Runbooks

### 18.1. Dev Container Requests Host Docker Socket Mount

**Symptom:** a project template or README requires `-v /var/run/docker.sock:/var/run/docker.sock` to run integration tests.

**Risk:** processes can drive the host Docker API to launch containers, mount host volumes, and reach outside project boundaries. In many setups, this approaches host-root equivalence.

**Runbook:**

1. Verify whether the task genuinely needs a container engine or merely a test database/queue.
2. If only dependencies are needed, use a controlled service provisioner or Compose setup.
3. If containerized builds/tests are truly required, evaluate rootless builders or a managed remote/VM sandbox profile.
4. For any privileged exception, bind user/team/project, isolated node/VM, TTL, auditing, and review.
5. Never add host socket mounts to the **default golden path** to work around one edge case.

**Do not:** disable `privileged` checks or mount host filesystems for all portal users.

### 18.2. Workspace Accesses Another Tenant's Database

**Symptom:** developer A accidentally or via tests reads records inside sandbox B.

**Runbook:**

1. Restrict access per policy and consider isolating affected workspaces/resources.
2. Inspect binding scopes, DB users/roles, schema/prefix/row-level policies, and networking.
3. Verify no shared admin credentials or overly broad service accounts were used.
4. Determine which data was accessed and follow data-classification/incident rules.
5. Fix IAM/ACLs or resource provisioning, rotating/revoking credentials as needed.
6. Run negative tests from principal A to B and vice versa; close the incident only after checks pass.

**Do not:** merely rename schemas or databases while keeping shared credentials intact.

### 18.3. NetworkPolicy Exists in Git Yet Workspace Reaches the Internet

**Symptom:** default-deny manifest merged, yet egress tests from the Pod reach an unapproved endpoint.

**Runbook:**

1. Check namespace, Pod labels, and other policies selecting the same Pod.
2. Verify CNI support/enforcement for NetworkPolicy and its running version.
3. Inspect `hostNetwork`, node/metadata routes, IPv6, DNS caching, and proxy/gateway paths.
4. Check whether YAML structure made `to` selectors unexpectedly broad.
5. Verify tests ran inside the target Pod/namespace—not from a laptop or control-plane host.
6. If a mandatory guardrail fails enforcement, **block/suspend affected profiles** per policy and fix instead of reporting compliant.
7. After remediation, verify both positive tests to registries/dev DBs and negative tests to blocked endpoints.

**Do not:** assume security works simply because the Kubernetes API accepted the NetworkPolicy object.

### 18.4. Fork PR Attempts to Assume a Cloud Role in CI

**Symptom:** an untrusted job requests an OIDC token or finds cloud keys in variables.

**Runbook:**

1. Identify the exact job, event, ref, repo, and active trust tier.
2. Inspect the cloud trust policy, issuer, audience, subject, and role permissions.
3. Block untrusted jobs from privileged secrets or role sessions; split workflows.
4. Audit exposed runners, artifacts, caches, and logs.
5. Check write permissions on protected branches, release artifacts, and deployment workflows.
6. Re-test in a sandbox under tightened policy to prove out-of-scope privilege requests fail.

**Do not:** relax trust policies to let all PRs pass, or merely shorten the TTL on an overly broad cloud admin role.

### 18.5. Registry Dependency Installs Yet Package Script Finds Tokens

**Symptom:** security tests catch a post-install script reading user registry or cloud credentials.

**Runbook:**

1. Quarantine or block the suspicious package/script; inspect source trustworthiness and integrity.
2. Identify readable credentials, scopes/TTLs, and whether logs/artifacts captured tokens.
3. Revoke/rotate exposed credentials per risk; audit for anomalous usage.
4. Move builds/installs into least-privilege sandboxes without mounted host credentials.
5. Review lockfiles, package provenance, and code diffs.
6. Add regression tests for package installation and credential isolation.

**Do not:** believe lockfiles prevent malicious install scripts from running; lockfiles identify dependencies, not runtime privilege boundaries.

### 18.6. Restricted Data Exfiltrated from Workspace

**Symptom:** egress telemetry or user reports show restricted data leaving via IDE downloads, APIs, or artifacts.

**Runbook:**

1. Trigger organizational data-incident response procedures.
2. Tighten egress routes or isolate the workspace within authorized powers.
3. Identify dataset source, principal, path, region, and destination.
4. Audit related artifacts, logs, backups, shared links, and credentials.
5. Purge/revoke at destinations where authorized and legal—without destroying needed forensic evidence.
6. Update classifications, admission checks, egress/DLP controls, and export permissions.
7. Re-test with synthetic datasets to ensure legitimate workflows still run.

**Do not:** claim "exfiltration is impossible because the workspace sits in a private subnet" while download, copy-paste, or artifact upload paths exist.

### 18.7. Deleted Workspace Leaves Volumes or Credentials Behind

**Symptom:** portal shows `DELETED`, yet cloud inventory retains PVCs, buckets, or service accounts with active rights.

**Runbook:**

1. Trace workspace ID → volumes / secret leases / network bindings / provider resource IDs.
2. Separate policy-retained data from orphaned resources.
3. Revoke sessions/credentials or block access per provider capabilities.
4. Clean up strictly by **exact resource ID and owner mapping**—never by name prefix.
5. Verify actual provider/control-plane state and update operation status.
6. Alert reconciliation whenever cleanup misses deadlines.

**Do not:** treat IDP database records as proof of deletion across external providers.

### 18.8. Secure Environment Blocks Developers from Running Tests

**Symptom:** policies block required package indexes or test DBs, breaking setup.

**Runbook:**

1. Identify project profile, trust tier, network rules, and resource bindings.
2. Separate **legitimate policy denials** from profiles missing valid dependencies.
3. If legitimate, add a tightly scoped allow rule through review—never open the entire Internet.
4. If disallowed, supply a mock, mirror, or alternative sandbox with matching capabilities.
5. Update doctor, docs, and templates with concrete remediation steps.
6. Track time-to-first-test and repeat ticket volume after the fix.

**Do not:** flip the whole profile to `allow-all egress` or hand out admin tokens to unblock one dependency.

## 19. Measuring Isolation Quality Alongside Work Effectiveness

An IDP tracking only workspace counts ignores both security and usability. Measure three groups: **guardrail enforcement, resource hygiene, and developer task success**.

| KPI | Proposed Definition | Purpose |
|---|---|---|
| **Isolation acceptance pass rate** | Workspaces/profiles passing all mandatory isolation tests / total valid checks | Are guardrails actually enforced? |
| **Cross-tenant access test success (deny)** | Negative tests properly blocked / total valid negative tests | Is data/network separation holding? |
| **Untrusted job privilege exposure** | Untrusted jobs holding out-of-policy access / evaluated jobs | Trust boundary risk |
| **Privileged exception backlog** | Active/overdue exceptions by risk tier | Security debt and migration progress |
| **Secret exposure incidents** | Token leak incidents across repos/logs/images/caches per period | Secret handling quality |
| **Egress violation attempts** | Blocked/unblocked attempts by rule and category | Surfaces missing policies or anomalies |
| **Data classification compliance** | Workspaces in compliant regions/datasets / in-scope workspaces | Data protection |
| **Credential revocation latency** | From revocation request to confirmed resource denial | Residual privilege window |
| **Orphaned resource rate** | Post-cleanup PVCs/roles/network bindings left against policy / resources due for cleanup | Lifecycle and cost hygiene |
| **Bootstrap success rate** | Environments passing setup/doctor/smoke checks / valid creations | Security not breaking golden paths |
| **Time-to-first-productive-task** | From selecting profile to passing test or editing code | Real-world experience |
| **Policy-denied task remediation time** | From denial error to valid resolution | Policy friction |
| **Workspace stability** | Sessions free of unexpected IDE/network errors / valid sessions | Reliability and usability |
| **Developer task completion** | Hands-on tasks completed unaided / attempted tasks | Does the product enable delivery? |

### 19.1. Pilot Evaluation Example

Suppose a pilot creates **120 valid workspaces**:

- **108 workspaces** pass all mandatory isolation tests and run smoke tests.
- **7 workspaces** are properly blocked for incompatible policy/region configs.
- **5 workspaces** fail bootstrap or enforcement and require platform fixes.

If **108 workspaces** are both **safe and usable**:

~~~text
Safe-and-usable workspace rate = 108 / 120 × 100% = 90%
Correctly blocked requests     =   7 / 120 × 100% ≈ 5.8%
Platform remediation needed    =   5 / 120 × 100% ≈ 4.2%
~~~

Numbers are **illustrative only**. Formal reporting must separate pre-provisioning policy rejections from provisioned workspaces, keeping denominators consistent across periods. A properly blocked request is a **valid protective event**, yet UX still needs clear explanations or alternatives.

### 19.2. Measurement Quality and Privacy

- Slice by project type, region, trust tier, local/remote/CI, OS/architecture, and profile version.
- Separate P50/P95 startup times from actual developer task-completion times.
- Never log keystrokes, clipboards, source code, or arbitrary terminal history to "measure productivity."
- Low-count incident metrics often need absolute counts and qualitative review alongside percentages.
- Never infer safety from "zero alerts"—tests or telemetry may simply lack coverage.
- Evaluate policy changes on two questions: does the rule block the proven attack path **and** keep legitimate workflows running?

### 19.3. Sample Scorecard

| Item | PASS When | Remediation |
|---|---|---|
| **No privileged runtime** | Pods/images match security profile with tested enforcement | Fix template/runtime or switch sandbox profile |
| **No shared admin credentials** | Workspace identities carry tight scopes and TTLs | Migrate to broker / workload identity |
| **Approved data region** | Workspaces, volumes, logs, and sandboxes stay in approved regions | Relocate or switch profile |
| **Minimal egress** | Negative tests block out-of-policy endpoints | Fix policy/CNI/proxy |
| **Tenant storage isolated** | No cross-tenant volume mounts or reads | Fix storage IAM/ACLs and mappings |
| **Untrusted CI isolated** | PR tests lack privileged roles/caches | Separate workflows and runners |
| **Cleanup verified** | Volumes/leases/network rules reconciled cleanly | Add reconciliation and auditing |
| **Task usable** | Developers run setup/tests and debug via docs | Improve golden path and doctor |

Scorecards guide improvements, yet **never replace runtime verification**. A green PASS cell in a portal proves nothing if tests are stale or source policies drifted.

## 20. Implementation Roadmap for Platform Teams

### Phase 1 — Understand Scope and Risk Tiers

1. Inventory top project types, devices, workspaces, and CI workflows.
2. Catalog data tiers (synthetic, internal, restricted) and permitted regions/export paths.
3. Map untrusted code sources: fork PRs, package installers, editor extensions, code generators, scripts.
4. Map trust boundaries and anywhere privileged credentials could surface.
5. Baseline setup times, shared tokens, policy exceptions, and cross-tenant negative tests.

### Phase 2 — Build One Secure Golden Path per Project Type

1. Publish a versioned, owned profile with a support matrix for a common project type.
2. Provide local Dev Containers with pinned toolchains/lockfiles and synthetic data, avoiding broad host credential mounts.
3. Provide remote workspaces with per-workspace identities, quotas, and network/storage policies.
4. Split CI jobs for untrusted PRs vs. releases with no shared privileged tokens or caches.
5. Run positive smoke tests and negative isolation tests before declaring READY.

### Phase 3 — Integrate with the IDP

1. Service catalog holds Components, owners, docs, and logical dependencies—**zero raw secrets**.
2. Templates pick security profiles aligned with project type and data classification.
3. Self-service APIs validate permissions, trust tiers, regions, quotas, and expirations.
4. Provisioners create workspace/sandbox bindings with resource IDs and network/identity guardrails.
5. Portal displays enforcement states, actionable errors, and allowed next steps.
6. Operations maintain audits, token revocation, resource cleanup, and support runbooks.

### Phase 4 — Operate and Scale

1. Re-verify configs and enforcement after CNI, cluster, image, or broker upgrades.
2. Track CVEs/base images and roll out profile updates via PRs with rollback support.
3. Audit offboarding, rotation/revocation, and workspace deletions.
4. Track safe-and-usable rates, time-to-first-test, exception age, orphan costs, and user feedback.
5. Add Java/Python/Go/IaC, GPU, build-container, or restricted-data profiles as real demand proves out.

### 20.1. A Valuable MVP

An MVP does not need every security product or VM hypervisor on day one:

- One supported project type with **synthetic fixtures** and explicit data classification.
- Local or remote profiles with **non-privileged execution and zero shared admin tokens**.
- Private IDE/preview access and egress narrowed to required dependencies.
- Resource owners, TTLs, workspace-scoped identities, and verified cleanup.
- Separate untrusted and trusted CI workflows.
- Doctor checks and positive/negative tests with clear remediation paths.
- Minimal dashboard tracking bootstrap success, policy enforcement, and tickets.

An MVP nailing fundamental boundaries beats a flashy "secure" dashboard where nobody actually verifies egress or resource credentials.

## 21. Case Study Exercise: Securing the checkout-api Environment

**Context:** An enterprise has 160 developers on Linux, macOS ARM64, and Windows/WSL2 building TypeScript APIs, Java workers, and Python data pipelines. It runs:

- **Developer Portal** launching local Dev Containers or remote Kubernetes workspaces.
- **Private source control and package registries**; CI builds internal and external pull requests.
- **Dev PostgreSQL**: some per-workspace databases, some shared instances.
- **Production DB and customer data** in a strictly regulated region.
- **Remote IDE gateway** and shared build caches.
- **Cloud roles** currently used by several CI jobs to upload artifacts.

The platform team discovers:

1. A Dev Container template mounts the host Docker socket to run Testcontainers.
2. A remote workspace sets `privileged: true` and mounts the default service-account token.
3. A NetworkPolicy specifies default-deny, yet the workspace still reaches an unapproved public endpoint.
4. A fork PR runs a `postinstall` script and can write into a cache read by protected release jobs.
5. One team copies production DB dumps onto laptops to debug bugs.
6. A deleted workspace leaves behind an active PVC and valid cloud credentials.

### Requirements

1. **Threat model:** list assets, principals, attack surfaces, trust boundaries, and worst-case impacts for all six findings.
2. **Data classification:** propose synthetic fixtures, classification tiers, regions, and policies for debugging sensitive data bugs.
3. **Execution layering:** select sandboxes for untrusted PRs, approved internal code, and privileged provisioning; explain why standard containers may fall short.
4. **Network topology:** map paths among IDE gateway, workspaces, Git/registries, DB sandboxes, and control plane; highlight required ingress/egress controls.
5. **Kubernetes security:** propose at least five Pod hardening controls and note each control's limitations.
6. **NetworkPolicy:** explain why default-deny YAML might fail to block the Internet, and design positive/negative verification tests.
7. **Credentials:** separate human SSO, workspace identity, CI job identity, cloud roles, and DB roles without shared admin secrets.
8. **CI:** separate fork PR validation from protected release workflows, and prevent cache/artifact poisoning.
9. **Data storage:** establish rules for PVCs, dev DBs, object storage, logs, snapshots, and retention across suspend/delete.
10. **Resource lifecycle:** design mappings from workspace ID → PVC/lease/network/binding/provider IDs and safe cleanup runbooks.
11. **Policy exceptions:** a Java service genuinely needs containerized integration tests; propose safer alternatives to unmanaged host Docker socket mounts.
12. **Measurement:** define three security KPIs and three Developer Experience KPIs with denominators and slicing by project/region/trust tier.
13. **Acceptance tests:** write at least four positive tests proving usability and six negative tests proving boundaries hold.

### Solution Hints

**Finding 1:** Host Docker sockets carry near-root host risk. Offer a dedicated build/test service or isolated VM sandbox instead of mounting sockets into every project.

**Finding 2:** Switch remote workspaces to non-root, drop privileges/capabilities, disable automatic service-account token mounts, and enforce quotas alongside dedicated network/volume identities.

**Finding 3:** Check CNI enforcement, overlapping policy selectors/rules, NodeLocal DNS/host routes, egress proxies, and test from live processes rather than trusting API objects.

**Finding 4:** Fork PRs must never get release secrets or roles; isolate runners/caches and build trusted artifacts from reviewed protected sources.

**Finding 5:** Prohibit copying production datasets to laptops; use synthetic fixtures or in-region remote data sandboxes with export/logging controls.

**Finding 6:** Track workspace/resource IDs, revoke credentials, honor retention, clean up PVCs and network rules, and mark deleted only after verification.

KPIs can include negative isolation pass rate, residual privileges, orphaned resource counts, bootstrap success, time-to-first-productive-task, and policy-denied remediation time. Measure both **protection** and **developer flow** so security never turns into manual ticket queues.

### Evaluation Rubric

| Criterion | Passes When |
|---|---|
| **Clear boundaries** | Distinguishes local, remote, CI, control plane, resource, and data boundaries |
| **No control illusions** | Never treats containers, namespaces, or NetworkPolicy alone as absolute security |
| **Enforced permissions** | Human/workload identities and data ACLs enforced at targets |
| **Evidence-based tests** | Positive and negative tests executed from real processes/tenants |
| **Safe lifecycles** | Covers TTLs, cleanup, revocation, retention, and partial-failure handling |
| **Usable workflows** | Provides Dev Container/remote/CI golden paths for real engineering work |
| **Operability** | Clear owners, runbooks, policy versions, audits, support, and KPIs |

## 22. Self-Check Questions

1. Why can opening a repository inside a Dev Container still put the host laptop at risk?
2. In this context, does "untrusted code" always mean proven malware?
3. How do the data, network, and code-execution axes differ? Give an example where one axis fails to protect another.
4. Why is a Kubernetes namespace not a complete security boundary on its own?
5. How does a container sharing the host kernel differ from a VM/microVM in a threat model?
6. Is a Pod running `runAsNonRoot` sufficient to run fork PRs alongside sensitive data?
7. How severely can a mounted Docker socket or privileged container expand blast radius?
8. Why can a schema-isolated database still leak data if SQL roles are overly broad?
9. How do synthetic fixtures differ from a production dump that merely scrubbed customer names?
10. When a workspace suspends, are access tokens and persistent volumes guaranteed to be deleted?
11. Why does a private subnet fail to prevent exfiltration via IDE downloads, logs, or artifacts?
12. How must IDE gateway ingress controls be distinguished from workspace egress controls?
13. Can standard Kubernetes NetworkPolicies natively filter HTTP methods or FQDNs?
14. Why can two NetworkPolicies selecting the same Pod widen allowed traffic instead of canceling each other out?
15. If the CNI does not enforce policies, what false assurances does declaring default-deny create?
16. Which positive and negative tests must pass before marking a workspace `READY`?
17. How do you protect privileged release workflows from unreviewed PR code?
18. Does CI OIDC federation automatically prevent fork PRs from assuming cloud admin roles?
19. How can cache poisoning compromise trusted builds?
20. Why do short-lived credentials still require audience, scope, resource ACLs, and revocation design?
21. When a deleted workspace leaves a PVC behind, which identifiers guide safe lookup and cleanup?
2. Why do secret scanning and image scanning not replace runtime isolation?
23. When a secure profile blocks a needed registry, how do you improve DX without opening the entire Internet?
24. What defines a well-governed security exception with an owner, expiration, and exit plan?
25. What security and experience issues can a high "Pod Running rate" hide?
26. Why must authorization be verified at target systems rather than trusting portal approval status alone?

## Reference Glossary

| Term | Meaning |
|---|---|
| **Untrusted code** | Code lacking sufficient vetting for the privileges of an execution context |
| **Threat model** | Structured view of assets, actors, attack paths, boundaries, and mitigations |
| **Trust boundary** | Point where data, privileges, or trust assumptions change between components |
| **Sandbox** | Environment constraining what code and processes can access or mutate |
| **Multi-tenant isolation** | Preventing one workload/user from reaching another's rights or data |
| **Ingress / egress** | Network traffic entering / leaving an execution zone |
| **Default deny** | Allowing only explicitly declared traffic or actions |
| **Kubernetes NetworkPolicy** | API expressing Pod network rules via selectors/IPs/ports when CNI-enforced |
| **Pod SecurityContext** | Pod/container settings governing process identity and runtime privileges |
| **Capability** | Specific privilege or action available to a process or principal |
| **Workload identity** | Identity assigned to a process, job, or workspace |
| **Scoped credential** | Credential usable only within bounded resources, actions, and TTL |
| **Data classification** | Sensitivity tiers and handling rules for data |
| **DLP** | Controls reducing unauthorized data leakage, export, or access |
| **Cache poisoning** | Injecting untrusted content into caches/artifacts reused by trusted contexts |
| **Blast radius** | Scope of impact if a bug, credential, or process is abused |
| **Golden path** | Platform-supported workflow with secure defaults and guardrails |

## Conclusion

**Isolating data, networks, and untrusted code in development environments** is not simply "enabling Docker" or "putting Pods in a namespace." Effective isolation starts with a **threat model**, then layers **data classification and per-tenant access, purposeful network ingress/egress, risk-matched runtime sandboxes, least-privilege workload identities/credentials, policy enforcement, and positive–negative testing**. Local machines, Dev Containers, remote workspaces, and CI serve different roles and must never inherit shared networks, secrets, or privileges merely for sharing a repository.

In an **Internal Developer Platform**, these principles must become **practical golden paths**: the service catalog guides users to the right projects and owners; templates pick safe profiles; self-service APIs provision workspaces, dependencies, and scoped access; the platform operates lifecycles and detects drift; and developers get clear errors, remediation paths, and capable environments. Quality is proven both by **boundaries holding firm** and by **developers building, testing, debugging, and shipping PRs safely with minimal friction**—never by a configuration badge or raw count of policies.
