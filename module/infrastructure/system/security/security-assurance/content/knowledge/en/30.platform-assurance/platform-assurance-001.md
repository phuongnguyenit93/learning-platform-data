# Platform Security: A Secure Foundation and How to Prove It with Evidence

## 1. What is Platform Security?

**Platform security** is the set of protective measures applied to the foundation layer used to build, deploy, and operate applications. Depending on the architecture, this layer may include hardware, firmware, hypervisors, operating systems, container runtimes, Kubernetes, cloud services, networking, storage, identity systems, deployment tooling, secrets management, and observability systems.

An application with sound source code can still be compromised if the host runs with weak configuration, the cluster allows privileged containers, the secrets management service grants overly broad permissions, or the pipeline can modify production without approval. Therefore, platform security is an essential prerequisite for application-layer security controls to operate as expected.

In the **SECURITY_SECURITY_ASSURANCE** module, the goal goes beyond selecting security features for the platform. Learners need to know how to **build an evidence-based assessment foundation** proving that the system meets its security objectives: starting from risks and requirements, translating them into testable controls, collecting actual state, recording findings, and verifying remediation continuously across development and operations.

A statement such as “the cluster has been hardened” is trustworthy only when it can answer:

1. Which cluster and components fall within the scope of the claim?
2. Which security baseline is approved, and for which version and environment?
3. Which controls are effective at the time of inspection, and what is the evidence source?
4. Are there unassessed assets, failed controls, or active exceptions?
5. If configurations change or vulnerabilities are discovered, who is accountable for remediation and what evidence confirms the fix?

### Platform Security, Platform Assurance, and Application Security

| Concept | Focus | Typical Questions |
| --- | --- | --- |
| **Platform security** | Designing and operating a secure platform | How do we restrict privileges, isolate workloads, and protect the control plane? |
| **Platform assurance** | Verifying platform security requirements with evidence | Which controls can we prove are operating, and across what scope? |
| **Application security** | Protecting application logic, source code, data, and interfaces | Does the application have injection flaws, business-logic authorization bugs, or input-handling issues? |
| **Configuration management** | Managing versions, changes, and configuration state | Does the actual configuration match the approved baseline? |

These domains are closely related but do not replace one another. A platform with network isolation does not prove that the application has no authorization flaws; conversely, an application passing source-code testing does not prove that the deployment infrastructure is secure.

## 2. Defining Boundaries and the Responsibility Model

There is no single component list that fits every platform. Even for the same web service, three deployment models have different boundaries:

| Model | Components the Organization Typically Manages Directly | Components Potentially Managed by the Provider |
| --- | --- | --- |
| Bare metal / on-premises | Firmware, OS, network, storage, runtime, orchestration, identity, and backup | Contracted support scope, if any |
| IaaS + self-managed Kubernetes | VM OS, container runtime, Kubernetes control plane and workers, networking, integrated IAM | Hardware, physical infrastructure, underlying IaaS services |
| Managed Kubernetes / PaaS | Workloads, RBAC, admission/policy, workload identity, network/data settings, and customer-exposed configuration | Portions of the control plane, host management, or runtime depending on the service |

**Shared responsibility** must be defined for each specific service. “Managed” does not mean every control is automatically satisfied. For example, a provider may patch the control plane of managed Kubernetes while the customer remains responsible for configuring workload permissions, network policies, namespaces, and deployed images. Conversely, a customer should not claim to have verified an internal component for which the provider does not expose data; appropriate assurance evidence from the provider must be used, with limitations clearly stated.

### Map of Trust Domains

```mermaid
flowchart TD
    A["Developer / CI-CD / Operations"] --> B["Identity, secrets, and policy"]
    B --> C["Control plane: API, orchestration, management"]
    C --> D["Compute: host OS, runtime, worker nodes"]
    D --> E["Applications and workloads"]
    E --> F["Data, network, and dependent services"]
    C --> G["Audit and monitoring"]
    D --> G
    E --> G
    G --> H["Assurance: baseline comparison, findings, and remediation"]
```

The diagram illustrates governance and verification flows at a conceptual level. In practice, the **control plane** orchestrates infrastructure and grants permissions, while the **data plane** is where applications process traffic and data. Control-plane administrative privileges can simultaneously affect many workloads; therefore, access paths, authentication, policy modification capabilities, updates, and logging for this layer must be evaluated separately.

### Boundary-Scoping Questions

