# Identifying Threat Actors and Initial Access in Container Systems

## Learning Objectives and Scope

Within the **Threat Modeling** chapter of `DEVSECOPS_CONTAINER_SECURITY`, this lesson shows how to determine **who can attack**, **where they enter the system**, **what privileges they hold initially**, and **which paths lead from the entry point to the assets needing protection**. This is the first step in building a verifiable threat model, laying the groundwork for lessons on image design, vulnerability scanning, SBOMs, registry protection, Linux privilege limits, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response.

After completing this lesson, learners will be able to:

1. Distinguish between a *threat actor*, threat source, *entry point*, *initial access*, privilege escalation, and final attack objective.
2. Identify threat actor groups relevant to each trust boundary along the chain **source code → build/CI → registry → deployment → runtime → data**.
3. Formulate evidence-backed assumptions about an actor's initial capabilities and privileges; avoid assuming the attacker starts with `root` or `cluster-admin`.
4. Build a table of initial access paths, preconditions, potential impact, defensive layers, and detection signals in container/Kubernetes systems.
5. Derive prioritized threat scenarios and verification questions from an illustrative architecture to assign to development, platform, and security teams.

> The scope of this lesson is **identifying and modeling** initial access paths for defensive purposes. The attack paths below are hypothetical scenarios; they do not assert that any specific system is vulnerable or compromised.

## 1. Concepts to Distinguish Before Modeling

| Concept | Meaning in threat modeling | Container/Kubernetes example |
| --- | --- | --- |
| **Threat actor** | Entity with intent or capability to perform unauthorized actions; may be external, internal, a compromised supplier, or acting via stolen accounts | Someone holding CI runner credentials; an attacker targeting a public app |
| **Asset** | Something requiring protection for confidentiality, integrity, or availability | Customer data, image signing keys, registry, Kubernetes API, deploy permissions |
| **Attack surface** | Components, interfaces, or mechanisms an actor can interact with | APIs, webhooks, SSO login, dependencies, registry, admin endpoints, nodes |
| **Entry point** | Location/interface where an attack chain can begin; does not imply successful compromise | Public `/upload` API, image push action, CI UI, Kubernetes API endpoint |
| **Initial access** | First foothold or privilege an actor gains **inside the system boundary under review** | Code execution in an API process, logging in with a CI account, unauthorized image push |
| **Initial identity/privileges** | Who the system recognizes and the corresponding permission set at first access | Anonymous HTTP client, app user, Git `developer`, service account in a namespace |
| **Privilege escalation** | Gaining privileges beyond currently held permissions | From an unprivileged process to host manipulation, from Pod rights to broader API access |
| **Lateral movement** | Reaching other components from a controlled component | From a compromised Pod to internal services or a cloud account |
| **Objective/impact** | What the actor aims to achieve or the potential consequence | Data leakage, image tampering, service disruption, deployment takeover |

**Most important question:** “What exact capabilities does the threat actor hold *initially*?” Answers like “has container access” or “is a hacker” are too vague. Be explicit: can send unauthenticated HTTP requests; holds a read-only Git account; holds a registry token restricted to pushing repo A; or can execute code under UID 10001 inside a specific Pod.

Do not equate “can send requests to an endpoint” with “authenticated successfully”, “has RCE” with “has root”, or “has a service account token” with “has cluster-admin”. These are distinct steps and assumptions; each step requires its own success preconditions.

### 1.1. The Definition of *Initial Access* Depends on the Boundary Under Analysis

If the scope is an **HTTP application**, an unauthenticated request is an external interaction; a flaw yielding code execution inside the process may be considered initial access. If the scope is the **software supply chain**, compromising an account authorized to edit a build workflow already constitutes initial access to the supply chain, even before touching a production Pod. If the scope is a **cluster**, using a leaked kubeconfig to perform an API-accepted operation can be initial access to the cluster.

A single attack path may contain multiple “initial accesses” relative to different boundaries. Explicitly state the **system boundary** to avoid terminology debates and help teams place controls at the right layer.

## 2. Identifying Assets and Trust Boundaries Before Listing Actors

You cannot determine how “dangerous” an actor is without knowing what the system protects, which access paths exist, and which components the system trusts.

For a containerized product, compile a minimum list:

- **Business assets:** customer data, transactions, partner access keys, uptime, and processing result integrity.
- **Supply chain assets:** source repositories, lockfiles, build recipes, CI runners, build secrets, images, digests, SBOMs, signatures/attestations, registries.
- **Control assets:** deployment configs, GitOps repositories, Kubernetes API, RBAC permissions, admission policies, cloud identities, admin tokens.
- **Runtime assets:** container processes, Linux namespaces/capabilities, nodes/kernel, runtime sockets, volumes, Pod network, service-to-service credentials.
- **Observability and recovery assets:** audit logs, image provenance, events, metrics, data backups, and credential revocation / rollback capabilities.

An illustrative architecture is shown below. Solid lines represent legitimate flows, and each block represents a distinct administrative domain or trust level:

```mermaid
flowchart LR
    U[Internet User] -->|HTTPS| I[Ingress / API gateway]
    subgraph S[Development and build zone]
        G[Git repository] --> CI[CI runner / build]
    end
    subgraph R[Artifact distribution zone]
        REG[Private registry]
    end
    subgraph K[Production Kubernetes zone]
        AD[Admission & Deployment]
        API[API Pod]
        DB[(Database)]
        OBS[Audit & runtime telemetry]
        AD --> API
        API -->|Permitted connection| DB
        API -.-> OBS
    end
    CI -->|Push image| REG
    REG -->|Pull by digest| AD
    I --> API
    IAM[IdP / Secrets / Cloud IAM] -. Identity, privileges .-> CI
    IAM -. Identity, privileges .-> API
    IAM -. Identity, privileges .-> AD
```

