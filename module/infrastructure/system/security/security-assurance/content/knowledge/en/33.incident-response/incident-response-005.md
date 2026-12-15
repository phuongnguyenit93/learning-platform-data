# Eradication: Eliminating Intrusion Causes and Verifying the System Is Clean

## 1. Learning Objectives

After this lesson, learners can:

- Explain **eradication** within incident response, distinguishing it from **containment**, **recovery**, and **post-incident improvement**.
- Determine intrusion scope, root cause, persistence mechanisms, and potentially affected assets before deciding how to eradicate.
- Choose appropriately among **controlled cleanup**, **rebuilding from trusted sources**, **patching**, **privilege revocation**, and **credential rotation** based on asset trustworthiness.
- Coordinate removing adversary footholds across hosts, identities, cloud infrastructure, Kubernetes, CI/CD pipelines, and data systems.
- Preserve evidence, record decisions, and verify eradication outcomes before restoring services.
- Design **controls**, **test scenarios**, **completion criteria**, **assurance evidence**, and metrics for tracking re-intrusion risk.

This lesson belongs to the **Incident response** chapter of the `SECURITY_SECURITY_ASSURANCE` service. The broader objective is building **evidence-based assessment** that systems meet security objectives—from risk analysis, requirements, and security controls to testing, auditing, and finding remediation. During eradication, the focus is **proving that the conditions allowing the incident to continue or recur have been mitigated to an accepted risk level**, while preserving investigative capability and sustaining business operations.

## 2. What Is Eradication?

**Eradication** is the set of actions to remove **malicious components**, **unauthorized access**, **persistence mechanisms**, and **the technical root causes that enabled the intrusion** from the affected environment, grounded in an understanding of incident scope.

For example, a web server exploited through a file-upload vulnerability may contain malicious files and an abused privileged account. Deleting suspicious files is insufficient if the exploitable endpoint remains, stolen tokens stay valid, or a self-regenerating component goes undetected.

The goal of eradication is not simply "no more alerts." It must answer:

1. **What privileges did the intruder obtain, and where?**
2. **Which entry paths and re-entry paths still exist?**
3. **How were they removed or disabled?**
4. **Is there evidence that changes took effect across all relevant assets?**
5. **Are residual risks identified, owned, and accepted under proper authority?**

### 2.1. Distinguishing Adjacent Phases

| Phase | Primary Question | Example Actions | Proof Criteria |
|---|---|---|---|
| **Detection & analysis** | What is the incident, its scope, and confidence? | Analyze logs, endpoints, accounts, access paths | Hypotheses and corroborated evidence exist |
| **Containment** | How to limit damage immediately? | Isolate host, block network flows, disable a session | Impact/spread bounded per objective |
| **Eradication** | How to remove footholds and root cause? | Rebuild host, revoke credentials, fix vulnerability, remove persistence | Intrusion paths and related persistence addressed, with rechecks |
| **Recovery** | How to bring the service back safely? | Restore clean data, reopen traffic in phases | Service meets business and security criteria with heightened monitoring |
| **Post-incident** | How to prevent recurrence and improve the program? | RCA, update policies, detections, training | Improvement actions have owners and completion evidence |

Activities can overlap: for example, keeping a system isolated while building a clean environment, or restoring a low-risk service while still investigating other assets. **Sequencing is a risk- and evidence-based decision**, not a rigid script applied uniformly to every incident.

### 2.2. Eradication Cannot "Recall" Already-Exfiltrated Data

If data was copied outside the organization, deleting malware and revoking privileges **does not make external copies disappear**. Track exposed data scope, notification obligations under applicable policies/regulations, harm mitigation, and residual risk separately. This is critical to incident closure, and "successful eradication" must never be used to imply "no leakage consequences."

## 3. Mental Model: Assets, Intrusion Paths, and Re-Emergence Mechanisms

A useful way to analyze eradication is mapping the **intrusion dependency graph**:

```mermaid
flowchart TD
    A["Entry point: app defect / exposed credential"] --> B["Initial privileges"]
    B --> C["Compromised workload or host"]
    C --> D["Persistence / accounts / tokens"]
    C --> E["Lateral movement"]
    E --> F["New identities or resources"]
    C --> G["Sensitive data access"]
    D --> H["Re-entry capability"]
    F --> H
    I["Patch / fix configuration"] --> A
    J["Revoke sessions, credentials, privileges"] --> D
    K["Rebuild from trusted source"] --> C
    L["Scope hunt + verification"] --> E
```

*Conceptual diagram:* the bottom arrows illustrate countermeasures targeting groups of links, not an automated execution sequence.

Responders must examine all of the following:

- **Initial access:** application flaws, exposed endpoints, leaked credentials, missing authentication, or configuration changes.
- **Execution/privilege:** unauthorized code, high-privilege accounts, system services, or container/node permissions.
- **Persistence:** services, scheduled tasks, new accounts, SSH keys, API tokens, IAM policies, automation/controllers, and modified resources.
- **Lateral movement:** other touched assets/identities, connections, and reuse of a single credential across environments.
- **Defense impairment:** disabled logging, EDR, endpoint protection, admission, backups, or cloud policies.
- **Data access:** sensitive data read, altered, exported, or encrypted; trustworthiness of backup data.

A single indicator (IOC) such as a file hash or IP address is helpful, yet **not a complete model of an intrusion**. When an adversary renames files, infrastructure, or accounts, hunting solely for old IOCs can miss the exact same behavior.

## 4. Entry Conditions and Decision Authority

Eradication typically begins once responders have **contained urgent impact** and gathered enough context to choose remediation steps without losing pivotal evidence. Before any high-impact change, clarify:

1. **Incident commander / owner:** who coordinates and decides scope?
2. **Asset owner:** who understands business dependencies and holds operational responsibility?
3. **Security/forensic lead:** what evidence must be collected before altering or deleting?
4. **IAM/cloud/platform owner:** who holds authority to revoke, rebuild, or update policies?
5. **Legal/privacy/compliance liaison:** are there preservation, notification, or data-handling restrictions?
6. **Business continuity owner:** what disruption is acceptable, and what is the service priority order?
7. **Reviewer/approver:** who verifies outcomes and authorizes resuming operations?