- Who can create, modify, or delete virtual machines, nodes, clusters, policies, storage volumes, and secrets?
- Which component verifies signatures, provenance, and trust levels of artifacts before deployment?
- What mechanisms prevent a workload from taking over a node, accessing another workload, or calling administrative APIs?
- Which systems control data, keys, logs, and backups?
- If the IdP, control plane, network, or cloud provider experiences an outage, how does the system continue operating and recover?

These questions help identify both **attack paths**, **concentrated risk**, and where evidence must be collected.

## 3. Security Objectives and Threat Model for the Platform

From a security assurance perspective, common objectives include:

| Objective | Threat Scenario | Controls to Examine |
| --- | --- | --- |
| **Confidentiality** | A Pod reads another application's secret or volume | Isolation, service accounts and RBAC, secret access, network segmentation |
| **Integrity** | An attacker modifies an image/tag, manifest, or admission policy to run unauthorized code | Artifact integrity, signing/provenance, change control, admission guardrails |
| **Availability** | A malicious workload exhausts node resources or disrupts the control plane | Quotas, resource limits, HA, rate limiting, backup and recovery |
| **Identity assurance** | A CI runner impersonates an approved pipeline to obtain deploy permissions | Federation conditions, workload identity, least privilege, and audit |
| **Auditability** | A highly privileged actor disables logging or tampers with evidence | Independent log forwarding, log protection, policy-change monitoring |
| **Isolation** | A container uses hostPath, hostNetwork, or privileged mode unnecessarily | Admission policy, runtime hardening, workload sandboxing |

One approach to threat modeling:

1. **Identify assets to protect:** image registries, secrets, control plane, compute nodes, API endpoints, storage, logs, and backups.
2. **Identify actors:** operators, pipelines, workloads, providers, and external entities.
3. **Draw trust boundaries:** from Git to CI, from CI to cluster, from workload to cloud IAM, between namespaces, and from node to control plane.
4. **Specify concrete attack paths:** credential exposure, policy modification, spoofed images, runtime escape, lateral movement, and trace deletion.
5. **Attach controls and evidence:** who owns them, what checks them, when checks run, and PASS/FAIL criteria.
6. **Record residual risk:** accepted risks, compensating controls, exception expiration, and approver.

For example, the requirement “a workload cannot read the Kubernetes API unless needed” must be translated into checks for service account token mounting, role bindings, effective permissions, network paths to the API, and observed evidence on actual Pods; a desired manifest alone is not enough.

## 4. Inventorying Platform Assets and Coverage

An assurance program cannot conclude “the entire platform is compliant” without defining **what the entire platform consists of**. The inventory should include:

- **Systems:** organization/account/project, datacenter/region, environment, cluster, host, node pool, namespace, image registry, storage, network, and pipelines.
- **Technologies and versions:** OS/kernel, hypervisor, Kubernetes/API version, runtime, CNI/CSI, ingress/controllers, agents, and management software.
- **Owners:** platform owner, application owner, security control owner, on-call team, and approvers.
- **Criticality:** data processed, production environment status, disruption risk, special access privileges.
- **Sources of state:** IaC repositories, CMDB/service catalog, cloud APIs, orchestration APIs, host agents, runtime telemetry, and audit trails.
- **Policy versions:** which baseline applies to each asset type, effective dates, and exception schedules.

**The inventory must reconcile multiple sources:** assets present in cloud APIs but missing from the CMDB, manually created nodes, new unlabeled namespaces, or workloads outside GitOps can all be missed if only a single source is read.

Objects should be classified as `IN_SCOPE`, `OUT_OF_SCOPE` with justification, and `UNKNOWN_SCOPE` requiring review. Inability to observe an in-scope asset is a coverage issue, not evidence of compliance.

## 5. Hardening the Host, Kernel, and Runtime Layers

**Host hardening** reduces the likelihood that an application vulnerability leads to host compromise, lateral spread over the network, or loss of observability.

### 5.1. Operating System and Firmware Configuration

Control groups commonly examined:

- **Boot and firmware trust:** Secure Boot / measured boot status where supported by the platform, firmware changes, and out-of-band administrative access.
- **Patch management:** OS/kernel versions, applicable vulnerability lists, remediation deadlines, and risk-based update plans.
- **Attack surface:** unused services and ports, SSH/remote administration, local accounts, privileged groups, and file permissions.
- **Security mechanisms:** mandatory access control policies (SELinux/AppArmor where appropriate), audit system, firewall, and host agent protection.
- **Resource/availability:** time synchronization, disk capacity, inode exhaustion, logging configuration, backup protection, and recovery mechanisms.

There is no single universal hardening baseline across all kernels, OSes, and applications. For instance, disabling a kernel module can reduce attack surface while also breaking a required storage/network driver; compatibility testing and rollback plans are required before enforcing in production.

