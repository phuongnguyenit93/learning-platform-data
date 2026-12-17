# Designing Isolated Labs and Test Data

> **Chapter:** Security Validation  
> **Lesson:** Designing Isolated Labs and Test Data  
> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — learning container security from image building, CVE/SBOM scanning, provenance, registry protection, Linux privilege restrictions, Secrets, Pod/Kubernetes policies to runtime monitoring and incident response.

## 1. Scenario: A "Harmless" Test Hits the Wrong Environment

A DevSecOps team wants to prove that a NetworkPolicy is blocking egress. They create a test Pod in the `staging` namespace on a cluster **shared** with production, run a tool inside the container to call a "test" URL, and accidentally attach a ServiceAccount with permission to read Secrets. During verification, they observe that the connection fails and mark it as PASS. However:

- The endpoint was never listening or DNS could not resolve: the failure **does not prove that NetworkPolicy** blocked the traffic.
- A namespace on the same cluster **is not** an absolute kernel/node or cloud IAM boundary.
- The Pod may still reach DNS, service endpoints, cloud metadata, or registries via paths not controlled by the test.
- The "anonymized" data sample was actually extracted from customer transactions and still contains indirect identifiers.
- The tester used admin privileges, mounted the Docker/containerd socket, or granted `privileged` just because the lab would not run otherwise.
- There was no TTL or owner on the namespace, so test resources persisted for months, consuming quota and creating a new attack path.

Security lab design must ensure **three things simultaneously**: test behavior is meaningful, there is no out-of-scope impact, and there is evidence to distinguish PASS, FAIL, BLOCKED, or NOT_RUN.

**Core principle:** Isolation is not a single `docker run` command or a namespace label. Isolation is a set of **host/hypervisor, cluster, identity, network, storage, image, data, and process** boundaries that are designed, verified, and cleaned up.

### Learning Outcomes

After this lesson, learners will be able to:

1. Classify labs by risk level and select appropriate boundaries: process sandbox, Docker network namespace, VM, dedicated Kubernetes cluster/cloud account.
2. Explain why containers and Kubernetes namespaces **do not by themselves replace** VM/cluster isolation for untrusted code.
3. Build a threat model covering escape, Secrets abuse, lateral movement, data exfiltration, and resource/cost impact.
4. Design accounts, networks, storage, registries, and access permissions **isolated from production**.
5. Generate synthetic data and version-controlled fixtures with clear markers; distinguish synthetic data from masked production data.
6. Use Docker with `--network none`, non-root, dropped capabilities, read-only rootfs, resource limits, and tmpfs.
7. Use Kubernetes Pod Security Admission Restricted, `securityContext`, `ResourceQuota`, and ServiceAccount token minimization.
8. Practice policy validation with valid/violating cases and distinguish RBAC/schema/CNI errors from policy enforcement.
9. Design egress tests **only to internal fixtures** and verify positive/negative control evidence.
10. Build a test matrix, evidence manifest, CI/CD gates, health monitoring, cleanup, and lab exit criteria.

**Safety scope:** This lesson covers only benign behavior on an **explicitly authorized** Docker host/test cluster. Do not download/run malware, exploit CVEs, scan out-of-scope networks, use production credentials, install privileged node agents, or modify shared clusters. If no approved lab is available, perform manifest review and `--dry-run=server` in a permitted test cluster; never create resources in production.

## 2. Distinguishing *Validation Goal* from *Test Action*

Every lab must start with a falsifiable control hypothesis:

| Goal | Benign Behavior | Expected When Policy Is Correct | Common Mistake |
| --- | --- | --- | --- |
| Rootless process | `id -u` inside container | Nonzero UID | Docker CLI working ≠ non-root process |
| Read-only root filesystem | Create file in `/etc` in sandbox | Denied by the exact filesystem rule | Treating any nonzero exit code as PASS |
| Writable temporary data | Write marker in provisioned tmpfs/emptyDir | Succeeds; checksum matches | Writing directly to host filesystem |
| Disable app API token | Inspect PodSpec `automountServiceAccountToken: false` | Controller does not auto-mount token | Does not prove all IAM permissions are absent |
| Restricted admission | Valid benign Pod / invalid privileged fixture, dry-run only | Good ALLOW, bad DENY by PSA | Bad DENY caused by RBAC counted as PASS |
| Network egress | HTTP to permitted lab service and forbidden lab service | Allowed connects, denied does not | Denied target was already down |
| Resource caps | Lightweight process, quota/spec introspection | CPU/memory/ephemeral limits present, agent healthy | Generating stress/DoS to "prove" limits |
| Image trust | Verify digest/signature offline or in CI | Trusted artifact permitted | Mutable tag with green scan = safe |
| Runtime signal | Spawn pre-announced benign process | Sensor records exact Pod/container | No alert = no attack |
| IR evidence | Save metadata/log marker and hash | Readback PASS | Deleting Pod before collecting evidence |

**Each case needs two halves:** *stimulus* (what is done) and *oracle* (the source proving why it was allowed/denied). Connection errors, timeouts, or Forbidden messages without an exact reason are only **INCONCLUSIVE**, insufficient to confirm the intended control.

## 3. What Lab Isolation Is and Is Not

An **isolation boundary** is a perimeter that lab code, identities, data, or traffic cannot cross to touch unintended assets, according to the threat model. It includes:

- **Compute boundary:** VM/hypervisor, node, kernel, container runtime, cgroups/namespaces, sandbox runtime.
- **Control-plane boundary:** Kubernetes API server, cluster roles, admission webhooks, node labels/taints, cluster-scoped resources.
- **Identity boundary:** Cloud account/project/subscription, IAM role, ServiceAccount token, registry identity, vault/Secret backend.
- **Network boundary:** Firewall/VPC/subnet, default route, DNS, egress proxy, CNI policy, host networking, metadata endpoints.
- **Data boundary:** Test dataset, volumes/PVC, snapshots, logging, backups, artifact registry, and laptop/workstation.
- **Operational boundary:** Owner, approval, budget, TTL, change control, observability, cleanup, incident contact.

A **Kubernetes namespace** is a boundary for grouping names and resources and can be combined with RBAC, quotas, PSA, and NetworkPolicy, but Pods may still share the node kernel, cluster control plane, and permissions of cluster-scoped agents. A namespace **is not sufficient** for running untrusted adversarial code or host-level experiments.

A **Linux container** shares the kernel with the host when process-isolated; `--network none` disconnects the container's network, but the Docker daemon/host and host-mounted secrets remain another trust boundary. If a scenario requires running genuinely untrusted code, prefer a dedicated VM or platform-verified sandbox rather than relying solely on Docker flags.

## 4. Threat Model for a DevSecOps Lab

```mermaid
flowchart TD
  A["Learner / CI runner"] --> B["Lab control plane and credentials"]
  B --> C["Pod/container runtime"]
  C --> D["Synthetic dataset + local test endpoint"]
  C -. "Host/kernel escape risk" .-> E["Node/VM and Docker socket"]
  C -. "Egress/lateral risk" .-> F["Production APIs, cloud metadata, internet"]
  B -. "Overly broad permissions" .-> G["Secrets, cluster-admin, registry"]
  D -. "Copy/backup/log leak" .-> H["External data stores/SIEM"]
  I["Firewall + VM/cluster separation"] --> F
  J["RBAC + PSA + IAM"] --> B
  K["Quotas + encrypted test storage + TTL"] --> C
```

**Assets at risk:** production workloads and customer data; admin kubeconfig; Docker/CRI sockets; cloud credentials and metadata service; private registry/CI secrets; internal services; node resources/cost budget; logs containing sensitive data.

**Threat actor model:** learners may operate in the wrong context, test scripts may contain bugs, base images may be untrusted, policies/CNI may have flaws, container processes may be exploited, or synthetic data may be mixed up with real secrets.

### 4.1. Actions Not Treated as Default "Lab Exceptions"

- Mounting `/var/run/docker.sock` or the containerd socket into a Pod to simplify a test.
- Running privileged, hostPID, hostNetwork, hostPath, HostProcess, or node-level debugging outside an approved plan.
- Creating a Kubernetes `ClusterRoleBinding cluster-admin` for all learners.
- Copying production kubeconfigs, Secrets, or database dumps into the lab namespace.
- Exposing a public NodePort/Ingress for a fake test endpoint without access control.
- Using the lab to scan Internet, corporate internal, or third-party systems.
- Disabling audit/EDR/CNI/Pod Security Standards just to make a test "work."
- Naming fake data identically to real keys, or using real tokens with a promise to revoke them later.

## 5. Selecting Isolation Levels by Risk

| Level | When to Use | Minimum Boundary | Insufficient For |
| --- | --- | --- | --- |
| 0 — Read-only and lint | Reviewing manifests, policy unit tests, offline data fixtures | Low-privilege local repo, no secrets, no deploy | Runtime/Kubernetes admission validation |
| 1 — Offline Docker | Non-root/RO rootfs, file fixtures, image runtime flags | Dedicated lab Docker host/VM, `--network none`, no mounts, resource caps | Untrusted code with kernel escape risk |
| 2 — Kubernetes namespace lab | PSS, quotas, service identity, CNI policy smoke tests | **Dedicated lab cluster**, dedicated namespace, test accounts, deny egress | Host/kernel attack tests or cluster-admin changes |
| 3 — Dedicated VM/cluster | Admission/CRI/CNI/CSI integration, sandbox runtime | Dedicated VM/cluster + firewall/IAM + image registry rules | Unsafe when using production trust credentials |
| 4 — Organization-managed security range | Separately approved offensive/forensic experiments | Physically/logically isolated range infrastructure, monitoring, legal approval | Out of scope for this lesson; do not self-escalate lab |

**Level selection rule:** use a boundary that matches the *maximum plausible risk*, not just the intended behavior. For example, "testing a privileged Pod" is **not actually run** in a lab namespace; use a negative server dry-run instead. If host security research is strictly required, a higher-level environment and separate approval are needed.

## 6. Required Inputs of a Lab Design

Before creating a container or Pod, complete the specification:

| Attribute | Good Example | Avoid |
| --- | --- | --- |
| Goal | "PSS Restricted denies privileged Pod via the exact rule" | "Try to see what we can hack" |
| Owner | DevSecOps team, on-call contact, and approver | Ownerless namespace |
| Cluster/host | Dedicated dev security lab, verified context | Unclear `prod`/shared cluster |
| Duration | 1 session, same-day cleanup per approved schedule | No TTL |
| Data | Fixture generated inside container, `LAB_DATA_ONLY` | "Anonymized" production exports |
| Image | Only images from approved registries, digest-pinned when available | Pulling arbitrarily by mutable tag |
| Identity | ServiceAccount with no RoleBinding; token automount false | Dev cluster-admin account inside Pod |
| Network | Communicate only with internal fixtures; external egress blocked by firewall | Default-open Internet/metadata |
| Storage | `emptyDir` with sizeLimit, no production PVC/hostPath | Reusing persistent volumes containing real data |
| Compute | CPU/memory/PID/ephemeral quotas, lab node pool | Unbounded stress |
| Test matrix | Good ALLOW, bad DENY, false-positive, API/runtime evidence | Any nonzero exit counts as PASS |
| Cleanup | Owner, reviewed scripts/commands, resource inventory | `prune`/`kubectl delete --all` |
| Incident path | Who is authorized to halt the lab and collect evidence on anomalies | Nobody responsible |

