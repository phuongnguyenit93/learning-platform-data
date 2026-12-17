# Identifying Owners of Images, Workloads, and Security Controls

> **Chapter:** Security Governance  
> **Lesson:** Identifying Owners of Images, Workloads, and Security Controls  
> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — container security across image design and build, CVE/SBOM scanning, provenance, registry, Linux privileges, Secrets, Pod/Kubernetes policies, runtime monitoring, and incident response.

## 1. Why Does Container Security Need Clearly Defined Owners?

An image `registry.example.invalid/platform/orders@sha256:...` is built by the platform team, deployed via GitOps, and runs as three Deployments across different namespaces. The scanner reports a critical vulnerability, yet the registry has no owner responsible for updating the base image, the Deployment carries a label `team=devops` that does not clarify whether it belongs to operations or a product team, and the NetworkPolicy is disabled via an exception with no expiration date. Who fixes it? Who accepts the temporary risk? Who proves that all three workloads have moved to the new digest?

The answer cannot rely on whoever last ran `kubectl apply`. **Security governance** requires an accountability chain that can be traced from **source/build → image digest → workload instance → control → compliance evidence → response and remediation**.

This lesson focuses on three distinct entities:

- **Image:** the artifact delivering built and distributed software bytes; it has maintainers, release approvers, and consuming teams.
- **Workload:** the application executing the image in Docker/Kubernetes in a specific environment; it has a service owner responsible for features, data, uptime, and blast radius.
- **Control:** preventive, detective, and responsive requirements and mechanisms such as image signature verification, Pod Security Admission, RBAC, NetworkPolicy, Secret rotation, or runtime detections; it has a control owner responsible for design, deployment, operation, and verification.

**Opening takeaway:** the owners of an image, a workload, and a control **can be different teams**. A useful inventory must clearly specify the scope and contact route of each team; do not collapse everything into an undefined `owner` label.

### Learning Objectives

After this lesson, learners can:

1. Distinguish between accountable owner, implementer/operator, approver, incident on-call, consumer, and independent reviewer.
2. Establish RACI for images, workloads, controls, and security exceptions with one clear accountable point of contact.
3. Trace image tags/digests, CI provenance, registry records, deployment templates, and actual Pod/container `imageID`s.
4. Trace Pod UIDs, `ownerReferences`, ReplicaSet/Deployment, namespace, ServiceAccount, node, and service catalog entries **without confusing `ownerReferences` with human owners**.
5. Design trustworthy ownership metadata, avoiding reliance on self-declared labels not verified by admission/CI.
6. Assign each control to a design owner, operating owner, monitor, exception approver, and evidence reviewer.
7. Detect orphan images, orphan workloads, stale owners, shared-base-image blast radius, and "unowned" controls.
8. Test positive/negative/edge cases using sample manifests, synthetic inventories, read-only queries, and admission server dry-runs.
9. Preserve owner-to-asset/control mapping evidence with timestamps, immutable IDs, provenance, approvals, and remediation status.
10. Build governance metrics, handoff workflows during staffing changes, drift handling, and closure conditions after a security incident.

**Hands-on scope:** the labs use only synthetic content, a Docker host, or an authorized Kubernetes test cluster; do not read production Secrets, do not create privileged Pods, and do not modify user-facing webhooks/ClusterRoles/NetworkPolicies. This document is an instructional guide and does not claim that the commands have been executed against live environments.

## 2. Governance Terminology: Ownership Is Not Access Permission

| Term | Practical Meaning | Not Synonymous With |
| --- | --- | --- |
| **Asset owner** | Team responsible for the lifecycle and risk state of an image/workload | Someone with root access inside the container |
| **Accountable (A)** | Single ultimate point of contact responsible for decisions and handling/escalating risk | The person doing all technical work themselves |
| **Responsible (R)** | Person/team performing specific tasks: patching, deploying, reviewing | Automatically authorized to accept risk |
| **Consulted (C)** | Party providing domain expertise: AppSec, Platform, Data Protection, SRE | Primary owner |
| **Informed (I)** | Party that needs to receive outcomes/status updates | Approver |
| **Operator/custodian** | Operates registry/cluster/collector/Secret backend | Owns business code and bugs of all applications |
| **Control owner** | Accountable for control objective, scope, design, and effectiveness | Whoever first wrote a policy file |
| **Control operator** | Operates enforcement points, log pipelines, CI gates | Able to self-approve every exception |
| **Evidence owner** | Manages source, retention, integrity, and retrieval of evidence | Owner of the system being audited |
| **Risk acceptance authority** | Role authorized to accept time-bound risk | Person who created the exception ticket |
| **Incident commander** | Coordinates response decisions under organizational procedure | Default owner of every image/Pod |

**RACI principle:** each *decision or outcome* should have **one clear Accountable (A)**, even when multiple parties execute. If two co-owners exist without final decision authority, an escalation/arbitration mechanism is required. A team/role table **does not itself grant system permissions**; execution depends separately on IAM/RBAC, change control, and auditing.

## 3. Three Layers of Responsibility That Cannot Be Merged

| Entity | Primary Owner Question to Answer | Source of Confirmation | Stakeholders |
| --- | --- | --- | --- |
| Dockerfile/app image | Who fixes source, dependencies, and base version? | Service catalog, repository ownership, CI build config | AppSec, base-image team, CI |
| Shared base image | Who publishes base patches and notifies consumers? | Registry catalog, repo, versioned advisory | Consuming app teams |
| Published image digest | Who signs/approves promotion, retention, and patch SLA? | CI/SLSA provenance, registry records, approvals | Registry operator, release manager |
| Deployment/Job/Pod | Who decides releases, maintenance, SLO, and data sensitivity? | GitOps desired state + service catalog | SRE, product owner, on-call |
| Namespace/cluster | Who operates admission, nodes, CNI/CRI/CSI, default RBAC? | Platform inventory + access policies | Security/platform |
| NetworkPolicy | Who defines allowed flows and verifies enforcement? | Service owner dependency map + Network team | CNI operator, AppSec |
| Secret/IAM identity | Who defines scope, lifecycle, rotation/revocation? | Vault/IAM catalog, issuance logs | Service owner, Identity team |
| Runtime rule/SIEM alert | Who defines detections, and who directly receives alerts? | Detection repository, sensor inventory, paging route | SOC, app on-call |
| Control exception | Who approves residual risk, and who removes it upon expiry? | Exception register, approval, expiry | Control owner, service owner |

For example, the image `base/python@sha256:...` is maintained by Platform; Deployment `billing-api` is owned by the Billing team. When the base image has a CVE, Platform builds the patched base, Billing rebuilds and deploys the application, and AppSec/Security verifies the control as agreed; a ticket cannot be closed merely because Platform pushed a new base.

## 4. Ownership Is a Time-Bound Relationship, Not a Static Field

An asset can change owners during team reorganizations, product handoffs, cluster migrations, or decommissioning. An image digest may outlive its original repository; a Deployment may be deleted and recreated by GitOps; Pod UIDs and container IDs change continuously.

The inventory should store:

- **Asset ID:** repository ID, OCI digest, cluster ID, workload namespace/name + controller UID, Pod UID, control/policy ID.
- **Role:** image publisher, source maintainer, runtime consumer, service owner, platform operator, control owner, exception approver.
- **Owner identity:** stable team/service catalog ID; avoid recording only individual people.
- **Contact route:** on-call route or response group with backup; do not put personal phone numbers in public labels.
- **Validity window:** `valid_from`, `valid_until`, or catalog/change ticket version.
- **Verification level:** provenance attested, GitOps-approved, catalog-linked, observed runtime, or self-declared.
- **Status:** `ACTIVE`, `DEPRECATED`, `TRANSFER_PENDING`, `ORPHAN_CANDIDATE`, `RETIRED`.
- **Scope:** registry/repository/digest, environment, namespace/controller, data zone, and control enforcement point.
- **Evidence:** verification result, approval ID, review timestamp, and owner of the next action.

An `owner=team-x` field from a three-month-old snapshot may have been accurate then, yet **does not prove** `team-x` is still on call today. Hence versions/timestamps, authority, and a handoff process are needed.

## 5. Sources of Truth: What Is Authoritative and What Is Only a Hint?

### 5.1. Systems Authorized to Define Ownership

Typical implementation model:

- **Service catalog** (e.g., an internal system with service IDs): defines owner team, tech lead role, on-call route, data classification, SLO, and dependencies.
- **Repository ownership rules** such as `CODEOWNERS`: define who must review code/build configuration; do not replace service ownership outside the repo.
- **CI/CD and artifact attestation:** prove which actor/build system created the image, source commit/builder identity, and promoted artifact type.
- **Registry catalog/audit:** records digests, signer identity, publish/retention, access, and promotion rights.
- **GitOps/IaC:** declares who approved deployment, environment/namespace, controller/workload, and selected image.
- **IAM/RBAC policy store:** authoritative source enforcing permissions to create/edit/read objects, separate from administrative owner fields.
- **Control inventory:** maps security requirements → policy ID/enforcement point → owner → evidence and exception register.

**No single source owns everything.** The registry knows which artifact was pushed but does not automatically know who accepts business risk; `kube-apiserver` knows who created/patched a resource but does not itself define the business owner; the service catalog knows the team but must be reconciled against actual runtime.

### 5.2. Recommended Trust Order

1. Approved service/control catalog entry with an active owner and approval record.
2. GitOps/CI record with authorized identity, signed provenance, and immutable revision.
3. Kubernetes actual status/`ownerReferences` and runtime digests/IDs to verify **what is running**.
4. Labels/annotations applied and validated by a trusted admission pipeline.
5. Self-entered labels, namespace names, email in a Dockerfile, commit author, last updater — **hints only**.

Do not place blind trust in this order: if a CI runner/signing key is compromised or the service catalog is stale, switch to forensic/incident verification rather than "verifying an owner" via an arbitrary signature.

## 6. Kubernetes `ownerReferences` Are **Not** Human Owners

In Kubernetes, `metadata.ownerReferences` stores the **controller/garbage-collection** relationship between API objects. For example:

```text
Deployment (service workload)
  └── ReplicaSet (managed by Deployment)
       └── Pod (managed by ReplicaSet)
            ├── app container (image digest A)
            └── sidecar container (image digest B)
```

This is a pointer for tracing back to the parent workload, **not the on-call team or risk acceptor**. For StatefulSet, Job, CronJob, DaemonSet, and standalone Pod, the `ownerReferences` chain differs.

Distinguish:

- `ownerReferences[*].uid` = UID of the Kubernetes parent object; used for controller relationships.
- `metadata.labels[".../owner-team"]` = team metadata that **can be wrong/spoofed**.
- `spec.serviceAccountName` = workload identity when calling the Kubernetes API; not the person accountable for security.
- `metadata.managedFields[*].manager` = server-side apply field manager name; not the accountability owner.
- Kubernetes audit `user.username` = principal that called the API; does not prove the business-owning team.
- `imagePullSecrets` = registry authentication credentials; do not prove who administers the image.
- Pod UID/container ID = runtime instance identity; not an asset identity persisting across deployment revisions.

**Sensible workflow:** find the parent controller, identify the catalog service ID from manifest/GitOps, cross-check the approved team owner, and link to actual image digests and the control inventory.

## 7. Image Identity: Tag, Digest, Image Index, and Artifact Provenance

### 7.1. Why Is a Tag Not Enough?

A name like `registry.example.invalid/orders:stable` is a **mutable tag reference** and does not uniquely identify bytes over time. A digest reference `repository@sha256:...` is immutable; however, you still need to check the repository, manifest type, registry policy, and signer.

- An OCI image may have a **single-platform manifest** or a **multi-platform image index**; the digest at the two levels can differ.
- Actual Pod `status.containerStatuses[*].imageID` may be a digest/reference reported by the runtime/CRI in its own format; record the exact bytes and explain scope without assuming every engine returns the same syntax.
- Image config/layers, SBOM, provenance attestation, and signature have their own IDs/subjects; link them by exact digest.
- A digest proves content cryptographically, **not** that the signer is trusted, CVE-free, from the right source, or runtime-safe.
- Signatures/provenance prove claims under a trust policy if identity/key/builder are valid; evaluate key compromise and trust roots.
- The local image ID in a Docker daemon may be the image config digest and differ from the registry manifest digest.
- In Kubernetes, one Deployment can contain multiple containers, and **each image needs publisher and consumer mappings**.