**Boundaries to mark:** Internet ↔ ingress; developer ↔ repository; repository ↔ runner; runner ↔ registry; registry ↔ deployment; control plane ↔ Pod/node; Pod ↔ database/secret manager; cluster ↔ cloud IAM. A real design may also include a GitOps controller, artifact signing service, mesh, or runtime security agent; add them if they actually exist in the target system.

A diagram that merely lists components without showing **who may cross each boundary, via which authentication mechanism, and what actions are permitted** is insufficient to identify initial access paths.

### 2.1. Entry Point Matrix Across Boundaries

| Boundary | Reachable interfaces | Common initial identities/privileges | Data to verify |
| --- | --- | --- | --- |
| Internet → application | APIs, login UI, uploads, webhooks, ingress | Anonymous client or standard app user | Which endpoints are public, authn/authz, rate limiting, input handling path |
| Developer → source | Git web UI, Git tokens, pull requests, workflow config | Developer, contributor, bot, reviewer | Branch protection, workflow edit rights, review rules, commit audit |
| External systems → CI | Webhooks, dependency actions, self-hosted runners, CI API | Bot/runner identity, job token, integration account | Triggers, runner isolation, token permissions, secret scope |
| CI → registry | Push API, manifest/tag updates, artifact signing | Repo-scoped push credential or broader credential | Registry authorization, tag rules, signatures, push audit |
| Registry → cluster | Image pull, admission, GitOps sync | Pull identity, deploy identity, controller | Digest pinning, signer trust policy, GitOps permissions |
| Users/automation → Kubernetes API | Kubeconfig, service account tokens, API endpoint | User/robot with specific Role/ClusterRole | Effective RBAC, network conditions, MFA/IdP, audit |
| Pod → API, cloud, and internal services | Mounted tokens, workload identity, metadata endpoint, network | Process UID, service account, IAM role, network identity | Token mount, RBAC, cloud IAM, NetworkPolicy, egress, secret access |
| Node/host → runtime | Runtime socket, SSH, kubelet/runtime API, host filesystem | Node admin, host process, or admin identity | Node access, socket mounts, hostPath, hardening/patching |

The interfaces in this table are **candidates**. Never assume every Kubernetes cluster exposes a public API, every workload mounts a token, or every CI uses self-hosted runners. Mark `Yes / No / Unverified` based on the real architecture.

## 3. Typical Threat Actor Groups

Identify actors by **starting position, existing privileges, and usable capabilities**, not merely generic labels like “external hacker” or “insider”. A compromised internal account may be operated by an external actor; in that case, record both the **operator** and the **identity the system sees**.

| Actor group | Assumed initial privileges/capabilities | Potential access points | Objectives or impacts to evaluate |
| --- | --- | --- | --- |
| **Unauthenticated Internet visitor** | Sends requests to public endpoints without application credentials | Ingress, web/API, upload, webhook | Exploit bugs to gain code execution or read out-of-scope data |
| **Low-privilege application user** | Valid login, limited to viewing/editing own data | Authenticated APIs, import/export features | Access other users' data via authorization flaws, abuse privileged functions |
| **Actor with leaked credentials** | Holds a valid token/password/key within that credential's exact scope | Git, CI, registry, cloud IAM, Kubernetes API | Modify pipelines, push images, read resources allowed by the token |
| **Malicious/compromised contributor or dependency maintainer** | Able to submit code, packages, or updates to a dependency source | Pull requests, package registries, actions/plugins, base images | Introduce malicious changes into builds or trusted artifacts |
| **Authorized internal personnel** | Repo, cluster, registry, or environment rights tied to job role | Consoles, CI/CD, kubectl, secret manager | Misuse privileges, make out-of-duty changes, bypass approval workflows |
| **Third-party vendor/integration** | Granted webhook/API tokens or integration rights in part of the system | SCM apps, CI integrations, image sources, SaaS APIs | Abuse trust between the organization and the third party |
| **Actor controlling a Pod** | Can execute within a specific process/container; privileges depend on config | Pod filesystem, network egress, mounted tokens, kernel API | Exploit overly broad privileges to move laterally, steal Secrets, or attack nodes |
| **Actor with node/host privileges** | Accesses node OS or runtime with corresponding privilege level | SSH, runtime sockets, kubelet, host filesystem | Impact workloads on the node and associated data/credentials |

“Controlling a Pod” may be an **intermediate state**, not the starting actor. When modeling the full chain, explain how they obtained that foothold: application flaw, malicious image, leaked token, or abused deploy rights.

### 3.1. Binding Actors to Verifiable Capabilities

Use four dimensions to avoid subjective descriptions:

1. **Vantage point:** on the Internet, on a workstation, inside the CI network, inside a namespace, or on a node?
2. **Identity:** anonymous, end-user, Git contributor, CI job token, registry bot, Kubernetes service account, or cloud role?
3. **Permitted actions:** send requests, edit branches, trigger builds, push repos, create Pods, read ConfigMaps, call internal services...?
4. **Constraints:** restricted to one repository/namespace, requires approval, restricted to specific IPs/VPN, token TTL, monitoring/audit, blocked egress...?

Example of a strong actor profile:

> **ACT-CI-01 — Holder of a leaked CI token.** Authorized to trigger jobs and read build logs for project `catalog`, but **not** permitted to edit protected branches, lacks artifact signing keys, and can only push to `registry.example.com/catalog/testing`. Token lifetime is unknown. Hypothesized objective: introduce an unauthorized image into staging. Need to verify the job token's effective permissions and registry protections.

This profile states testable assumptions. If verification reveals the token can actually push production images, update the model and raise the risk assessment.

### 3.2. Motivation Does Not Replace Technical Preconditions

Motivation may be financial gain, service disruption, espionage, sabotage, or unauthorized testing. However, **severity cannot be inferred from motivation alone**. A highly motivated attacker who cannot reach any entry point may be less viable than a leaked automation account permitted to push production images. Prioritization must weigh reachability, exploit preconditions, effective privileges, controls, and impact together.

## 4. Key Initial Access Paths in Container Security