For shared infrastructure assets, "cleanup" operations can affect systems across multiple owners. Decisions should specify **target, assets, risks, timing, execution method, recovery plan, and rollback criteria**.

### 4.1. When Should You Not Delete or Rebuild Immediately?

Examples:

- It is unknown whether other credentials or assets were compromised.
- Necessary records, snapshots, or logs for determining cause and scope are not yet captured.
- The system is the sole evidence source for a severe incident.
- Data must be preserved for legal investigation or business requirements.
- Change authority is unconfirmed, or the recovery procedure is unreliable.
- Remediation actions might alert the intruder and trigger evidence destruction before responders are ready.

This does not mean always delaying. If a system is causing severe ongoing harm, **safety-first containment** may need immediate execution per playbook while recording captured evidence and investigative limitations.

## 5. Preserving Evidence Before and During Eradication

Eradication commonly involves deleting files, destroying resources, revoking tokens, replacing disks, or altering logs. These actions can destroy investigative data if unorganized.

### 5.1. Evidence Layers to Consider

| Layer | Evidence Examples | Why Needed |
|---|---|---|
| **Timing & coordination** | Incident ID, timeline, decision log, approvers | Reconstruct decisions and action sequence |
| **Host/endpoint** | Snapshots/disk images, process/service inventory, runtime metadata, EDR telemetry | Identify behavior, persistence, and scope |
| **Identity** | IAM role bindings, sessions, token metadata, grant/revoke history, MFA events | Trace privilege paths and reuse potential |
| **Cloud control plane** | API audits, security group/route changes, resource inventory, object metadata | Find out-of-process resource/route changes |
| **Kubernetes** | Pod/Deployment specs, ServiceAccounts, RBAC, admission events, audits, node inventory | Identify cluster privileges and affected workloads |
| **Network** | DNS, flow/firewall/proxy logs, connection metadata | Examine lateral movement and outbound behavior |
| **Application/data** | Access logs, transaction history, file/object integrity, DB audits | Determine data accessed, altered, or exported |
| **Build/CI/CD** | Pipeline runs, commits, artifact digests, signers, deployment records | Check supply chain and deployment source |
| **Post-fix evidence** | New state snapshots, test results, effective permissions, telemetry | Prove eradication took effect |

For live machines, **volatile evidence** such as memory or active connections is lost on shutdown. Memory or disk imaging requires qualified personnel, proper authority, and preservation procedures; do not capture memory for every incident by default given cost, sensitive data, and service-impact risks.

### 5.2. Chain of Custody and Reliability

Record collector, source, UTC timestamp, method, tool/version, storage location, and access history. Where appropriate, apply hashes/checksums and storage permissions preventing unauthorized modification. Records must explicitly state **what resources were altered during evidence collection**, as some collection operations modify metadata.

Snapshots containing secrets, tokens, or personal data require access control and retention per policy. Never send sensitive content into unapproved tickets or chat channels.

### 5.3. Collecting Without Finding Evidence Does Not Mean No Intrusion

A powered-off machine may show no processes or connections. A disabled collector may emit no logs during a critical window. When data is missing, record **UNKNOWN/NOT_ASSESSED** for unproven claims and seek corroborating sources; never convert missing events into a "verified clean" conclusion.

## 6. Scoping and Root Cause Analysis Before Remediation

**Scoping** identifies all potentially affected assets, identities, data, and access paths. **Root cause analysis** identifies the conditions enabling the incident to emerge and persist.

### 6.1. Minimum Investigative Questions

- When did the earliest confirmable event occur? Are there unobserved gaps?
- What was the entry point? Was there more than one?
- Is the affected scope a VM, a Pod, an entire node, or cluster/cloud-account privileges?
- Which credentials may have been exposed, and where else are they valid?
- Which accounts/roles/policies, system services, tasks, cron jobs, webhooks, CI jobs, or images were modified?
- Were security controls—firewalls, logging, backups, admission, encryption—altered?
- Is there evidence of lateral movement, data access, or activity post-containment?
- Are any hosts, namespaces, regions, tenants, or DR environments missing telemetry?
- What regenerates resources? E.g., Kubernetes Deployment controllers, autoscaling groups, or IaC pipelines.

### 6.2. Distinguishing Three Information States

| Status | Meaning | Example |
|---|---|---|
| **Confirmed compromised** | Credible evidence of intrusion exists | Host running unauthorized code; unapproved IAM binding |
| **Potentially affected** | Access path or related trace exists, insufficient to confirm | Other workloads sharing an exposed credential |
| **No evidence observed** | No indicators seen in inspected data; does not guarantee absence | Asset scanned, yet logs missing for a window |

Never substitute "none detected" for "proven clean." Document scope and limitations when using results to decide recovery.

### 6.3. Correlating Multiple Sources

Example of a service account exposed from a Pod:

1. Read Kubernetes PodSpec, ServiceAccount, secret mounts, and related RBAC permissions.
2. Identify links to cloud workload identity/IAM.
3. Query cloud audits for activity by this identity across accounts/regions.
4. Inspect network flows and accesses to relevant data services.
5. Check deployments, jobs, and automations that could reuse the same credential.
6. Correlate EDR/SIEM findings with actual resource state.

The possibility of an attacker using tokens outside the cluster means "deleting the Pod" is insufficient if tokens remain valid.

## 7. Selecting an Eradication Strategy

Two common approaches exist: **verified cleanup** or **replacing with a clean system from a trusted source**. They can be combined per component.