### 7.2. Sample Inventory with Synthetic Artifact ID

```yaml
asset_type: OCI_IMAGE
registry_repository: registry.example.invalid/learning/orders
artifact_ref: registry.example.invalid/learning/orders@sha256:REPLACE_WITH_64_HEX_CHARS
publisher_team_id: team-build-platform
source_repository_id: repo-orders-demo
source_commit: SYNTHETIC_COMMIT_ID
builder_identity: approved-ci-builder
release_approver_role: image-release-approver
consumer_service_ids:
  - svc-orders-lab
sbom_ref: SBOM_DOC_REFERENCE
provenance_ref: ATTESTATION_REFERENCE
last_owner_review_utc: REPLACE_WITH_REAL_UTC
```

**This is a governance template**, not a real OCI manifest or Kubernetes API object. The placeholder `sha256:REPLACE...` is not a valid digest for deployment; do not use it as a real image pin.

## 8. Image Ownership Can Be Many-to-One or One-to-Many

**Scenario A: one base image, many apps.** The Platform owner patches the base, but app teams must rebuild/publish/roll out products using the new base. Ticket ownership should separate **base remediation** from **consumer rollouts** with independent deadlines.

**Scenario B: one app, many images.** A Pod has app, sidecar, and init containers; the sidecar image owner may be a vendor/platform, while the service owner is accountable for deciding to run that sidecar and its impact on SLO/Secrets/network.

**Scenario C: one digest deployed across multiple environments.** Consumers in staging and production have different owners/SLAs/exceptions; do not apply a staging approval to production.

**Scenario D: team has left the organization.** The image and Deployment remain active while the team ID is deleted; mark as orphan/transfer rather than silently attributing every asset to platform.

**Scenario E: signed image where the registry repository owner differs from the signer.** Publisher/custodian, signing identity, workload consumer, and risk approver must be linked, yet **not treated as identical**.

## 9. Workload Ownership: The Right Anchor Is the Service, Not the Pod

A workload can be a Deployment, StatefulSet, DaemonSet, Job/CronJob, or Docker Compose service. A service catalog entry is usually more stable than a Pod UID.

An application inventory should include:

| Field | Example | Rationale |
| --- | --- | --- |
| `service_id` | `svc-orders-lab` | Unique key of the service |
| `owner_team_id` | `team-orders-lab` | Accountable for runtime/app risk |
| `operating_team_id` | `team-platform-lab` | Operator with clear responsibilities |
| `oncall_route_id` | `pager-route-orders-lab` | Escalation on alerts/CVEs |
| `criticality` | `LOW_LAB` | SLA and remediation priority |
| `data_classification` | `SYNTHETIC_ONLY` | Governs Secret/storage/log controls |
| `environment` | `dedicated-sandbox` | Prevents confusion with production |
| `cluster_id` | `sandbox-cluster-id` | Avoids context/cluster name collisions |
| `namespace` | `gov002-lab` | Kubernetes scope |
| `controller_kind/name/uid` | `Deployment/gov002-demo/<UID>` | Actual workload on the API |
| `desired_image_digest` | artifact digest per GitOps | Desired source-of-truth |
| `observed_image_ids` | Actual CRI status `imageID` | Drift detection |
| `controls_required` | `CTRL-PSA-001, CTRL-IMG-001` | Control coverage |
| `last_verified_utc` | collection timestamp | Data freshness assessment |

**Do not put personal phone numbers/emails or customer information in public Pod labels.** Use a team slug/coded catalog ID and resolve routing inside an access-controlled system.

## 10. Control Ownership: Design, Enforcement, Monitoring, Verification, and Exceptions

A control must have an **objective**, **applicable scope**, **enforcement point**, **operator**, **evidence**, and **failure handling path**.

Example:

| Control ID | Objective | Accountability | Enforcement / Operator | Validation & Escalation |
| --- | --- | --- | --- | --- |
| `CTRL-IMG-001` | Deploy only images with approved digest/signature/provenance | Supply-chain Security | CI/Admission operated by Platform | Policy denial tests + registry audit; alert AppSec |
| `CTRL-VULN-001` | Alert/patch CVEs according to risk | Service owner for own artifacts; baseline owner for base | Image scanner + CI team | Scan/SBOM digest + remediation tickets |
| `CTRL-PSA-001` | PSS Restricted on appropriate namespaces | Cluster Security owner | Kube admission/namespace owner | Server dry-run positive/negative and exemptions |
| `CTRL-RBAC-001` | Least privilege for human/workload identities | Identity Governance | IAM/Kubernetes RBAC operators | Effective permission tests + audit |
| `CTRL-SEC-001` | Secret rotation and mount restrictions | Service owner / Identity owner per scope | Vault/External Secrets operators | Issuer revoke, mount/permission checks |
| `CTRL-NET-001` | Block egress outside dependencies | Service owner defines flows; Network Security accountable for baseline | CNI/VPC policy operator | Allowed/denied dataplane tests |
| `CTRL-RUN-001` | Detect runtime process/file drift | SOC Detection Engineering | EDR/Falco DaemonSet operator | Benign E2E signal + dropped-event metric |
| `CTRL-IR-001` | Approved containment, evidence, and recovery | Incident Response owner | SOC/SRE/Platform | Runbook drills, signoff, and postmortem |
| `CTRL-BACKUP-001` | Restore data meeting RPO/RTO and integrity | Data service owner | DBA/CSI/Backup team | Restore rehearsal and checksum/integrity |

In real organizations, responsibilities may be split differently. The table above is an **illustrative model**, grants no IAM/RBAC permissions, and is not evidence that controls are enforced.

## 11. RACI: Assigning Responsibility Without Losing the Decision-Maker

RACI (Responsible / Accountable / Consulted / Informed) must attach to an **outcome**, not merely tag teams.

| Task/Decision | App/Service Team | Base/Build Team | Platform/SRE | Security/AppSec | Identity/IR |
| --- | --- | --- | --- | --- | --- |
| Patch app code/dependencies | **A/R** | C | C | C | I |
| Release patched base image | C | **A/R** | C | C | I |
| Rebuild/roll out new app digest | **A** | C | **R** | C | I |
| Design cluster PSA baseline | C | I | R | **A** | C |
| Verify network policy per dependencies | **A** | I | R | C | C |
| Workload RBAC/service credential scope | **A** | I | R | C | **R** |
| Operate runtime sensor pipeline | C | I | R | **A** | C |
| Accept security control exception | C | C | C | **A** per delegation | C |
| Command major incident and containment | R | C | R | C | **A** |
| Verify app data restore | **A** | I | R | C | C |

This is a hypothetical role split. **A task may have multiple Rs but should have only one A**; if "RBAC scope" belongs to Identity Governance under enterprise policy, update the RACI explicitly rather than keeping the example table as default. Modeling A/R does not mean a team can bypass authorization/approval workflows.

### 11.1. Exception Decisions Do Not Automatically Belong to the Service Owner

The service owner owns business operations, but authority to accept risk on a control is delegated by the organization. For example, waiving image signature verification may require a Security risk approver, with Platform and Data Protection consulted, an expiry, and compensating controls. **Never allow an app team to add a label `exception=true` and bypass admission.**

## 12. Lifecycle for Building a Trustworthy Ownership Record

```mermaid
flowchart TD
  A["Service catalog: owner team + service ID"] --> B["Repository/build pipeline + CODEOWNERS"]
  B --> C["OCI image digest + SBOM/provenance/registry"]
  C --> D["GitOps desired workload + image refs"]
  D --> E["Admission: verify owner metadata and policy"]
  E --> F["K8s API/CRI: controller UID, Pod UID, imageID"]
  F --> G["Control inventory + evidence + runtime telemetry"]
  G --> H{"Mapping & owner still valid?"}
  H -->|"Yes"| I["Monitor, review, renew ownership"]
  H -->|"No"| J["Orphan/drift ticket, escalation, SLA"]
  J --> A
```

**Note:** the diagram shows an information flow and does not assume Kubernetes webhooks/CI are already installed. Every accepted step must have a source, timestamp, authorized identity, and mapping from desired to observed state.

## 13. Checklist of Questions Before Assigning an Owner

1. Who decides image/artifact changes? Who has signing/promotion authority?
2. Who is responsible when a CVE is found in a base image, when the app has not rebuilt, and when the production workload has not rolled out?
3. Which team owns the service catalog entry, SLO, data, and incident on-call?
4. Which controller/GitOps manages the Deployment; who is authorized to review changes?
5. Which actual Pods are running the old digest? Are there other init/sidecar images to check?
6. Which mandatory controls apply by environment, data classification, and runtime/OS?
7. Who defines network dependencies and who operates CNI enforcement?
8. Who owns ServiceAccount scope and external cloud IAM roles, rotation/incident access?
9. Who creates control exceptions, who approves them, and what are the expiry and verification evidence?
10. If an owner team is deleted or lacks on-call coverage, what is the escalation path and who temporarily assumes ownership?
11. Is ownership data generated by a trusted system or merely edited by an actor on an annotation?
12. When was the last review? Is there a commit/approval/attestation tied to the record?
13. Who verifies that the action completed on **actual runtime**, not just PR merge?
14. During an off-hours incident, who is paged first and who is authorized to order containment?

If key questions cannot be answered, the asset needs status **UNKNOWN/ORPHAN_CANDIDATE** and an escalation owner—never auto-fill "platform" just to make a dashboard look complete.


## 14. Metadata Standard: Names, Keys, Sources, and Controlled Values

To enable programmatic querying, a consistent schema is needed; at the same time, do not turn Kubernetes labels into a full CMDB.

An illustrative convention on a lab workload:

| Field | Function | Allowed Source |
| --- | --- | --- |
| `app.kubernetes.io/name` | Logical app name | Reviewed manifest/GitOps |
| `app.kubernetes.io/part-of` | Larger application/system | Service catalog + GitOps |
| `app.kubernetes.io/managed-by` | Deployment tool (e.g., GitOps) | Authorized deployment pipeline |
| `governance.example.invalid/service-id` | Service catalog lookup key | Catalog sync from trusted pipeline |
| `governance.example.invalid/owner-team` | Stable team slug | Verified catalog mapping |
| `governance.example.invalid/criticality` | Priority tier for risk policy | Service owner/risk registry |
| `governance.example.invalid/environment` | `sandbox`/`staging`/`prod` | Cluster/environment policy |
| `governance.example.invalid/change-id` | Change approval reference | GitOps/CI run metadata (annotation if long) |
| `governance.example.invalid/control-profile` | Environment control profile | Platform/Security policy catalog |

**The `governance.example.invalid/*` prefixes are only syntactically valid DNS-subdomain examples for Kubernetes label keys**, not an existing DNS service, and must not be assumed to be built-in Kubernetes labels. Labels have length and character-set limits; long strings, URIs/tickets/complex context should go into a catalog or policy-governed annotation rather than being crammed into labels.

### 14.1. Labels/Annotations Do Not Inherently Carry Authority

Labels are useful for search and policy selection, but can be modified by any principal with `update/patch` permissions on the resource unless additionally protected. A client-written annotation like `security-approved=true` **does not prove** Security approval. Enforcement requires:

- validating an authoritative catalog source and valid service ID;
- allowing only authorized roles/deployers to write policy-deciding metadata;
- admission validation/immutable metadata rules or GitOps reconciliation by design;
- auditing identity, change records, and timestamps;
- preventing a label-based exception from automatically bypassing critical policies.