Classify initial access paths by the **door the actor passes through**, then record the first achieved outcome. These scenarios are framed for control and monitoring design, without assuming every component exists in a given project.

### 4.1. From Public Application to Container Process

**Origin:** anonymous actor or low-privilege app user. **Entry point:** HTTP/TCP endpoints, queue consumers, file imports/uploads, or webhooks. **Preconditions:** authentication/authorization flaws, input-handling bugs, or reachable library vulnerabilities. **First foothold:** unauthorized data reads or code execution inside the container *process*, under the current process UID and permissions.

Process execution inside a container **does not** equate to host or Kubernetes API privileges. To assess subsequent attack paths, inspect `runAsUser`, capabilities, privilege escalation, filesystem writes, host mounts, service account tokens, and network egress.

**Controls:** resource-level authn/authz, library patching, input validation, WAF where appropriate, minimal images, non-root, dropped capabilities, seccomp, network policies, and secret scoping. **Signals:** anomalous requests, spikes in app errors, unexpected processes/connections, behavior deviating from runtime baseline.

### 4.2. From Git/Dependencies to the Build Pipeline

**Origin:** someone able to submit source changes, edit workflows, update dependencies, or control an upstream package source. **Entry point:** pull requests, actions/plugins, package/build scripts, base images, build workflows. **Preconditions:** the build system fetches and executes untrusted content with overly broad privileges/secrets, or approval checks are bypassed. **First foothold:** code execution inside the build job or modification of output artifacts.

Distinguish separate paths: (a) merged application code changes; (b) malicious packages fetched; (c) swapped base images; (d) abused workflow triggers and job permissions. **SBOMs** help identify involved components but do not prove packages are safe; provenance/attestation and source integrity help determine where an artifact originated and by which process.

**Controls:** branch protection, code review, appropriate dependency/action pinning, runner isolation, least-privilege job permissions, short-lived credentials, withholding sensitive secrets from untrusted PRs, build provenance, image and signature verification. **Signals:** unusual commits/workflows, dependency/lockfile changes, anomalous runner behavior, off-schedule pushes, SBOM/artifact diffs.

### 4.3. From Registry or Artifact Distribution Rights to Deployment

**Origin:** an account authorized to push/overwrite an image or a compromised registry credential; could also be an actor already controlling the pipeline. **Entry point:** registry push API, tag updates, release mechanisms, or GitOps manifests. **Preconditions:** deployment trusts mutable tags, allows unverified artifacts, or the actor can alter deployment references. **First foothold:** influencing the image consumed by the environment; once deployed, code runs under the corresponding container/workload privileges.

A tag like `latest` is a mutable name; a digest identifies specific image content. However, **pinning a digest does not guarantee an image is trustworthy**: you must control who builds images, which sources are trusted, and verify attestations/signatures at deployment time.

**Controls:** per-repository pull/push scopes, separate staging/production CI permissions, immutable tags where appropriate, digest pinning, signing and admission verification policies, registry audits, scanning, and CVE exception management. **Signals:** unexpected digests, unexpected pushing actor, new images outside standard pipelines, admission rejections, or GitOps-to-cluster drift.

### 4.4. From Compromised Identity to the Kubernetes API

**Origin:** someone holding a leaked kubeconfig/token or compromised SSO/cloud credentials. **Entry point:** reachable Kubernetes API endpoint. **Preconditions:** credentials remain valid, the actor can reach the API server, and RBAC authorizes the action. **First foothold:** solely the verbs/resources/namespaces granted to that identity (plus privileges derivable from those verbs).

For instance, permission to create Pods may allow executing code in a workload; permission to read Secrets may allow using another system's credentials; permission to edit Deployments may allow changing the running image. Therefore, examine **effective and derivable permissions**, not just Role names. `get pods` does not equal `create pods` or `get secrets`.

**Controls:** IdP/MFA for humans, short-lived tokens, network restrictions to the API, least-privilege RBAC, admission policies, audit logs, just-in-time privilege workflows. **Signals:** anomalous logins, API audit `user`/`verb`/`objectRef` outside baseline, RoleBinding/Deployment/Pod changes bypassing standard workflows.

### 4.5. From Workload Identity or Leaked Secrets to Other Services

**Origin:** an actor with an existing foothold inside a Pod, an actor reading an unintended secret, or an over-provisioned account. **Entry point:** service account token mounts, secret volumes, environment variables, app logs, cloud workload identity, metadata services, internal connections. **Preconditions:** credentials exist, are accessible, and have permissions on the target resource. **First foothold in the second system:** permission to call Kubernetes/cloud/database/other service APIs granted to that credential.

Always record the **prior foothold** across the full chain. A Pod might not mount a Kubernetes token yet still carry a cloud identity; blocking the Kubernetes token does not automatically revoke cloud permissions. Likewise, a Secret is an API object or file, and permission to read one Secret does not mean the actor can read all other Secrets.

**Controls:** disable token auto-mounting when unnecessary, per-workload RBAC, secret managers and rotation, workload-specific cloud IAM, appropriate encryption at rest, default-deny/allowlist networking, logging, and monitoring of sensitive access.

### 4.6. From Node or Runtime Host to Workloads

**Origin:** an actor with node administrative rights, runtime socket access, or a compromised host. **Entry point:** SSH, node management APIs, runtime sockets, host filesystem, or operational tools. **Preconditions:** host permissions suffice for the operation, runtime APIs are exposed/mounted, or host policies are weak. **First foothold:** ability to manipulate one or more containers on the node, depending on effective privileges.

This path is especially severe because containers generally share the node kernel. Never assume an application vulnerability leads directly to the host; if a scenario involves **container escape**, record it explicitly as a subsequent step with its own preconditions.

**Controls:** restrict host admin access, segregate nodes, do not mount runtime sockets into workloads, avoid arbitrary `privileged`/`hostPath`, patch nodes/kernel/runtime, harden and monitor host operations. **Signals:** anomalous node logins, runtime operations bypassing the orchestrator, Pod/host config changes, node events and telemetry.