| Strategy | Appropriate When | Benefits | Limitations / Risks |
|---|---|---|---|
| Remove malicious components | Narrow, verified artifact scope; host trust base intact | Less disruption | May miss persistence or subtle changes |
| Patch and fix configuration | Root-cause vulnerability/misconfiguration identified | Closes exploit path | Leaves footholds and exposed credentials unaddressed |
| Revoke privileges, keys, tokens, sessions | Identity may be compromised | Blocks credential reuse | Must check inherited rights, token caches, service impact |
| Reimage/rebuild from golden image | Host/workload trust lost; clean build source available | Reduces reliance on knowing every malicious artifact | Requires restoring data/config and checking artifact provenance |
| Replace immutable workload | Containers/VMs managed via IaC | Reproducible and versioned | Compromised controllers, images, or pipelines can recreate bad resources |
| Broad infrastructure/identity rotation | Cluster/account-level or root key compromise | Restores stronger trust boundaries | Complex; can cause outages if poorly planned |
| Restore from trusted backup | Data altered/encrypted; trustworthy backup exists | Recovers data | Backups may harbor malware/weak config or miss RPO |

### 7.1. When to Prioritize Rebuilding?

When a host was likely controlled with high privileges, or OS/runtime integrity cannot be confirmed, **rebuilding from trusted sources** generally yields higher confidence than removing individual traces. Verify:

- Golden images, AMI/base images, package sources, and artifact digests come from trusted origins.
- Build/CI/CD pipelines are not compromised.
- New IaC/policy configurations fix the intrusion path.
- Restored data is checked and does not reintroduce dangerous persistence.
- Identities/secrets tied to old assets are appropriately revoked or replaced.

**Rebuilding does not solve every incident** if the root cause is an exposed cloud credential or a control-plane policy still granting excessive permissions.

### 7.2. Avoid Deleting Before Knowing Regeneration Sources

On controller-managed platforms, a deleted Pod can be recreated by a Deployment still pointing to a malicious image. A replaced VM can be respawned by an autoscaling group with old user-data or images. Eradication must address **desired-state sources, control privileges, and release paths**, not just running resources.

## 8. Eradication at the Identity and Access Layer

Stolen credentials often allow intruders to keep accessing systems even after the initial host is cleaned.

### 8.1. Components to Review

- New or no-longer-valid user accounts.
- Sessions, refresh tokens, API keys, access keys, SSH keys, and long-lived credentials.
- Service accounts, workload identities, managed identities, and external principals.
- Role bindings, memberships, custom IAM policies, and inherited privileges.
- MFA settings, recovery options, OAuth app grants, federation/trust relationships.
- Break-glass accounts and emergency provisioning mechanisms.
- Credentials stored in repositories, build artifacts, logs, snapshots, and secret managers.

A **credential exposure** incident does not end automatically upon changing a password. Inspect surviving sessions/tokens, refresh capabilities, credential copies, usage locations, and revocation propagation times per service.

### 8.2. Controlled Revocation Sequence

1. Identify affected principals, effective permissions, resources, and sessions.
2. Preserve necessary audit records and metadata per evidence procedures.
3. Lock or revoke dangerous access paths when needed for containment.
4. Generate/issue clean credentials via secure channels, never through untrusted environments.
5. Update legitimate consumers and verify application operation.
6. Revoke old credentials and related sessions; verify they are no longer accepted.
7. Review inherited privileges, trust policies, delegated grants, and newly created permissions.
8. Monitor activity audits, test controlled authentication, and reconcile IAM state post-fix.

Exact sequencing depends on urgency: for an actively abused admin account, **immediate revocation** may outweigh preserving functionality; for system secrets not clearly exploited, rotation plans must avoid cascading outages.

### 8.3. Verifying Effective Permissions

Do not merely read role names. A principal can inherit permissions via groups, resource policies, inherited policies, trust relationships, or alternate credentials. After changes, check **effective access** for sensitive actions and verify old tokens/sessions can no longer execute prohibited actions.

If a system cannot revoke tokens immediately, document remaining TTL, compensating controls, and residual risk rather than marking "fully revoked" without evidence.

## 9. Eradication on Hosts, Endpoints, and OS Platforms

### 9.1. Items to Address

On an affected host, investigation may uncover:

- Unapproved executables or services.
- Unusual autoruns, scheduled tasks/cron, agents, and system configurations.
- New users/groups/admin rights, SSH authorized keys, or unfamiliar credentials.
- Modified binaries/libraries or application configurations.
- Disabled firewalls, EDR, log pipelines, and update mechanisms.
- OS or application vulnerabilities, exposed services, weak-password accounts.
- Connections to other assets and privilege escalation paths.

Eradication must address **malicious components**, **persistence sources**, **entry points**, **related credentials**, and **altered controls**.

### 9.2. Reference Host Rebuild Workflow

```text
Asset isolated and required evidence collected
             ↓
Lock suspicious deployment/provisioning sources
             ↓
Select golden image and verified artifacts
             ↓
Create replacement host in restricted network
             ↓
Apply OS/network/identity hardening + patches
             ↓
Restore data verified for trustworthiness
             ↓
Verify configuration, versions, EDR, logging, permissions
             ↓
Test business logic and previously exploited conditions
             ↓
Open connectivity incrementally per recovery gate
             ↓
Decommission/handle old host per evidence preservation decision
```

A new host is not automatically trustworthy if bootstrap scripts or source images were altered. Verify provenance, image-management permissions, and pipelines.

### 9.3. When In-Place Cleanup Is Unavoidable

Some environments are hard to rebuild immediately, such as specialized appliances, legacy systems, or hardware-bound hosts. If choosing in-place cleanup:

- Document rationale and who accepts the strategy's risk.
- Build a checklist of artifacts, persistence, and configurations to remediate based on forensic findings.
- Log every action and before/after state.
- Independently verify via EDR/host scans, inventory, logs, and network behavior.
- Maintain heightened monitoring and a replacement plan when feasible.
- Avoid asserting "100% clean" when host trust cannot be fully restored.

## 10. Eradication in the Cloud and IAM Control Plane

In the cloud, an intrusion can leave behind **resource management rights**, **API keys**, **ancillary resources**, **route/firewall rules**, **storage access**, or **automations**. Deleting an infected VM is insufficient if the actor still holds API privileges.