### 14.2. PodSpec Example Recording Metadata for Traceability

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: governance-orders-lab
  namespace: gov002-lab
  labels:
    app.kubernetes.io/name: governance-orders-lab
    app.kubernetes.io/part-of: learning-commerce
    governance.example.invalid/service-id: svc-orders-lab
    governance.example.invalid/owner-team: team-orders-lab
    governance.example.invalid/environment: sandbox
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: governance-orders-lab
  template:
    metadata:
      labels:
        app.kubernetes.io/name: governance-orders-lab
        governance.example.invalid/service-id: svc-orders-lab
        governance.example.invalid/owner-team: team-orders-lab
        governance.example.invalid/environment: sandbox
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: busybox:1.36.1
          command: ["/bin/sh", "-ec"]
          args: ["echo GOV002_LAB_READY; exec sleep 900"]
          resources:
            requests: {cpu: 25m, memory: 16Mi}
            limits: {cpu: 100m, memory: 64Mi}
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

**Note:** labels contain synthetic values to teach traceability and do not prove catalog confirmation. `busybox:1.36.1` is a demo tag, not an image trust pin; real pipelines require immutable digests with verified signature/provenance. The manifest above grants no RBAC permissions and guarantees no network isolation; learners should only apply it in an approved test namespace.

## 15. Distinguishing Declared Metadata from Runtime Data

A manifest may state the correct owner/team, while the Pod actually runs on a different cluster, with a different `imageID`, or modified by a controller.

| Source | What It Can Tell You | What It Has Not Verified |
| --- | --- | --- |
| Repository file | Intended Git revision | Has the cluster applied it accurately? |
| GitOps desired state | Desired version/revision | Is there drift, manual hotfix, or policy mutation? |
| Deployment metadata | Current controller fields | Is there an actual mapping to the service catalog? |
| Pod metadata/`ownerReferences` | Pod instance, parent controller | Owner team/on-call/risk authority |
| Pod `status.containerStatuses[*].imageID` | Actual image reported by CRI | Signature, malware-free status, provenance |
| Registry signature/SBOM | Attested artifact by digest | Which Pod consumes it, service data/risk |
| API audit | Principal calling API and timestamp | Is the principal the accountable owner? |
| `docker inspect` | Image ID, mounts, env/config, container state | Catalog ownership or release approval |
| EDR/Falco logs | Runtime behavior within sensor scope | No events = no compromise? |
| Ticket/exception register | Approval/budget/expiry details | Whether the control is actually enforced |

A useful verification workflow always has at least two directions: **desired → observed** to detect drift; **observed → authoritative owner** to detect unowned workloads. Both directions must include timestamp, scope, and identity.

## 16. Keeping Mapping Keys Accurate When Environments Change

### 16.1. Do Not Use Pod Names as Long-Term Keys

Deployment Pods are routinely replaced during rollouts; Pod name/UID and container ID change, whereas service catalog ID and workload owner remain stable. Do not file a CVE ticket against "Pod abc-xyz" as the final object; use service/environment/controller/digest and attach Pod instances as evidence.

### 16.2. Docker Container Labels Need Context

Docker supports container labels; `--label governance.example.invalid/service-id=...` can be set at creation time. However, CLI-supplied labels carry weak trust: they require an orchestrator/approved provisioning identity and cross-checking against registry metadata.

### 16.3. CronJobs/Jobs and Ephemeral Workloads

For Jobs/CronJobs, Pods may already be gone when a scanner runs. Ownership anchors to **job template, CI pipeline, schedule, namespace, and image digests**, alongside proper API/audit log retention. Do not omit short-lived workloads from the coverage denominator.

### 16.4. Helm, Operators, and CRDs

For chart/operator-generated Deployments, the owner of the CRD/operator is not necessarily the business owner of the generated workload. Link custom resource → generated Deployment/Pod → service catalog, and record controller-generated defaults/admission mutations. Directly deleting or editing operator-managed objects may be reconciled back; patch the source at the right layer.

## 17. Where Is Ownership Anchored in GitOps?

GitOps can be where **desired state** is deployed, yet authority over security requirements must remain separated:

- **Repository reviewer:** approves Kustomize/Helm values, image references, resources/labels, `securityContext`.
- **Service owner:** confirms releases, dependencies, data classification, and risk.
- **Platform owner:** manages namespaces, image registry policy, admission, CNI, and Kubernetes controllers.
- **Security control owner:** manages policy-as-code, mandatory requirements, and how they are tested.
- **CI/GitOps operator:** confirms pipeline identity, signed commits/revisions, approvers, and actual sync results.
- **Auditor/reviewer:** checks evidence, stale/unknown owners, exceptions, and drift.

### 17.1. States to Reconcile

```text
Approved Git commit & catalog service_id
          ↓
Rendered manifests (Helm/Kustomize)
          ↓
Admission decisions + mutation record
          ↓
Deployment/StatefulSet/Job desired spec
          ↓
Actual Pods/containerIDs/imageIDs
          ↓
Runtime/security telemetry & control evidence
          ↓
Owner dashboard: mapping and drift
```

Do not treat `git blame` of the last author as the substantive accountable party. Whoever edited the YAML could be a CI bot, dependency-update automation, or an SRE mitigating an incident.

## 18. Separating Metadata Write Access, Risk Acceptance, and Bypass Authority

A key governance principle is **separation of duties**:

| Permission | Should Belong To | Risk If Combined |
| --- | --- | --- |
| Register service/team owner | Catalog maintainer + service approver | Spoofing a fake owner to dodge risk |
| Commit Deployment | Reviewed App/GitOps contributor | Deploying unreviewed images |
| Sign/promote image | Controlled release automation | Key compromise, self-approval |
| Change admission exemptions | Security/Platform under change control | Disabling all controls |
| Create scoped exceptions | Requester proposes, risk authority approves | User self-writing `exception=true` |
| Revoke credentials | Identity operator with approval/logging | Incident response unable to verify old tokens |
| Modify detection rules | SOC detection team under review | Muting alerts to avoid tickets |
| Verify fix | Independent reviewer or delegated owner | Self-certifying without testing |

System RBAC/ABAC/IAM must reflect these boundaries. **An owner label is governance metadata, not an authorization grant**, and does not replace Kubernetes API server reviews or permissions.

## 19. Ownership State Model and Handoffs

An asset ownership record can follow a state machine:

```mermaid
stateDiagram-v2
  [*] --> PROPOSED
  PROPOSED --> VERIFIED: owner + authoritative source confirmed
  VERIFIED --> ACTIVE: asset deployed/published
  ACTIVE --> REVALIDATE: review due / team changed / drift
  REVALIDATE --> ACTIVE: fresh approval and evidence
  REVALIDATE --> TRANSFER_PENDING: team reorg
  TRANSFER_PENDING --> ACTIVE: new owner accepts
  ACTIVE --> ORPHAN_CANDIDATE: missing/invalid owner
  ORPHAN_CANDIDATE --> ACTIVE: owner found + verified
  ORPHAN_CANDIDATE --> RETIRE_REVIEW: asset not needed
  ACTIVE --> RETIRE_REVIEW: decommission proposed
  RETIRE_REVIEW --> RETIRED: no consumers + cleanup verified
```

These states are an illustrative convention; real implementations must include approval/identity auditing and retention obligations. **Do not delete an actively pulled artifact or a workload still processing data merely because its record transitions to `ORPHAN_CANDIDATE`.** Evaluate blast radius and retention before cleanup.

### 19.1. When a Previous Team Dissolves

1. Inventory image repositories/digests, workloads, Secrets, service accounts, dashboards/alerts, and controls registered under the old team.
2. Identify the current business owner and interim custodian; record an exception if none is immediately found.
3. Transfer ownership via a ticket approved by both parties/authority.
4. Audit CI/registry/namespace/backup/incident route permissions; properly revoke legacy identities.
5. Verify actual running workloads, open remediations, and on-call routing.
6. Never simply overwrite a label using an admin account and declare the handoff complete while catalog/permissions remain stale.

## 20. Managing Image Vulnerabilities: Layered Ownership

When a CVE is reported for a digest:

```text
Scanner finding for OCI digest X
  ├── Base image owner: publishes patched digest Y
  ├── App image publisher: rebuilds X → Z using Y
  ├── Registry/release owner: verifies signature/provenance and promotion
  ├── Workload owners: update desired image ref and rollout Z
  ├── Platform: observes actual Pod imageIDs, admission policy
  └── Security: validates exploitability, exception, SLA and evidence
```

**Do not close a workload finding merely because a new base digest exists.** You must prove each running workload is using the appropriate app build (or has been decommissioned), with valid exceptions and relevant tests.

### 20.1. Risk- and Environment-Linked Remediation SLAs

Illustrative example, **not a mandatory standard**:

| Scenario | Priority Guidance | Accountable Party |
| --- | --- | --- |
| Active exploitation + exposed critical service | Urgent incident response per situation | Incident commander + service owner |
| Critical CVE, exploitable path, and privileged workload | High priority, scope node/secrets | Service/AppSec/Platform |
| High CVE in an uncalled library | Assess context/exploitability, still track remediation | App owner + AppSec |
| Base image CVE affecting hundreds of consumers | Base owner fix + fanout rebuild/rollout tickets | Base owner + service owners |
| False-positive scanner/CVE not applicable | Record evidence and review expiry | Security reviewer + service owner |
| End-of-life image/repository | Migration/decommission per risk | Publisher + consumers |

Figures like "24 hours / 7 days / 30 days" must come from organizational policy and risk tier, not an assumed universal SLA for all CVEs. Regardless of SLA, the owner dashboard must track **first detected time, due date, fix artifact, and actual deployed evidence**.

## 21. SBOM, Licensing, Provenance, and Signing: Each Item Has Its Own Owner

- **SBOM producer:** build/publisher team, responsible for completeness/format and binding to the exact artifact digest.
- **SBOM consumer:** AppSec/scanner service using the SBOM to evaluate CVEs/licenses, checking freshness and mapping.
- **Provenance signer/CI owner:** protects builder identity, keys, attestations, and trusted release workflows.
- **Image release authority:** approves promotion to staging/production, digest pinning, and registry allowlists.
- **License/compliance owner:** reviews usage terms and package origins under legal/organizational policy.
- **Workload owner:** accepts deployments using approved artifacts and patches/rolls out per risk.
- **Control owner:** verifies gates (SBOM required, signature required, provenance subject matched) with tests and evidence.

### 21.1. Checks That Must Never Be Substituted for One Another

"Has an SBOM" does not prove zero CVEs. "Validly signed image" does not prove the signer/builder was authorized. "Green scan" does not prove runtime was unaltered. "Provenance exists" does not prove the Pod actually runs that digest. **Every assertion needs its own oracle and control owner.**

## 22. Workload Identity, Secrets, and Sensitive Data

The service owner may own business data, but granting/revoking cloud/DB/Kubernetes API permissions is a cross-team effort:

| Entity | Who Defines Scope? | Who Operates Mechanism? | Evidence |
| --- | --- | --- | --- |
| Kubernetes ServiceAccount | App service owner + Platform/IAM review | Kubernetes RBAC operator | SA ref, RoleBindings, SubjectAccessReview |
| Cloud workload identity | Service owner states use case | Cloud/IAM security | Role trust policy, token issuance/denial logs |
| Database credential | DB data owner + service owner | DB/Secret vault operator | Issuer rotate/revoke, consumer tests |
| Registry pull identity | Registry/Platform + service owner | Registry/CI operators | Access audit, scope of token |
| TLS/PKI key | PKI policy owner + app owner | CA/mesh/Secrets operators | Certificate issuance/expiry/revocation |
| Backup encryption keys | Data governance + Security | KMS/backup operators | Access logs, rotation and restore tests |

**Do not confuse:** `automountServiceAccountToken: false` disables automatic mounting of the projected Kubernetes API token as configured, **does not** automatically block cloud metadata services/IAM if the node/platform permits them, and does not prove no Secret is injected via `env`/volume. Ownership must cover all major identity paths.

### 22.1. Who Can View a Secret During Investigation?

"Owning" a workload **does not by default grant permission to read all Secret values**. RBAC/approvals, break-glass auditing, data sensitivity, and least privilege still apply. Owner tables/reports only store Secret **references, issuer/role, classification, and expiry**; never print tokens, passwords, or private keys.

## 23. Control Catalog: Every Control Must Have a Lifecycle and Test Results

A standard control inventory record:

```yaml
control_id: CTRL-PSA-001
control_name: restrict_privileged_pods
objective: deny privileged workload submissions
scope:
  environment: sandbox
  namespaces_selected_by: platform_policy_inventory
  node_os: linux
accountable_team_id: team-security-platform
operator_team_id: team-kubernetes-platform
verifier_team_id: team-appsec-review
evidence_owner_team_id: team-security-telemetry
enforcement_point: kubernetes_pod_security_admission
expected_positive_test: restricted-compliant-pod-allowed
expected_negative_test: privileged-pod-denied-by-psa
exception_policy_id: EXCEPTION_POLICY_REFERENCE
last_verified_utc: REPLACE_WITH_REAL_UTC
status: PROPOSED_NOT_PRODUCTION_VERIFIED
```

This is a **governance data template**, not a CRD or compliance certification. `status` in the example belongs to the sample catalog and **is unrelated to this lesson's YAML metadata**. Test evidence on a real cluster must be recorded, distinguishing failures caused by RBAC/webhook timeout/scheduler from a true Pod Security Admission denial.

## 24. Who Owns a NetworkPolicy?

A NetworkPolicy may be authored by an app team, GitOps platform, or network security controller; however, three distinct objectives must be clarified:

1. **Dependency decision:** the service owner knows which DNS, DB, queue, and API endpoints the app must reach.
2. **Policy intent/baseline:** the Network Security owner defines egress/ingress boundaries and exceptions.
3. **Dataplane operation:** the CNI/platform owner ensures plugin enforcement; tracks additive policy semantics, node OS, and dropped flow events.
4. **Validation:** the verifier tests against healthy allowed/denied endpoints and network telemetry.
5. **Incident response:** who has authority to block egress immediately, approve restoration, and retain flow logs.

An existing Kubernetes NetworkPolicy object **does not prove** traffic is denied; positive/negative tests and CNI evidence are required. And one cannot assume "AppSec's deny policy overrides every other allow" because NetworkPolicies are generally **additive**.

## 25. Ownership by Environment and Data: Do Not Copy Approvals

For the same service:

- **Sandbox:** synthetic data, low risk; teams can test PSS/admission and CI policy fixtures.
- **Staging:** tests identity/network partially resembling production without arbitrary use of real secrets/customer exports.
- **Production:** stricter approvals, data classification, rollback/incident playbooks, SLOs, PagerDuty/on-call, retention, and risk signoff.
- **Shared base/cluster components:** system DaemonSets, ingress/CSI/CNI/EDR belong to Platform, not blindly assigned to every application team.
- **Ephemeral CI Jobs:** may run for only minutes yet still require an image owner, pipeline identity, permissions, and logs/retention.

Adding `environment=staging` to a label **does not make a workload actually belong to staging** if the API context is a production cluster. Cross-check cluster identity, namespace policy, GitOps target, and actual node/CRI.


## 26. Inventory Workflow: From Declared Source to Runtime and Back

### 26.1. Forward: Catalog → Build → Runtime

1. Retrieve active service IDs and owner teams from the authorized catalog.
2. Link repositories/build pipelines and published image digests; retain source/builder attestations and registry records.
3. Retrieve desired workload manifests/GitOps targets, namespaces, clusters, and image references.
4. Query actual Kubernetes controllers, Pod UIDs/containerIDs/imageIDs, and current labels/annotations.
5. Join by **service ID + environment scope + approved controller mapping**, not short-lived Pod names.
6. Compare image digests: desired vs observed; classify in-progress rollouts, image index/platform differences, or drift.
7. Join required controls by criticality/data classification; cross-check policy/gate/telemetry evidence.
8. Export unmatched, stale, conflicting owner, or unavailable control cases for review.

### 26.2. Reverse: Runtime → Catalog

1. List all controller-managed workloads/Jobs/DaemonSets in the cluster within inventory permissions.
2. Retain only necessary metadata; **never** dump full Secret objects or container `.env`.
3. Trace Pod → `ownerReferences` → controller/Job/CRD, environment/namespace.
4. Inspect declared `service-id`, but enforce validation against the catalog mapping and trusted source.
5. Workloads lacking a mapping or with an invalid owner = **`ORPHAN_CANDIDATE`**; do not auto-delete.
6. Image digests not belonging to an approved publisher or lacking provenance = **`ARTIFACT_UNVERIFIED`**.
7. Controls lacking an owner/telemetry or with an expired exemption = **`CONTROL_GAP`**.
8. Open tickets with evidence (IDs/timestamps), temporary alert routing, and an approver to resolve.

**A forward-only inventory misses shadow workloads. A reverse-only inventory may miss undeployed registry images or completed CI Jobs.** Use both with consistent snapshot timestamps.

## 27. Matrix of Missing, Incorrect, and Conflicting Owner Scenarios

| Scenario | Symptom | Appropriate Response |
| --- | --- | --- |
| Missing `service-id` | Deployment has no label | Cross-check GitOps/catalog; if unclear, `ORPHAN_CANDIDATE` |
| Non-existent `service-id` | Label points to deleted ID | Block promotion per policy if applicable; escalate |
| `owner-team` mismatches catalog | Manifest declares `team-B`, catalog lists `team-A` | Do not pick one arbitrarily; review change/provenance |
| Owner team exists without on-call | Alert route empty/stale | Establish temporary routing + transfer ticket |
| Base image owner exists, app team gone | Artifact builds, runtime lacks CVE owner | Reassign app ownership before marking "remediated" |
| Multiple service IDs on one image | Shared library/base image | Shared publisher owner + separate consumer owners |
| Co-owners without an A | Ticket "ping-pong" | Organization designates one Accountable per decision |
| User adds `approved=true` | Self-declared exception | Reject; require verified risk authority |
| Audit principal is a bot | CI bot patches Deployment | Trace change approval/GitOps; do not assign bot as owner |
| Pod UID changes after rollout | Controller creates new Pod | Link to service/controller, retain historical UIDs |
| Control owner unaware sensor failed | No events yet green dashboard | Fail coverage; control owner and operator investigate |
| Team hands off yet old permissions persist | Updated GitOps/catalog, stale RBAC/registry | Revoke/rotate old grants and verify effective permissions |

**Prioritize severity by consequence:** an orphan production Pod holding Secrets and open egress matters more than an undeployed demo image. Do not replace data classification and exposure assessment with a single score.

## 28. Control Exceptions: Without an Owner There Is No Valid Risk Acceptance

An exception request needs:

```yaml
exception_id: EX-GOV002-LAB-001
requested_by_team: team-orders-lab
scope:
  environment: sandbox
  service_id: svc-orders-lab
  control_id: CTRL-IMG-001
  workload_ref: governance-orders-lab
reason: TEST_ONLY_FOR_DOCUMENTATION
risk_assessment_ref: RISK-TICKET-REFERENCE
compensating_controls:
  - dedicated_lab_no_prod_network
  - time_bounded_review
approver_role: authorized-security-risk-owner
approval_record: PENDING_APPROVAL
expires_utc: REPLACE_WITH_APPROVED_TIME
verification_owner_team: team-appsec-review
state: PROPOSED_NOT_APPROVED
```

This is a synthetic request and **does not itself bypass** any control. A valid exception must identify the waived control, narrow scope to image digest/workload/namespace/environment, and data impact; never use cluster-wide wildcards. Expiration must be **enforced/monitored by the system**, not merely written as a date in a ticket.

### 28.1. Exception Lifecycle

1. Asset owner proposes and states why immediate remediation is not possible.
2. Control owner evaluates impact and compensating controls.
3. Authorized risk acceptance authority approves or rejects.
4. Platform enforces the exception within the scope **matching approval**, stored in a trusted source.
5. CI/admission/sensors record evidence of the rule, exception ID, and affected resources.
6. Monitor expiry, reminders, and remediation requirements.
7. Revoke the exception when the fix is complete or expired; negative tests prove the policy denies again.
8. Audit every renewal and decision owner.

**Caution:** policy exceptions can be exploited as a "backdoor" if a service owner can freely create/modify labels that trigger bypasses. Validation must verify identity/approval provenance, not just label names.

## 29. Modeling Verification Obligations by Criticality

A production workload storing PII, a sandbox app using synthetic data, and an ephemeral CI Job do not need the same detailed checklist, yet **all require an owner**.

| Risk Attribute | Control Requirement Change | Example Evidence |
| --- | --- | --- |
| Internet exposure | Stricter ingress/egress, runtime detections, WAF/API auth | Route inventory + E2E allow/deny |
| Production data | Secret/DB/backup encryption, data access, retention | IAM reviews, restore/rotation logs |
| Privileged/host access | Deeper threat boundary and node scope review | Admission review, node policy/sandbox evidence |
| Shared base image | Fanout CVE patching and consumer inventory | Digest graph, rebuild/rollout status |
| Runtime critical SLO | Canary, incident route, backup owner | Readiness/availability, recovery drills |
| Regulated data | Privacy/legal/control reporting and access minimization | Approval/retention attestation |
| Short-lived Job | CI/pipeline ownership, logs/artifact retention | Source commit, job UID, audit evidence |
| Deprecated workload | Decommission, identity revocation, and archive proof | Cleanup/owner signoff |

Do not hardcode `criticality=HIGH` inside the Pod itself to self-grant exceptions or lower controls; classification must come from an approved catalog/risk authority.

## 30. Reconciliation Workflow When Drift Is Detected

Drift can include:

- desired image digest differs from actual Pod `imageID`;
- owner label on Pod differs from Deployment template or catalog;
- ServiceAccount/RoleBinding or egress policy broader than baseline;
- control disabled or exception expired;
- registry publisher/release identity changed without approval;
- new controller spawned in the cluster missing from the GitOps registry.

### 30.1. Drift Classification

| Type | Example | Action |
| --- | --- | --- |
| **Expected transient** | RollingUpdate with Pods running old/new digests within approved window | Track deadline; do not raise permanent errors |
| **Data formatting** | Team slug label changed via ticketed transfer | Sync catalog + manifests, record version |
| **Configuration drift** | Manual human patch unknown to GitOps | Diff, revert/approve per policy |
| **Unauthorized change** | Image/SA/policy differs from desired with no audit approval | Containment/incident triage if high risk |
| **Stale owner** | On-call route no longer maps to a valid team | Governance escalation |
| **Telemetry gap** | Sensor drops events or control evidence stale | Do not PASS; control owner/operator investigates |

Do not automatically roll back a Pod while volatile evidence remains or if GitOps desired state is also compromised; coordinate with IR. A drift detector **should not** have default permission to delete production workloads.

## 31. Organizing CVE and Security Incident Response via the Ownership Graph

During an incident:

```text
Alert: suspicious process on Pod UID P
    ↓
P → owner ReplicaSet R → Deployment D → service ID S
    ↓
S → accountable owner team + oncall route
    ↓
Pod actual imageID I → OCI digest + image publisher
    ↓
S/I → required controls + exemptions + status
    ↓
Incident commander coordinates app, platform, IAM, SOC
    ↓
Preserve → contain → remediate → validate → evidence → CAPA
```

**Note:** Pod `ownerReferences` may disappear if the Pod is deleted/GC'd; maintain historical inventory with appropriate retention. The API audit principal or EDR user is not automatically the service owner. If the endpoint holds credentials, include the Identity owner/Secret issuer in the graph to determine who revokes tokens, not just who restarts the Deployment.

### 31.1. Urgent Orphan Handling Rule

If an unowned workload is found using `hostPath`/`privileged`, broad tokens, an unfamiliar image, or customer data, do not assign it to a random team. Escalate to the incident commander and platform on-call by urgency, preserving Pod UID/container ID/image digest/audit evidence before containment if safe. Ownership transfer and compromise investigation are related yet separate workflows.

## 32. Useful Security Governance KPIs