## 5. Determining Initial Privileges Accurately

Every scenario should have a *starting privilege statement*: **“At time T0, actor A is permitted to perform actions X on resources Y, via path Z, for duration W.”** If unknown, mark it as an assumption or uncertainty rather than defaulting to maximum privilege.

### 5.1. Privilege Layering by Environment

| Environment | Specific privilege questions to ask | Important distinctions |
| --- | --- | --- |
| Application | Anonymous, standard account, business roles, API token scopes | Valid login does not imply ability to read every tenant's data |
| Source/SCM | Read, branch creation, opening PRs, merging, editing workflows, creating releases | Permission to open a PR does not imply permission to merge into protected branches |
| CI/CD | Trigger, read logs, read secrets, edit workflows, push artifacts, deploy | A repo read-only job token differs from a production deploy token |
| Registry | Pull, push, overwrite tags, delete, manage policies, sign | Pulling an image does not equal pushing or overwriting images |
| Linux/container | UID/GID, DAC permissions, capabilities, seccomp, namespaces, mounts, host privileges | RCE under UID 10001 differs from `root` and differs greatly from host admin |
| Kubernetes | `verb` + `resource` + `namespace` + cluster scope | `list pods` differs from `create pods`; privileges may come from RoleBinding or ClusterRoleBinding |
| Cloud | Role, action, resource, condition, token lifetime, trust relationship | Reading a bucket differs from modifying IAM/secret managers |
| Network | Source, destination, port/protocol, egress control | HTTP ingress does not mean a Pod can reach every internal service |

### 5.2. Direct vs. Derivable Privileges

Privileges must be evaluated by their **potential to create impact**. For example:

- `update deployments` may allow swapping images/commands or referenced service accounts, depending on enforced admission and policies.
- `create pods` may allow launching workloads running arbitrary images and requesting volume mounts or service accounts; admission, Pod Security Standards, and relevant RBAC determine what is accepted.
- Broad `get secrets` can expose other services' credentials, opening new trust boundaries.
- Pipeline editing rights paired with secrets can carry high impact even if the actor lacks direct access to the production cluster.

**Do not automatically conclude** these privileges lead to `cluster-admin`. Build the exact chain of preconditions: permission source → permitted API action → guardrails → next achievable privilege.

### 5.3. Initial Privilege Recording Template

```text
Actor ID: ACT-<code>
System/boundary: <e.g., CI project catalog>
Entry point: <API / console / endpoint / dependency>
Entry precondition: <valid credential / public endpoint / merge workflow>
Identity seen by system: <anonymous / user / service account>
T0 privileges: <verb-action + resource + namespace/repository + TTL>
Absent / prohibited privileges: <commonly misinferred rights>
Evidence: <RBAC export / policy / audit / test / owner confirmation>
Confidence: Confirmed | Assumed | Unknown
Verification date / owner: <date, accountable team>
```

If permissions change after modeling, update the actor profile and re-evaluate priorities; a threat model is a living document tied to architecture and operational policy.

## 6. Systematic Process for Identifying Actors and Initial Access

Use the following six-step process in threat-modeling workshops with application, DevOps, platform, and security teams. The goal is not to predict every possible attack behavior, but to produce a list of **grounded entry points ready for remediation assignment**.

### Step 1 — Lock Scope and Critical Assets

Specify the service, namespace, environment, image source, CI pipeline, registry, network zone, and highest-impact assets. Example: “Assess the build–deploy flow and runtime of `catalog-api` in namespace `catalog-prod`; priority assets are product data, partner API keys, and production deploy permissions.”

Without a locked scope, teams can spend too much time on out-of-system scenarios (e.g., company-wide administrator privileges) while missing the service's actual deploy rights.

### Step 2 — Draw Boundaries and Identify Who Can Cross

Mark every flow *from less trusted to more trusted*: Internet to API, contributor to repository, job to runner, runner to registry, deploy controller to cluster, Pod to database, Pod to metadata/cloud API. Add authorized identities, authentication mechanisms, and existing guardrails at each boundary.

**Distinguish** data flows from control flows: a user can send data to an API without permission to modify deployments; a runner can push images to a registry without needing cluster RBAC edit rights.

### Step 3 — List Actors with Different Starting Conditions

Start from realistically reachable actors instead of assuming uniform capabilities. Begin with these roles: Internet anonymous, app user, Git contributor, dependency maintainer, CI token holder, registry bot, Kubernetes service account, platform operator, third-party personnel. Then select **those applicable** to the architecture.

For each actor, clearly describe **legitimately granted privileges**, **privileges susceptible to compromise/abuse**, and **privileges currently lacking evidence**. This separates misconfiguration problems from vulnerability exploitation.

### Step 4 — Identify Each Path Capable of Establishing a Foothold

A guiding question is: “If the actor only holds the recorded T0 privileges, what first action can cross a trust boundary?” Hypothetical paths include sending inputs triggering mishandling, using leaked credentials, modifying build workflows, updating a deployed image tag, or abusing Kubernetes API rights.

Each path must contain at least:

- **Entry point:** specific endpoint, repository, registry, API, or identity.
- **Preconditions:** credentials, privileges, configuration state, or bug class; record `Unknown` when evidence is missing.
- **First outcome:** reading a resource, executing code in a job, swapping an image reference, or calling an API; do not assume higher privileges.
- **Guardrails and verification:** preventive controls, detection signals, tests, or audits capable of proving the entry path is blocked.

### Step 5 — Map Post-Foothold Steps and Limit Blast Radius

Only after locking initial privileges should you evaluate progression toward objectives: can secrets be retrieved, can the Kubernetes API be called, is egress open, can workloads be modified? Every arrow in the chain is **a separate assumption** needing evidence. If tokens are not mounted, the path “foothold → read token from filesystem” is invalid; if egress is blocked and CNI enforcement is verified, exfiltration over that connection is much harder.

### Step 6 — Prioritize and Assign Actions