### 10.1. Mapping the Affected Surface

| Surface | What to Query | Remediation Examples |
|---|---|---|
| **Identity/IAM** | New principals, role bindings, trust policies, access keys, sessions | Revoke/remove unauthorized grants, rotate and verify |
| **Network** | Public IPs, security groups, firewalls, routes, peering, VPN | Restore baseline and test reachability |
| **Compute** | VM images, startup scripts, scheduled tasks, autoscaling templates | Rebuild and fix template sources |
| **Storage/Data** | Bucket/object permissions, sharing, snapshots, backups | Narrow permissions, check integrity and exposure level |
| **Serverless/PaaS** | Function code, environment, triggers, connectors, roles | Redeploy clean artifacts, fix triggers and privileges |
| **Security logging** | Audit trails, sinks, retention, delete permissions, alerts | Restore collection and protect evidence |
| **Automation/IaC** | Service principals, pipelines, state files, secrets | Fix IaC, lock compromised pipelines, reissue credentials |
| **Multi-account/region** | Organization scope, cross-account trust, lightly monitored assets | Scan full scope, address links and blind spots |

### 10.2. Evidence Sources

Prioritize cloud audit APIs, asset inventories, IAM effective permissions, configuration snapshots, service logs, and test results. Audit events indicate **an action was requested or executed per provider semantics**; to know actual state, retrieve **post-change configuration and effective permissions**.

An API audit showing `success` on a permission grant does not guarantee the principal still holds that exact permission at assessment time; it may have been revoked or overridden by another policy. Conversely, seeing no event does not prove no change occurred if auditing lacked scope or was disabled.

### 10.3. Verifying Independent Control Planes

If an attacker had permission to alter audit sinks or security rules, verify logs remain intact, delete/modify permissions are reduced, and sensitive changes can be independently detected. For cloud managed services, direct access to certain provider components may be limited; distinguish provider-supplied evidence from customer-verified evidence.

## 11. Eradication in Kubernetes and Container Platforms

Kubernetes traits include: **Pods can be recreated**, service accounts can carry cluster/cloud privileges, and controllers can mutate resources. Hence a compromised Pod is not necessarily solely a Pod issue.

### 11.1. Identifying Compromise Level

| Suspected Level | Impact to Inspect | Handling Direction |
|---|---|---|
| **Container process** | Foreign code in container, process privileges, mounted data | Investigate Pod, swap clean image, patch vulnerability |
| **Pod/ServiceAccount** | Tokens, Kubernetes RBAC, and cloud rights attached to Pod | Revoke credentials/privileges, verify Pods and API activity |
| **Node** | HostPath, privileged mode, runtime sockets, kernel/node integrity | Investigate/rebuild node and co-located Pods |
| **Controller/namespace** | Modified Deployment/DaemonSet/Job/Helm release or admission | Fix desired-state sources and policies |
| **Cluster control plane** | ClusterRoleBindings, webhooks, API settings, cloud IAM | Assess cluster-wide scope, rotation, and trust recovery plan |
| **Supply chain** | Exposed registry, images, pipelines, signing keys | Rebuild artifacts/pipelines and verify provenance |

### 11.2. Useful Read-Only Queries

In authorized environments, inspect states such as:

```bash
kubectl -n payments get deployment payments-api -o yaml
kubectl -n payments get pods -l app=payments-api -o json
kubectl -n payments get serviceaccounts
kubectl -n payments get rolebindings
kubectl get clusterrolebindings
kubectl -n payments get networkpolicies
```

These commands are solely a **collection step** and do not themselves prove a cluster is clean. Check current Pods, older Pods lingering during rollouts, effective identities, image digests, cloud privileges, and logs across the incident window.

Avoid storing raw `-o json`/`-o yaml` outputs in public repositories, as they may expose metadata, environment variables, or internal details needing protection.

### 11.3. Preventing Recreation of Malicious Pods

Suppose Pod `payments-api` is compromised and runs an image with an insecure configuration. Deleting only the Pod allows the Deployment controller to spawn a new Pod **from the same Pod template**. Eradication needs to:

1. Prevent untrusted deployment sources from continuing releases.
2. Verify image digests, registries, and provenance; swap to a clean artifact.
3. Patch the application or configuration flaw that enabled intrusion.
4. Inspect and fix ServiceAccounts, Kubernetes RBAC, and workload/cloud identities.
5. Review admission policies, NetworkPolicies, Secrets, and related controllers.
6. Replace Pods/Nodes failing trust requirements according to plan.
7. Verify runtime state of **all in-scope Pods** and check rollout completion.
8. Monitor token activity, API audits, network behavior, and new config events.

If a node shows signs of compromise, **redeploying the application onto that node may be insufficient**. A plan to isolate, replace nodes, and inspect co-scheduled workloads is required.

### 11.4. Handling Persistent IAM/RBAC Changes

An unauthorized ClusterRoleBinding can allow spawning new workloads. Verify:

- Whether the actor and related identities retain valid sessions.
- Binding is revoked and principal's effective RBAC does not exceed baseline.
- Other ClusterRoles, RoleBindings, admission webhooks, and ServiceAccounts were not altered.
- The audit pipeline observed changes throughout the suspected compromise window.
- No custom operator/controller recreates the Binding or alters security controls.

Even after a resource is deleted, investigation must retain pre-deletion records and confirm no regeneration mechanism exists.

## 12. Applications, Data, Secrets, and Recoverability

### 12.1. Fixing Application Root Causes

For incidents originating from an application vulnerability, eradication typically requires:

- Identifying input vectors and affected component versions.
- Deploying tested fixes or mitigating configurations.
- Disabling unneeded features or endpoints where appropriate.
- Reviewing authorization, parsing/input validation, session handling, and related dependencies.
- Verifying the new runtime build runs across every instance.
- Re-testing the failure scenario in a controlled environment against security objectives.

**Patching does not replace removing malicious code, accounts, altered data, or still-valid tokens.** Both must be connected in the plan.