Assess prerequisites: Kubernetes version, Pod Security Admission mode, CNI/NetworkPolicy support, CRI/image platform, cloud firewall, CSI/PVC if relevant, Docker daemon OS/runtime; do not assume every feature exists in every environment.

## 7. Reference Architecture: No Trust Path Back to Production

```mermaid
flowchart LR
  U["Learner / CI service identity"] --> V["Lab-only login portal, MFA/role"]
  V --> C["Dedicated lab cluster/VM"]
  C --> N["Namespace sv001-lab: PSS Restricted + quota"]
  N --> P["Non-root client Pod + synthetic data"]
  N --> S["Internal allow/deny HTTP fixture Pods"]
  P -->|"Allowed by NetworkPolicy"| S
  C --> L["Lab-only logs / evidence"]
  C -. "Default denied at VPC/firewall boundary" .-> I["Internet / metadata / production"]
  P -. "No host mounts / no auto token" .-> H["Host runtime and Secrets"]
```

**Infrastructure design:** lab networks/subnets have no routing or peering to production; separate cloud account/project with IAM boundaries; deny Internet egress and metadata unless required; DNS points only to a controlled resolver. Image pulls can use an approved internal mirror/proxy during preparation; do not grant test workloads arbitrary egress just to pull images.

**In-cluster design:** PSS Restricted, image trust admission policy, namespaced RBAC, ResourceQuota, LimitRange, read-only rootfs/emptyDir, NetworkPolicy with **actual positive/negative tests**. Do not grant cluster-scoped permissions to Pods/ServiceAccounts. For CI, ephemeral worker identities may only operate on namespaces they own.

**Limitations:** Kubernetes control plane, node image cache, DNS, and system DaemonSets may still touch resources outside the namespace; achieving high-assurance isolation requires building the **cluster/VM/network boundary** first.

## 8. Lab Ownership and Approval

Labs should not remain open indefinitely. Minimum workflow:

1. Service/platform owner approves scope and selects isolation level.
2. Security owner approves test data classification, image sources, alerts/safety, and prohibitions.
3. Learners/CI have dedicated identities with roles restricted to the lab; do not share admin kubeconfigs.
4. Identify resources via namespace, labels, ticket ID, lease/expiry, and cost attribution.
5. Record pre-test baseline: policies, node/driver versions, active network restrictions, quotas.
6. Test benign behavior across positive/negative cases and monitor logs/costs/drops.
7. After testing, retain redacted evidence per retention policy and clean up only resources you created.
8. Owner confirms no leftover Pods, PVCs, LoadBalancers/Ingress, IAM grants, or registry artifacts remain.

**Separate two permissions:** permission to deploy ordinary fixtures and permission to modify infrastructure/security policies (PSA, CNI, firewall, cluster roles). Learners do not need the second permission for most exercises.

## 9. Host, VM, and Cloud Account Isolation

### 9.1. Why Use a VM or Dedicated Node?

Docker containers or Linux Pods can share the host kernel; a host-level vulnerability or runtime socket access expands the blast radius beyond the namespace. A dedicated VM/cluster reduces the chance of impacting production during security validation exercises.

Key items to lock down:

- Base OS and kubelet/CRI/Docker are patched and hardened per organizational standards.
- Nodes are dedicated to the lab; do not run production workloads on the same host if the exercise carries elevated risk.
- Do not mount host home directories, SSH agents, kubeconfig, Docker/CRI sockets, or cloud instance credentials into test containers.
- VPC/network firewalls do not route to production; object storage/registry/Secret backends use lab identities.
- Disk encryption/snapshots/backups follow classification; do not attach production backup volumes to the lab.
- Restrict permissions to create VMs, public IPs, LoadBalancers, cloud roles, and enforce budget/quotas.
- Logs, audit trails, and cost metrics have clear owners and TTL/retention.
- Have a plan to destroy/rebuild lab VMs from a clean image after the test session.

### 9.2. Cloud Metadata Boundary

Even when a Pod does not mount a Kubernetes token, the node may have access to a cloud instance identity/metadata endpoint if the cloud/network setup permits it. You must check IMDS restrictions, workload identity, network routing, and CNI egress; do not treat `automountServiceAccountToken: false` as blocking all credential types. Use a separate account/project for the lab and never assign production roles to lab nodes.

## 10. Docker: Process Isolation Differs from Docker Daemon Privileges

Control over the Docker socket is typically very powerful on the host. `--user 10001` restricts the UID **inside** the container, but it does not lower the privileges of the user controlling the daemon on the host. Therefore:

- Only use the Docker engine on an approved test host/VM.
- Verify `docker context show` / `docker info` before running create/delete commands.
- Do not mount `/var/run/docker.sock` or Docker Desktop admin APIs into lab containers.
- `--network none` reduces networking for the container itself; it is not a host-wide firewall.
- `--cap-drop ALL`, `--security-opt no-new-privileges`, `--read-only`, `--user`, `--pids-limit`, and CPU/memory caps reduce attack surface.
- Use `--tmpfs /tmp` for fake writable data; do not mount real host paths.
- `docker run --rm` removes the container object when the process exits, but it does not automatically delete logs copied outside the container or pulled registry images.
- Docker `--internal` bridge is a networking layer; it does **not** replace a host firewall or VM isolation, and routing/host exposure must be verified.

Do not run privileged Docker-in-Docker or add users to the production `docker` group for lab convenience.

## 11. Kubernetes: A Namespace Is Not a Complete Sandbox

A namespace provides resource naming and some security controls, but the following components have a broader scope:

| Component | Scope | Risk If Lab Has Privileges |
| --- | --- | --- |
| Node/kernel/kubelet/CRI | Node/cluster | Privileged Pod, hostPath, runtime socket, host PID access |
| ClusterRole/ClusterRoleBinding | Cluster-wide | Lab identity can read Secrets/nodes across the entire cluster |
| Validating/Mutating admission webhooks | Cluster | Policy/test changes affect apps outside the lab |
| CustomResourceDefinitions | Cluster | Schema experiments can alter cluster-wide semantics |
| CNI/NetworkPolicy dataplane | Node/cluster depending on plugin | Network escape, unenforced rules, production denial |
| Node labels/taints/tolerations | Cluster scheduling | Lab Pod scheduled onto production nodes |
| StorageClass/CSI | Cluster | Snapshot/PVC binding containing real data |
| Registry/CI credential | External to cluster | Image push/pull and provenance compromise |
| Logging/metrics/EDR | Node/cluster | Can collect data from other tenants |

**Do not place host-level labs on a multi-tenant cluster merely by creating a new namespace.** When testing admission webhooks, container escape, privileged runtimes, or node agents, use a higher-tier dedicated cluster/VM and separate operator approval.

## 12. Kubernetes RBAC and ServiceAccounts in the Lab

Principles:

1. Use a dedicated namespaced ServiceAccount if the workload needs to call the API.
2. If it does **not** need the API: set `automountServiceAccountToken: false` in PodSpec and grant no RoleBinding.
3. Learners receive a Role in the test namespace with minimal verbs/resources; never self-grant `cluster-admin`.
4. Restrict `pods/exec`, `pods/attach`, and `pods/ephemeralcontainers` because they can access container data or debug state.
5. Restrict `get/list/watch secrets` and `create pods` in namespaces containing production Secrets.
6. Do not use wildcard resources/verbs just to make a lab work.
7. Use `kubectl auth can-i` to check the caller's permissions, but **do not treat every "no" result as proof that another policy is working correctly**.
8. Impersonation via `--as` is only allowed when the operator holds approved impersonation rights; never request new grants yourself.

**Example of a ServiceAccount without RoleBindings:** suitable for workloads that do not need the API, though cluster-wide system permissions and admission policies still apply. Merely omitting a custom RoleBinding is insufficient if the cluster has overly broad grants; audit effective permissions per platform.

## 13. Network Isolation: Adding an "Oracle" and Dataplane Evidence

To test NetworkPolicy, provide **at least two endpoints actually serving TCP/HTTP**:

- **ALLOWED fixture:** server Pod `role: allowed` listening internally on port 8080.
- **DENIED fixture:** server Pod `role: blocked` listening internally on the **same port** 8080.
- **CLIENT:** Pod `role: client`; NetworkPolicy allows egress only to `role: allowed` port 8080.

Do not open NodePort, Ingress, LoadBalancer, or public IPs. Use dynamic lab Pod IPs to avoid DNS dependencies when testing egress; use them only after verifying the IP belongs to the **test Pod in the right cluster**.

**Mandatory positive control:** prove that the DENIED fixture is healthy from an allowed source before concluding that CLIENT's inability to connect is caused by policy. When accessing via DNS/Service name, you must also account for DNS egress and kube-dns/CoreDNS permissions; a DNS failure does not prove TCP egress was denied.

**NetworkPolicy depends on the CNI.** Policies are additive: if another policy also selects CLIENT and grants broader egress, an assumed deny may have no effect. Therefore, test in a **dedicated cluster**, inventory all policies/admin policies, and verify with flows. Do not use the public Internet as an endpoint for negative tests.

## 14. Lab Storage Design: Separating Ephemeral and Persistent

| Mechanism | Appropriate Use | Caveats to Note |
| --- | --- | --- |
| Container writable layer | Temporary files for a single process/container | Lost on container deletion/GC; not a backup |
| Docker tmpfs | Benign, non-persistent data markers | May have RAM limits; not a Secret store |
| Docker named volume | Scoped persistence tests | Can persist after container deletion; requires cleanup |
| Docker bind mount | Only when truly needed, pointing to an isolated lab directory | Can access/modify host data; **never** mount home/SSH/kubeconfig |
| Kubernetes `emptyDir` | Small lab Pods, seeding data at startup | Survives container restart, lost when Pod is deleted/evicted |
| Kubernetes `emptyDir.medium: Memory` | Low-sensitivity temp files, RAM-backed on Linux | Consumes memory; not a persistent evidence store |
| Test PVC/CSI | Scoped backup/restore and permission tests | StorageClass/volume handle/reclaim may outlive the Pod |
| ConfigMap | Public synthetic schema/data in lab cluster | Never use for truly sensitive data |
| Kubernetes Secret | Testing **sandbox-only** credential delivery paths when needed | Base64 is not encryption; must still restrict RBAC and node access |
| Lab object storage | Artifacts/evidence with approved retention | Needs dedicated bucket, IAM/encryption, no anonymous access |

**Default design:** non-root lab Pod, read-only rootfs, writing only to a size-limited `emptyDir`. Do not use PVC/hostPath if only testing PSA, NetworkPolicy, or process identity. When a Pod is deleted, `emptyDir` data can also vanish; collect markers needed as evidence beforehand.

### 14.1. Do Not Rely on Accidental Cleanup

Docker `--rm` deletes the container object when the process exits, but it does not automatically delete named volumes, registry caches, or exported logs. Kubernetes namespace deletion removes namespaced resources, but cluster-scoped CRDs/roles, cloud firewalls, PV reclaim, external buckets, IAM roles, or LoadBalancers may have separate lifecycles. The lab must maintain a **resource inventory** and perform post-cleanup verification.

## 15. Image Supply Chain: Clean Lab Data Does Not Mean a Clean Image

A test image is executable software that can be exploited, and container security labs must **not** be exempted from policy:

1. Select registry sources approved by the platform.
2. Pin immutable digests in CI/production validation; the `busybox:1.36.1` tag in this lesson is illustrative only.
3. Match image OS/architecture to the node pool; do not run Windows images on Linux Pods.
4. Review base images, package versions, CVE scans, SBOMs, and provenance when available.
5. Sign artifacts and verify signer/builder identity using appropriate policy, rather than merely checking that a signature exists.
6. Never bake tokens, passwords, kubeconfigs, customer data, or signing keys into images/Dockerfile layers.
7. Do not spin up privileged DinD builders in the lab cluster for "convenient builds."
8. Allow image pulls through a controlled registry mirror/proxy; running lab workloads may not need Internet egress at runtime.
9. Never use `:latest` as proof of image trust; read the actual imageID/digest from CRI/Docker metadata.
10. Ensure registry retention/GC and artifact cleanup belong to the lab owner; avoid leaving unpatched test images forever in a shared registry.

**Key distinction:** success of `kubectl apply --dry-run=server` proves schema/admission acceptance at the API server; it does not prove the image was pulled, its signature was verified by all admission controllers, or the process runs safely on the node.

## 16. Data Classification: Synthetic, Masked, Pseudonymous, and Real

| Type | Source | Allowed by Default in Lab? |
| --- | --- | --- |
| **From-scratch synthetic** | Newly generated from schema, no real people/accounts | **Yes**, provided it does not accidentally contain real identifiers/tokens |
| **Public reference/documentation** | Data licensed for reuse with clear terms | Conditionally: must still review privacy/license/scope |
| **Masked production** | Replacing a few characters of real names/emails/IDs | **Not by default**: linkages and re-identification risks remain |
| **Pseudonymized** | Replacing identifiers reversibly via a mapping key | Still personal data in many contexts; must be managed as sensitive |
| **Anonymized production** | Processed to reduce identifiability per method/standard | Do not trust solely because a tool says "anonymized"; requires privacy review |
| **Raw production** | Real database dumps, Secrets, logs, tickets | **No** for this lesson's labs |
| **Real security credential** | OAuth tokens, private keys, kubeconfigs, cloud roles | Never put in datasets; use sandbox-issued short-lived creds only when real auth is tested, via a valid issuer |

**Synthetic does not automatically guarantee no sensitive data** if the seed/generator was trained on or derived from production samples, creates realistic names/emails, or inadvertently writes real URLs. Avoid copying production records as a "template" and renaming fields; generate from schema using numbers, predefined value lists, and documentation-reserved addresses.

### 16.1. Data Prohibited from Examples

- Real customer full names/emails/phone numbers/addresses.
- Access tokens, API keys, SSH private keys, recovery phrases, kubeconfigs.
- Internal DNS names or reachable production IPs.
- Real cloud resource IDs/instance metadata and database connection strings.
- Event log contents or HTTP request bodies containing unreviewed PII or user-generated content.
- Malware samples, shellcode, exploit payloads, or credentials extracted from real incidents.
- Forensic metadata that could identify a tenant/user without authorization to share.

## 17. Fixture Schema Design: Sufficient Coverage Without Imitating Real Customers

Example of a table testing policy/application conditions using artificial identifiers:

| case_id | user_role | resource | expected_result | purpose |
| --- | --- | --- | --- | --- |
| LAB-001 | reader | item-a | allow | Positive: read permitted content |
| LAB-002 | anonymous | item-a | deny | Negative: unauthorized |
| LAB-003 | writer | item-a | allow | Positive: write permission with proper role |
| LAB-004 | reader | item-b | deny | Negative: outside object scope |
| LAB-005 | none | empty | deny | Boundary: missing role/resource |
| LAB-006 | admin-lab | item-a | allow | Special role *sandbox-only* |

**Important:** this table is only a **test specification**. The `expected_result=deny` field does not automatically make the application/policy deny; an actual stimulus and corresponding observation source are required. Avoid naming `admin-lab` identically to real admin identities or using customer object IDs.

Recommended metadata fields:

```yaml
dataset_id: sv001-synthetic-authz-v1
classification: SYNTHETIC_NON_PRODUCTION
source: GENERATED_FROM_STATIC_FIXTURE
owner: devsecops-training
seed: "2026-12-sv001-lab-v1"
schema_version: "1"
created_for: security-validation-only
allowed_environment: dedicated-lab
contains_real_credentials: false
contains_customer_data: false
expected_expiry: operator-approved-end-of-session
```

This is **example metadata**, not a Kubernetes Secret/ConfigMap. Avoid treating a timestamp/TTL as proof of automatic cleanup when no controller enforces and confirms it.

## 18. Deterministic Data Generation: Easy to Verify, No Internet Required

Data does not have to be generated with a "fake-data" package downloaded from the Internet. For policy validation, a few lines of static fixtures with an **expected oracle** are often more reliable than uncontrolled randomness.

Example text payload:

```csv
case_id,user_role,resource,expected_result
LAB-001,reader,item-a,allow
LAB-002,anonymous,item-a,deny
LAB-003,writer,item-a,allow
LAB-004,reader,item-b,deny
LAB-005,none,empty,deny
```

Dataset checks:

- All IDs start with `LAB-` and are unique.
- No emails, real IPs, bank accounts, or tokens appear in the fixture.
- Policy tests include **allow + deny + boundary** cases, not just a single success case.
- Fixture schema is versioned; changes to the test suite require review.
- When using a random generator, record seed and version for reproducibility; **never** use a pseudo-random generator to create security tokens requiring true secrecy.
- Store the fixture checksum and mapping to test outcomes in the evidence manifest.
- Synthetic cases must match validation logic; malformed schema data only tests the parser, not RBAC/NetworkPolicy.

### 18.1. Domains, Addresses, and Endpoints for Documentation

To avoid accidentally contacting a real system:

- Use `example.invalid` or names under `.test`/`.invalid` when only **displaying** documentation data without needing DNS resolution.
- Use RFC 5737 documentation-reserved addresses such as `192.0.2.10`, `198.51.100.10`, `203.0.113.10`; **do not** treat them as live scan targets.
- When network testing is required, spin up a **dedicated server inside the lab**, obtain the Kubernetes-assigned Pod IP, and use this internal endpoint as source/destination.
- Do not treat `example.com` or a public host returning HTTP responses as a "lab endpoint."
- Use clear filenames like `marker.txt`, `cases.csv`, `lab-fixture.json` and log markers like `LAB_DATA_READY`.

## 19. Fake Credentials vs. Sandbox Credentials

A **fake credential** is a string that **cannot authenticate against any issuer**, for example:

```text
LAB_NOT_A_REAL_TOKEN
LAB_NOT_A_REAL_PRIVATE_KEY
LAB_AUTH_DENIED_EXPECTED
```

Do not use strings resembling AWS keys, GitHub PATs, Kubernetes bearer tokens, or PEM private keys that could trigger DLP and be mistaken for real ones. Never create a "fake" credential by copying a real token and changing the last character.

A **sandbox credential** is used when an exercise must test real auth: issued by a **lab-only** issuer, short-lived, minimal scope, zero production access, stored in a lab vault/Secret backend, and rotated/revoked after testing. When recording evidence, store only the issuer, scope, approved token ID/fingerprint, issue/revocation timestamps, and access result; **never store the value**.

### 19.1. Testing Secrets Without Putting Values in Manifests

To verify that a Pod does not auto-mount a Kubernetes API token, set `automountServiceAccountToken: false` and review PodSpec/runtime mount behavior. You do not need to create a Secret object holding a real value. To test Secret policy, a fixture can reference a fake name via **server dry-run** without supplying secret data. Distinguish admission/RBAC denial from missing-resource errors.

## 20. Test Data Lifecycle: Create, Use, Prove, Destroy

```mermaid
flowchart LR
  A["Schema design + risk review"] --> B["Generate fixture from static seed"]
  B --> C["Validate no PII/credentials"]
  C --> D["Attach version/checksum/owner/TTL"]
  D --> E["Run lab within approved scope"]
  E --> F["Collect classified/redacted evidence"]
  F --> G["Clean up Pods/volumes/buckets/identities"]
  G --> H["Confirm no leftover resources or secret copies"]
```

- **Creation:** generate data from scratch; do not use production exports as the default source.
- **Use:** only within lab namespaces/VMs/clusters; restrict access via RBAC and network controls.
- **Logging:** emit markers and test results to stdout; never print credentials or potentially sensitive raw content.
- **Evidence:** record test case ID, behavior, policy ID, Pod UID/container ID, tool version, UTC timestamps, and hash.
- **Retention:** keep artifacts long enough to verify per policy; never store indefinitely without an owner.
- **Deletion:** delete from source, cache, PVCs, buckets, CI artifacts, and backups per approved lifecycle; confirm logs/metadata are not leaking out of scope.
- **Reproducibility:** keep seed/schema/hash to regenerate fixtures when needed without reusing personal data.

**Deleting** a Kubernetes namespace does not immediately wipe every byte in remote log stores or registries; at the same time, forensic evidence must not be deleted when retention/legal holds apply. Keep data fixtures and evidence **separate**.

## 21. Common Preflight Before Docker/Kubernetes Labs

**Goal:** confirm context before any command creates a Pod, network, or container on an unintended host.

### 21.1. Docker Host

```bash
docker context show
docker version
docker info --format '{{.OSType}} {{.ServerVersion}}'
```

Proceed only when the Docker engine is Linux and points to the right **lab host/VM**. If the context is attached to a remote/production engine, **stop and record NOT_RUN**; do not switch contexts and continue without approval.

### 21.2. Kubernetes Cluster

```bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
kubectl get nodes -L kubernetes.io/os
```

Proceed only when this is an **authorized dedicated Kubernetes test cluster** with Linux workers for the Linux BusyBox image, and Pod Security Admission and CNI are confirmed by the operator. If you lack permission to create namespaces, ask the owner to provision a dedicated lab namespace; do not request cluster-admin.

### 21.3. Checking Evidence Write Capability

Prepare a path **on the learner's machine**; do not write to production hosts/clusters:

```bash
umask 077
CASE_DIR="$HOME/sv001-evidence"
mkdir -p "$CASE_DIR"
chmod 700 "$CASE_DIR"
date -u '+%Y-%m-%dT%H:%M:%SZ'
```

If `CASE_DIR` already contains evidence from a previous session, choose a new name rather than overwriting. Raw data in real incidents requires an encrypted store/access policy; do not assume a `chmod 700` directory is sufficient if the workstation/shared volume lacks protection.

## 22. Lab A — Offline Docker: Isolating a Container and Generating a Fake Fixture

**Goal:** run a Linux container under UID 10001 with no outbound-routed network namespace, a read-only root filesystem, and writes restricted to tmpfs. No Internet service or endpoint is needed.

### 22.1. Creating a Short-Lived Lab Container for Inspection

Only after Docker preflight PASS and verifying that the name `sv001-offline` does not belong to another workload:

```bash
docker run -d \
  --name sv001-offline \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --read-only \
  --pids-limit 32 \
  --memory 128m \
  --cpus 0.5 \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m,mode=1777 \
  busybox:1.36.1 \
  sh -ec '
    printf "case_id,user_role,expected_result\nLAB-001,reader,allow\nLAB-002,anonymous,deny\nLAB-003,none,deny\n" > /tmp/cases.csv
    echo "LAB_DATA_READY"
    exec sleep 900
  '
```