For each scenario, record: exposure, preconditions, T0 privileges, existing guardrails, impact, confidence, owner, tests to run, and due date. Paths lacking evidence go into a **to-be-verified** list rather than silently being treated as safe or definitely exploitable.

```mermaid
flowchart TD
    A[Lock scope and assets] --> B[Draw trust boundaries]
    B --> C[List actors and T0 privileges]
    C --> D[Select entry points and preconditions]
    D --> E{Is foothold viable?}
    E -->|With evidence / clear assumption| F[Analyze subsequent steps]
    E -->|Lacking evidence| G[Assign verification to owner]
    F --> H[Prioritize + controls + tests]
    G --> H
    H --> I[Update when architecture or privileges change]
```

## 7. Catalog of Initial Access Scenarios to Seed Threat Models

This table is a **prompt for asking questions**, not a list of confirmed vulnerabilities. Keep only items relevant to your system and add business-specific attack paths.

| ID | Starting actor | Entry point / preconditions | First privilege or foothold | Preventive defenses | Signals and verification methods |
| --- | --- | --- | --- | --- | --- |
| IA-01 | Internet anonymous | Public endpoint receiving dangerous input; exploitable bug exists | Execution in API process or unauthorized data access | Input/authz review, patching, non-root, seccomp, file/network limits | App access/error logs; runtime process/network alerts; authorized app testing |
| IA-02 | Low-privilege app user | API missing object/tenant authorization checks | Read/modify out-of-scope business resources | Server-side per-resource authorization, authz testing | Object access audit, cross-tenant tests in staging |
| IA-03 | Holder of leaked Git token | Token authorized to edit branches/workflows or merge | Alter source/build config | Branch protection, reviews, MFA/SSO, token scope/TTL | Login/push audits, workflow diffs, token inventory |
| IA-04 | Compromised dependency maintainer/package source | Build accepts untrusted packages/scripts | Execution during build or altered output artifact | Locking/pinning, provenance, isolated builds, dependency checks | SBOM diffs, dependency diffs, build logs, provenance verification |
| IA-05 | Actor able to trigger CI jobs | Job accepts untrusted input; overly broad job tokens/secrets | Run commands in runner with job privileges | Isolate runners, withhold secrets from untrusted inputs, least-privilege tokens | CI job logs, token usage, egress and registry push audits |
| IA-06 | Holder of registry credentials | Credential authorized to push or overwrite deployed images | Replace artifact/tag referenced by environment | Repo-scoped credentials, digests, signature/admission policies | Registry audit, digest mismatches, admission decisions |
| IA-07 | Holder of deploy credentials | Rights to edit GitOps manifests or deploy controller | Alter deployed workload configuration | Protected configs, approvals, RBAC, admission policies | GitOps diffs, Deployment/Pod audits, image reference tracking |
| IA-08 | Holder of kubeconfig/token | API server reachable, valid token, RBAC permits | Perform verbs/resources within RBAC | Network restrictions, token rotation, MFA/IdP, least-privilege RBAC | Kubernetes audit, authz review, API request anomalies |
| IA-09 | Actor controlling a Pod process | Broad service account token or cloud identity available | Use workload identity to call other APIs | Disable unnecessary token mounts, scoped RBAC/IAM, secret controls | Kubernetes/cloud audit, token mount checks, policy reviews |
| IA-10 | Actor inside a workload | Open internal network, target service implicitly trusts network source | Connect/access other services | NetworkPolicy, service authn/authz, egress gateway | Network flows, service access logs, forbidden-flow tests |
| IA-11 | Node operator / host attacker | Host access or runtime socket access | Control containers/processes at host privilege level | Limit host admin, block socket mounts, node hardening | Host audit, runtime events, node process/log reviews |
| IA-12 | Compromised SaaS/integration account | OAuth/app token scoped across SCM/CI/registry | Actions matching integration permissions | Review app scopes, short-lived grants, approvals and revocation | App authorization inventory, permission and action audits |

Note that rows IA-09 and IA-10 typically describe **initial access into a second system** after an actor has already compromised a workload. They should be linked to an earlier-stage scenario rather than inaccurately treating the actor as “spontaneously appearing inside a Pod”.

## 8. Three Illustrative Attack Chains with T0 Privilege Analysis

### 8.1. Scenario A — Public Application Exploited While Pod Holds Restricted Privileges

**Architecture:** Internet → Ingress → `catalog-api` in `catalog-prod` → database. The application has no need to call the Kubernetes API; it exposes health endpoints and holds a database credential scoped to a dedicated schema. It is configured with an unprivileged UID, minimal capabilities, read-only filesystem, no mounted Kubernetes token, and egress limited solely to the required database/DNS.

**Actor A0:** anonymous Internet client; T0 privileges are strictly sending HTTP requests to public endpoints, with no application account or cluster access.

| Step | Assumed capability and new privilege | Required evidence | Relevant guardrails |
| --- | --- | --- | --- |
| A1. Reach API | Send requests to public endpoints | Ingress routing, authn, API inventory | Authn, input validation, rate limiting |
| A2. Gain foothold | If a suitable flaw exists, execute within the API process | Authorized vulnerability testing, code review | Patching, SAST/SCA, WAF where appropriate, runtime alerts |
| A3. Attempt workload privileges | Privileges remain the current UID/process; can only read files/tokens permitted by OS | Pod securityContext, mount list, file permissions | Non-root, read-only root FS, drop capabilities, seccomp |
| A4. Seek paths to other assets | Only explicitly granted egress/credentials are usable | RBAC, cloud IAM, NetworkPolicy/CNI, secret inventory | Unmounted token, network allowlist, scoped credentials |
| A5. Potential impact | Can affect data the API is permitted to process; extent depends on DB rights and app logic | Database privileges and audit, application logs | DB least privilege, anomaly detection, recovery |