### 12.2. Secrets and Encryption Keys

The list of secrets to evaluate is typically broader than credentials "seen" in logs:

- DB passwords, API tokens, OAuth credentials, SSH keys.
- Signing keys, webhook secrets, service-to-service certificates.
- Cloud access keys and workload identity credentials.
- KMS key policies and key usage permissions.
- Secrets inside repositories, CI variables, container images, backups, and logs.

When signing keys or credentials are suspected exposed, rotation plans must account for **validity scope of already-issued signatures/tokens**, dependent clients, and revocation mechanisms. Rotating a key in a secret manager without updating consumers or invalidating old sessions can cause outages or leave risks unresolved.

### 12.3. Data and Backup Integrity

If an attacker had permission to modify/delete/encrypt data, merely getting the service back online is insufficient. Verify:

- Earliest possible modification time and which backup snapshots remain trustworthy.
- Which data changed anomalously; whether independent business reconciliation sources exist.
- Whether backups contain persistence, rogue accounts, faulty policies, or autorun scripts.
- Whether restore rehearsals verify integrity and meet RPO/RTO per policy.
- Whether post-restore access rights and connectivity are narrowed to baseline.

A backup "from before the detection date" is not guaranteed clean if the intrusion started earlier. Evaluate **when compromise may have begun**, not merely when the alert fired.

## 13. CI/CD, Supply Chain, and Clean Deployment Sources

When an incident involves artifacts or pipelines, eradication must ensure **compromised components are not continuously re-released**.

### 13.1. Checkpoints

| Component | Risk | Post-Fix Verification |
|---|---|---|
| Source repository | Unauthorized commits, modified workflows, leaked secrets | Review history, branch protections, secret scanning |
| CI/CD runner | Compromised runner, tainted credentials or caches | Runner image/rebuild, runner permissions, secrets rotation |
| Artifact registry | Swapped tags, untrusted-origin images | Digests/provenance, push permissions, signing/verification if present |
| Deployment service account | Overly broad cluster/cloud permissions | Effective IAM/RBAC, scope, and audits |
| IaC state / templates | Policies or networks recreated violating baseline | Plan/review, runtime state, and drift checks |
| Signing keys | Artifacts may be signed with exposed key | Rotation/trust updates, revocation per platform capability |
| GitOps/controller | Automatically recreates faulty resources | Inspect source repo and reconciliation status |

If a signing key is suspected exposed, "artifact has a valid signature" ceases to be sufficient proof of a trusted source. Establish **the window the key was affected**, entities using the key, and the scope of artifacts requiring rebuild/revalidation.

### 13.2. Clean Sources Require Independent Verification

Artifact hashes/digests, provenance, review workflows, and distribution permissions increase confidence, yet no single indicator proves an entire build pipeline is clean. When supply-chain compromise severity is high, design a recovery chain with **approvers, accounts, and environments** independent of the suspected untrusted system itself.

## 14. Sequenced Eradication Plans and Stop Conditions

A practical plan follows the **dependency graph**: demote control sources, fix regeneration sources, replace assets, and verify. Exact ordering varies by incident, yet must be documented.

### 14.1. Phase Template

```mermaid
flowchart TD
    A["Containment & incident scope"] --> B["Evidence preservation"]
    B --> C["Root cause & persistence hypotheses"]
    C --> D["Approved eradication plan"]
    D --> E["Identity / control-plane access cleanup"]
    E --> F["Fix vulnerability & desired state"]
    F --> G["Rebuild / remove compromised artifacts"]
    G --> H["Runtime + effective access verification"]
    H --> I{"Exit criteria met?"}
    I -->|"Not yet"| J["Investigate gaps / additional eradication"]
    J --> C
    I -->|"Yes, with evidence"| K["Recovery gate + heightened monitoring"]
```

Identity does not always precede host work: if a credential is actively causing harm, containment may come immediately; if systems are isolated yet lack vital snapshots, evidence may take priority. The diagram illustrates controlled decision logic only.

### 14.2. Sample Eradication Action Register

```yaml
incident_id: INC-2026-042
phase: eradication
scope:
  environment: production
  affected_assets:
    - payments-api
    - service-account-payments
assumptions:
  - "Initial access began via defective application"
  - "Workload token potentially exposed"
actions:
  - id: ERA-01
    goal: "Revoke unauthorized access paths"
    owner: identity-team
    approval_ref: CHG-2026-218
    evidence_before: "evidence://incident-042/iam-before"
    change: "Revoke related bindings and credentials"
    evidence_after: "evidence://incident-042/iam-after"
    verify: "Effective IAM/RBAC and session/credential validity"
    status: planned

  - id: ERA-02
    goal: "Remediate application intrusion path"
    owner: application-team
    approval_ref: CHG-2026-219
    evidence_before: "evidence://incident-042/vulnerable-release"
    change: "Deploy clean patched build"
    evidence_after: "evidence://incident-042/release-evidence"
    verify: "Runtime digest + security regression testing"
    status: planned

  - id: ERA-03
    goal: "Confirm no re-entry mechanisms remain in scope"
    owner: security-incident-team
    verify: "Scoping hunt, persistence checks, log review"
    status: planned
recovery_gate:
  owner: incident-commander
  requires:
    - "All high-risk actions verified"
    - "Evidence gaps evaluated"
    - "Heightened monitoring plan activated"
```

This is a **plan template**, not real incident data. `status: planned` indicates actions have not occurred yet; expected `evidence_after` paths must never be interpreted as already-existing evidence.

### 14.3. Change Control Rules

Each action should specify:

- Clear asset/resource ID, environment, executor, and timestamp.
- Approval aligned with severity and authority.
- Pre-change evidence, provided collection does not cause unacceptable additional harm.
- Dependency sequence, verification method, and rollback or supplemental rebuild plan.
- Residual risk handling decisions.
- Actual outcome and independent verifier where appropriate.