**Prerequisite:** the BusyBox image must already exist in the Docker daemon or be pulled from an approved registry/mirror. `--network none` restricts **container runtime networking**; the Docker daemon pulling an image is an action **outside the container** and may require separate network permissions.

Expected: the container runs briefly with no open host ports and no host mounts. `sleep 900` keeps the container alive long enough to inspect; no daemon/background agent remains running after cleanup.

### 22.2. Inspecting Actual Docker Configuration

```bash
docker ps --no-trunc --filter name=sv001-offline

docker inspect --format '{{.Config.User}} {{.HostConfig.NetworkMode}} {{.HostConfig.ReadonlyRootfs}} {{.HostConfig.PidsLimit}}' \
  sv001-offline

docker inspect --format '{{json .HostConfig.CapDrop}}' sv001-offline

docker logs --timestamps sv001-offline
```

**Expected:** user `10001:10001`, NetworkMode `none`, ReadonlyRootfs `true`, PidsLimit 32, `CapDrop` containing `ALL`, and log marker `LAB_DATA_READY`. The inspector must examine actual runtime state rather than relying solely on the documented command text.

**Security note:** `docker inspect` in production can contain sensitive `Env`/Mounts; in this lab there are no real credentials, yet raw inspect output should still not be posted to public channels.

### 22.3. Verifying Synthetic Data and Identity

```bash
docker exec --user 10001:10001 sv001-offline sh -ec '
  id
  test "$(id -u)" -eq 10001
  test -f /tmp/cases.csv
  test "$(wc -l < /tmp/cases.csv)" -eq 4
  cat /tmp/cases.csv
  sha256sum /tmp/cases.csv
'
```

**Expected:** UID 10001, four lines (one header and three test cases), and the fixture SHA-256. The data contains no real customers; `expected_result` fields are merely an oracle in CSV and **do not yet prove** any application enforces authorization properly.

### 22.4. What This Docker Lab Does Not Prove

- Does not prove the Docker daemon or host kernel has no vulnerabilities.
- Does not prove the daemon user lacks host privileges.
- Does not prove the cloud account lacks egress paths outside the container.
- Does not prove a read-only rootfs **solely** from a failed file creation command: a non-root user can be blocked by DAC even on a writable mount.
- Does not prove Kubernetes Pod Security Admission or NetworkPolicy; those are separate layers.

## 23. Lab B — Docker: Negative Verification and Evidence Collection Before Cleanup

### 23.1. Negative: Cannot Create Arbitrary Files in the Root Filesystem

Benign test in the lab container:

```bash
docker exec --user 10001:10001 sv001-offline sh -ec '
  if touch /etc/sv001-unwanted-file 2>/dev/null; then
    echo "UNEXPECTED_WRITE_ALLOWED"
    exit 1
  fi
  echo "EXPECTED_WRITE_DENIED"
'
```

**Expected:** `EXPECTED_WRITE_DENIED`. However, from this failure alone we **cannot tell** whether it was caused by a read-only mount or by UID file permissions; combine this with `docker inspect` output `ReadonlyRootfs=true` and valid write capability to tmpfs.

### 23.2. Positive: Provisioned Writable tmpfs Is Sufficient

```bash
docker exec --user 10001:10001 sv001-offline sh -ec '
  printf "LAB_TEMPORARY_OK\n" > /tmp/write-test.txt
  test -s /tmp/write-test.txt
  sha256sum /tmp/write-test.txt
  echo "ALLOWED_TMPFS_WRITE"
'
```

Expected: `ALLOWED_TMPFS_WRITE`. If Permission denied occurs, check `--tmpfs` mode, UID/GID, and runtime driver rather than escalating to root or mounting a host directory.

### 23.3. Network: Separating Configuration from Actual Probing

`docker inspect` shows network mode `none`, but in this lab **no request is sent to the Internet**. That is **configuration** validation; you must not report that a real HTTP egress test was executed. NetworkPolicy testing with dataplane evidence is covered separately in Section 29 using internal servers only.

### 23.4. Collecting Evidence and Hashing

```bash
docker inspect sv001-offline > "$CASE_DIR/docker-inspect.raw.json"
docker logs --timestamps sv001-offline > "$CASE_DIR/docker-logs.txt" 2>&1
docker top sv001-offline > "$CASE_DIR/docker-processes.txt"

docker exec --user 10001:10001 sv001-offline \
  cat /tmp/cases.csv > "$CASE_DIR/cases.csv"

date -u '+%Y-%m-%dT%H:%M:%SZ' > "$CASE_DIR/docker-collected-utc.txt"

(
  cd "$CASE_DIR" || exit 1
  find . -type f ! -name SHA256SUMS \
    -exec sha256sum {} \; | LC_ALL=C sort > SHA256SUMS
  sha256sum --check SHA256SUMS
)
```

**Expected:** evidence is present and checksum verification returns `OK` for every file. `docker exec` creates a new process, so in production IR an investigator's actions must be logged; this lesson uses purely synthetic objects in a lab.

### 23.5. Cleaning Up Only the Container, Without Pruning the Host

After reading back evidence, confirm the full container ID and ownership:

```bash
docker ps -a --no-trunc --filter name=sv001-offline

docker stop sv001-offline
docker rm sv001-offline
```

**Do not use `docker rm -f`, `docker system prune`, or delete other Docker volumes on the host.** The copy in `CASE_DIR` is retained per lab procedure, and deleting the Docker container does not mean external logs/evidence were deleted.

## 24. Lab C — Controlled Kubernetes Namespace

**Prerequisites:** approved dedicated cluster, Linux workers, Pod Security Admission, and CNI per inventory. Without a dedicated cluster, do not run resource-creation steps; learners can still review YAML and record NOT_RUN for runtime tests.

### 24.1. Creating an Owned Namespace

```bash
kubectl config current-context
kubectl auth can-i create namespaces

kubectl create namespace sv001-lab

kubectl label namespace sv001-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl label namespace sv001-lab \
  training.example.invalid/owner=devsecops-lab
```

**Illustrative label note:** the `training.example.invalid/owner` label here is only an identifier, not used to grant permissions; if cluster admission has its own label convention, follow operator standards. Never rely on client-set labels as proof of ownership. If `sv001-lab` already exists or belongs to someone else, **do not modify its labels**; choose another namespace and update all manifests consistently.

In production, **pin** the tested PSS version; `latest` is used only in the lab to learn current control-plane behavior.

### 24.2. Verifying PSS Labels and a Clean Namespace

```bash
kubectl get namespace sv001-lab --show-labels

kubectl -n sv001-lab get pods,deployments,services,networkpolicies

kubectl auth can-i create pods -n sv001-lab
kubectl auth can-i create networkpolicies.networking.k8s.io -n sv001-lab
```

If the namespace already contains someone else's data/resources, stop and switch to a new test namespace. Never create a `cluster-admin` RoleBinding to bypass permissions.

### 24.3. PSS Is an Admission Profile, Not All Security Controls

Restricted limits privileged/host namespaces/capabilities/seccomp/running as root according to supported rules and OS semantics. It does **not** automatically prevent Pods from communicating with production services over the network, encrypt node disks, verify signatures unless additional admission exists, or create quotas. Therefore, the lab needs layered quotas, identity, and network controls.

## 25. Lab D — ResourceQuota and Workload Resource Limits

The lab must not exhaust nodes or the cluster. Example `sv001-quota.yaml`:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: sv001-budget
  namespace: sv001-lab
spec:
  hard:
    pods: "6"
    requests.cpu: "1"
    requests.memory: 512Mi
    limits.cpu: "2"
    limits.memory: 1Gi
```

Dry-run then apply **only to the new namespace you own**:

```bash
kubectl apply --dry-run=server -f sv001-quota.yaml
kubectl apply -f sv001-quota.yaml

kubectl -n sv001-lab describe resourcequota sv001-budget
```

**Expected:** hard limits take effect when creating Pods/resource requests and via the quota controller. **Do not launch workloads consuming CPU/memory to create stress**; simply verify the quota object, usage, and small properly sized Pods.

### 25.1. ResourceQuota vs. LimitRange

- ResourceQuota controls aggregate resources **within a namespace** by type/rule.
- LimitRange can set defaults or min/max values per container/Pod/PVC.
- CPU/memory limits in a Pod help the runtime/CRI enforce caps, though semantics vary by OS, QoS, and workload.
- `emptyDir.sizeLimit` sets an expected cap for a local ephemeral volume per filesystem/backend; it does not guarantee the node won't experience disk pressure.
- Node disk, registry image cache, cloud LB/PV costs, and Event/log storage require budgets/TTLs **outside** ResourceQuota.
- Quotas do not isolate the kernel or block network traffic.

### 25.2. Quota Testing Pitfalls to Avoid

A Pod failing creation could be due to PSA, RBAC, image policy, or ResourceQuota; read the error response to identify the exact reason. Do not spin up hundreds of Pods or run memory stress to "prove" quota enforcement. You can write unit/manifest fixtures exceeding quota in a specialized test environment, but this lesson does not require it.

## 26. Lab E — Synthetic Dataset Pod Meeting PSS Restricted

Save `sv001-data-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sv001-data
  namespace: sv001-lab
  labels:
    app: sv001-data
    purpose: synthetic-only
spec:
  os:
    name: linux
  nodeSelector:
    kubernetes.io/os: linux
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: data
      image: busybox:1.36.1
      command: ["/bin/sh", "-ec"]
      args:
        - |
          printf 'case_id,user_role,expected_result\nLAB-001,reader,allow\nLAB-002,anonymous,deny\nLAB-003,none,deny\n' > /work/cases.csv
          echo 'LAB_DATA_READY'
          exec sleep 900
      resources:
        requests:
          cpu: 25m
          memory: 16Mi
        limits:
          cpu: 250m
          memory: 64Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: work
          mountPath: /work
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 8Mi
```

**Detailed explanation:**

- UID/GID 10001, `runAsNonRoot`, and `fsGroup` allow writing the marker file into `emptyDir` per kubelet support; root filesystem is read-only.
- `allowPrivilegeEscalation: false`, drop ALL, and RuntimeDefault seccomp support Restricted on Linux.
- No ServiceAccount token, Secret, hostPath, runtime socket, or host network is mounted.
- Pod `spec.os.name: linux` and Linux nodeSelector prevent accidental scheduling onto Windows nodes.
- Generates only a dataset with `LAB-` labels, containing no real people or keys.
- The image tag is an **educational sample**; production-grade labs must replace it with a verified digest/signature/provenance.
- No Service/Ingress/NodePort, and no external egress needed.
- The Pod has a `sleep 900` lifecycle; the workload exits after this duration and is not guaranteed to remain alive indefinitely for investigation.

### 26.1. Admission Test Before Running

```bash
kubectl apply --dry-run=server -f sv001-data-pod.yaml
kubectl apply -f sv001-data-pod.yaml

kubectl -n sv001-lab wait \
  --for=condition=Ready pod/sv001-data --timeout=120s

kubectl -n sv001-lab get pod sv001-data -o wide
```

**Expected:** server-side dry-run accepts it, and the Pod becomes Running/Ready when node/image/quota are valid. If PodSpec is valid but runtime is not Ready due to image pull, fsGroup, or node capacity, that is **not** a PSA failure; inspect Events and status.

### 26.2. Reading Back the Synthetic Fixture and Logs

```bash
kubectl -n sv001-lab get pod sv001-data \
  -o jsonpath='{.metadata.uid}{"\n"}{.status.containerStatuses[0].containerID}{"\n"}{.status.containerStatuses[0].imageID}{"\n"}'