**Model conclusion:** the application vulnerability still needs remediation, but it does not automatically become `cluster-admin`. The team must verify database credentials, NetworkPolicy enforcement, and actual file permissions to determine blast radius. If the DB credential can read all tables or the Pod uses a broad IAM role, the incident scope changes drastically.

### 8.2. Scenario B — Image Supply Chain Impacted via CI

**Architecture:** developer merges code → CI builds automatically → pushes image to private registry → GitOps updates Deployment → admission verifies policies. Separate staging and production environments exist.

**Actor B0:** holder of a leaked CI credential. Initial assumption is the credential only permits running jobs on test branches and reading project logs, **not** pushing to production repos or editing GitOps configs.

```mermaid
flowchart LR
    A[Actor with CI credential] --> B{What is the token permitted to do?}
    B -->|Trigger staging only| C[Staging build]
    B -->|Broader rights due to misconfiguration| D[Push / modify critical artifact]
    C --> E[Audit & restrict access]
    D --> F{Does admission verify trust?}
    F -->|Rejects| G[Prevent deploy]
    F -->|Missing / misconfigured| H[Workload receives unauthorized artifact]
```

Condition chain worth checking:

1. Can the token actually alter workflows, build inputs, or release images?
2. Are image signing secrets or rights accessible in jobs the actor can trigger? If signing keys are accessible, merely requiring “a signed image” is insufficient; trusted signing identities and provenance must be enforced.
3. Does the registry segregate staging/production permissions and accurately log the pushing actor? Can tags be overwritten?
4. Do GitOps/admission reject images whose digest, registry, signer, and attestation fail policy?
5. If an unauthorized artifact is deployed, under which service account/UID/IAM does the Pod run? This is the transition from supply-chain foothold to runtime foothold.

**Key takeaway for the threat model:** the ability to run staging jobs **does not prove** the actor can push images into production. Conversely, if a shared runner holds production push credentials without admission verification, that path is a high-priority fix. Signals include CI execution logs, workflow changes, registry audits, image digests/signatures, and Kubernetes deployment audits.

### 8.3. Scenario C — Compromised Kubernetes Identity

**Architecture:** a deploy bot has `get`, `list`, `patch` Deployment rights in namespace `catalog-prod`; it cannot create ClusterRoleBindings or read Secrets. An actor holds the bot token but lacks `cluster-admin`.

**Actor C0:** holder of a valid bot token; entry point is the reachable Kubernetes API. Expected T0 privileges are strictly the actions allowed by the bot's Role/RoleBinding.

**Paths to analyze:** can the actor change the Deployment's image; does admission restrict registries/digests and Pod settings; does the Deployment use a more privileged service account than the bot; can the Pod spec be changed to reference a different service account; what policies prevent indirect privilege escalation? Verify these via policy review and safe tests rather than guessing from the Role name.

| Question | If “Yes” | If “No” |
| --- | --- | --- |
| Can the bot `patch deployments` in the namespace? | Assess risk of swapping image/Pod spec | Modifying Deployment via the bot is not viable under current permissions |
| Does admission restrict images and service accounts? | Additional guardrail exists, enforcement must be verified | Risk from `patch` rights may be broader than intended |
| Are direct Secret reads allowed? | Assess scope and exposable credentials | Do not assume the actor can read Secrets; check other paths if any |
| Are user/verb/object audit logs enabled? | Enables tracing unauthorized changes | Evidence collection needs to be added |

This scenario illustrates the difference between **initial access via legitimate-but-abused credentials** and **privilege escalation via overly broad configurations or API permissions**.

## 9. Collecting Evidence by Layer

To assess initial privileges and access paths, teams typically need the sources below. Execute queries only in authorized environments and scopes; documents should store references or redacted outputs, avoiding real tokens/secrets.

| Source | What can be verified | Common blind spots |
| --- | --- | --- |
| Architecture and endpoint inventory | What is public, what traverses gateways, ports and network flows | Outdated diagrams, shadow endpoints |
| Repo permissions / branch protection | Who edits code/workflows, who merges and releases | Bot/integration credentials scoped wider than human roles |
| CI job definitions and runner policies | Under which identity jobs run, secrets/permissions, triggers | Shared runners or implicit host privileges |
| SBOM, provenance, image digest | Artifact components and origins, build–release linkage | Incomplete SBOMs, compromised signers, unenforced policies |
| Registry IAM and audit | Who pulls/pushes/deletes, when tags/digests change | Shared credentials obscuring attribution |
| Kubernetes RBAC and admission | Allowed verbs/resources/namespaces, prohibited Pod/image fields | Indirect privileges via editing workloads, other controllers, or cloud IAM |
| PodSpec/node/runtime | UID, capabilities, token mounts, volumes, seccomp, host privileges | Declared configs differing from runtime state, unrolled-out old workloads |
| NetworkPolicy and CNI flows | Permitted ingress/egress paths and actual traffic | Non-enforcing CNI, out-of-policy networks, DNS/metadata traffic |
| Cloud IAM and secret manager | Workload identities, trust policies, access to off-cluster resources | Inherited permissions, credentials in logs/files, slow token expiry |
| Audit/security telemetry | Which actor performed which actions, triggered alerts | Missing logs, clock skew, short retention, Pod-local-only logging |

### 9.1. Inspecting Kubernetes Permissions Safely

In an authorized environment, start with read-only commands to compare manifests against declared permissions:

```bash
# List identities and bindings in a namespace authorized for inspection
kubectl -n catalog-prod get serviceaccounts
kubectl -n catalog-prod get roles,rolebindings

# Observe Pod security configuration within authorized scope
kubectl -n catalog-prod get pods -o yaml

# Check permissions of the CURRENT identity itself
kubectl auth can-i get secrets -n catalog-prod
kubectl auth can-i patch deployments -n catalog-prod

# Check which namespace policies and network policies are declared
kubectl get namespace catalog-prod --show-labels
kubectl -n catalog-prod get networkpolicies
```