Never bulk-delete production resources automatically based on a low-confidence indicator. For irreversible steps, determine impact and authority prior to execution.

## 15. Automating Eradication: When Should You and When Should You Not?

Automation speeds up repetitive tasks, such as disabling a confirmed-exposed access key or replacing a workload with a clean artifact. However, automation can also destroy evidence or cause widespread outages if targeting the wrong object.

### 15.1. Design Conditions

- **Trusted triggers:** input data has appropriate identity, freshness, and certainty.
- **Bounded scope:** automation alters only designated assets with least privilege.
- **Preconditions:** verify current state and confirm conditions did not change between evaluation and execution.
- **Idempotency:** reruns do not create unintended side effects.
- **Auditability:** record actor/automation ID, action, target, before/after, and result.
- **Rollback/compensation:** know how to recover or replace if an operation fails.
- **Guardrails:** protect break-glass accounts, forensic data, and critical environments.
- **Human review:** cross-system, high-risk, or irreversible changes require procedural approval.
- **Independent validation:** re-query assets post-operation rather than relying solely on API success responses.

### 15.2. Control Logic Example in Pseudocode

```text
INPUT: finding, approved_plan, asset_inventory, current_state

if finding.confidence is insufficient:
    route_to_analyst("Needs more evidence")
elif asset not in approved_plan.scope:
    stop("Asset is outside authorized scope")
elif preconditions_have_changed(current_state):
    stop("Re-evaluate target and blast radius")
elif action_is_irreversible and not approved_plan.has_required_approval:
    stop("Approval required")
else:
    preserve_required_evidence()
    execute_preapproved_action()
    new_state = collect_independent_runtime_evidence()
    if exit_criteria_met(new_state):
        record_verified_completion()
    else:
        open_followup_investigation()
```

This is solely an educational logic model, not an execution tool. In production, race conditions, partial API failures, emergency stop procedures, and automation credential management must still be designed and tested.

## 16. Verifying Eradication and Criteria to Transition to Recovery

Completing a fix action **does not equal successful eradication**. Prior hypotheses must be tested and checks run for signs of continued system compromise.

### 16.1. Verification Matrix

| Risk Hypothesis | Post-Fix Check | Acceptable Outcome | Limitations to Document |
|---|---|---|---|
| Endpoint still holds initial flaw | Verify patched version and re-test scenario safely | Flaw no longer reproduces; control effective | Unknown other flaws may exist |
| Malware/persistence remains on host | Rebuild provenance + EDR/host inventory + system check | Related artifacts/regeneration sources absent in checked data | Cannot prove absolute absence of unknown code |
| Credentials remain valid | Check revocation status and test old token under control | Old tokens/sessions lack prohibited privileges | Some systems have TTL/caches requiring monitoring |
| IAM/RBAC privileges remain broad | Effective permission checks, bindings, trust policies | Principal holds no permissions beyond baseline | Privileges may stem from uncovered sources |
| Kubernetes controller respawns bad Pod | Check templates, registry digests, all runtime Pods | Only approved image/Pod configs run | Must assess other workloads/namespaces |
| Lateral movement paths remain open | Network policies, routes, and authorized flow tests | Unauthorized flows blocked | Tests do not cover every source/destination |
| Logs/audits were disabled | Check config, emit test event, verify at sink | New events reach repository on time | Lost log gaps may be unrecoverable |
| Data was altered | Reconcile DB/object/backup against trusted source | Restored data meets integrity criteria | Cannot delete already-exfiltrated data |
| Related assets uninspected | Inventory and cross-environment scoping hunt | High-risk assets assessed or risk-planned | UNKNOWN assets must be explicitly stated |

### 16.2. "No Signs Observed" Is Limited Evidence

A clean post-rebuild EDR scan is a positive sign, yet insufficient to conclude all re-entry paths are closed. Combine **multiple layers**:

1. Evidence that the **root cause** was fixed.
2. Evidence that relevant **persistence and credentials** were removed.
3. Configuration/identity/network effective states **match baseline**.
4. Tests of previously exploitable behavior fail as expected.
5. Detection/telemetry remain active and monitor for recurring behaviors.
6. In-scope assets are covered, with blind spots and residual risks explicitly documented.

### 16.3. Recovery Gate

Before reopening traffic, restoring sensitive information, or resuming full system operations, decision-makers must review:

- Affected assets and critical dependencies are identified.
- Primary entry paths and persistence are remediated or covered by approved compensating controls.
- Rebuilds/patches and credential rotations are verified.
- Secure configurations, auditing, and detections are restored.
- Functional, basic performance, and security test results are available.
- Backups/restores or recovery plans are assessed as trustworthy.
- **UNKNOWN** points are mitigated or accepted by authorized roles.
- A heightened monitoring plan, timeframe, and conditions to revert to containment if re-intrusion signs appear are in place.

Wait not for a difficult-to-prove claim of "100% clean." The goal is **substantiated confidence** and **explicitly governed residual risk**.

## 17. Evidence-Based Eradication in Security Assurance

A credible eradication conclusion links:

**Incident hypothesis → Scope → Root cause → Control/remediation → Execution record → Observed state → Validation result → Residual risk → Recovery decision.**

### 17.1. Sample Assessment Record

```yaml
incident_id: INC-2026-042
assessment_id: ERA-ASMT-2026-011
phase: eradication
asset:
  environment: production
  workload: payments-api
  namespace: payments
hypothesis: "Workload credential exposed with permissions exceeding baseline"
control_id: IAM-WORKLOAD-004
expected:
  workload_identity: "payments-api-sa"
  privileged_access: false
observed_before:
  service_account: "shared-deployer"
  privileged_binding_present: true
actions:
  - "Revoke out-of-baseline bindings"
  - "Replace suspected exposed credential and update workload"
  - "Fix deployment template"
observed_after:
  service_account: "payments-api-sa"
  privileged_binding_present: false
verification:
  effective_rbac_checked: true
  old_token_validity_checked: true
  runtime_pods_checked: true
  audit_pipeline_checked: true
status: "VERIFIED_IN_SCOPE"
checked_at: "2026-11-28T04:20:00Z"
evidence_before: "evidence://incident-042/iam-before"
evidence_after: "evidence://incident-042/iam-after"
owner: incident-response-team
reviewer: platform-security
residual_risk: "Monitoring other IAM sources outside scope"
```