| Metric | Conceptual Calculation | Easy to Game By |
| --- | --- | --- |
| Image ownership coverage | Verified active artifact digests / total active digests | Counting tags instead of digests; omitting undeployed images |
| Workload ownership coverage | Verified service mappings / active workloads | Skipping CronJobs/daemons/short-lived Jobs |
| Control ownership coverage | Controls with A/R/verifier/evidence route / mandatory controls | Counting controls that only have a YAML author |
| On-call coverage | Active services with tested routes / total | Team slug exists while pager is dead |
| Orphan dwell time | Time from orphan detection to accepted owner | Auto-assigning platform and marking done |
| Stale owner rate | Owner records past review/invalid | Failing to check actual effective permissions |
| Image CVE remediation lead time | First detection until **actual workload** runs fixed image | Closing ticket when base image is pushed |
| Exception overdue rate | Expired exceptions where control is not yet restored | Writing expiry in a file without enforcing it |
| Policy test coverage | Verified allow+deny cases / required control cases | Treating schema/RBAC deny as policy PASS |
| Signature/provenance coverage | Actual deployed digests verified / all deployed | Checking only build-stage tags |
| Drift resolution time | Detection to restored approved state | Failing to separate transient rollouts |
| Evidence freshness | Most recent verification of control evidence | Treating six-month-old data as PASS |

Every metric requires an owner, numerator/denominator, and sampling window. **Never claim 100% coverage** when checking only already-labeled workloads, because unlabeled workloads are precisely what gets missed.

## 33. Periodic Review and Effectiveness Verification Process

A governance cycle can follow:

1. Inventory active images and observed workloads by cluster/environment.
2. Reconcile the authoritative service/control catalog; record version and snapshot timestamp.
3. Verify owner teams still exist, on-call routes work, pending transfers, and expiring exceptions.
4. Run CI policy unit tests; run admission dry-runs for positive/negative fixtures on a lab cluster.
5. Check runtime CNI/PSA/RBAC/Secret/EDR evidence by control scope.
6. Assign findings with owner/priority/deadline; do not merely publish a dashboard.
7. Review closure evidence: actual image digest, control behavior, owner acceptance.
8. Retain audit trail and data retention, with redacted outputs for shared dashboards.
9. Update playbooks after incident postmortems and infrastructure/runtime version changes.
10. Respect risk/rate limits rather than scheduling every check during peak business hours.

**The control owner is accountable for ensuring the control is tested**; the operator supplies logs/metrics, the service owner coordinates workload fixes, and an independent reviewer verifies results when risk is high.

## 34. Lab Preparation: No Secrets or Production Clusters Required

Labs A–I below use **synthetic** team/service/control IDs, non-sensitive data, and BusyBox images strictly for illustration. Do not create ClusterRoles/admission webhooks or privileged Pods. There are two tracks:

- **Offline/Docker:** practice synthetic metadata inventory and read-only/benign commands on an isolated Docker host with `--network none`.
- **Kubernetes:** use only a learner-owned namespace on an authorized **dedicated test cluster** with Pod Security Admission Restricted and Linux workers; server dry-run commands help review policies when admission is present.

### 34.1. Mandatory Preflight

```bash
# Docker: use only an authorized test daemon/VM.
docker context show
docker version
docker info --format '{{.OSType}} {{.ServerVersion}}'

# Kubernetes: if a dedicated lab cluster is available.
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
kubectl get nodes -L kubernetes.io/os
```

If the context points to a production/shared cluster, or permissions and ownership are unverified, **stop before running any create/delete commands**. Do not add yourself to the `docker` group or request `cluster-admin` to bypass policy. Image pulls from a registry are performed by the Docker daemon/kubelet, separate from container egress under `--network none`.

### 34.2. Test Results Must Include Full Status Taxonomy

| Result | Meaning |
| --- | --- |
| **PASS** | Oracle matches, owner/asset/control mapping has evidence |
| **FAIL** | Behavior contradicts expectation in a verified environment |
| **NOT_RUN** | Missing test cluster, permission, tool, or approved image |
| **INCONCLUSIVE** | RBAC/schema/network/driver error unrelated to target; insufficient attribution |
| **UNVERIFIED_OWNER** | Declared owner not yet linked to authoritative catalog |
| **ORPHAN_CANDIDATE** | Missing/conflicting owner needing review; not yet concluded completely unowned |
| **CLEANUP_PENDING** | Evidence collected, but lab resources remain to be cleaned up |

Do not turn `NOT_RUN` into PASS simply because command documentation exists. For production, results require a risk authority evaluating scope rather than a small lab example.


## 35. Lab A — Creating a Verifiable Owner Catalog and Synthetic Data

**Objective:** a single clear owner-team mapping source for tests; strictly no personal names, client secrets, or production data.

On the learner machine, create `gov002-catalog.json`:

```json
{
  "catalog": {
    "teams": {
      "team-orders-lab": {
        "active": true,
        "oncall_route_id": "pager-sandbox-orders"
      },
      "team-platform-lab": {
        "active": true,
        "oncall_route_id": "pager-sandbox-platform"
      }
    },
    "services": {
      "svc-orders-lab": {
        "owner_team_id": "team-orders-lab",
        "environment": "sandbox",
        "status": "ACTIVE",
        "criticality": "LOW_LAB",
        "required_controls": [
          "CTRL-IMG-001",
          "CTRL-PSA-001",
          "CTRL-RBAC-001"
        ]
      }
    },
    "controls": {
      "CTRL-IMG-001": {
        "owner_team_id": "team-platform-lab",
        "evidence_required": "verified-image-digest"
      },
      "CTRL-PSA-001": {
        "owner_team_id": "team-platform-lab",
        "evidence_required": "admission-good-and-bad-test"
      },
      "CTRL-RBAC-001": {
        "owner_team_id": "team-platform-lab",
        "evidence_required": "effective-permission-review"
      }
    }
  }
}
```

**Definitions:** `services` lists valid service IDs; `teams[*].active` determines whether a team still accepts responsibility; `controls` links to owners and required evidence. This is **strictly a synthetic catalog**, does not become an authoritative production catalog, and `pager-sandbox-*` routes do not point to any real paging system.

### 35.1. Catalog Test Cases

| Case | Input | Expected |
| --- | --- | --- |
| CAT-P-01 | `svc-orders-lab` → `team-orders-lab` | `VALID_MAPPING` |
| CAT-N-01 | Service absent from `services` | `UNKNOWN_SERVICE` |
| CAT-N-02 | Service exists, owner label differs from catalog | `OWNER_MISMATCH` |
| CAT-N-03 | Owner team `active=false` | `STALE_OWNER`, handoff required |
| CAT-B-01 | Service has owner but no oncall route | `INCOMPLETE_CONTACT` |
| CAT-B-02 | Control ID has no owner | `CONTROL_GAP` |
| CAT-B-03 | Consumer workload lacks image provenance | `UNVERIFIED_ARTIFACT` |

N/B cases must be tested with matching fixtures; the declared table is only a **test oracle**, not observed output. For reproducibility, version-control schemas/cases securely and never store credentials in test data.

## 36. Lab B — Offline Docker: Container Tagged with Service/Team Metadata

**Run only on an approved dedicated lab Docker host/VM.** The container has no network, mounts no host paths, and holds no real credentials. BusyBox is used in the example; daemon image pulls may still require a registry/mirror and occur **outside the container**.

### 36.1. Create Lab Object with Owner Labels

```bash
# Verify context before creating.
docker context show
docker info --format '{{.OSType}} {{.ServerVersion}}'

# Only if gov002-owner-demo does not already belong to another container.
docker run -d \
  --name gov002-owner-demo \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --read-only \
  --pids-limit 32 \
  --memory 128m \
  --cpus 0.5 \
  --label governance.example.invalid/service-id=svc-orders-lab \
  --label governance.example.invalid/owner-team=team-orders-lab \
  --label governance.example.invalid/environment=sandbox \
  busybox:1.36.1 \
  sh -c 'echo GOV002_OWNER_DEMO_READY; exec sleep 900'
```

**Expected:** container running in the lab Docker context, `--network none`, UID 10001, and labels persisted by the Docker engine. No shell command executed from external sources, no listening/public ports created.

### 36.2. Read Runtime Metadata and Separate Claims from Verification

```bash
docker ps --no-trunc --filter name=gov002-owner-demo

docker inspect --format '{{.Id}} {{.Image}} {{.State.Status}}' \
  gov002-owner-demo

docker inspect --format '{{index .Config.Labels "governance.example.invalid/service-id"}}' \
  gov002-owner-demo

docker inspect --format '{{index .Config.Labels "governance.example.invalid/owner-team"}}' \
  gov002-owner-demo

docker logs --timestamps gov002-owner-demo
```

**Expected:** `svc-orders-lab`, `team-orders-lab`, and marker `GOV002_OWNER_DEMO_READY`. Checking `gov002-catalog.json` confirms this mapping is valid **within the sample dataset**.

**Not yet proven:** that the container creator was authorized; that owner labels were not tampered with; that the image is signed; or that the owner has a real on-call route. When policy requires trust, metadata must be written by an authorized deployment pipeline and reconciled against the service catalog.

## 37. Lab C — Docker: Checking Actual Image and Publisher Responsibility

Also read the image object ID and repository metadata on the lab Docker daemon:

```bash
docker inspect --format '{{.Image}}' gov002-owner-demo

docker image inspect busybox:1.36.1 \
  --format '{{.Id}} {{json .RepoDigests}}'
```

**Points to record in the report:**

- The declared container image reference is `busybox:1.36.1` in the learning command; this is a **mutable tag**, not a production trust source.
- Docker's Image ID is a daemon-local object; `RepoDigests`, if populated, can link to a registry manifest digest, though format/availability depends on daemon/cache.
- Team `team-orders-lab` in the lab catalog is the **consumer workload owner**; not the official owner of the upstream BusyBox image.
- If the image release policy mandates digest/signer/provenance, this lab satisfies only the **owner metadata example**, not the image-trust gate. Record `ARTIFACT_UNVERIFIED_FOR_PRODUCTION`.
- Never infer license, CVE status, builder identity, or signing approval solely from `docker image inspect`.

### 37.1. Do Not Use Docker Labels as Evidence of Strong Authorization

Any Docker CLI caller can set arbitrary container labels if they control the daemon. **Never grant Docker socket access to learners on a production host.** A self-declared owner field is not an ACL and grants no permission to patch or revoke secrets.

## 38. Lab D — Negative Owner Test Matrix Without Creating Malicious Workloads

You do not need to modify running containers or escalate privileges to test negative cases. Use **three short JSON files** on the learner machine as inputs to the validator in Lab H:

| Case | Test Labels or Catalog Data | Expected |
| --- | --- | --- |
| OWNER-P-01 | `service=svc-orders-lab`, `team=team-orders-lab` | 0 policy denials |
| OWNER-N-01 | Missing `service-id` | Deny missing service ID |
| OWNER-N-02 | `service=svc-unknown-lab` | Deny unknown service |
| OWNER-N-03 | Valid service, `team=team-other-lab` | Deny owner mismatch |
| OWNER-B-01 | Owner team valid but missing contact | Review contact evidence (outside sample rule) |
| OWNER-B-02 | Mutable image tag, missing digest | Fails separate image-trust gate |
| OWNER-B-03 | Team label matches but lacks approved GitOps mapping | `SELF_DECLARED_UNVERIFIED`, not governance PASS |

**Do not** equate "0 denials from the owner validator" with a secure application. It only proves the **owner metadata conditions** modeled by that validator; `securityContext`, image trust, runtime privileges, RBAC, egress, CVEs, and data privacy require separate controls.

## 39. Lab E — Kubernetes: Restricted Namespace and Owned Deployment

**Only on a dedicated Kubernetes lab cluster with Linux workers**, in a new learner-owned namespace. Do not use a shared production cluster or edit others' namespaces.

### 39.1. Preflight and Namespace

```bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces

kubectl create namespace gov002-lab

kubectl label namespace gov002-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl auth can-i create deployments.apps -n gov002-lab
kubectl auth can-i get pods -n gov002-lab
```

If a namespace with that name already exists, **do not alter its labels or delete it**; pick a new name and update all manifests/commands. In production, pin a tested Pod Security Standards version rather than using `latest` as a cluster-wide policy standard.

### 39.2. Positive Fixture

Save the sample Deployment from Section 14 to `gov002-good.yaml` on the learner machine, keeping namespace `gov002-lab` and the synthetic service/team IDs. It contains no Secrets, `hostPath`, privileged containers, or network listeners.