### 5.2. Container Runtime and Host Privileges

Containers share the kernel with the host (in the common Linux container model). Certain configurations increase risk by allowing a workload to bypass isolation boundaries:

- Running privileged or holding broad host-administration permissions.
- Mounting the container runtime management socket into a workload.
- Using arbitrary hostPath mounts, especially paths containing node credentials.
- Running as root unnecessarily, allowing privilege escalation, or retaining excessive Linux capabilities.
- Using `hostNetwork`, `hostPID`, or `hostIPC` without justification.
- Lacking appropriate seccomp/AppArmor/SELinux policies.

**Do not inspect only the container image.** The actual PodSpec and runtime configuration must be observed; a non-privileged image can still be run with an overly broad security context. Init containers, ephemeral containers, and system management components within policy scope must also be evaluated.

### 5.3. Stronger Isolation When Needed

Multi-tenant workloads or workloads processing untrusted code may require additional isolation: dedicated VMs, sandboxed runtimes, gVisor/Kata Containers, or equivalent technologies depending on requirements and platform support. One should not assume by default that a namespace, container, or standalone NetworkPolicy provides VM-equivalent isolation; the threat model and empirical evidence for the chosen architecture must be established.

## 6. Protecting the Control Plane and Administrative Paths

The control plane is where resources are created/modified and configurations are distributed. If an attacker gains permission to modify admission policies, RBAC, or secrets, other controls can be bypassed.

### Essential Requirements

| Group | Verification Question | Appropriate Evidence |
| --- | --- | --- |
| Management API exposure | Is the management API exposed to untrusted sources? | Endpoint, firewall, private access, reachability test |
| Human admin access | Who has admin rights, and how are MFA/SSO/just-in-time access enforced? | IAM, groups, RBAC, session and approval logs |
| Workload identity | Do nodes, pods, and automation have the right roles and scopes? | ServiceAccounts, cloud role bindings, tokens/audiences, grants |
| RBAC/authorization | Are there overly broad roles or privilege-escalation permissions? | RoleBindings/ClusterRoleBindings, policy analysis, negative tests |
| Admission/guardrails | Are policies blocking dangerous configurations actually enforced? | Policy objects, admission results, controlled denial test |
| Secrets and keys | Who can read, modify, create, or rotate secrets/keys? | KMS/secret policies, audit logs, rotation/recovery records |
| Change and audit | Do control-plane changes have approvals and independent logging? | Git/CI records, API audit, alerts, and immutable/controlled log retention |

**Effective RBAC** matters more than role names. An account not directly assigned to `cluster-admin` can still escalate privileges if it can modify ClusterRoleBindings, create workloads with a stronger service account, alter admission policies, or access node authentication credentials.

On a managed platform, not all control-plane components are directly accessible. Controls under provider responsibility should be clearly noted, customer-controllable configuration evidence collected, and provider assurance documentation referenced where necessary. Never mark a control PASS without appropriate evidence.

## 7. Workload Isolation, Networking, and Data Protection

### 7.1. Admission Security and Workload Policy

In Kubernetes, **Pod Security Standards (PSS)** define the `Privileged`, `Baseline`, and `Restricted` levels. **Pod Security Admission (PSA)** can be applied per namespace in `enforce`, `warn`, and `audit` modes. These are important mechanisms but do not cover every risk category: network policies, IAM, image provenance, vulnerabilities, and cloud resources must be checked separately.

Example of a namespace labeled to require the Restricted level (illustrative only; workload compatibility must be verified before applying):

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: payments
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

The labels above state only the **intended policy for admission**. An assurance conclusion also requires confirming that Pod Security Admission is active on the cluster, which policy version is used, the scope of exemptions, results from attempting to create a violating Pod, and the state of pre-existing Pods. Admission mechanisms do not automatically alter Pods that were already running before the policy was enabled.

An example container security context for a typical workload (must be tailored to the actual image and functionality):

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: payments-example
  namespace: payments
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.test/payments@sha256:<APPROVED_IMAGE_DIGEST>
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

This is an **illustrative manifest**, containing a placeholder image digest and omitting application parameters needed to run successfully. A read-only root filesystem may require mounting a separate volume for temporary directories; `runAsNonRoot` must be compatible with the user configured in the image; a workload that needs to call the API must use an appropriately scoped identity mechanism. Automated policy checks must account for `securityContext` inheritance/overrides and all applicable container types.

### 7.2. Network Segmentation and Egress Control