To check another service account's permissions, operators can use `kubectl auth can-i ... --as=system:serviceaccount:catalog-prod:<service-account>` if granted the required **impersonate permission**, or follow a platform-team-approved workflow. Do not treat a `yes/no` output as exhaustive proof of every way to gain privileges; also inspect RoleBindings/ClusterRoleBindings, admission, and privileges derivable from modifying resources.

### 9.2. Minimum Evidence Set for a Scenario

Each conclusion should have a verification trail. For example, an entry in a risk table may look like:

```yaml
scenario_id: IA-08
asset: catalog-prod deployment integrity
actor: compromised deployment bot token
initial_identity: deploy-bot
starting_access:
  action: patch
  resource: deployments
  namespace: catalog-prod
entry_point: Kubernetes API
preconditions:
  - token remains valid
  - API endpoint is reachable
evidence:
  - RBAC Role and RoleBinding snapshot
  - authorized access review result
  - admission policy review
confidence: assumed_pending_verification
owner: platform-security
next_action: verify effective patch scope and deployment admission
```

This YAML is solely a **threat model recording template**, not a Kubernetes manifest for `kubectl apply`. The `confidence` field prevents presenting assumptions as verified facts. When archiving the record, add inspection dates, outcomes, and links to sanitized evidence.

### 9.3. Distinguishing Access, Behavior, and Impact Signals

- **Access signals:** CI/registry logins, Kubernetes API requests, public endpoint requests, token issuances.
- **Foothold signals:** off-schedule image pushes, modified workflows, workloads running unexpected images, new processes inside containers.
- **Impact signals:** anomalous database queries, Secret reads, outbound traffic to unfamiliar destinations, data tampering, or service disruption.

A single alert reporting “HTTP 500 errors” does not prove RCE; a successful Kubernetes API request using a valid token does not prove the caller had business authorization. Correlate multiple evidence sources and timelines before concluding.

## 10. Prioritizing Initial Access Scenarios by Risk

Not all actors pose equal danger. A path with few preconditions, direct Internet exposure, leading to sensitive assets without controls may take precedence over a path viable only if multiple people share admin access. Simple evaluation factors:

1. **Reachability:** public, requires standard account, or requires specialized credentials?
2. **Preconditions for foothold:** relies on an unconfirmed flaw, leaked token, or an actively granted privilege?
3. **Post-foothold privileges/impact:** single process/namespace, multiple workloads, registry, or cloud account?
4. **Preventive guardrails:** do they exist and enforce? Is there separation of duties and independent approval?
5. **Detection and recovery:** are there audit logs, alerts, credential revocation, and verified artifacts?
6. **Information confidence:** backed by evidence, untested assumption, or `Unknown`?

Scenarios can be rated **High / Medium / Low / Needs Verification**. If your organization uses a quantitative formula, standardize scales, data sources, and uncertainty handling. Never multiply arbitrary numbers and treat the score as a real attack probability.

Illustrative prioritization example; conclusions apply strictly to the stated assumptions:

| Scenario | Known assumptions | Unknowns | Initial handling direction |
| --- | --- | --- | --- |
| IA-06: CI token pushes to production | Runner uses credentials able to write production repo, no admission verification | Whether untrusted jobs receive the credentials | **High if assumption holds**; split push rights, implement verification, verify CI secret scope |
| IA-01: Public API | Public endpoint; no evidence of exploitable flaw yet | Input nature and application flaws | **Needs verification** via authorized review/scan/test; maintain runtime hardening |
| IA-09: Pod obtains Kubernetes token | Pod does not auto-mount token; no cloud privileges confirmed | Workload identity / cloud permissions | **Needs verification** on cloud and other secret privileges; do not assume Kubernetes token exists |

Practical rule: keep **assumptions, evidence, risks, and recommendations** in separate columns. Reviewers can then challenge an assumption without rewriting the entire model.

## 11. Practice Lab: Modeling Actors and Initial Access for an Orders Service

### 11.1. Hypothetical Context

An `orders-api` system runs in Kubernetes namespace `orders-prod`. Users access it via HTTPS ingress; the service reads/writes an orders database and runs an asynchronous worker. Images are built from Git via CI runners, pushed to a private registry, and deployed via GitOps. The team is considering image scanning, SBOMs, artifact signing, Pod privilege restrictions, NetworkPolicy, and runtime monitoring.

Initial information provided to learners:

- The API has a login endpoint and an order-creation endpoint. Some endpoints allow authenticated users to query their own orders.
- CI has two workflows: `pull-request-check` and `release`. Permission maps and secret scopes for both workflows are not yet documented.
- The registry hosts `orders/staging` and `orders/production`. Whether the CI token can write to both is unverified.
- The Deployment uses service account `orders-api`; Kubernetes/cloud IAM rights and token mounting are unchecked.
- Pods need database and DNS access; actual egress policies or CNI enforcement are unverified.
- The team retains access logs and Kubernetes audit logs; whether registry audit logs and runtime event forwarding exist is unknown.

**Do not assume without evidence** that the API has RCE, CI tokens are leaked, the service account holds `cluster-admin`, or the Internet can reach the Kubernetes API. Include those only as hypotheses when supporting indicators/conditions exist.

### 11.2. Tasks

1. Select at least **four actor profiles** with distinct starting positions: anonymous client, app user, CI-related actor, and a Kubernetes or cloud identity; specify T0 privileges for each.
2. Draw a trust boundary diagram spanning Internet, Git, CI, registry, GitOps, and Kubernetes runtime through to the database and secret manager.
3. Formulate at least **six initial-access hypotheses** specifying `entry point`, `precondition`, `first foothold`, and consequences if subsequent layers fail to block.
4. Choose two priority scenarios and describe **at least three sequential steps** from initial privileges to target assets, marking which steps are confirmed and which remain unconfirmed.
5. Propose preventive/detective controls per trust boundary and non-disruptive verification tests.
6. Draft questions for the owners of Git/CI, registry, platform, application, and cloud IAM; each question must resolve a specific assumption.

### 11.3. Ready-to-Use Worksheet Template