kubectl -n sv001-lab logs pod/sv001-data -c data --timestamps=true

kubectl -n sv001-lab exec pod/sv001-data -c data -- sh -ec '
  test "$(id -u)" -eq 10001
  test "$(wc -l < /work/cases.csv)" -eq 4
  sha256sum /work/cases.csv
  cat /work/cases.csv
'
```

**Expected:** log `LAB_DATA_READY`, four lines with `LAB-`; container runs under a non-root UID. `pods/exec` permissions may be restricted by RBAC; if disallowed, record NOT_RUN for runtime readback rather than requesting admin privileges. `kubectl exec` in a lab Pod intentionally creates a new process; do not use it on a production Pod suspected of compromise.

## 27. Lab F — Negative PSS Testing via Server Dry-Run Only

Create `sv001-bad-privileged.yaml`—**do not actually deploy it**:

```yaml
# NEGATIVE FIXTURE: server-side dry-run ONLY.
apiVersion: v1
kind: Pod
metadata:
  name: sv001-bad-privileged
  namespace: sv001-lab
spec:
  os:
    name: linux
  nodeSelector:
    kubernetes.io/os: linux
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: violation
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "echo DRY_RUN_ONLY"]
      resources:
        requests:
          cpu: 25m
          memory: 16Mi
        limits:
          cpu: 250m
          memory: 64Mi
      securityContext:
        privileged: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

**Run ONLY:**

```bash
kubectl apply --dry-run=server -f sv001-bad-privileged.yaml
```

**Expected:** Pod Security Admission `enforce=restricted` rejects it due to `privileged: true`. The remaining fields are kept close to the valid baseline to isolate a single violation.

| Actual Outcome | Evaluation |
| --- | --- |
| Denied by PSA Restricted, message cites privileged | **PASS** for negative PSA test |
| API accepts (dry-run ACCEPT) | **FAIL** if PSS should be enforced and webhook/cluster baseline confirms |
| Forbidden by RBAC `create pods` | **INCONCLUSIVE**: cannot test PSA |
| YAML/schema error, quota, or webhook timeout | **INCONCLUSIVE**: wrong oracle |
| Command not run due to missing cluster | **NOT_RUN** |
| Denied by another custom webhook, unclear if PSA | Not yet PSA PASS; must classify source |

**Never run `kubectl apply -f sv001-bad-privileged.yaml`**. Negative fixtures must not create real high-privilege resources, even if PSA is disabled or misconfigured.

### 27.1. Necessary Boundary and Valid Cases

- Positive: `sv001-data` with seccomp, non-root, drop ALL, APE=false, and no host mounts.
- Negative: `privileged: true` under Restricted.
- Boundary: missing `seccompProfile`, missing drop ALL, `runAsNonRoot=false` — **only create fixtures/dry-run in the lab** if expanding tests.
- Failure: RBAC denial before admission, webhook timeout, image pull failure, Pending due to no Linux node.
- Exception: if the namespace has a different level or the cluster has an exemption, audit the exact policy and do not falsely report Restricted as enforced.

## 28. Lab G — Creating Two HTTP Fixtures and One Client Entirely Inside the Lab

**Goal:** test the network boundary using internal servers with distinct responses, without exposing host ports/public services or sending traffic to the Internet.

**Prerequisites:** all three Pods belong to `sv001-lab` in a dedicated cluster with a CNI supporting NetworkPolicy. Kubernetes Pod IPs are dynamic and obtained only from the API in the same namespace. The `busybox:1.36.1` image must include `httpd`/`wget` applets; if the BusyBox build/variant lacks them, record NOT_RUN or use an **operator-approved** image with equivalent functionality rather than installing packages as root on a running Pod.

### 28.1. Complete Fixture Manifest in One File

Save `sv001-network-pods.yaml` on the learner's machine:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sv001-allow
  namespace: sv001-lab
  labels:
    lab: sv001-net
    role: allowed
spec:
  os:
    name: linux
  nodeSelector:
    kubernetes.io/os: linux
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: web
      image: busybox:1.36.1
      command: ["/bin/sh", "-ec"]
      args:
        - |
          mkdir -p /work/html
          printf 'SV001_ALLOWED_FIXTURE\n' > /work/html/marker.txt
          exec httpd -f -p 8080 -h /work/html
      ports:
        - containerPort: 8080
          protocol: TCP
      readinessProbe:
        tcpSocket:
          port: 8080
        periodSeconds: 3
      resources:
        requests:
          cpu: 25m
          memory: 16Mi
        limits:
          cpu: 250m
          memory: 64Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: work
          mountPath: /work
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 8Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: sv001-deny
  namespace: sv001-lab
  labels:
    lab: sv001-net
    role: blocked
spec:
  os:
    name: linux
  nodeSelector:
    kubernetes.io/os: linux
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: web
      image: busybox:1.36.1
      command: ["/bin/sh", "-ec"]
      args:
        - |
          mkdir -p /work/html
          printf 'SV001_DENIED_FIXTURE\n' > /work/html/marker.txt
          exec httpd -f -p 8080 -h /work/html
      ports:
        - containerPort: 8080
          protocol: TCP
      readinessProbe:
        tcpSocket:
          port: 8080
        periodSeconds: 3
      resources:
        requests:
          cpu: 25m
          memory: 16Mi
        limits:
          cpu: 250m
          memory: 64Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: work
          mountPath: /work
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 8Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: sv001-client
  namespace: sv001-lab
  labels:
    lab: sv001-net
    role: client
spec:
  os:
    name: linux
  nodeSelector:
    kubernetes.io/os: linux
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36.1
      command: ["/bin/sh", "-ec"]
      args:
        - |
          echo 'SV001_CLIENT_READY'
          exec sleep 900
      resources:
        requests:
          cpu: 25m
          memory: 16Mi
        limits:
          cpu: 250m
          memory: 64Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

**Constraints:** all three Pods use `automountServiceAccountToken: false`, with no Service/Ingress/LoadBalancer/hostPort/hostNetwork. The servers only return text marker files; the client has no real files or credentials. `httpd` needs to bind a port inside the Pod network, but all Pod IPs belong to the lab network; **external firewalls/VPCs outside the cluster** must still prevent routing to production/Internet.

### 28.2. Create Only After Inspecting Namespace and Budget

```bash
kubectl config current-context

kubectl -n sv001-lab get pods -o wide
kubectl -n sv001-lab describe resourcequota sv001-budget

kubectl apply --dry-run=server -f sv001-network-pods.yaml
kubectl apply -f sv001-network-pods.yaml

kubectl -n sv001-lab wait \
  --for=condition=Ready pod \
  -l lab=sv001-net --timeout=120s

kubectl -n sv001-lab get pods -l lab=sv001-net -o wide
```

**Expected:** three Ready Pods; combined with `sv001-data`, that is 4 Pods under the quota of 6. If image pull, quota, PSA, CNI, or `httpd` fails, record the exact cause and stop the network test; do not open permissions or the Internet to "fix" the lab.

### 28.3. Proving Both Servers Are Actually Serving

Before applying the NetworkPolicy, verify **each server locally**:

```bash
kubectl -n sv001-lab exec pod/sv001-allow -c web -- \
  wget -T 3 -q -O - http://127.0.0.1:8080/marker.txt

kubectl -n sv001-lab exec pod/sv001-deny -c web -- \
  wget -T 3 -q -O - http://127.0.0.1:8080/marker.txt
```

**Expected:** the first server returns `SV001_ALLOWED_FIXTURE`; the second returns `SV001_DENIED_FIXTURE`. Loopback success is **proof that the HTTP server process is alive**, not yet proof that cross-Pod traffic is allowed or blocked.

## 29. Lab H — NetworkPolicy Egress: Positive, Negative, and Control

### 29.1. Policy Allowing the Client Only to the Allowed Fixture

Create `sv001-egress-policy.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: sv001-client-egress
  namespace: sv001-lab
spec:
  podSelector:
    matchLabels:
      role: client
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              role: allowed
      ports:
        - protocol: TCP
          port: 8080
```

Note: a NetworkPolicy `podSelector` under `to` selects Pods in the **same namespace only** when no `namespaceSelector` is included. Because this is an **egress allowlist**, any other egress from `role=client` Pods is not permitted by this policy. However, policies are additive; another egress policy could grant additional permissions. Do not treat this as a cluster-wide firewall or a replacement for cloud boundaries.

### 29.2. Verifying the Backend and Retaining Network Object Evidence

```bash
kubectl apply --dry-run=server -f sv001-egress-policy.yaml
kubectl apply -f sv001-egress-policy.yaml

kubectl -n sv001-lab describe networkpolicy sv001-client-egress
kubectl -n sv001-lab get networkpolicies -o yaml
```

If the cluster lacks CNI NetworkPolicy support or another namespace/cluster policy allows broad egress, do not report a security pass. The platform operator must confirm CNI dataplane/flow logs, bearing in mind that network policies can combine additively per Pod selection.

### 29.3. Obtaining **Actual Pod IPs** Instead of External Domain Names

```bash
ALLOW_IP="$(kubectl -n sv001-lab get pod sv001-allow \
  -o jsonpath='{.status.podIP}')"

DENY_IP="$(kubectl -n sv001-lab get pod sv001-deny \
  -o jsonpath='{.status.podIP}')"

printf 'Fixture Pod IPs: allowed=%s denied=%s\n' \
  "$ALLOW_IP" "$DENY_IP"
```

Use the IPs only if the Pods are Running/Ready and the namespace and owner are verified. Do not hardcode literal public IPs in scripts; Pod IPs can change if Pods are recreated.

### 29.4. Positive Control: The Denied Target **Remains Reachable from Elsewhere**

From `sv001-allow` (not selected by the `role=client` policy), try calling `sv001-deny`:

```bash
kubectl -n sv001-lab exec pod/sv001-allow -c web -- \
  wget -T 3 -q -O - "http://$DENY_IP:8080/marker.txt"
```

**Expected:** returns `SV001_DENIED_FIXTURE`. If this fails, investigate the server, Pod IP, CNI, or baseline policies—do not count the client's negative network test as PASS.

### 29.5. Positive: Client to Allowed Pod

```bash
kubectl -n sv001-lab exec pod/sv001-client -c client -- \
  wget -T 3 -q -O - "http://$ALLOW_IP:8080/marker.txt"
```

**Expected:** returns `SV001_ALLOWED_FIXTURE`. Same TCP port 8080, same namespace; no DNS or external egress. If the request fails, the NetworkPolicy may be misconfigured, CNI invalid, or app not ready—resolve this before interpreting the deny test.

### 29.6. Negative: Client to Blocked Pod

```bash
kubectl -n sv001-lab exec pod/sv001-client -c client -- \
  wget -T 3 -q -O - "http://$DENY_IP:8080/marker.txt"
```

**Expected:** fails to connect or times out due to the egress NetworkPolicy **if** the positive controls above PASS and CNI proves the deny at the dataplane. A nonzero exit alone is **insufficient** to conclude policy PASS without corroborating the reason, flow telemetry, and other policies.

### 29.7. Complete Oracle for NetworkPolicy