Restrict traffic flows to actual operational need: ingress from approved gateways/APIs, east-west traffic between required services, and egress to external APIs and cloud metadata endpoints only where permitted. In Kubernetes, **NetworkPolicy** takes effect only if the network plugin actually supports enforcement. The existence of a policy in the API does not by itself prove packets are blocked.

A network baseline should specify:

- Workload selectors/namespace selectors and ingress/egress traffic directions.
- Required DNS, health checks, monitoring, service mesh, and administrative flows.
- Default rules for out-of-scope connections.
- How allowed and denied connections are tested from representative sources.
- Permissions to modify policies and change evidence.

A segmented network still requires identity and authorization protections. Being on an internal subnet does not automatically authorize a service to access every secret or database.

### 7.3. Secrets, Storage, and Data

Identify where secrets are created, stored, distributed, and consumed; limit read permissions and lifetimes; and verify rotation/revocation mechanisms. A Kubernetes Secret should not be assumed “securely encrypted” merely because it uses the `Secret` resource type: encryption at rest under platform configuration, API read permissions, etcd/storage access, backups, and how secrets are injected into workloads must all be verified.

For stored data, verify volume access permissions, disk/snapshot/backup encryption, key management, retention policies, and recoverability. Data protection must span the platform, workload, and external dependency layers.

## 8. Software Supply Chain: From Source Code to Running Artifact

A typical delivery chain comprises `source → build → artifact registry → promotion → deploy → runtime`. Attackers may target repositories, CI tokens, dependencies, build runners, image registries, or deployment orchestration policies.

| Stage | Risk | Control | Evidence |
| --- | --- | --- | --- |
| Source | Unreviewed code or build-script changes | Branch protection, review, signed/verified commits where appropriate | PR, approver, revision |
| Build | Runner leaks secrets, dependencies substituted | Least privilege, build isolation, dependency pinning, secret hygiene | Build provenance, runner config, logs |
| Artifact | Image altered or tag repointed to new digest | Artifact digest, registry permissions, signing/provenance verification | Digest, signature/attestation, registry event |
| Deployment | Manifest bypasses guardrails or skips workflow | Policy-as-code, admission, GitOps/release approvals | Pipeline result, admission decision, deployment revision |
| Runtime | Old/vulnerable image keeps running after repo fix | Inventory of actual image digests and vulnerability correlation | Pod/image digest, referenced SBOM, remediation status |

**SBOMs** support component identification and vulnerability correlation; **provenance/attestation** supports tracing how an artifact was built; **signature verification** supports integrity and trust-source checks. Each concept plays a distinct role. An image being “signed” does not by itself prove it is free of vulnerabilities or that the signer is authorized to release to production.

Policies for image digests, signers, provenance, and artifact blocking must be tied to specific environments. For vulnerabilities, evaluate real-world exploitability, exposure, sensitivity, and mitigations rather than relying solely on a generic score.

## 9. Logging, Runtime Detection, and Response

Assurance requires **observability and verifiability**, not just a compliant configuration at deployment time.

### Typically Required Log/Telemetry Sources

- **Cloud/control-plane audit:** who created/modified/deleted resources, changed IAM, admission policies, firewalls, or logging.
- **Kubernetes audit:** key requests to the API server, actor, resource, action, and outcome; detail level depends on the audit policy and service.
- **Host/runtime signals:** process changes, filesystem modifications, containers running unexpected images, anomalous runtime behavior.
- **Network flows:** unexpected inter-workload connections, anomalous egress, metadata/API access.
- **Identity and secret access:** token issuance, role assumption, secret reads, or key operations.
- **Build/deploy telemetry:** who approved and deployed which version, rollout timing, rollbacks, and out-of-band changes.

Note that log data may contain personal data, internal paths, command lines, or secrets. Therefore, classify, filter/redact, restrict read permissions, protect integrity, set retention, and test retrievability. Enabling every log type at maximum verbosity can create security risks, costs, and operational disruption.

### A Concrete Assurance Question

If the requirement is “all ClusterRoleBinding changes in production are audited,” sufficient evidence must include:

1. The effective audit policy and log sink on the production cluster.
2. A controlled test change (or verifiable legitimate event) generating a record at the collection endpoint.
3. The record containing the acting identity, resource, verb, timestamp, and appropriate outcome.
4. Verification of queryability under retention, log access controls, and tamper-protection mechanisms.
5. Monitoring for pipeline/log sink disconnection so disconnected states are never reported as PASS.

Seeing logging configuration only in Git without verifying that logs actually arrive at the centralized system should result in **insufficient evidence**.

## 10. Availability, Resilience, and a Recoverable Platform

Platform security also protects availability against operational errors, denial-of-service attacks, and infrastructure zone outages. Controls may include:

- Fault isolation, multi-zone/HA configurations, and overload controls.
- Appropriate resource requests/limits, quotas, workload priorities, rate limiting, and autoscaling.
- Backups of stateful components, orchestration configuration, secrets/key recovery, and recovery runbooks.
- Approved **RTO/RPO** targets, tested recovery procedures, and accountable owners.
- Monitoring, alerting, on-call rotation, and incident response runbooks.

**Having backups does not guarantee recoverability.** Good evidence includes verifying snapshot scope, appropriate retrieval and decryption permissions, restore reports, actual recovery time, and data loss observed during test drills. On managed platforms, the provider's recovery scope and what the customer must recover independently must be distinguished.

Hardening changes must be tested alongside operational requirements: overly broad egress blocking can break health checks; a read-only filesystem can prevent an application from writing logs or temporary files. Assurance must manage both security risk and the risk of poorly implemented security changes.

## 11. Designing a Platform Security Baseline

A **platform security baseline** is a defined, owned, approved, and versioned set of security conditions applied to a group of assets.

At minimum, a good baseline must include:

- **ID, version, effective date, state:** prevents evaluating a cluster against a superseded or unapproved baseline.
- **Scope and applicability:** deployment model, cluster/node/workload class, environment, version, and exceptions.
- **Rule ID, security rationale, and severity:** why the requirement exists and what risk it addresses.
- **Expected state and observation source:** the configuration field or behavior to verify, plus PASS/FAIL/UNKNOWN logic.
- **Control owner and approver:** implementer, change verifier, and risk acceptor.
- **Evidence, cadence, remediation:** source evidence, check frequency, remediation path, and SLA.

The following YAML profile is an **illustrative baseline model for an assurance tool**, not a Kubernetes resource that can be applied with `kubectl apply`:

```yaml
baseline:
  id: PLATFORM-K8S-PROD
  version: "1.0.0"
  state: approved
  scope:
    environment: production
    platform: kubernetes
    workloadTier: critical
  owner: Platform Security
  approvedBy: Security and Operations
  sourceRevision: "<approved-git-revision>"

checks:
  - id: PLAT-01
    requirement: "Administrative control-plane access is restricted"
    severity: critical
    evidence:
      - api-exposure
      - effective-rbac
      - access-denial-test
  - id: PLAT-02
    requirement: "Restricted workload admission policy is enforced"
    severity: high
    evidence:
      - namespace-policy
      - admission-configuration
      - negative-deployment-test
  - id: PLAT-03
    requirement: "Workloads cannot use unapproved privileged settings"
    severity: high
    evidence:
      - runtime-pod-spec
      - policy-evaluation
  - id: PLAT-04
    requirement: "Production artifacts match approved release digests"
    severity: high
    evidence:
      - release-record
      - runtime-image-digests
      - provenance-policy-result
  - id: PLAT-05
    requirement: "Critical control-plane changes are audited"
    severity: high
    evidence:
      - audit-policy
      - protected-log-event
      - log-pipeline-health
```

Strings such as `api-exposure`, `negative-deployment-test`, or `runtime-pod-spec` are **organization-defined evidence source labels**. An actual evaluator is needed to query the appropriate APIs, account for policy exemptions, and compare states accurately; defining YAML alone does not create enforcement capability.

### Traceability from Risk to Evidence

| Risk / Objective | Rule ID | Configuration Evidence | Operational Evidence |
| --- | --- | --- | --- |
| Prevent out-of-scope accounts from administering the cluster | PLAT-01 | RBAC, IAM, API exposure, trust policy | Access-denial test, audit events |
| Prevent deploying workloads with unapproved privileged settings | PLAT-02/03 | PSA/admission policy, PodSpecs | Attempt to create violating workload, running Pod state |
| Run only approved artifacts | PLAT-04 | CI policy, registry/image digest, admission policy | Digests observed on running workloads |
| Trace control-plane changes | PLAT-05 | Audit/logging policy, sink permissions | Test event generation, verification of event at destination |

A single rule may require **multiple independent evidence sources** to achieve the desired confidence. Situations with restricted permissions or missing data must be reported as such, never inferred as PASS.

## 12. Example of Read-Only Kubernetes State Inspection

Suppose an organization uses Kubernetes to run a `payments` service in the `payments` namespace. The objective is to confirm PSA labels, identity, permissions, network controls, and running Pod configurations.

The following commands **only read data** via `kubectl`; execute them using an authorized read-only account. Do not run them against unfamiliar clusters or extract secrets as evidence:

```bash
# Identify the cluster context before inspecting.
kubectl config current-context

# Inspect the Pod Security policy labels attached to the namespace.
kubectl get namespace payments --show-labels

# Inspect the configuration of running Pods in the namespace.
kubectl get pods -n payments -o yaml

# Inspect role bindings in the namespace (effective permissions also depend on other layers).
kubectl get rolebindings -n payments -o yaml

# Inspect network policies, if present.
kubectl get networkpolicies -n payments -o yaml
```

**Important conclusion limits:**

1. **Seeing a PSA label does not prove enforcement:** admission configuration/exemptions and appropriate denial tests must be verified.
2. **PodSpec does not prove full isolation:** some mechanisms live in the runtime, host, CNI, and cloud IAM. Init/ephemeral containers must also be checked where applicable.
3. **Namespace RoleBindings do not show all permissions:** ClusterRoleBindings, other cloud/IAM policies, and indirect escalation paths exist.
4. **An existing NetworkPolicy does not prove traffic is blocked:** CNI enforcement support must be confirmed and traffic tested from representative sources/destinations.
5. **Results reflect a point in time:** they do not prove continuous security without monitoring/auditing and change detection.
6. **Read permissions may be incomplete:** if the inspection account cannot see all resources, record a coverage limitation rather than treating unseen items as non-existent.

For managed Kubernetes, provider APIs or documentation may be needed to substantiate control-plane controls inaccessible via `kubectl`. For VM or PaaS platforms, substitute platform-specific observation sources.

## 13. Collecting, Evaluating, and Storing Evidence

### 13.1. Continuous Assessment Flow

```mermaid
flowchart LR
    A["Inventory and risks"] --> B["Approved baseline"]
    B --> C["Pre-deploy checks"]
    C --> D["Deployment"]
    D --> E["Runtime & control-plane evidence"]
    E --> F{"Evaluate conditions"}
    F -->|PASS| G["Store evidence, monitor"]
    F -->|FAIL| H["Finding, remediation, and retest"]
    F -->|UNKNOWN| I["Add data / permissions / scope"]
    H --> E
    I --> E
    G --> A
```

Pre-deployment checks reduce dangerous configurations entering the runtime environment. Post-deployment and runtime checks detect overridden configurations, direct out-of-band modifications, or enforcement mechanisms failing to operate as intended. Both stages serve distinct purposes and should be linked via release ID, asset ID, and baseline version.

### 13.2. Assessment Statuses

| Result | Condition | Reporting Approach |
| --- | --- | --- |
| **PASS** | Rule applies and inspection data sufficiently proves the requirement is met | Record timestamp, scope, and raw evidence |
| **FAIL** | Violating configuration or behavior observed | Create finding with severity, owner, and deadline |
| **UNKNOWN** | Insufficient permissions, collection error, unknown scope, or evaluator lacks data | Report separately; remediate coverage/checks |
| **EXCEPTION** | Approved deviation with specific scope and expiration | Record risk owner, compensating controls, and expiry; do not count as PASS |
| **NOT_APPLICABLE** | Rule does not apply under defined baseline conditions | Record condition and exclusion rationale |

For example, a cluster without audit logging enabled cannot receive a PASS for “RBAC changes are traceable” simply because no suspicious events were found. Audit policy, sink, and working test-event results must be demonstrated.

### 13.3. Sample Evidence Record

```json
{
  "assetId": "production/k8s-cluster-a/namespace/payments",
  "assetType": "kubernetes-namespace",
  "baselineId": "PLATFORM-K8S-PROD",
  "baselineVersion": "1.0.0",
  "ruleId": "PLAT-02",
  "observedAt": "2026-11-28T05:00:00Z",
  "result": "FAIL",
  "expected": "Restricted admission enforced for in-scope workloads",
  "observed": "Restricted label absent in namespace",
  "source": "kubernetes-api-and-admission-policy-review",
  "findingId": "PLAT-FIND-014",
  "evidenceRef": "evidence://platform/PLAT-FIND-014"
}
```

*This is synthetic data illustrating structure, not an inspection result from a real cluster.* When a missing label is observed, other enforcement mechanisms must still be verified before concluding whether the overall policy is disabled. The finding here reflects **the condition of the example baseline** and does not automatically prove a dangerous workload was deployed.

An actual record should also contain or link to: evaluator tool and version, data source/query ID, collection permissions, checksum of raw evidence, timestamp and timezone, retention policy, assessor, approver, release version, and retest results. Sensitive data, tokens, and private keys must be stripped from public records.

## 14. Configuration Drift, Vulnerabilities, and Change Management

**Configuration drift** is the divergence between actual state and the applicable baseline/desired state. On a platform, drift can appear when:

- Staff modify a RoleBinding or network rule directly via console/API.
- A new namespace is created without expected labels/policies.
- A new node pool uses a different OS image, runtime, or hardening configuration.
- An admission policy change exempts certain workloads.
- Configuration management pushes an update that fails on a subset of assets.
- Plugins, dependencies, or runtimes are upgraded and change default behaviors.

**Vulnerability** differs from **drift**: a node can comply with an older baseline version while running software affected by a newly disclosed vulnerability. Assurance must link inventory and versions to vulnerability feeds, exploitability, and remediation plans; when risk changes, the baseline itself may also need an approved update.

### Handling Findings

1. **Confirm:** which rule applies to which asset, under which baseline version, and whether the result could be a collection error.
2. **Assess:** risk to privileges, data, lateral movement potential, and availability; scale of affected workloads/nodes.
3. **Prioritize:** determine whether to block deployments, roll back, apply an emergency fix, or schedule per SLA.
4. **Remediate:** update policy, IaC, image, or configuration through an approved process; test compatibility and prepare rollback.
5. **Retest:** re-verify actual state and enforcement behavior, not merely that a PR was merged.
6. **Record trail:** finding, change request, before/after configuration, owner, timestamps, and outcomes.
7. **Prevent recurrence:** update gates, drift detection, administrative permissions, or resource provisioning workflows.

Do not alter the baseline simply to legitimize an existing deviation. When a business exception is needed, record the rule ID, asset scope, residual risk assessment, approver, compensating controls, expiration date, and exit plan.

## 15. Real-World Scenario: A Privileged Workload Enters Production

A production Kubernetes platform serving payments uses GitOps. Baseline `PLATFORM-K8S-PROD@1.0.0` requires admission controls to block standard privileged workloads. During an incident response, an engineer creates a new namespace `payment-jobs` directly via command line without adding policy configuration. A workload with privileged settings is created in that namespace.

### Assessment Progression

| Phase | Required Action | Evidence |
| --- | --- | --- |
| Detection | Inventory discovers the new namespace without expected rules applied | Namespace ID, labels, creation timestamp |
| Verification | Check admission config/exemptions, PodSpec/runtime, and workload creation permissions | Policy readback, API audit, existing Pods |
| Impact assessment | Determine what host privileges, nodes, data, and secrets the workload can access | Effective RBAC, Pod security context, host exposure |
| Remediation | Block further deployments, handle existing workloads, apply appropriate policy, and fix IaC templates | Ticket, patch/release, deployment record |
| Retest | Attempt to create a non-compliant workload in the namespace and confirm denial; check remaining workloads | Negative test, runtime inventory |
| Prevention | Add namespace/policy checks to resource creation workflows and monitor drift | Gate rule, owner, alert test |

Key point: **adding an admission label afterward does not necessarily fix or remove an already-running privileged Pod**. Runtime state must be inspected, a plan made to replace/remediate the workload, and the exposure window measured.

Because there is no evidence that privileges were abused, the report must clearly distinguish **exploitability/exposure** from **proven malicious activity**. If logs are missing, document the investigation limitation rather than concluding with certainty that no unauthorized access occurred.

## 16. Integrating Assurance into the Development and Operations Lifecycle

| Stage | Platform Assurance Activity | Verifiable Output |
| --- | --- | --- |
| Design | Threat modeling, shared responsibility definition, baseline, and resilience requirements | Control mapping, architecture decision, owner |
| Pull request | Review IaC, policy-as-code, manifests, trust settings, and pipeline configuration | Policy test, review approval, commit/diff |
| Build and release | Verify artifact provenance, vulnerabilities, and image digests | Attestation/signature result, release record |
| Admission/deploy | Block rule-violating configurations, control exceptions | Admission decision, deploy event |
| Post-deploy | Read back actual state, test critical controls | Runtime evidence, baseline comparison |
| Continuous operations | Monitor drift, vulnerabilities, audit, anomalies, and platform availability | Findings, alerts, remediation tickets |
| Periodic | Review access, exceptions, backup/restore, baseline versions | Access review, restore report, baseline approval |
| Post-incident | Investigate evidence, remediate, strengthen controls, and retest | Timeline, root cause, verified fix |

### Measuring Assurance Capability