```bash
kubectl apply --dry-run=server -f gov002-good.yaml

# Apply for real only in the dedicated lab namespace after dry-run passes.
kubectl apply -f gov002-good.yaml

kubectl -n gov002-lab rollout status \
  deployment/governance-orders-lab --timeout=120s

kubectl -n gov002-lab get deployment governance-orders-lab -o wide
kubectl -n gov002-lab get pods \
  -l app.kubernetes.io/name=governance-orders-lab -o wide
```

**Expected:** the API server accepts the Restricted manifest and the Deployment has one Ready Pod; the workload emits the marker text and holds the process briefly. When `sleep 900` finishes, the Deployment may restart the container under default policy, affecting observed state. If image pull/scheduling/quota or custom admission fails, classify accurately and **do not lower PSS**.

### 39.3. Reading IDs and Metadata to Correlate

```bash
kubectl -n gov002-lab get deployment governance-orders-lab \
  -o jsonpath='{.metadata.uid}{"\n"}{.metadata.labels.governance\.example\.invalid/service-id}{"\n"}'
```

**JSONPath note:** Kubernetes extended JSONPath for keys containing `.` or `/` requires escaping compatible with your shell/client version. If the expression above errors or returns empty, **do not conclude the label is missing**; safely retrieve all labels instead:

```bash
kubectl -n gov002-lab get deployment governance-orders-lab \
  -o jsonpath='{.metadata.labels}{"\n"}'

kubectl -n gov002-lab get pods \
  -l app.kubernetes.io/name=governance-orders-lab -o json
```

Raw Pod JSON may contain sensitive fields in real environments. This lab uses synthetic metadata only; production requires redaction and access control.

## 40. Lab F — Distinguishing Controller `ownerReferences` from Team Ownership

### 40.1. Tracing Pod → ReplicaSet

```bash
kubectl -n gov002-lab get pods \
  -l app.kubernetes.io/name=governance-orders-lab \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,OWNER_KIND:.metadata.ownerReferences[0].kind,OWNER_NAME:.metadata.ownerReferences[0].name,IMAGE:.status.containerStatuses[0].imageID'

kubectl -n gov002-lab get replicasets \
  -l app.kubernetes.io/name=governance-orders-lab \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,OWNER_KIND:.metadata.ownerReferences[0].kind,OWNER_NAME:.metadata.ownerReferences[0].name'
```

**Expected:** the Pod typically has `ownerReferences` pointing to the ReplicaSet, and the ReplicaSet points to the Deployment. The `ownerReferences` field here **does not** show `team-orders-lab`; it is a Kubernetes controller/GC relationship. Fields may be null if the workload is not yet created or under a different cluster policy/operator; do not fabricate missing data.

### 40.2. Linking Service Owner to Actual Image

```bash
kubectl -n gov002-lab get deployment governance-orders-lab \
  -o jsonpath='{.spec.template.spec.containers[*].name}{"\n"}{.spec.template.spec.containers[*].image}{"\n"}'

kubectl -n gov002-lab get pods \
  -l app.kubernetes.io/name=governance-orders-lab \
  -o jsonpath='{range .items[*]}{.metadata.uid}{"\t"}{.status.containerStatuses[0].containerID}{"\t"}{.status.containerStatuses[0].imageID}{"\n"}{end}'
```

**Expected:** read the desired image from the Pod template, actual `imageID` from Pod status, and Pod UID/container ID to trace versions. Actual `imageID` may differ in representation from the upstream image digest; inspect source registry/CRI format before concluding drift.

### 40.3. Do Not Use Pod Names to Conclude Permanent Ownership

A Deployment rollout or Job restart can create new Pod UIDs. Across changes, keep the service catalog ID and controller relationship as the service key; Pod UIDs/container IDs are point-in-time evidence. Never mark a ticket "CVE fixed" merely because the old Pod was deleted: check the actual digest of the new Pods.

## 41. Lab G — Negative Ownership Fixture: Validate Only, Do Not Deploy

If **no custom ownership admission policy is deployed**, Kubernetes has no built-in rule requiring `governance.example.invalid/owner-team`. Therefore:

- Missing owner **may still ALLOW** on server dry-run, even with namespace PSS Restricted enforced.
- If denied, read the exact reason: RBAC, PSA, signature webhook, custom ownership policy, quota, or schema.
- Do not count "denied for any reason" as an ownership validation PASS.
- Governance rules must be enforced by a CI policy gate or a ValidatingAdmissionPolicy/webhook/Policy Engine **approved by the operator**; this lesson does not ask you to alter cluster admission.

Sample fixture missing an owner, **server dry-run only**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: gov002-missing-owner
  namespace: gov002-lab
  labels:
    app: gov002-missing-owner
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "echo DRY_RUN_ONLY"]
      resources:
        requests: {cpu: 25m, memory: 16Mi}
        limits: {cpu: 100m, memory: 64Mi}
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Save as `gov002-missing-owner.yaml` and run:

```bash
kubectl apply --dry-run=server -f gov002-missing-owner.yaml
```

**Conditional expectation:** if an ownership admission rule requiring an owner is present, it must DENY with that exact rule; if no such rule is installed, ACCEPT does not indicate a PSS bug. **Never actually apply** this negative fixture. Record `INCONCLUSIVE` if the webhook/RBAC source is unclear.

### 41.1. Negative PSS Control Is a **Different** Test

A privileged Pod will be rejected by PSS Restricted when enforce is configured properly. That only proves the **privilege control**, not owner mapping verification. Do not mix policy IDs or conclude "owner metadata protected" from a PSA denial alone.


## 42. Lab H — Testing Ownership Policy-as-Code with OPA/Rego v1

**Objective:** validate Kubernetes object metadata against the **synthetic** service catalog and reject missing/non-existent service IDs, team mismatches, or inactive teams. This is an **offline** lab and does not modify cluster admission controllers.

**Prerequisite:** OPA CLI approved by the platform/learning unit, supporting `import rego.v1`. Do not download binaries from unknown URLs, do not elevate host privileges, and do not execute policy code from untrusted sources. The Rego files below are examples learners create in their own directories; workers **must not create extra files in the repository**.

### 42.1. Source Data

Use `gov002-catalog.json` from Section 35. Because the JSON contains the root object `catalog`, when running `opa eval -d gov002-catalog.json`, data is accessed via `data.catalog.services` and `data.catalog.teams`.

### 42.2. Rule File `ownership.rego`

```rego
package gov.ownership

import rego.v1

labels := object.get(object.get(input, "metadata", {}), "labels", {})

service_id := object.get(labels, "governance.example.invalid/service-id", "")

declared_team := object.get(labels, "governance.example.invalid/owner-team", "")

deny contains msg if {
  service_id == ""
  msg := "MISSING_SERVICE_ID"
}

deny contains msg if {
  service_id != ""
  object.get(data.catalog.services, service_id, null) == null
  msg := sprintf("UNKNOWN_SERVICE_ID:%s", [service_id])
}

deny contains msg if {
  service_id != ""
  record := object.get(data.catalog.services, service_id, null)
  record != null
  declared_team != record.owner_team_id
  msg := sprintf("OWNER_MISMATCH:expected=%s", [record.owner_team_id])
}

deny contains msg if {
  service_id != ""
  record := object.get(data.catalog.services, service_id, null)
  record != null
  team := object.get(data.catalog.teams, record.owner_team_id, null)
  team == null
  msg := "OWNER_TEAM_NOT_IN_CATALOG"
}

deny contains msg if {
  service_id != ""
  record := object.get(data.catalog.services, service_id, null)
  record != null
  team := object.get(data.catalog.teams, record.owner_team_id, null)
  team != null
  team.active != true
  msg := "OWNER_TEAM_INACTIVE"
}
```

**Read the scope accurately:** this rule checks only **Kubernetes object `metadata.labels`**, and does not itself verify Kubernetes `ownerReferences`, image signatures, caller identity, ServiceAccount rights, exception approvals, or data classification. An object with valid labels could still be created by an unauthorized actor; separate CI/GitOps trust, RBAC, and admission identity validation are required.

### 42.3. Rego Unit Tests

Create `ownership_test.rego` in the lab directory:

```rego
package gov.ownership

import rego.v1

test_good_mapping if {
  count(deny with input as {
    "metadata": {
      "labels": {
        "governance.example.invalid/service-id": "svc-orders-lab",
        "governance.example.invalid/owner-team": "team-orders-lab"
      }
    }
  }) == 0
}

test_missing_service_id if {
  count(deny with input as {
    "metadata": {
      "labels": {
        "governance.example.invalid/owner-team": "team-orders-lab"
      }
    }
  }) > 0
}

test_unknown_service if {
  count(deny with input as {
    "metadata": {
      "labels": {
        "governance.example.invalid/service-id": "svc-unknown-lab",
        "governance.example.invalid/owner-team": "team-orders-lab"
      }
    }
  }) > 0
}

test_mismatched_team if {
  count(deny with input as {
    "metadata": {
      "labels": {
        "governance.example.invalid/service-id": "svc-orders-lab",
        "governance.example.invalid/owner-team": "team-other-lab"
      }
    }
  }) > 0
}
```

Run on the learner machine **if an approved OPA CLI is already installed**:

```bash
opa version
opa fmt --list ownership.rego ownership_test.rego
opa test ownership.rego ownership_test.rego gov002-catalog.json -v
```

**Conditional expectation:** parser/Rego versions must match; all four unit tests PASS against the sample catalog. If `opa fmt --list` reports formatting issues, run `opa fmt` under code review inside the lab directory; do not format production control files. If an older OPA version does not support `rego.v1`, record **`NOT_RUN`/`INCONCLUSIVE`** and use an operator-approved version rather than rewriting v1 policy into unfamiliar semantics.

### 42.4. Self-Checking Actual Decisions

Create `gov002-good-input.json` with valid labels, and `gov002-bad-input.json` with missing or mismatched owner labels. Good input example:

```json
{
  "kind": "Deployment",
  "metadata": {
    "name": "governance-orders-lab",
    "namespace": "gov002-lab",
    "labels": {
      "governance.example.invalid/service-id": "svc-orders-lab",
      "governance.example.invalid/owner-team": "team-orders-lab"
    }
  }
}
```

Test:

```bash
opa eval --format pretty \
  --data ownership.rego \
  --data gov002-catalog.json \
  --input gov002-good-input.json \
  'data.gov.ownership.deny'
```

**Expected:** an empty `deny` set for the good input. A missing service ID case should return `MISSING_SERVICE_ID`; an owner mismatch should return `OWNER_MISMATCH`. Never use `opa eval` with an empty deny set as evidence that live Kubernetes admission policy is enabled: this is an **offline decision**.

### 42.5. When Promoting the Rule to CI/Admission

Additional checks needed:

- Rendered manifests after Helm/Kustomize/mutation, not just unrendered template files.
- Catalog integrity: CI reads read-only from an approved source; prevent a PR from editing both the owner mapping and the rule to self-bypass.
- Workflow identity/provenance, branch protection, approvals, and environment scope.
- Reading owner from both the Pod template **and** controller metadata; the sample rule inspects only `input.metadata.labels`.
- Emitting error/denial codes from the right policy without conflating PSA/RBAC denials.
- Handling cluster-scoped or generated resources, init/sidecar image owners, and controller mappings.
- Failure mode when the catalog is unavailable: fail-open vs fail-closed per risk approval, monitoring drift.
- Exceptions with TTL/approvers and separate regression tests; disallow client-supplied `ignore-owner=true`.

**Do not deploy the sample rule directly as a cluster-wide validating webhook.** It does not yet cover authorization, controller relationships, catalog availability, or real-world exceptions.

## 43. Lab I — Verifying Permissions and Owner-Related Control State

Below are **read-only** commands to show which security context and namespace policy a workload uses, without reading Kubernetes Secrets:

```bash
kubectl -n gov002-lab get deployment governance-orders-lab \
  -o jsonpath='{.spec.template.spec.securityContext.runAsUser}{"\n"}{.spec.template.spec.securityContext.seccompProfile.type}{"\n"}'

kubectl -n gov002-lab get deployment governance-orders-lab \
  -o jsonpath='{.spec.template.spec.containers[0].securityContext.allowPrivilegeEscalation}{"\n"}{.spec.template.spec.containers[0].securityContext.capabilities.drop}{"\n"}'

kubectl get namespace gov002-lab --show-labels

kubectl auth can-i get secrets -n gov002-lab
kubectl auth can-i create pods/exec -n gov002-lab
```

**Expected:** the sample manifest declares UID 10001, seccomp `RuntimeDefault`, APE `false`, drop `ALL`. The last two `kubectl auth can-i` commands check the **current caller's permissions**, not the permissions of the ServiceAccount used by the Pod. `automountServiceAccountToken: false` does not itself prove cloud metadata/IAM is unreachable.

The control inventory must map:

- PSA rules/namespace labels → `CTRL-PSA-001` → control owner and operator;
- RBAC/SA effective permissions → `CTRL-RBAC-001` → IAM/Platform owner;
- Actual `imageID`/signed digest → `CTRL-IMG-001` → Publisher/Supply-chain owner;
- Runtime telemetry/CNI/Secret policies → corresponding control IDs if deployed in the system.

**Do not mark PASS** for image signature, CNI egress, or runtime detection from PodSpec alone. Each control requires evidence from its own enforcement point with version/scope.

## 44. Building Ownership Evidence and Integrity Checks

### 44.1. Minimum Evidence Package

On an authorized learner/unit machine; all data in this lesson is synthetic:

```bash
umask 077
CASE_DIR="$HOME/gov002-owner-evidence"
mkdir -p "$CASE_DIR"
chmod 700 "$CASE_DIR"

date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > "$CASE_DIR/collection-start-utc.txt"

docker context show > "$CASE_DIR/docker-context.txt"
docker inspect gov002-owner-demo \
  > "$CASE_DIR/docker-inspect.raw.json"

kubectl config current-context > "$CASE_DIR/kube-context.txt"
kubectl -n gov002-lab get deployment governance-orders-lab \
  -o json > "$CASE_DIR/deployment.raw.json"

kubectl -n gov002-lab get pods \
  -l app.kubernetes.io/name=governance-orders-lab \
  -o json > "$CASE_DIR/pods.raw.json"

kubectl get namespace gov002-lab -o json \
  > "$CASE_DIR/namespace.raw.json"

date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > "$CASE_DIR/collection-end-utc.txt"
```

**Condition:** run only the Docker or Kubernetes parts actually practiced and authorized for viewing. If an environment does not exist, record `NOT_RUN`; never mix synthetic outputs into a package and claim completeness. Raw inspect/Pod JSON on real systems may contain sensitive Env/Secret references/metadata — store in an encrypted, access-controlled evidence store and redact shared copies.

### 44.2. Hash Index

```bash
(
  cd "$CASE_DIR" || exit 1
  find . -type f ! -name SHA256SUMS \
    -exec sha256sum {} \; | LC_ALL=C sort > SHA256SUMS
  sha256sum --check SHA256SUMS
)
```

**Expected:** artifacts return `OK`. SHA-256 checks bytes against checksums after collection, yet does not itself prove the source/controller is accurate or the collector identity was authorized. Record case/run ID, UTC timestamps, operator, tool versions, catalog revision, policy version, **which control each evidence item belongs to**, and gaps.

### 44.3. Evidence Mapping Example

```text
RUN_ID: GOV002-LAB-EXAMPLE
ENVIRONMENT: dedicated-sandbox
CATALOG_REVISION: STATIC_SYNTHETIC_V1
SERVICE_ID: svc-orders-lab
DECLARED_OWNER_TEAM: team-orders-lab
OWNER_VERIFICATION: MATCHED_SYNTHETIC_CATALOG
WORKLOAD_CONTROLLER: Deployment/governance-orders-lab
CONTROLLER_UID: OBSERVED_FROM_K8S
POD_UIDS: OBSERVED_FROM_K8S
CONTAINER_IDS: OBSERVED_FROM_RUNTIME
IMAGE_ID_DIGESTS: OBSERVED_FROM_RUNTIME
IMAGE_PUBLISHER: NOT_VERIFIED_IN_THIS_LAB
CONTROLS:
  CTRL-PSA-001: ADMISSION_ONLY_IF_VERIFIED
  CTRL-RBAC-001: PRINCIPAL_SCOPE_MUST_BE_IDENTIFIED
  CTRL-IMG-001: NOT_RUN_UNLESS_DIGEST_SIGNER_VERIFIED
RUNTIME_NETWORK_MONITORING: NOT_RUN_UNLESS_SENSOR_DATA_EXISTS
EVIDENCE_HASH_INDEX: SHA256SUMS
REVIEWER_AND_TIMESTAMP: TO_BE_FILLED_BY_OPERATOR
```

**Do not modify original evidence after hashing.** When new files are added, create a new manifest/index revision to preserve chain of custody rather than silently overwriting the sealed copy.


## 45. Lab J — Owner-Scoped Cleanup Without Broad Delete Commands

**Do not clean up before collecting and hashing evidence.** Final deletion applies only to resources created in the dedicated lab by the learner; if a colliding resource name of unclear ownership exists, stop and ask the operator to inspect.

### 45.1. Docker Lab

```bash
docker context show
docker ps -a --no-trunc --filter name=gov002-owner-demo

# Only after verifying the exact container ID and that you created it:
docker stop gov002-owner-demo
docker rm gov002-owner-demo

docker ps -a --filter name=gov002-owner-demo
```

**Never** use `docker rm -f`, `docker system prune`, or delete volumes or images on a shared host. The evidence folder contains only synthetic markers/metadata; keep according to lab retention and clean up properly.

### 45.2. Kubernetes Lab

```bash
kubectl config current-context
kubectl -n gov002-lab get deployments,pods -o wide
kubectl get namespace gov002-lab --show-labels

# Only if you created this deployment and evidence has been preserved:
kubectl -n gov002-lab delete deployment \
  governance-orders-lab --ignore-not-found

kubectl -n gov002-lab get deployments,pods
```

Only when the namespace **was created by you**, contains no one else's resources, and the owner approves, you may remove the namespace:

```bash
# For safety, do not execute automatically:
# kubectl delete namespace gov002-lab
```

Next verify registry artifacts, IAM grants, PVCs/PVs, cloud load balancers, CI runner logs, or control exceptions if a real lab created any. Never assume deleting a namespace deletes all cloud resources/registry caches. Never delete evidence under legal hold.

### 45.3. Cleanup Also Has a RACI

- **Operator:** executes scoped deletion after approval/owner verification.
- **Service owner:** confirms app workload/fixture is no longer needed.
- **Platform:** confirms no leftover cloud/storage/namespace-level artifacts.
- **Security reviewer:** confirms no lingering unapproved exceptions, credentials, or access grants.
- **Evidence owner:** preserves hashes/catalog and retention records.

**Takeaway:** governance ownership does not end at deployment; cleanup and decommissioning also need accountable owners and evidence.

## 46. End-to-End Verification Matrix by Responsibility

| ID | Verification | Stimulus/Input | Valid Oracle | Misinterpretation to Avoid |
| --- | --- | --- | --- | --- |
| GOV-P-01 | Catalog owner exists | `svc-orders-lab` | Active team and matching owner | Team name merely appears in text |
| GOV-P-02 | Docker metadata | Container `gov002` | Owner/team labels readable | Self-declared = trusted owner |
| GOV-P-03 | K8s desired owner | Deployment with team/service labels | Matches approved manifest | Label means IAM-authorized |
| GOV-P-04 | Controller mapping | Pod → ReplicaSet → Deployment | Correct `ownerReferences` UID chain | `ownerReferences` are human names |
| GOV-P-05 | Runtime image | Pod/container `imageID` | Actual ID accurately recorded | Tag equals digest and signer |
| GOV-P-06 | Offline OPA good | Catalog + correct labels | Empty deny set | Live admission verified |
| GOV-N-01 | Missing service ID | Object without service label | `MISSING_SERVICE_ID` | Any arbitrary parse/permission error |
| GOV-N-02 | Non-existent service ID | Unknown catalog key | `UNKNOWN_SERVICE_ID` | Defaulting owner to platform |
| GOV-N-03 | Owner mismatch | Claimed team ≠ catalog | `OWNER_MISMATCH` | Allowing self-approval |
| GOV-N-04 | Inactive team | Catalog marked inactive | `OWNER_TEAM_INACTIVE` | Team still active on-call |
| GOV-N-05 | Missing owner admission | Bad fixture server dry-run | Deny **if** real policy is installed/enforced | PSA deny = owner deny |
| GOV-B-01 | Shared image | Base + multiple app consumers | Fanout task per app | New base = all workloads patched |
| GOV-B-02 | Orphan control | Control lacks accountable/operator | Control gap ticket | YAML rule exists = has owner |
| GOV-B-03 | Transfer pending | Owner team dissolved | Temporary escalation + accepted transfer | 100% dashboard by auto-assigning team |
| GOV-B-04 | Expired exception | Policy exception expired | Enforcement restored + negative test | Expiry text alone suffices |
| GOV-B-05 | CI/GitOps drift | Desired ≠ actual | Reasoned diff, change/approval trace | Every difference is an attack |
| GOV-E-01 | Evidence integrity | Hash index | Every original item `OK` | Hash proves publisher trusted |
| GOV-C-01 | Cleanup scope | Named test resources | Owned resources gone | Using prune/delete-all |
| GOV-F-01 | Missing cluster/OPA | Tool unavailable | `NOT_RUN` with reason | Self-marking PASS |

**Close a test** only when input, output, scope, source, timestamp, and verifier are recorded. For policy deny cases, verify the **exact expected message/rule**; an HTTP timeout, RBAC Forbidden, or schema error does not prove an ownership gate.

## 47. Governance Runbook: Discovering an Unowned Image/Workload

### 47.1. Triage While the Owner Is Not Yet Found

1. Record case ID, asset scope (cluster/repository/digest/namespace/controller UID), and UTC timestamp.
2. Preserve necessary metadata; do not collect Secret values or unnecessary personal data.
3. Trace GitOps/Catalog/CI registry/audit provenance, Pod `ownerReferences`, and actual `imageID`.
4. Classify: unknown owner, stale owner, conflicting owner, unverified artifact, missing control owner.
5. Assess risk: internet exposure, production data, privileged mounts/host access, unpatched CVEs, active exfiltration.
6. Set a **temporary escalation route** under platform/Security incident procedure without declaring them permanent service owners.
7. Request service/business authority to confirm an owner or initiate a decommission review.
8. On signs of compromise, switch to the incident response playbook; urgent containment may be needed before ownership transfer.
9. Update catalog/manifest via change control, transfer IAM/registry/on-call rights, and require the new team to **accept** responsibility.
10. Test actual workload/controls and track closure evidence; never close the ticket just because a label was edited.

### 47.2. When the Owner Is Identified but Lacks Authority to Act

The service owner knows the app has a CVE but lacks production deploy permissions; Platform can deploy but does not own application code. Rather than unnecessarily escalating the owner's privileges, create a coordinated change: app publisher rebuilds, release manager approves, Platform/GitOps rolls out, Security verifies digest/admission, and the service owner signs off. RACI helps resolve friction caused by separated duties rather than recommending collapsing all permissions into one account.

### 47.3. Sample Incident Story

A sensor detects an unexpected shell inside the `payments-api` Pod; the Pod label reads `team-platform`, whereas GitOps/service catalog records `team-payments`. The operator sees the audit principal is a CI bot and the image digest was built by `shared-build`. Reasonable order:

- Verify Pod UID, `ownerReferences`, and service ID from the approved source.
- Do not blame the bot or Platform solely based on labels or process creator.
- Route the alert to Payments service on-call and Security/IR; Platform assists with node/CRI/CNI evidence.
- Supply-chain owner verifies provenance/digest if image tampering is suspected.
- Identity owner checks credential scope/rotation if the Pod has mounts/DB access.
- After containment and RCA, fix catalog/labels/GitOps mapping or revoke permissions from users who made unauthorized owner metadata edits.
- Each remediation has an owner, deadline, and actual runtime negative tests.