This is an **illustrative record**, not real results. `VERIFIED_IN_SCOPE` means listed checks passed **within the recorded scope**. Typing `checked: true` into a document does not generate evidence: each field must link to verifiable test outputs.

### 17.2. Evidence Quality Criteria

| Criterion | Question to Answer |
|---|---|
| **Right target** | Are asset, account/cluster/namespace, user, and incident scope identified? |
| **Right cause** | Do fixes link to verified attack paths and root causes? |
| **Adequate coverage** | Were related credentials, nodes, assets, and accounts checked? |
| **Right timing** | When was before/after evidence captured; was there overlap during rollout/rotation? |
| **Right source** | Were effective states pulled from IAM/cloud/API/runtime, or merely PRs? |
| **Reproducible** | Are tool versions, queries, policies/baselines, test cases, and conditions recorded? |
| **Trustworthy** | Does evidence have chain of custody, storage permissions, and needed integrity controls? |
| **Reviewed** | Who approved results and exceptions? Is separation of duties appropriate? |
| **Remaining limits** | Are missing logs, unscanned areas, or unresolved exfiltration impacts noted? |

### 17.3. Distinguishing Execution Conclusions from Effectiveness Conclusions

| Status | Meaning |
|---|---|
| `ACTION_COMPLETED` | An action was executed per plan |
| `VALIDATION_PENDING` | Post-fix checks not yet run or results awaiting convergence |
| `VERIFIED_IN_SCOPE` | Verification criteria met within defined scope |
| `PARTIALLY_VERIFIED` | Some checks passed yet gaps or insufficient sources remain |
| `UNKNOWN` | Data lacking to assess a critical hypothesis/asset |
| `EXCEPTION_APPROVED` | Residual risk accepted with time limit and compensating controls |
| `REOPENED` | Evidence of recurrence or prior results invalidated |

Exact labels are defined by the organization, yet **running commands** never equals **proven effective eradication**.

## 18. Case Study: Compromised API and Exposed Kubernetes Token

**Hypothetical context:** service `orders-api` runs in namespace `orders`. An input-handling flaw allows unauthorized code execution inside the container. The Pod auto-mounts a Kubernetes ServiceAccount token; this account has an overly broad RoleBinding capable of reading sensitive Secrets. EDR/runtime monitoring detects anomalous behavior and operations isolates the workload.

### 18.1. Initial Investigation

Evidence shows:

- One Pod running a process absent from the approved image.
- The ServiceAccount token may have been accessed.
- Kubernetes API audits show several requests from that ServiceAccount identity.
- The Deployment points to an image containing the vulnerable application version.
- No definitive evidence of node host-privilege compromise yet.
- For a period, the cloud IAM audit pipeline suffered high latency.

Initial scope is **compromised container**, **potentially exposed workload identity**, and **resources reachable by that identity**. Do not rely solely on the detected Pod to rule out lateral movement.

### 18.2. Remediation Plan

| Logical Order | Action | Required Evidence |
|---|---|---|
| 1 | Preserve Pod/runtime and audit evidence under safe conditions | Incident timeline, object metadata, logs/snapshots |
| 2 | Block abused paths and inspect sessions/credentials | Before/after IAM/RBAC state, API audits |
| 3 | Fix application cause and rebuild image via trusted pipeline | Commit/review, artifact digest, test results |
| 4 | Reduce ServiceAccount rights, disable token mount if API does not need it | RoleBinding, Pod template, and effective RBAC |
| 5 | Replace Pods and inspect related nodes | New Pod UID/digest, node assessment |
| 6 | Hunt API calls and resources accessed by related identities | Cloud/K8s audits, inventory, per-asset findings |
| 7 | Restore missing telemetry and reconcile delayed log windows | Data health, backfill status, UNKNOWN windows |
| 8 | Verify runtime, app behavior, and network restrictions | Runtime tests, functional tests, network checks |
| 9 | Confirm recovery gate and heighten monitoring | Approvals, residual risk, monitoring period |

### 18.3. Incorrect Approach

Responders merely delete the Pod and restart the Deployment, then silence alerts because no foreign processes appear anymore.

This **fails eradication** because:

- The Deployment can still respawn Pods with the flawed image.
- Exposed tokens may still be usable outside the Pod depending on mechanism and lifetime.
- The RoleBinding still grants unneeded privileges.
- Read Secrets may have been copied; requiring assessment and rotation where appropriate.
- Logging has blind-spot windows, making it impossible to be sure no other API activity occurred.
- There is no verification that the flaw was patched or new Pods carry the right identity.

### 18.4. Appropriate Post-Handling Conclusion

A conclusion might read:

> "Replaced the workload with a patched and verified image, aligned ServiceAccount/RBAC to baseline, handled suspected exposed credentials, and verified running Pods in namespace `orders`. Listed checks passed within the cluster and assessment timeframe. A delayed cloud audit window was partially reconciled; unrecoverable activity gaps remain recorded as UNKNOWN and stay under scheduled monitoring."

This is a **conditional conclusion phrasing template**, not confirmation that a real incident occurred. A good conclusion states actions taken, verification evidence, and what could not be proven.

## 19. Metrics for Eradication Assurance

Metrics are not meant to "reward" fast teams for skipping verification. They must reflect **scope**, **risk**, and **evidence quality**.