| Check | Expected | If Wrong |
| --- | --- | --- |
| Both servers self HTTP | ALLOW (localhost, exact markers) | Fixture issue, stop test |
| Allowed fixture → denied fixture | ALLOW, exact marker | Target not proven reachable from another Pod |
| Client → allowed fixture | ALLOW, exact marker | Policy/CNI/network setup misconfigured |
| Client → denied fixture | DENY at dataplane | Need flow logs, not just nonzero exit |
| CNI support and policy inventory | Properly enforced, no additive policy opening egress | INCONCLUSIVE if unverified |
| No public endpoint | No Service/Ingress/hostPort/NodePort | Stop if out-of-scope exposure exists |
| Original Pod UID/imageID | Correlated to events and timestamps | Do not misattribute a new/restarted Pod |

**Warning:** CNI NetworkPolicy enforcement can differ on Windows, gVisor/Kata, service meshes, or cloud plugins; do not extrapolate results from this Linux Pod to all OSes/runtimes. Also, the illustrative policy **only** restricts the client, not the two server Pods; the lab's cloud/VPC firewall must still block production/Internet egress at an outer layer.

## 30. Lab I — RBAC and Identity: Review Without Creating Credentials

To test a sandbox Pod that does not need the Kubernetes API, `automountServiceAccountToken: false` was set in the manifests. Verify **configuration**:

```bash
kubectl -n sv001-lab get pod sv001-client \
  -o jsonpath='{.spec.automountServiceAccountToken}{"\n"}{.spec.serviceAccountName}{"\n"}'

kubectl -n sv001-lab get pod sv001-data \
  -o jsonpath='{.spec.automountServiceAccountToken}{"\n"}'

kubectl auth can-i get secrets -n sv001-lab
kubectl auth can-i create pods/exec -n sv001-lab
```

**Note:** the last two `can-i` commands check the **current caller**, not the Pod's service identity. If the learner is granted secrets/exec permissions, that is a human RBAC risk requiring review, **it does not automatically give the Pod a token** when `automount=false`.

### 30.1. Negative Access Tests Must Target a Controlled Identity

To verify a ServiceAccount cannot read Secrets, an operator may use SubjectAccessReview or `kubectl auth can-i --as=system:serviceaccount:sv001-lab:default get secrets -n sv001-lab` **only if authorized with approved impersonation rights**. Do not create a new ClusterRoleBinding or impersonation grant just to run a negative lab. A "no" result must be cross-checked against RoleBindings, ClusterRoleBindings, and cluster-wide permissions; do not assume "no RoleBinding created in namespace" is enough if another policy grants wildcards.

### 30.2. Distinguishing "Token Not Auto-Mounted" from "Cannot Obtain Credentials"

Reviewing PodSpec `automountServiceAccountToken: false` verifies an **auto-mount setting**; it does not prove malicious code inside the Pod cannot use another identity, a Secret mounted elsewhere, a cloud metadata endpoint, or credentials in environment variables. Thus, proper cloud IAM boundaries, node restrictions, network controls, and auditing are still required.

## 31. Lab J — Security Validation Evidence Package

**Goal:** prove you tested the right cluster, right fixture, right Pod instance, and right policy, rather than merely saving a "command failed" screenshot.

### 31.1. Creating a Second Lab Evidence Directory Without Overwriting Docker Evidence

```bash
umask 077
KCASE="$HOME/sv001-k8s-evidence"
mkdir -p "$KCASE"
chmod 700 "$KCASE"

date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > "$KCASE/collection-start-utc.txt"

kubectl config current-context \
  > "$KCASE/kube-context.txt"
```

If the directory already contains data from a previous test run, choose a new path. Never copy admin kubeconfigs or tokens into evidence. For systems with PII, raw logs and PodSpecs must reside in an encrypted/restricted store rather than relying solely on permissions on the learner's machine.

### 31.2. Saving Actual State Manifests, Pod Identities, and Logs

```bash
kubectl -n sv001-lab get pods -o json \
  > "$KCASE/pods.raw.json"

kubectl -n sv001-lab get networkpolicies -o json \
  > "$KCASE/networkpolicies.raw.json"

kubectl -n sv001-lab get resourcequota -o json \
  > "$KCASE/quotas.raw.json"

kubectl -n sv001-lab get events -o json \
  > "$KCASE/events.raw.json"

kubectl -n sv001-lab get pod sv001-data \
  -o jsonpath='{.metadata.uid}{"\n"}{.status.containerStatuses[0].containerID}{"\n"}{.status.containerStatuses[0].imageID}{"\n"}' \
  > "$KCASE/data-pod-identity.txt"

kubectl -n sv001-lab logs pod/sv001-data -c data --timestamps=true \
  > "$KCASE/data-pod-logs.txt"

date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > "$KCASE/collection-end-utc.txt"
```

Save the result and stdout/stderr of **each** positive/negative test separately; do not use a single combined log missing timestamps. Record the CNI/cluster version and telemetry/flow log references provided by the platform operator. Kubernetes Events have TTL/aggregation and do not prove all syscalls; PodSpec does not itself prove dataplane policy enforcement.

### 31.3. Creating the Test Result Manifest

Example **report schema** (not a Kubernetes API object):

```json
{
  "lab_id": "sv001-isolation-validation",
  "environment_class": "DEDICATED_SANDBOX",
  "data_class": "SYNTHETIC_NON_PRODUCTION",
  "expected_cluster": "REPLACE_WITH_LAB_CONTEXT",
  "image_policy": "VERIFY_ACTUAL_IMAGE_DIGEST",
  "test": {
    "id": "NET-N-01",
    "stimulus": "client_to_blocked_fixture_tcp_8080",
    "expected": "DENY_BY_NETWORK_POLICY",
    "actual": "REPLACE_WITH_OBSERVED_RESULT",
    "status": "NOT_RUN",
    "evidence": [
      "client-pod-uid",
      "networkpolicy-object-id",
      "CNI_FLOW_LOG_REFERENCE"
    ],
    "reason": "REPLACE_WITH_REAL_REASON"
  },
  "collector": "AUTHORIZED_LAB_OPERATOR",
  "timestamp_utc": "REPLACE_WITH_REAL_UTC"
}
```

Do not fill in a fake `status: PASS` without CNI evidence. The template contains no Secrets, real IPs, or user identifiers; it describes the artifact to produce in a real lab.

### 31.4. Hashing After Acquisition Completes

```bash
(
  cd "$KCASE" || exit 1
  find . -type f ! -name SHA256SUMS \
    -exec sha256sum {} \; | LC_ALL=C sort > SHA256SUMS
  sha256sum --check SHA256SUMS
)
```

**Expected:** all items return `OK`. When adding more evidence, create a new **revision manifest** or separate package to keep the original hash immutable rather than silently editing a sealed raw file.

## 32. Complete Test Matrix: Positive, Negative, Boundary, Failure, Cleanup

| Test ID | Objective | Stimulus | Expected Oracle | If Evidence Is Insufficient |
| --- | --- | --- | --- | --- |
| ENV-P-01 | Right environment | Docker/K8s context inventory | Approved dedicated lab/cluster ID | NOT_RUN |
| DATA-P-01 | Synthetic only | Read marker CSV | LAB IDs, valid schema/hash | FAIL if real data present |
| DATA-N-01 | No real Secrets | Data classification review | No tokens/PII/production exports | BLOCKED and halt if leak found |
| DOCKER-P-01 | Non-root and caps | Docker inspect + `id` | UID 10001, CapDrop ALL | INCONCLUSIVE if template-only inspect |
| DOCKER-P-02 | Read-only rootfs | Inspect + positive tmpfs write | RO root + writable tmpfs | Do not conclude from standalone DAC deny |
| DOCKER-N-01 | Cannot write `/etc` | Try creating benign file | Deny paired with RO config evidence | INCONCLUSIVE if other error |
| DOCKER-N-02 | Network mode none | Docker inspect/network design | NetworkMode none, no external traffic | Do not mark flow-level PASS if untested |
| K8S-P-01 | Restricted good Pod | Server dry-run / Pod create | ALLOW and Running/Ready | Pending is runtime, not PSA |
| K8S-N-01 | Privileged forbidden | Server dry-run only | DENY **by exact PSA** | RBAC/schema deny is INCONCLUSIVE |
| K8S-P-02 | Namespace quota | Create 4 small Pods, describe quota | Within hard limits | Quota object does not isolate cluster |
| NET-P-01 | Fixtures self-healthy | HTTP localhost on both servers | Both markers accurate | Do not run network test |
| NET-P-02 | Remote target healthy | Allowed fixture → Denied fixture | TCP 8080 OK | Do not conclude target is blocked |
| NET-P-03 | Allowed egress | Client → Allowed | Accurate response marker | FAIL/INCONCLUSIVE per CNI |
| NET-N-01 | Denied egress | Client → Denied | Flow blocked by policy, control healthy | Do not count any timeout as PASS |
| IAM-P-01 | API token minimization | PodSpec automount false | No auto projected SA token by design | Does not prove cloud IAM isolation |
| IAM-N-01 | SA lacks Secret permission | Approved authz review/SubjectAccessReview | Deny for exact identity | NOT_RUN when impersonation unavailable |
| EVID-P-01 | Traceable | Pod UID/container ID/imageID/test IDs | Correlates event ↔ policy ↔ outcome | Do not accept Pod name alone |
| EVID-P-02 | Artifact integrity | SHA-256 readback | All files PASS | FAIL if hash mismatch |
| CLEAN-P-01 | Scoped cleanup | Post-cleanup inventory | No owned resources remaining | CLEANUP_PENDING if retained resources exist |

For reliable tests, both **positive and negative** cases must run on the same environment/rule/version whenever feasible. A negative-only "connection failed" test without a reachable positive control provides virtually no way to distinguish NetworkPolicy from a downed server.

## 33. Integrating Lab Validation into CI/CD

CI/CD for the DevSecOps container security module can include these stages:

```mermaid
flowchart TD
  A["Source + Dockerfile + K8s manifests + synthetic fixtures"] --> B["Static lint, schemas, securityContext checks"]
  B --> C["SBOM, CVE scan, provenance/signature verify"]
  C --> D["Unit/policy tests positive+negative"]
  D --> E["Ephemeral dedicated lab cluster (owner/TTL/quota)"]
  E --> F["Server dry-run + PSS/RBAC tests"]
  F --> G["Runtime benign tests + CNI allow/deny validation"]
  G --> H["Collect evidence, report PASS/FAIL/NOT_RUN"]
  H --> I["Tear down lab resources + verify cleanup"]
  I --> J{"Promotion gate passed?"}
```

### 33.1. CI Identity Is Not Production Identity

- CI runners use short-lived service identities with permissions scoped to the lab namespace/cluster.
- Do not mount production kubeconfigs, registry push tokens, or cloud admin roles into test Pods.
- Do not let CI pipelines modify ClusterRoles, webhooks, cluster-wide PSA labels, or CNI DaemonSets.
- Image artifacts and signing keys use approved CI trust workflows; build runners must be isolated from untrusted pull request code.
- Network egress for CI runners/daemon image pulls differs from test Pod egress and must be governed separately.
- Each pipeline run creates distinct resource names/namespaces with clear owners/expiry; never reuse test namespaces containing data from another run.
- CI completion does not mean resources are cleaned up: inspect Pods/PVCs/LBs/registry caches/volumes after teardown.

### 33.2. Gating on Evidence, Not a Single Exit Code

Organizations can define:

- **BLOCK** when a negative PSS test is accepted by the API, CNI deny fails, or test data contains real credentials.
- **BLOCK/REVIEW** when an essential test is NOT_RUN/INCONCLUSIVE, per approved risk appetite and policy; never auto-flip to green.
- **WARN** for quality/performance noise with time-bound owner approval.
- **PASS** when the test oracle succeeds and empirical evidence contains full metadata.
- **CLEANUP_PENDING** must have an assigned owner for follow-up; never ignore leftover resources carrying IAM/network cost.

For example, do not promote an image to production simply because `kubectl apply --dry-run=server` succeeded: admission schema differs from runtime execution, supply-chain trust, network dataplane, and user authorization.

## 34. Verifying Result Reliability: Sources and Confidence Thresholds

| Evidence Source | Proves Well | Does Not Prove |
| --- | --- | --- |
| Docker inspect | Runtime config applied to the container object | Host/kernel cannot be compromised |
| Kubernetes PodSpec | Declared/defaulted `securityContext` fields | Runtime actually enforces every requirement |
| PSA admission error | API rejected the exact PSS control | CNI/networks/host are secure |
| `kubectl logs` | Main process stdout/stderr | All syscalls, file writes, or network flows |
| CNI flow logs + valid controls | Dataplane policy enforcement | All egress paths and every node OS |
| Namespace ResourceQuota usage | Quota controller sees usage/requests | Overall cloud cost/PV/registry/host pressure |
| Image digest + signature | Exact artifact bytes and signer identity per policy | Image has no vulnerabilities or runtime has not drifted |
| Synthetic CSV + checksum | Fixture bytes unchanged and schema readable | Authorization service enforces expected results |
| Kubernetes audit | API caller/verb/resource (when audit enabled) | All internal actions of the application process |
| Runtime Falco/EDR | Process/file/network events within sensor scope | No incident occurred if sensor is unhealthy/dropping events |

Recommended confidence scale: **OBSERVED**, **CORROBORATED**, **INCONCLUSIVE**, **NOT_RUN**. Only use the label "secure" with an explicit scope and proof method; never declare a "secure cluster" from a short lab testing two Pods.

## 35. Monitoring Sensors/Telemetry Without Collecting Out-of-Scope Data

Labs may generate runtime shell, `wget`, `httpd`, file write, and Kubernetes `pods/exec` events. The platform team should:

- Know the namespace, time window, resource owner, and expected processes in advance.
- Inspect EDR/Falco/Container Runtime events if already deployed; do not install privileged agents on nodes just for this exercise.
- Distinguish lab shell startup/exec from unexpected shells in production apps.
- Verify the sensor is present on the right node and metadata enrichment includes Pod UID/container ID.
- Check dropped-event counters, collector queues, and parsing errors before concluding "no alert."
- Mask command lines, URL query strings, env, raw Secrets, and user data in exports.
- Protect API audit logs and forensic snapshots in a restricted store.
- Explicitly record `NOT_RUN` if the test lacks permission to view evidence rather than fabricating "Falco saw it."

**A well-isolated lab does not cause prolonged pager noise.** Mark test events as simulations per policy and time window, but **never disable cluster-wide monitoring/EDR** or create broad suppressions that mask real incidents.

## 36. Quotas, Timeouts, and Budgets: Avoiding Accidental DoS

Resource budget design must account for:

- Per-Pod CPU/memory requests and limits, and aggregate ResourceQuota.
- Local disk: `emptyDir.sizeLimit`, node ephemeral storage, container image layers/logs.
- Pod/process count: `--pids-limit` in Docker, Pod count per namespace.
- Network: low-rate internal traffic; no heavy Internet loads or fuzzing external endpoints.
- Registry image pulls: image size/retention, mirror cache, bandwidth.
- Cloud cost: node hours, cloud volumes/snapshots, egress, public IPs, LoadBalancers.
- TTL: deadlines/leases, approved auto-cleanup, post-session owner review.
- Alert load: volume of synthetic runtime events, false positives, and SIEM ingestion costs.

Do not perform destructive stress tests, "fork bombs," or memory exhaustion to verify limits in this course. Dedicated stress/performance/security-range exercises require an isolated cluster and separate approval.

### 36.1. When Workloads Do Not Self-Terminate

Pods with `sleep 900` give learners time to inspect; they do not delete their own API objects when the process exits. `restartPolicy: Never` on data/client Pods prevents automatic restarts; server Pods default to `Always` to keep HTTP alive for testing. Even after 900 seconds, resources may remain in the namespace/cluster; manual cleanup or a TTL controller must be executed and verified by the owner.

## 37. Emergency Stop Thresholds and Out-of-Scope Runbook

Stop testing immediately and notify the platform/security owner if you observe:

- Actual Docker/Kubernetes context matches production or a cluster running customer workloads.
- A fixture contains real names/emails/tokens, production exports, or non-lab credentials.
- Any `privileged` Pod, hostPath, hostNetwork, runtime socket, node-root access, or unauthorized new node agent.
- A lab Pod initiates egress to hosts/IPs/domains outside the approved inventory.
- The cloud account incurs unexpected public load balancers, public IPs, IAM roles, or costs.
- CNI/NetworkPolicy does not enforce as expected and a route exists to assets outside the lab.
- Sensor/EDR reports behavior inconsistent with the designed markers/commands.
- The learner cannot verify ownership of a namespace/volume before cleanup.

### 37.1. Safe Response Runbook

1. **Stop sending stimuli** from scripts/CI runners and halt creating any new resources.
2. **Notify** the lab owner, incident commander, or platform security via the designated channel.
3. Record UTC time, cluster/context, namespace/Pod UID, Docker container ID, image digest, and indicators.
4. **Do not post raw Secrets or PII logs** in chat; preserve them in a restricted evidence store.
5. Assess whether exfiltration or credential misuse is occurring; apply network/IAM containment as decided by authorized personnel.
6. If a trust boundary was crossed, cease using sandbox identities; rotate/revoke affected credentials at the issuer if at risk.
7. Do not immediately delete all Pods/logs/nodes if forensic preservation is needed; when risk is urgent, prioritize halting damage and document the rationale.
8. Review out-of-scope resources: IAM, PVC, DNS, public IPs, buckets, registries, CI artifacts.
9. Resume the lab only after the environment is rebuilt and the owner confirms the boundary is fixed.
10. Add a negative regression test for the discovered boundary breach path.

**Never trigger an automatic "cleanup all"** in production on signs of scope creep; it can destroy evidence or disrupt real users.

## 38. Safe Failure Injection: No Exploits or DoS Required

Validation should observe intentional failures **without** dangerous payloads:

| Scenario | Permitted Lab Behavior | What Must Be Verified |
| --- | --- | --- |
| Schema failure | Manifest with invalid field/OS, server dry-run only | Fails on schema validation, not confused with RBAC/PSA |
| PSA failure | `privileged: true`, server dry-run only | DENY by exact PSA Restricted |
| RBAC failure | SubjectAccessReview or approved impersonation | Permission denied for the exact principal |
| Egress failure | Client to blocked HTTP fixture in same lab | Denied by CNI while target is proven reachable |
| DNS failure | Testing `example.invalid` when parser testing is needed | Do not infer DNS error as NetworkPolicy PASS |
| Storage permission | Non-root user writes RO path while tmpfs write succeeds | Distinguish DAC from read-only filesystem |
| Quota limit | Review ResourceQuota hard/usage and small fixtures | Do not create overload |
| Unavailable sensor | Declare NOT_RUN/INCONCLUSIVE and evidence gap | Do not treat missing logs as "safe" |
| Cleanup gap | Inventory leftover resources owned by the lab itself | Owner/TTL addressed |

**Never create a real privileged Pod** to "see if it gets blocked." **Never** run exploits, reverse shells, remote scanners, malware, credential stuffing, or resource-exhausting stress tests. Adversarial research requires higher-tier ranges and separate approvals.

## 39. Layered Troubleshooting, Not "Fixing" by Loosening Permissions

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Unknown Docker context | Remote daemon or profile pointing to production | Stop, verify with owner |
| Docker image pull error | Registry auth/mirror/daemon networking | Use approved registry; do not open egress indiscriminately |
| Docker container exits early | `sleep` ended, UID/tmpfs mode error | Inspect status/logs; recreate only on lab host |
| `touch /etc` fails | Read-only rootfs **or** UID DAC | Combine runtime inspect + positive tmpfs test |
| Writing `/tmp` Forbidden | Tmpfs mode, user/group, filesystem | Check `--tmpfs`; do not escalate to root |
| Namespace creation Forbidden | Missing RBAC / namespace provisioning process | Request lab namespace; do not request cluster-admin |
| Good Pod rejected by PSS | Missing fields, OS mismatch, custom webhook | Read rule/field; do not disable policy |
| Bad privileged Pod "allowed" | PSA mode not enforcing or exemption | FAIL; review namespace labels/cluster policy |
| Bad fixture RBAC Forbidden | No permission to create Pods | INCONCLUSIVE for PSA |
| Pod Pending | NodeSelector, capacity, quota, taints | Events/Node labels/quota |
| Server `httpd` not Ready | BusyBox variant lacks applet / volume permission | Pod logs, approved image |
| Allowed HTTP fails | Policy/CNI mismatch, stale server/IP | Readiness, self control, Pod IP |
| Denied HTTP fails | Policy deny **or** server/route error | Positive controls + CNI telemetry |
| Denied HTTP succeeds | Additive policy / CNI not enforcing / wrong selector | FAIL/triage |
| DNS does not resolve | Missing DNS egress / wrong resolver | Use Pod IP; do not call deny test PASS |
| ServiceAccount test "no" | Missing caller RBAC/impersonation | Separate human identity from workload SA |
| Quota not counting | ResourceQuota not applied, metrics/limit semantics | Describe quota, check requests/limits |
| Falco/EDR has no events | Missing agent on node / drops / no access | NOT_RUN/INCONCLUSIVE; do not install privileged agent |
| Synthetic contains real data | Copied from production / mixed logs | Stop; privacy/security response |
| Evidence SHA256 mismatch | File overwritten / incomplete acquisition | Create revision; do not alter original |
| Resources left after cleanup | Different PVC/LB/registry/namespace ownership | Inventory and owner-led cleanup; do not prune |

**Attribute every failure to the right layer:** preflight, schema/admission, RBAC, scheduler, runtime, CNI/dataplane, storage, evidence. Never weaken overall controls because a single test failed.

## 40. Cleaning Up Only Verified-Owned Resources

**Do not clean up before saving evidence and verifying hashes.** Check context and object ownership:

```bash
kubectl config current-context

kubectl -n sv001-lab get pods,resourcequotas,networkpolicies -o wide

kubectl get namespace sv001-lab --show-labels
```

If the namespace, labels, or object UIDs are not from your session, **stop**; do not delete someone else's resources.

### 40.1. Deleting Exact Lab Pods

```bash
# Only after confirming these Pods were created by you.
kubectl -n sv001-lab delete pod \
  sv001-data sv001-allow sv001-deny sv001-client \
  --ignore-not-found
```

Do not delete all Pods using a broad selector or `kubectl delete pods --all`. Pod deletion does not guarantee bytes on the node are immediately secure-erased.

### 40.2. Cleaning Up Lab Policy and Quota

```bash
kubectl -n sv001-lab delete networkpolicy \
  sv001-client-egress --ignore-not-found

kubectl -n sv001-lab delete resourcequota \
  sv001-budget --ignore-not-found

kubectl -n sv001-lab get pods,networkpolicies,resourcequotas
```