| ID | Actor / T0 privileges | Entry point | Preconditions | First foothold | Path to asset | Existing controls | Evidence / owner | Priority |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| IA-EX-01 | Anonymous HTTP client; requests only | `orders-api` public endpoint | Exploitable application flaw exists | API process or unauthorized data read | Credentials/DB per process rights | Unverified | App team: review auth/input, Pod config | Needs verification |
| IA-EX-02 | CI job actor; privileges unverified | `release` workflow → registry | Can use production push credentials | Production image replaced | GitOps/admission → Pod | Unverified | CI owner + registry owner | Needs verification |
| IA-EX-03 | Holder of `orders-api` token if present | Kubernetes API | Token mounted and RBAC permits action | Access resources per RBAC | Secrets/other Pods if authorized | Unverified | Platform: SA, RBAC, mount, audit | Needs verification |

The worksheet can be expanded with confidence levels, verification dates, and evidence links. `Unverified` cells represent follow-up tasks, not confirmed vulnerabilities.

### 11.4. Example of an Interpreted Analysis Result

**Hypothesis IA-EX-02:** If the `pull-request-check` job can access credentials authorized to push `orders/production`, a contributor controlling build inputs could affect artifacts deployed to production. This chain has two independent conditions: (i) untrusted content/commands can execute in a job holding credentials; (ii) the deployment environment accepts the affected image. Both conditions must be verified via workflow permissions, secret injection policies, registry ACLs, and admission verification.

**Evidence that can refute or bound the hypothesis:** PRs from untrusted contributors run in isolated runners without sensitive secrets; job tokens are read-only, and the production registry only allows pushes from an approved release identity; admission requires images with provenance from the authorized release workflow. In that case, the path to production is blocked across multiple layers, though build and registry monitoring remain warranted.

**Evidence that raises priority:** the same token pushes to both staging and production, workflows fail to control input sources, deployment tags are mutable, and signatures are unchecked. Several of these factors could indicate high risk; you still must verify actual credential scope rather than judging solely by job names.

### 11.5. Practice Evaluation Criteria

| Criterion | Meets expectations when |
| --- | --- |
| Actor | Includes identity, position, T0 privileges, and privilege limits; not just “hacker” |
| Entry point | Each entry maps to the right interface/trust boundary and states preconditions |
| Attack chain | Distinguishes initial access, escalation, lateral movement, and final impact |
| Evidence | Every key assumption has a verification source, owner, and confidence level |
| Defense | Includes prevention, detection, and appropriate enforcement tests for priority scenarios |
| Practical value | Output yields concrete backlog actions across CI, registry, IAM, Pods, or networking |

## 12. Common Reasoning Errors

| Error | Consequence | How to fix |
| --- | --- | --- |
| Starting with “attacker is cluster-admin” | Model skips realistic access paths and misjudges priorities | Start from verifiable T0 privileges for each actor |
| Equating entry point with successful compromise | Falsely concludes every public endpoint has RCE | Separate exploit preconditions from foothold outcomes |
| Considering only Internet actors | Overlooks pipelines, dependencies, registries, staff, and integrations | List actors at every trust boundary across supply chain and runtime |
| Confusing signed images with malware-free images | Ignores compromised signing sources, builders, or source code | Inspect build provenance, signer trust, and admission policy |
| Assuming any Pod service account has broad API rights | Overstates risk without checking token mounts and RBAC | Verify tokens, verbs/resources/namespaces, and cloud identities |
| Assuming an existing NetworkPolicy automatically enforces | Underestimates lateral movement or egress risk | Verify CNI, union of allow policies, and live flow tests |
| Writing “can access all Secrets” from an unverified right | Creates unsupported attack paths | Record direct RBAC, derivable rights, and verification results separately |
| Merely listing scan/alert tools | Fails to answer who gets where and under which conditions | Link actor → entry → foothold → asset → control |
| Omitting assumption status | Threat model quickly becomes stale or hard to review | Use `Confirmed / Assumed / Unknown`, dates, and owners |
| Ignoring off-cluster cloud rights | Misses permissions Pods hold via workload identity or metadata | Map both Kubernetes RBAC **and** cloud IAM per workload |

## 13. Checklist Before Finalizing the Initial Access Model

- [ ] Scope, environments, assets, and trust boundaries to analyze are locked.
- [ ] Public endpoints, code sources, runners, registries, deploy controllers, cluster API, and cloud identities applicable to the system are listed.
- [ ] Each actor has a starting position, identity, permitted actions/resources, time/scope limits, and confidence level.
- [ ] Each initial-access hypothesis states interface, preconditions, first foothold outcome, and evidence.
- [ ] Container RCE is not equated with root/host admin, and service account tokens are not assumed to hold admin rights.
- [ ] Entry paths from applications, SCM/dependencies, CI, registry, Kubernetes API, workload identities, and nodes are evaluated as applicable.
- [ ] At least one preventive layer and one detection source exist for critical scenarios; untested enforcement layers are flagged.
- [ ] Evidence-backed conclusions are separated from assumptions; each unclear item has an owner and verification step.
- [ ] Priority paths have concrete actions: fix authorization, reduce runtime privileges, protect images, restrict networking, improve observability, or prepare response.
- [ ] A schedule exists to update the model when CI/registry permissions, service accounts, network architecture, dependencies, or deployment mechanisms change.

## Conclusion

Identifying threat actors and initial access is the process of **pinpointing realistic starting points, exact T0 privileges, and preconditions to cross each trust boundary**. In container security, starting points span HTTP requests, dependencies, CI runners, registries, the Kubernetes API, Pod identities, and nodes. A solid model must demonstrate **which actor can enter where, what they can do from there, what remains unknown, and which controls prevent or detect privilege abuse**. This output helps the `DEVSECOPS_CONTAINER_SECURITY` team prioritize image hardening, vulnerability scanning, SBOM/registry protection, Linux/Kubernetes privilege limits, secrets, runtime monitoring, and incident response readiness.