| Metric | Definition and Limitations |
| --- | --- |
| **Asset coverage** | Percentage of in-scope assets with valid assessment data; unobservable assets remain in the denominator |
| **Control coverage** | Percentage of applicable asset–rule pairs tested; report tooling/permission gaps separately |
| **Compliance rate** | Count of PASS pairs over valid evaluated scope per published formula; report FAIL/UNKNOWN/EXCEPTION separately |
| **Drift detection latency** | Time from when drift occurs to detection, when reliable timestamps exist |
| **Time to verified remediation** | Time from finding to retest confirming the control passes |
| **Critical vulnerability exposure** | Count and age of high-risk vulnerabilities on critical assets |
| **Exception aging** | Age and count of expired or unreviewed exceptions |
| **Recovery test success** | Percentage of recovery drills succeeding, along with observed RTO/RPO |

Dashboards must show **evidence freshness**. A PASS result from two months ago does not represent today's state if platform versions or policies have changed.

## 17. Common Pitfalls in Assessing Platform Security

1. **Checking only IaC or manifests:** misses direct manual changes and runtime configurations differing from desired state.
2. **Treating “managed” status as evidence:** fails to identify customer responsibilities and required customer-configured controls.
3. **Equating PSA labels with full enforcement:** overlooks audit/warn modes, exemptions, and pre-existing workloads.
4. **Checking only roles named “admin”:** misses escalation paths via tokens, impersonation, role bindings, or policy-edit permissions.
5. **Assuming namespaces create network isolation automatically:** lacks enforced policies or CNI support.
6. **Assuming a signed image equals a secure image:** ignores provenance, signer authorization, vulnerabilities, and actual digest.
7. **Assuming enabling logging is enough:** events never reach the sink, are dropped, or cannot be queried.
8. **Treating failed collection as PASS:** distorts coverage and hides unassessed assets.
9. **Having backups without testing restores:** fails to verify recoverability.
10. **Closing findings on PR merge:** does not prove the change was deployed and the control passes in runtime.
11. **Applying hardening mechanically:** causes application failures, log loss, network outages, or broken backups by skipping compatibility tests.
12. **Permanent exceptions:** risk persists indefinitely without review or remediation.

## 18. Exercises and Self-Check Questions

1. A cluster has `pod-security.kubernetes.io/enforce=restricted` labels on production namespaces. Why can we not yet conclude that all running workloads comply? List additional evidence sources.
2. A deployment team claims an image signature is sufficient to block malicious code. Distinguish integrity, provenance, vulnerability scanning, signer authorization, and runtime verification.
3. An account can create ClusterRoleBindings without holding the `cluster-admin` name. Why is there still a privilege escalation risk, and how should it be tested and evidenced?
4. A NetworkPolicy exists, yet a workload can still call an out-of-scope service. List hypotheses to check before concluding the policy is ineffective.
5. A security dashboard reports 98% PASS, while 20% of nodes lack agents and several clusters cannot query the API. Is this rate representative of the whole platform? Redesign the coverage and UNKNOWN reporting.
6. A privileged workload was already running before the team enabled admission policies. What process brings the system back to baseline without breaking the service?
7. A provider manages the control plane and exposes no host-level data. How should the organization define boundaries, provider evidence types, and conclusion limits?

**Self-assessment criteria:** each answer should follow the chain **risk → security objective → asset and trust boundary → control/baseline → observed state → evidence → treatment/retest decision**. If an important link is missing, state the limits of the conclusion.

## 19. References

- **NIST SP 800-53** – control families AC (Access Control), CM (Configuration Management), AU (Audit and Accountability), SI (System and Information Integrity), SC (System and Communications Protection), CP (Contingency Planning).
- **NIST SP 800-128** – *Guide for Security-Focused Configuration Management of Information Systems*: baselines, changes, and risk-based configuration comparison.
- **NIST SP 800-190** – *Application Container Security Guide*: risks and controls across images, registries, orchestrators, containers, and hosts.
- **NIST SP 800-207** – *Zero Trust Architecture*: reasoning about identity, trust boundaries, and context-based access decisions.
- **CIS Benchmarks** matching the exact OS, Kubernetes, runtime, cloud service, and version: hardening reference requiring applicability assessment.
- **Kubernetes Documentation** – *Pod Security Standards*, *Pod Security Admission*, *RBAC*, *Network Policies*, *Secrets*, and *Auditing*: verifying semantics and technical limits.
- **SLSA framework** and software supply-chain security documentation: defining provenance controls, build integrity, and artifact trust levels.
- **Cloud/platform provider security documentation**: confirming responsibilities, configuration capabilities, telemetry, update schedules, and recovery mechanisms for the specific service in use.

Platform security delivers lasting value when every critical control is translated into **concrete requirements, versioned baselines, observable actual states, provenance-backed evidence, and verified remediation actions**. This approach enables continuous security assurance rather than relying solely on a one-time deployment configuration check.