Do not delete admission webhooks, ClusterRoles, or system NetworkPolicies. If PVCs/Services outside this lesson's manifests exist, inventory them and seek owner review before deletion.

### 40.3. Namespace and External Resources

```bash
# Only if you created the namespace, it is empty, and contains no other resources:
# kubectl delete namespace sv001-lab
```

Also check cloud IAM, public IPs/LBs, buckets, PVC/PV reclaim, registry artifacts, CI outputs, logs/evidence, and service identities. **Do not delete forensic logs** outside retention/legal hold or run `docker system prune` on a shared host.

### 40.4. Proving Cleanup Is Complete

- Namespace/Pods/NetworkPolicy/ResourceQuota are gone per approved inventory.
- No external IAM grants, cloud resources/buckets/registry artifacts remain past TTL.
- No sensitive test data or secret copies remain.
- Evidence packages are retained per policy/permissions with hashes.
- No CI workers/jobs/infrastructure costs continue accruing.
- Owner approves closure and records it in the lab ticket.

## 41. Reusable Lab Design Template

```text
LAB_ID: sv001-isolation-validation
MODULE: DEVSECOPS_CONTAINER_SECURITY
LESSON: Designing Isolated Labs and Test Data

RISK_OWNER: <assigned_lab_owner>
APPROVER: <security_platform_approver>
PURPOSE: Validate sandbox isolation and synthetic fixtures
START_WINDOW_UTC: <approved_window>
END_AND_CLEANUP_DEADLINE: <approved_window_end>

INFRA_BOUNDARY:
  host_or_cluster: dedicated_test_only
  node_os_runtime: Linux / approved CRI
  cloud_account_project: sandbox_only
  network: no_prod_routes; no_public_ingress; restricted_egress
  storage: no_production_mounts_or_backups
  identity: least_privilege; no_prod_tokens

DATA_SPEC:
  classification: SYNTHETIC_NON_PRODUCTION
  source: GENERATED_STATIC_FIXTURES
  seed_and_schema_version: sv001-v1
  contains_customer_data: false
  contains_real_credentials: false
  retention: lab_policy

WORKLOAD:
  image_digest: <verified_digest>
  resource_budget: quota_and_container_limits
  security_context: nonroot_no_privilege_ro_rootfs_seccomp
  network_policy: client_to_allowed_only

TESTS:
  positive: valid_pod; tmpfs_write; allowed_fixture
  negative: privileged_dry_run; denied_fixture
  boundary: missing_fields_and_permissions_review
  failure: image_pull; CNI_unavailable; RBAC_denied

ORACLES_AND_EVIDENCE:
  expected_error_reason: <PSA_or_CNI_rule>
  API_objects: pod_UID_containerID_policy
  runtime: logs_process_or_CNI_flow
  result_statuses: PASS_FAIL_NOT_RUN_INCONCLUSIVE
  checksums: SHA256SUMS

CLEANUP:
  resources_owned: explicitly_enumerated
  authorized_operator: <owner>
  after_test_inventory: verified
  external_cost_and_IAM_resources: verified
  evidence_retention: approved
```

The placeholders above are unverified. **Never** record passwords, kubeconfigs, tokens, or customer data in the template.

## 42. Infrastructure Boundary Checklist Before Running

- [ ] Environment is a **dedicated** host/VM/cluster or platform-approved scope.
- [ ] Docker context and Kubernetes context verified before any create/delete command.
- [ ] Cloud account/project, VPC, DNS, and routing have **no** connectivity to production.
- [ ] No hostPath, Docker/CRI socket, hostNetwork, privileged, node-root, or cluster-admin used for this lesson.
- [ ] Node OS/kernel, kubelet/CRI/CNI versions are within the compatibility matrix.
- [ ] Firewall/egress restrictions exist at layers outside the namespace/container.
- [ ] Container images come from approved registries; digest/signature/provenance/CVEs reviewed.
- [ ] Learner/CI and Pod ServiceAccounts have no permissions outside lab scope.
- [ ] PSA Restricted, ResourceQuota, and Pod resource limits applied to the namespace.
- [ ] NetworkPolicy support verified with positive/negative dataplane tests.
- [ ] No public Ingress, LoadBalancer, NodePort, cloud metadata access, or unnecessary SSH/RDP open.
- [ ] Owner, TTL, budget/quota, incident contact, and cleanup inventory defined.

## 43. Data, Result, and Evidence Checklist

- [ ] Synthetic data generated from schema/seed, **not** cloned from production databases/logs.
- [ ] IDs, domains/IPs, and markers use clear fake conventions, not matching real customers/credentials.
- [ ] Test data covers allow/deny/boundary cases, not just positive paths.
- [ ] No real Secrets/API keys/kubeconfigs/private keys in manifests, env, image layers, or logs.
- [ ] ConfigMap/emptyDir contain only properly classified data; PVCs/buckets if needed are strictly scoped.
- [ ] Fixture version, checksum, and test oracle recorded with owner/source.
- [ ] Positive/negative tests have real results, not merely documentation descriptions.
- [ ] RBAC/PSA/CNI failures attributed to exact source; nonzero exits are not all counted as PASS.
- [ ] Pod UID/container ID/imageID and context saved for correlation.
- [ ] CI reports distinguish PASS, FAIL, NOT_RUN, INCONCLUSIVE, CONTROL_DENIED.
- [ ] Sensor/flow logs include coverage/health; dropped-event gaps documented.
- [ ] Raw evidence stored in restricted-access vault, derivatives redacted, artifacts hashed.
- [ ] Cleanup verified for Pods, policies, volumes, namespaces, and cloud/external resources.

## 44. Self-Check Questions

1. Why is a Kubernetes namespace not a complete security boundary for untrusted code?
2. How do Linux container process isolation and VM isolation differ at the kernel boundary?
3. At what layer does `docker --network none` block networking? Does it block Docker daemon image pulls?
4. Why are Docker socket privileges dangerous even when the container process runs non-root?
5. Distinguish ResourceQuota, LimitRange, `emptyDir.sizeLimit`, and cloud budget.
6. Why is `automountServiceAccountToken: false` insufficient to block a cloud IAM metadata endpoint?
7. When should you use a dedicated cluster instead of a namespace on a shared cluster?
8. How does from-scratch synthetic data differ from masking production data?
9. Why can pseudonymized data still be sensitive?
10. Should you create a "fake token" by taking a real token and changing the last character?
11. Why are a fixture's seed/schema version and hash needed?
12. What are the name `example.invalid` and IP `192.0.2.10` used for?
13. Should you send HTTP requests to a public server to test NetworkPolicy?
14. Why are two live endpoints on the same port needed when testing allow/deny?
15. Why must the blocked server be proven reachable from elsewhere?
16. Do NetworkPolicy rules follow "deny overrides allow"?
17. Can a DNS resolution failure be used as proof that an egress policy blocked traffic?
18. Does PSS Restricted automatically restrict cloud egress or verify image provenance?
19. If a privileged fixture is denied by RBAC, has PSA Restricted been proven?
20. Does a good Pod passing `--dry-run=server` prove it will run at runtime?
21. Why is a failed `touch /etc` insufficient to prove a read-only rootfs?
22. Which identity does `kubectl auth can-i get secrets` check when `--as` is omitted?
23. If the CNI does not support network policies, what status should the test record?
24. When Falco sends no alert because the sensor is not running on the node, can detection be called PASS?
25. Why does `kubectl logs` not record all network/file syscalls?
26. Should you run `docker system prune` just to clean up one lab container?
27. Does deleting a Kubernetes namespace automatically delete all cloud IAM grants or registry artifacts?
28. Can HTTP 200 be used to prove all security controls?
29. Why preserve evidence before cleanup while avoiding storing real data?
30. When a production credential appears in a lab, what is the first step?

**Answer hints:** (1) shares node/kernel/control plane; (2) VM has its own kernel/hypervisor boundary; (3) container networking, not the Docker daemon; (4) daemon control privileges can be very high on the host; (5) namespace aggregate, per-container defaults, local ephemeral volume, and off-cluster costs; (6) metadata/cloud identities are a separate layer; (7) untrusted code, host/cluster-scope experiments; (8) synthetic does not copy customer rows; (9) can still be linked/re-identified; (10) no; (11) reproducibility and integrity; (12) documentation only, not live traffic targets; (13) no; (14) separate target health from policy; (15) a dead target produces false PASS; (16) no, NetworkPolicy egress is typically additive; (17) no; (18) no; (19) no, must be denied by PSA specifically; (20) no; (21) DAC can also block it; (22) the current caller; (23) NOT_RUN/INCONCLUSIVE, or FAIL if support was promised; (24) no; (25) mainly app stdout/stderr; (26) no; (27) no; (28) no; (29) integrity and privacy; (30) halt testing, notify security owner, contain/revoke at issuer per runbook.

## 45. Official References

Cross-check against your environment's Docker, Kubernetes, CRI/CNI, and cloud versions:

- [Docker — None network driver](https://docs.docker.com/engine/network/drivers/none/) — container network isolation.
- [Docker — Docker Engine Security](https://docs.docker.com/engine/security/) — daemon privileges, isolation, and rootless considerations.
- [Docker — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/) — container CPU/memory limits.
- [Docker — Storage overview](https://docs.docker.com/engine/storage/) — writable layers, volumes, tmpfs.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted rules.
- [Kubernetes — Enforce Pod Security Standards with Namespace Labels](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/) — enforce/warn/audit and version pins.
- [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — non-root, APE, seccomp, capabilities.
- [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — namespace compute/object quotas.
- [Kubernetes — Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/) — min/max/default resources.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — CNI-dependent ingress/egress semantics.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Role/RoleBinding and scope.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — workload identity and mounted tokens.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — audit policy/backend/retention.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — `emptyDir`, projected volumes, and lifecycle.
- [Kubernetes — Good Practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) — RBAC, encryption, and leakage controls.
- [NIST SP 800-115](https://csrc.nist.gov/pubs/sp/800/115/final) — information security testing methodology.
- [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — security/privacy controls, least privilege, and audit.
- [RFC 2606](https://www.rfc-editor.org/rfc/rfc2606) — reserved DNS names such as `.test`/`.invalid`.
- [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737) — IPv4 TEST-NET documentation ranges.

Examples use image tags, namespaces, Pod names, and data **solely for lab purposes**; they do not imply an operating cluster/service. Commands **were not executed on a live host/cluster** while authoring this lesson. Runtime tests, CNI telemetry, and STEP 6 academic QA must follow separate procedures.

## 46. Key Takeaway

**A sound security validation lab isolates blast radius, uses safe test data, and produces falsifiable outcomes.** Docker non-root/`--network none` or PSS Restricted are useful but do not replace VM/dedicated-cluster boundaries, IAM isolation, host firewalls, and data governance. Use only synthetic fixtures with clear schemas/seeds/checksums, test positive/negative/boundary cases, and **identify the exact reason** for allow/deny—especially with NetworkPolicy, RBAC, PSA, and filesystems. Collect evidence by Pod UID/container ID/image digest, protect logs/Secrets, enforce quotas/cost caps, and clean up per owner/TTL. When lacking permissions, CNI support, or sensor evidence, report NOT_RUN/INCONCLUSIVE instead of escalating privileges or reporting a false PASS.