| Metric | Calculation / Meaning | Limitations to State |
|---|---|---|
| **Time to containment** | From defined detection/confirmation to impact bounded | Does not mean the incident was eradicated |
| **Time to eradication** | From defined milestone to approved eradication criteria met | Requires consistent start/end milestones; complexity varies |
| **Verification coverage** | In-scope assets/credentials/controls verified post-fix / total needing verification | Incomplete inventory skews denominator |
| **Root-cause closure rate** | Causes fixed and rechecked / identified causes | Does not reflect undiscovered causes |
| **Credential revocation completion** | Risky credentials/sessions revoked and confirmed / total identified | Token caches, out-of-scope systems |
| **Repeat compromise / recurrence** | Incidents recurring via same cause or foothold | Depends on detection capability and tracking window |
| **Evidence completeness** | Records with before/after, timestamps, owner, method, result, reviewer | Does not prove unknown events |
| **Residual risk aging** | Open, overdue risks/exceptions | Do not fold approved exceptions into PASS |
| **Time to verified recovery** | From eradication gate to service restored and verified | Must separate from intrusion-handling time |

For example, in an incident with 12 potentially affected assets, 8 are fully checked and 2 yield findings needing extra remediation. One cannot say "100% cleaned" merely because the first two assets were reimaged. Accurate reporting states **8/12 assets assessed**, **4 assets still inconclusive**, status of the two findings, and risk levels per asset.

## 20. Common Mistakes

1. **Equating containment with eradication:** blocking an IP or isolating a host reduces harm without removing defects/credentials.
2. **Deleting indicators and calling it clean:** IOCs can change while persistence and re-entry paths endure.
3. **Rebuilding from untrusted sources:** compromised images, pipelines, or templates keep regenerating the issue.
4. **Skipping root cause checks:** deleting malicious files while leaving the exploited endpoint intact.
5. **Not reviewing inherited privileges:** revoking one RoleBinding while the principal retains rights via groups/other policies.
6. **Changing only passwords:** sessions, tokens, keys, or other delegations remain valid.
7. **Deleting Pods without fixing Deployments:** controllers recreate the same weak configuration.
8. **Ignoring the cloud control plane:** attackers keep rights to create new resources after VMs are destroyed.
9. **Not preserving evidence:** losing data needed to determine scope and attack chains.
10. **Not checking backups:** restores reintroduce weak configs, persistence, or altered data.
11. **Ignoring exposed data:** eradication does not erase copies the attacker already took.
12. **Ignoring disabled audit tools:** seeing no recurrence signs may stem from missing telemetry.
13. **Broad automated deletion:** causing outages or destroying evidence from a low-confidence alert.
14. **Closing incidents right after patching:** failing to verify runtime state and blocked behavior.
15. **Marking UNKNOWN as PASS:** omitting unscanned assets distorts conclusions.
16. **Having no fallback-to-containment condition:** reopening traffic prematurely when signs recur.
17. **Not recording exceptions and owners:** residual risks persist indefinitely.
18. **Assessing at a single point in time:** lacking post-reopen monitoring misses re-intrusion.

## 21. Practice Exercise

An enterprise operates an e-commerce API on cloud and Kubernetes. Responders find:

- **A:** an order-processing Pod running an unauthorized process; the Pod has a mounted ServiceAccount token.
- **B:** a related ServiceAccount holding permissions to read Secrets across multiple namespaces.
- **C:** a cloud IAM account added a security group opening an admin port to the Internet without a change ticket.
- **D:** developers patched the app in Git, yet old Pods remain in runtime.
- **E:** EDR on one node stopped sending logs for 12 hours; unclear whether that node was compromised.
- **F:** a backup was taken 10 days before detection, yet intrusion start time is undetermined.

### 21.1. Tasks

1. Distinguish **containment**, **eradication**, and **recovery** steps for A–F, identifying what can run in parallel.
2. Build lists of **confirmed**, **potentially affected**, and **UNKNOWN** assets and identities, explaining evidence sources.
3. For A–B, propose a remediation plan covering Pods, Deployment, ServiceAccount, Kubernetes RBAC, workload identity, and Secrets.
4. For C, show how to query IAM audits, effective permissions, and post-fix network state to confirm the rule is no longer open.
5. For D, design checks across **all running Pods**, image digests, CI/CD sources, and test results for the patched flaw.
6. For E, define criteria required to call the node "assessed," and how to handle missing EDR telemetry.
7. For F, identify evidence needed to pick an appropriate backup, test restore, and avoid reintroducing persistence.
8. Create three eradication actions in an action register with owner, preconditions, approval, evidence before, evidence after, and verification method.
9. Write a **recovery gate** with criteria for root cause, credentials, runtime, audits, data integrity, and residual risk.
10. Write an assurance conclusion under 200 words clearly stating what was achieved, what remains unproven, and accountable owners.

### 21.2. Self-Assessment Hints

- **A:** deleting the Pod is only partial; fix the application cause and verify the new image via Deployment/controller.
- **B:** revoke or reduce effective privileges, handle potentially exposed tokens/secrets, audit past usage.
- **C:** fix configuration and privileges of actors able to recreate rules; check IPv4/IPv6, routes, and effective reachability.
- **D:** merging a PR does not prove runtime replacement; lingering old Pods remain a risk until handled/approved.
- **E:** missing telemetry is **UNKNOWN**, requiring corroborating sources, node evaluation, and observability restoration.
- **F:** backup age alone cannot confirm safety; establish the compromise window and verify integrity.
- To close eradication, there must be **evidence of root-cause and persistence remediation**, **rechecks**, **clear scope**, and **governed residual risk**.

## 22. Core Takeaways

**Eradication** eliminates conditions permitting intrusion to persist or recur: malware, persistence, unauthorized privileges, exposed credentials, vulnerabilities, and weak configurations. Depth of handling depends on **actual scope**, **system trustworthiness**, **regeneration sources**, and **business impact risk**. No single removal command replaces root-cause investigation, identity reconciliation, and runtime verification.

In the `SECURITY_SECURITY_ASSURANCE` program, credible conclusions rest on **before/after evidence, clear verification criteria, approval authority, coverage, and residual risk governance**. Transition to recovery only when accountable owners have sufficient basis that critical re-intrusion paths are addressed, ongoing monitoring operates, and unresolved gaps are transparently identified.