This scenario is entirely hypothetical and not a real incident; the goal is identifying the right accountable party rather than guessing from resource labels.

## 48. Troubleshooting Inconsistent Ownership Evidence

| Symptom | Possible Cause | Proper Handling |
| --- | --- | --- |
| `kubectl get ... -L owner` blank | Missing label/wrong key/dot syntax | Read `metadata.labels` as JSON, check against schema |
| Pod `ownerReferences` shows only ReplicaSet | Controller GC relationship | Trace further ReplicaSet → Deployment → catalog |
| Deployment names valid team, missing in catalog | Team/service renamed/deleted | Open conflict ticket; do not fill manually |
| `docker inspect` shows valid label | Caller self-labeled at container creation | Require approved provisioning/provenance |
| Same image tag yet different `imageID` | Mutable tag, different image index platform, registry update | Compare immutable digest/platform/timestamp |
| Registry lacks `RepoDigests` | Local cache/offline build/unpushed image | Mark unverified, reconcile build/provenance |
| Pod actual `imageID` differs from GitOps | RollingUpdate, mutation, cache, or unauthorized change | Check rollout window/audit, evaluate drift |
| ServiceAccount name matches owner | SA is a runtime identity, not a human team | Use catalog and on-call; review RBAC separately |
| `kubectl auth can-i` returns `yes` | CLI caller has permission | Do not infer the Pod SA has the same permission |
| Policy denies missing owner | Another webhook/RBAC/schema | Check exact deny reason/policy ID |
| OPA rule good case fails | Wrong catalog path, package, Rego version/JSON schema | Inspect syntax/data path; do not edit real catalog to pass |
| Inactive team yet on-call route exists | Stale catalog state or incomplete handoff | Verify actual status, audit transfer |
| Exception expired yet workload still running | Runtime/admission policy applies only on creation or non-retroactively | Control owner evaluates remediation, not just label deletion |
| DaemonSet image belongs to no app service | System/platform component | Assign appropriate cluster/control owner |
| Job finishes before inventory | Short-lived Pods garbage-collected | Use templates/sources/run history and audits |
| Dashboards report 100% owner | Denominator includes only labeled resources | Inventory observed resources from API/registry |
| No runtime alerts | Sensor off, incompatible driver, or dropped events | Record coverage gap; do not conclude workload is safe |
| RACI has multiple As | Final decision authority unclear | Governance authority arbitrates |
| Change approval out of scope | Staging signoff reused for prod | Separate environments and risk authorities |
| Evidence hash mismatch | File altered after acquisition or incomplete copy | Use revision chain; never edit original |
| Cleanup hits colliding resource name | Shared environment, unclear ownership | Stop, verify UID/creator; never prune |

## 49. Checklist for an Ownership Governance Program

### Image and Supply Chain

- [ ] Every active image/repository has a publisher/build owner, source owner, and on-call/escalation.
- [ ] Shared base images maintain consumer lists and a CVE fix fanout workflow.
- [ ] Artifact inventory distinguishes image tag, manifest digest, image index/config ID, and actual runtime `imageID`.
- [ ] SBOM, provenance, signature, scan, and registry records bind to the exact digest/source/CI identity.
- [ ] Image release/promotion authority is separated from anyone permitted to modify policy bypasses.
- [ ] CVE remediation is verified on **running workloads**, not only in the registry.
- [ ] Artifacts lacking an owner/trust have a review ticket and risk-based deadline.

### Workload and Identity

- [ ] Every active workload/Job/sidecar/system component has an appropriate service or platform owner.
- [ ] Catalog mappings and owner labels are validated against authoritative sources.
- [ ] Pod UID/container ID/`imageID`/controller UID are collected for tracing over time, not just Pod name.
- [ ] Labels/annotations governing security policy cannot be self-edited by actors to bypass controls.
- [ ] Owner teams remain active, with backup on-call routes and transfer procedures.
- [ ] ServiceAccounts, cloud IAM, Secrets, and PVC/data classification have clear operators/issuers/owners.
- [ ] Desired GitOps/IaC and actual runtime are reconciled; drift and retired assets are managed.

### Controls and Exceptions

- [ ] Each control ID has an objective, scope, accountable owner, operator, verifier, and evidence source.
- [ ] PSA, RBAC, image signature, egress, Secret rotation, EDR, and backup/IR are checked at their own enforcement points.
- [ ] Positive/negative policy tests have valid oracles; do not count every denial as a policy PASS.
- [ ] Exceptions have an approver, duration, scope, compensating controls, enforced expiry, and audit.
- [ ] No client-supplied policy bypasses or unauthenticated catalog modifications exist.
- [ ] Processes exist for handling orphan/`CONTROL_GAP`, interim escalation teams, and risk signoff authority.
- [ ] Review processes exist for team reorganizations, build key compromises, cluster upgrades, and incidents.

### Evidence, Metrics, and Decommissioning

- [ ] Dashboard denominators include unlabeled workloads, short-lived Jobs, and unused active images.
- [ ] Owner evidence carries timestamp/source/catalog revision/change approvals.
- [ ] Raw logs/PodSpec/Docker inspect/registry audits are protected according to sensitivity.
- [ ] Fix closure proves actual digest/permissions/control behavior rather than PR merge alone.
- [ ] Evidence hashes and chain of custody/retention align with organizational requirements.
- [ ] Docker/namespace cleanup stays within scope; never use delete-all/prune on shared infrastructure.
- [ ] Owner signoff and IAM/registry/on-call grants are revoked upon resource retirement.


## 50. Self-Assessment Questions and Guided Answers

1. Why is the owner of an image not necessarily the owner of the workload running that image?
2. What three owner identities must be distinguished for a shared base image?
3. What do Kubernetes `ownerReferences` represent and what do they not represent?
4. Why is the person running `kubectl apply` or a CI bot not automatically the service owner?
5. Why is `spec.serviceAccountName` not the name of the business-accountable team?
6. How does a `:stable` tag differ from an immutable digest?
7. What causes an image index digest and an actual runtime `imageID` to differ?
8. Can an image be concluded safe simply because its signature is valid?
9. Why is `kubectl get pods -l owner=team-a` insufficient to find unowned workloads?
10. In what two directions must an inventory traverse (forward and reverse)?
11. How should an owner label that does not exist in the catalog be handled?
12. If an owner team dissolves, should all of its workloads automatically be assigned to Platform?
13. Who is responsible for patching a base image, and who must roll out applications consuming that base?
14. When a scanner reports a CVE, is closing the ticket once a new base image is pushed sufficient?
15. What conditions are required for a valid exception acceptance decision?
16. Why can a user-applied `security-approved=true` label be dangerous?
17. How many Accountables (A) should a RACI have per outcome?
18. How do an app owner and a CNI operator differ in NetworkPolicy responsibility?
19. Can a PodSecurity Restricted denial of a privileged Pod count as an ownership validation PASS?
20. If an offline OPA validator passes, does Kubernetes admission automatically enforce the owner rule?
21. When a server-side dry-run accepts a missing-owner Pod, does that prove PSA is disabled?
22. Whose permissions does `kubectl auth can-i get secrets` check when `--as` is omitted?
23. Why does declaring `automountServiceAccountToken: false` not prove zero cloud permissions?
24. How can ownership coverage metrics become inflated?
25. When a new Pod has a different UID within the same Deployment, what ownership anchor must persist across rollouts?
26. What does hashing evidence establish, and what does it not establish?
27. To decommission an image/repository, what must be checked beyond deleting Pods?
28. When a control owner and operator disagree on whether a sensor is working, what evidence resolves it?
29. Why should a CI pull request not be allowed to modify both the trusted catalog and ownership policy to self-pass?
30. If an unowned workload holds host/runtime socket privileges, what should the first action be?

**Suggested answers:** (1) publisher/maintainer differs from service consumer; (2) base publisher, app image publisher, and runtime consumer; (3) API controller/GC parent, not human/team owner; (4) the principal executing a change ≠ accountable risk owner; (5) runtime identity differs from governance; (6) tags are mutable while digests identify content; (7) OCI index/manifest/config IDs, platform/CRI reporting; (8) no, must verify trust root/provenance/code/runtime controls; (9) querying only labeled Pods omits unlabeled Pods; (10) catalog→runtime and runtime→catalog; (11) orphan/conflict ticket, review authoritative source; (12) no, requires risk authority/accepted transfer; (13) base team releases base, app owners rebuild/roll out; (14) no, must prove actual workloads run the fix; (15) scope, approver, compensating controls, expiry/enforcement, audit; (16) allows self-bypass if labels are trusted; (17) typically one clear A per outcome; (18) app decides dependencies, CNI operator enforces, control owner verifies; (19) no; (20) no; (21) no, built-in PSA does not require owner labels; (22) the current `kubectl` caller; (23) cloud metadata/other creds are a separate layer; (24) denominator counts only already-labeled assets; (25) service owner/catalog/controller mapping, UID is per-instance; (26) byte integrity, not source/authority; (27) consumers, snapshots, registry retention, CI, IAM, audit, owner signoff; (28) sensor health/coverage/event tests, not "0 alerts"; (29) self-approval/poisoning the trust source; (30) triage/escalate to Security IR and preserve evidence/containment per risk, without reckless deletion.

## 51. Standard References

The following sources help verify concepts against your Docker, Kubernetes, OCI/OPA versions and internal procedures; do not treat lesson examples as deployed policies:

- [Kubernetes — Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/) — `ownerReferences`, garbage collection, and controller relationships.
- [Kubernetes — Recommended Labels](https://kubernetes.io/docs/concepts/overview/working-with-objects/common-labels/) — application and governance label structure.
- [Kubernetes — Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/) — syntax, selectors, and metadata limits.
- [Kubernetes — Object Names and IDs](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/) — names/UIDs in API object lifecycles.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — ReplicaSet/Pod, rollouts, and revisions.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline and Restricted.
- [Kubernetes — Enforce Pod Security Standards](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/) — namespace labels, enforce/warn/audit.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Roles, bindings, authorization boundaries.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — workload identity and projected tokens.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API user/action evidence and audit policy.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — admission ordering and enforcement scope.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — CEL rules/bindings and admission semantics.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — CNI/egress/ingress dataplane.
- [Docker — Docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/) — labels, image IDs, runtime metadata.
- [Docker — Docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/) — image metadata/config and RepoDigests.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — image manifest/index/config/digests.
- [SLSA Specification](https://slsa.dev/spec/) — build provenance and software supply chain levels.
- [Open Policy Agent — Policy Language](https://www.openpolicyagent.org/docs/policy-language) — Rego, data/input, and unit evaluation.
- [Open Policy Agent — Policy Testing](https://www.openpolicyagent.org/docs/policy-testing) — `opa test`, assertions, and test coverage.
- [NIST Cybersecurity Framework 2.0](https://www.nist.gov/cyberframework) — Govern, Identify, Protect, Detect, Respond, Recover.
- [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — security control governance, configuration/asset inventory, identity, audit, and risk management.
- [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — incident response and continuous improvement.

**Verification limitation:** owner mappings, policy syntax, admission behavior, CNI/RBAC/CRI versions, and registry signatures are environment-dependent. Labs in this lesson are synthetic-data guides and **have not been executed live**; do not equate completed writing with specialist Content QA or a published course.

## 52. Key Takeaways

**Identifying owners of images, workloads, and controls means designing a verifiable accountability graph, not adding an `owner` label to make a dashboard look good.** Every image digest has publisher/build/release accountability and workload consumers; every workload has a service owner, on-call route, data, and runtime identities; every control has an accountable owner, operator, verifier, enforcement point, test oracle, and exception authority. Ownership data must connect to a trusted catalog/GitOps/CI, actual Pod UID/container ID/`imageID`, and point-in-time evidence. A self-declared owner label, Kubernetes `ownerReferences`, an image signature, or an audit principal **cannot replace** accountability verification. Detect orphans/drift, run positive/negative tests against the right sources, resolve time-bound exceptions, and transfer responsibilities before decommissioning. Only close a risk once the accountable owner has confirmed **actual running state and truly active controls**, not merely when a ticket or PR changes state.
