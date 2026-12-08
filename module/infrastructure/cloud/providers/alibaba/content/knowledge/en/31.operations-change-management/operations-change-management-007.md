# Managing Drift Between Declared Configurations and Live Resources on Alibaba Cloud

## 1. Objectives and operational context

In the `CLOUD_PROVIDERS_ALIBABA` module, infrastructure is provisioned across **RAM** accounts, **VPC** networks, **ECS** compute, **OSS** object storage, databases, **ACK** containers, serverless, and event services. During operations, beyond official deployment pipelines, administrators may also modify resources through the Alibaba Cloud Console/API, scripts, autoscalers, Kubernetes controllers, or incident response workflows. As a result, **declared configuration** and **live running state** can diverge.

**Configuration drift** is a mismatch between a resource's actual live state and the desired configuration managed by an authoritative system. Detecting drift is only step one. **Drift management** requires identifying configuration ownership, assessing whether changes are valid, sizing risk, choosing remediation, securing approval, and preserving verification evidence.

Because this lesson belongs to **Operations and Change Management**, the focus is an **ongoing operational process** rather than merely running `terraform import`. After this lesson, learners can:

1. Distinguish **desired state**, **observed state**, **state cache**, **compliance policy**, and **event audit**.
2. Build a per-field/per-resource **owner map** to prevent Terraform, ROS, GitOps, HPA, and scripts from overwriting the same attributes.
3. Detect drift using **Terraform plan**, **ROS drift detection**, **Argo CD**, and **Alibaba Cloud Config**, tracing actor history via **ActionTrail**.
4. Classify drift into risky unauthorized edits, approved emergency changes, expected controller adjustments, and tool noise.
5. Choose among **reverting live resources to Git/IaC**, **updating declared configs to match live state**, or **transferring ownership**, backed by test and rollback plans.
6. Establish scan schedules, alerts, tickets, SLAs, least-privilege access, and cost tracking across multiple accounts/regions.

**End-to-end scenario:** `order-api` runs on ECS/ACK inside a VPC, using OSS and RDS. Network and cloud resources are managed by Terraform/ROS; Kubernetes manifests are synced by Argo CD from Git. During an incident, operations temporarily edited a Security Group rule in the console while HPA continuously scales Deployment replicas. Both differ from declared files, yet **must not be handled by the same automated rule**.

> Account IDs, IP addresses, stack names, resource IDs, thresholds, and schedules here are **illustrative examples**. Never execute production changes without proper authorization and approvals. Detection commands are marked read-only; apply/correct/auto-remediation actions must run separately after review.

## 2. What is drift? Not every discrepancy is dangerous drift

### 2.1. Four state layers

| Layer | What it holds | Example | Question |
| --- | --- | --- | --- |
| **Desired configuration** | Approved code in Git/ROS templates/policies | Security Group opens port 443 only from approved sources | *How should it look?* |
| **Observed resource** | Live config returned by cloud/Kubernetes APIs | Security Group currently has an extra 22/TCP rule | *How does it look now?* |
| **IaC state/stack state** | Logical ID mappings and recorded attributes | `alicloud_security_group.*` in Terraform state | *What does the management tool know?* |
| **Compliance baseline** | Security/governance rules applied to assets | OSS bucket blocks public write; RDS enables backups | *Does it comply with policy?* |

**ActionTrail** forms the **API event audit** layer answering *which identity called which operation and when*; it does not replace reading live resource states. **Cloud Config** records resource configuration timelines and evaluates compliance rules; it does not automatically know every team's HCL or Git contents unless matching rules are configured.

```mermaid
flowchart LR
    G["Git / Terraform HCL / ROS template / GitOps"] --> C["Desired state"]
    API["Alibaba Cloud API / Kubernetes API"] --> A["Observed state"]
    S["Terraform state / ROS stack / Argo cache"] --> D["Recorded state"]
    P["Cloud Config compliance rules"] --> R["Policy state"]
    C --> COMP["Compare and classify drift"]
    A --> COMP
    D --> COMP
    R --> COMP
    COMP --> T["Ticket + change review + remediation"]
    TRAIL["ActionTrail / Git PR / controller logs"] --> T
```

### 2.2. Classifying discrepancies by cause

| Scenario | Is it drift? | Appropriate handling |
| --- | --- | --- |
| Admin opens SSH from Internet via console, absent in HCL | **High-risk config drift** | Investigate, contain exposure per policy, reconcile with approval |
| CI updates Git image digest awaiting manual production sync | **Pending desired change**, not necessarily out-of-band drift | Await approval/sync under release workflow |
| HPA adjusts `Deployment.spec.replicas` on CPU load | **Expected controller behavior** if field ownership is unseparated | Clarify ownership and scope ignore rules to that field |
| ROS stack actively updating via approved change set | **In-flight managed change** | Wait for update completion; do not trigger parallel rollback |
| Terraform provider normalizes a computed attribute | Likely **noise/schema normalization** | Verify provider version and comparison rules |
| OSS bucket flipped to PublicReadWrite violating policy | **Compliance violation** and potentially IaC drift | Prioritize containment, audit, and policy review |
| ECS instance replaced by Auto Scaling Group | Expected **controller behavior** | Manage ESS/Launch Template; do not import ephemeral ECS instances |
| Resource deleted outside stack or state | **Critical drift** | Identify actor, check backups/DR, plan recreation |

A system can show **zero Terraform diff** yet still **violate Cloud Config**. For example, if HCL declares a public OSS bucket, Terraform sees no diff against desired code while Cloud Config flags a compliance violation. You need **both checks**.

### 2.3. Ownership boundary model

Multiple controllers may *read* a physical resource or field, yet normally only **one owner should have write authority**:

```text
VPC / vSwitch / Security Group / ECS templates  -> Terraform or ROS
ACK Deployment image, probes, resources          -> GitOps/Argo CD
ACK Deployment replicas with HPA enabled         -> HPA controller
Application / business config secrets            -> Secrets Manager + dedicated controller
RDS/OSS data lifecycle                           -> Data service + dedicated policies
Cloud Config / ActionTrail                       -> Observation, auditing, compliance
Break-glass operator                             -> Time-boxed exception with ticket + expiry
```

**Never pit two controllers against each other writing the same attribute.** Flip-flopping configurations usually signal an ownership conflict rather than a buggy controller.

## 3. Designing an asset-centric drift governance model

### 3.1. Inventory first, detectors second

Running `terraform plan` inside one workspace misses resources created outside state. First build an asset inventory across ECS/OSS/RDS/VPC/ACK and Alibaba Cloud Config, then map each asset to an IaC owner.

| Field | Example | Purpose |
| --- | --- | --- |
| `asset_id` | `sg-example123` | Physical resource reconciliation key |
| `resource_type` | `ALIYUN::ECS::SecurityGroup` | Identifies supported tools |
| `account/region` | `prod / ap-southeast-1` | Prevents name collisions |
| `environment` | `production` | Drives SLAs and approvals |
| `business_owner` | `order-platform` | Accountable for business impact |
| `config_owner` | `network-iac` | Holds desired configuration |
| `controller` | Terraform workspace `network-prod` | Authoritative state manager |
| `desired_revision` | Git SHA / ROS stack version | Reconstructs desired state |
| `managed_fields` | SG inbound rules, tags | Actual comparison scope |
| `criticality` | high | Prioritizes triage |
| `approved_exception` | `CHG-2026-042`, expires 2h | Suppresses false alerts during active incidents |
| `last_verified_at` | UTC timestamp | Indicates freshness of evidence |

Compute **coverage** against all existing critical assets, not merely those inside IaC state. Any asset lacking an owner belongs in an **unmanaged inventory** rather than being treated as "drift-free".

### 3.2. Separating management domains

- **Cloud infrastructure:** VPC, Security Groups, ECS launch/configs, SLB/ALB, OSS policies, RDS instances, RAM permissions.
- **Cluster infrastructure:** ACK add-ons, node pools, CRDs, namespaces, network policies.
- **Workload GitOps:** Deployments, Services, Ingress, ConfigMaps, HPA, rollout policies.
- **Data and runtime:** RDS data, OSS objects, OS packages, application flags, schema versions—not fully visible to Terraform/ROS/Argo CD.
- **Compliance:** Internet exposure, encryption/backups, logging, IAM MFA, public access, and rules evaluated by Cloud Config/CSPM.

Never apply one generic JSON diff across all resource types; use **schema-aware comparison** and dedicated evidence sources for runtime attributes.

### 3.3. Assigning risk severity

Suggested classification before automating anything:

| Internal severity | Examples | Response principle |
| --- | --- | --- |
| **Critical** | OSS public write, wrongful RAM `AdministratorAccess`, SG exposing admin ports publicly on sensitive hosts | Immediate triage, authorized containment, open incident |
| **High** | RDS backup/encryption disabled, SG ingress rule broadened past standard | Same-day triage per organizational SLO; assess blast radius |
| **Medium** | ECS instance type or owner tag edited outside PR, fixed replica count reduced | Ticket + review within change window |
| **Low/noise** | Auto-generated non-security tags, provider schema normalizations | Log and refine detector/owner mappings |

These tiers are **governance suggestions**, not official Alibaba Cloud scores. Always factor in data sensitivity, exploitability, exposure, business criticality, compensating controls, and rollback feasibility.

## 4. Four primary tools and detection limits

| Tool | Compares what? | Best for | Blind spots |
| --- | --- | --- | --- |
| **Terraform plan** | Desired HCL vs. refreshed remote state per provider schema | Terraform-managed VPC/ECS/OSS/RDS/RAM | Unimported resources; unmanaged fields or `ignore_changes` |
| **ROS DetectStackDrift** | Stack template vs. live supported properties | ROS stacks and stack groups | Only supported resource types, properties, and stack states |
| **Argo CD diff/health** | Rendered Git manifests vs. live Kubernetes objects | ACK manifests, images, configs, resource presence | Runtime/state, ignored fields, data, other CRDs/controllers |
| **Alibaba Cloud Config** | Resource snapshots, history, and compliance rules | Cross-account/region sweeps and policy baselines | Does not capture every team's IaC desired config; scoped to supported types |
| **ActionTrail** | Control-plane API events and identities | Identifying actor/operation and root-cause timelines | Does not show live state; coverage/retention depend on trail config |
| **SLS, CloudMonitor, ARMS** | System impact logs, metrics, and traces | Verifying health and SLOs post-remediation | Cannot judge policy correctness of configs |

Strength comes from **correlating evidence**: IaC states how it should look, APIs show how it looks now, Cloud Config checks compliance, ActionTrail shows who touched it, and observability shows service impact.

## 5. Terraform: safe drift detection

### 5.1. Standard `plan` vs. `plan -refresh-only`

In a workspace managing resources:

- `terraform plan` refreshes remote objects and plans changes to force cloud state back to **desired HCL**. When HCL edits are queued unapplied, `plan` shows diffs even without out-of-band drift.
- `terraform plan -refresh-only` previews **how state would update** to match remote objects; it **modifies neither remote resources nor state**.
- `terraform apply -refresh-only` updates **state** to match observed resources (and outputs) **without mutating remote resources**; execute only after reviewing state implications.
- `terraform refresh` directly mutates state automatically and is deprecated; do not use it in detection jobs in place of `plan -refresh-only`.
- `-refresh=false` skips remote reads and is unsuitable for drift detection.

**Read-only observation commands:**

```bash
# Run in the target workspace with a secured state backend.
terraform init -input=false
terraform validate

# Compare live remote objects against recorded state (read-only plan).
terraform plan -refresh-only -input=false -no-color

# Compare live state against desired HCL (read-only plan).
terraform plan -input=false -no-color
```

`plan` output can leak sensitive attributes to stdout or artifacts. Never expose plans/state in public CI logs. Detection IAM roles need read access to provider resources, state, and state locking where required—never default to `Delete*` or `Update*` cloud permissions.

### 5.2. `-detailed-exitcode` in CI

Terraform exit codes:

| Exit | Meaning | Handling |
| --- | --- | --- |
| `0` | Plan succeeded, zero diff | Record clean check status |
| `1` | Plan errored; **inconclusive** on drift | Alert on pipeline/detection failure |
| `2` | Plan succeeded, **diff found** | Create finding for triage; do not auto-apply |

Sample Bash wrapper printing only a **summary** while storing full output securely:

```bash
set +e
terraform plan -refresh-only -detailed-exitcode \
  -input=false -no-color > drift-report.txt 2>&1
rc=$?
set -e

case "$rc" in
  0)
    echo "Terraform drift check: no state changes reported"
    ;;
  1)
    echo "Terraform drift check FAILED; inspect secure report"
    exit 1
    ;;
  2)
    echo "Terraform drift check found differences; create review ticket"
    ;;
  *)
    echo "Unexpected Terraform exit code: $rc"
    exit "$rc"
    ;;
esac
```

**Exit 2 does not automatically indicate a security incident.** It may reflect provider normalization, controller tags, deleted objects, unapplied HCL commits, or stale data. For production checks, store hashes/revisions and **review the full plan** before any remediation.

### 5.3. Example: Security Group rule opened too broadly

Desired definition (illustrative for a pinned provider version):

```hcl
resource "alicloud_security_group_rule" "admin_ssh" {
  type              = "ingress"
  ip_protocol       = "tcp"
  port_range        = "22/22"
  security_group_id = var.admin_security_group_id
  cidr_ip           = var.approved_admin_cidr
  policy            = "accept"
}
```

`var.approved_admin_cidr` must point to an **approved management IP range**, never `0.0.0.0/0`. If someone widens that rule out-of-band, `terraform plan` flags an update/replace per schema. However, if someone adds a brand-new rule **outside Terraform's managed resources**, `plan` may **miss the new rule completely** unless the provider manages the full rule set; cross-check Cloud Config, ActionTrail, and full Security Group APIs.

**Never conclude:** "Terraform plan says No changes, so no new ports were opened." That is a classic blind spot when forgetting **what is actually under management**.

### 5.4. State and locking

Protect the state backend (e.g., **OSS** with **Tablestore locking** where configured) with strict read/write ACLs, versioning, and concurrency locks. Never pass `-lock=false` to bypass someone else's active lock. Never run `terraform state rm` to make drift "vanish", as that simply orphans the resource from governance.

## 6. ROS: Stack and Resource drift

### 6.1. Capabilities and prerequisites

**Alibaba Cloud Resource Orchestration Service (ROS)** manages stacks via YAML/JSON templates. ROS supports:

- **DetectStackDrift:** compares a stack against live configuration.
- **DetectStackResourceDrift:** checks a specific resource after stack-level detection prerequisites are met.
- **Detect drift on a stack group:** evaluates member stacks across supported resource types.
- **View drift details:** shows expected vs. actual properties for inspected resources.

Per current ROS docs, drift detection applies only to **specific stack statuses** such as `CREATE_COMPLETE`, `UPDATE_COMPLETE`, `UPDATE_FAILED`, `ROLLBACK_COMPLETE`, and other documented states; **not every resource type or property** is supported. Review limits before relying on it blindly.

### 6.2. Read-only console workflow

1. Open **ROS → Stacks** and select the right account and region.
2. Open the stack, go to the **Drift** tab, and click **Detect Stack Drift**.
3. Wait for detection to complete; triggering the job does not guarantee detection succeeded.
4. Inspect **Stack Drift Status**, individual **Resource Drift Status**, and **View Drift Details**.
5. Match logical IDs, physical resource IDs, expected values, and actual values.
6. Log findings in a ticket with stack version, owner, UTC timestamp, and evidence links.

CLI trigger example (requires Alibaba Cloud CLI authenticated with an authorized identity):

```bash
aliyun ros DetectStackDrift \
  --RegionId ap-southeast-1 \
  --StackId "<actual-stack-id>"
```

This **starts an asynchronous detection job**, not a stack repair. Poll **GetStackDriftDetectionStatus** and **ListStackResourceDrifts** (or equivalent console views) for outcomes; never report `IN_SYNC` from the initial HTTP success code.

### 6.3. Interpreting drift statuses

| Status | Meaning | Guidance |
| --- | --- | --- |
| `IN_SYNC` | Supported properties match template | Excludes unsupported properties |
| `MODIFIED` | Live property differs from expected | Inspect before/after values and source of change |
| `DELETED` | Physical resource deleted outside ROS | Evaluate recovery and dependencies |
| `NOT_CHECKED` | Resource was not evaluated | Do not count as compliant |
| `DETECTION_IN_PROGRESS` | Scan still running | Wait for completion |
| `DETECTION_FAILED` | Job or resource check errored | File a "blind spot" finding; do not treat as clean |

In stack groups, separate **out-of-band external drift** from **member stacks updated via ROS**. A member stack template differing from the stack group template is not always reported identically to external drift, so monitor stack-group management configs as well.

### 6.4. Remediating drift in ROS

- **Actual → template:** update the stack/change set to bring live resources back to the template after reviewing dependencies and downtime.
- **Template → actual:** when a live change is valid, update the template or use `UpdateStackTemplateByResources` where supported; run drift detection first and peer-review the updated template afterward.
- **Out of scope:** if a resource lacks drift support, rely on Cloud Config/APIs/health checks and document the coverage gap.

Never run **Correct template** to rubber-stamp a security violation without policy-owner approval. An `IN_SYNC` stack can still describe an **insecure** configuration if the template itself is flawed.

## 7. ACK GitOps: drift in Kubernetes

### 7.1. Two statuses that must stay distinct

In **Argo CD** on ACK or **ACK One GitOps**, applications report:

- **Sync status:** `Synced` or `OutOfSync` when live manifests diverge from rendered Git configs.
- **Health status:** `Healthy`, `Progressing`, `Degraded`, `Missing`, or `Unknown` per resource health checks.

A **Synced + Degraded** app matches Git manifests yet has Pods in `CrashLoopBackOff`, image pull failures, or failing probes. An **OutOfSync + Healthy** app may reflect a valid un-synced release or live manual drift. Track both dimensions.

Inspection in an authenticated Argo CD session:

```bash
# Read-only inspection for an Argo CD-managed app.
argocd app get order-api-production
argocd app diff order-api-production

# Observe live workload on ACK.
kubectl get deployment order-api -n order-production
kubectl describe deployment order-api -n order-production
```

**ACK One GitOps** may host Argo CD on a Fleet/control plane, meaning access commands and Application CR locations differ from self-managed in-cluster Argo CD; select the appropriate kubeconfig/context.

### 7.2. `selfHeal`, `prune`, and self-healing risks

```yaml
# Partial illustrative Argo CD Application spec.
spec:
  syncPolicy:
    automated:
      enabled: true
      selfHeal: true
      prune: false
```

- `enabled` turns on automated syncing.
- `selfHeal` lets the controller revert live drift back toward Git within managed scope and sync rules.
- `prune: false` prevents auto-deleting cluster resources removed from Git; safer during adoption.
- `prune: true` deletes resources from ACK once absent in Git; exercise extreme caution around PVCs, CRDs, and stateful resources.
- `ignoreDifferences` skips fields owned by other controllers, yet overly broad ignores mask real drift.

**Break-glass on ACK:** if an SRE manually hot-patches a Deployment to save production, `selfHeal` can overwrite that fix within seconds. Maintain a process to temporarily pause/adjust auto-sync at the Application/ApplicationSet source with a ticket, expiry, and follow-up PR reconciling Git. For ApplicationSets, editing child Applications directly may be overwritten by the ApplicationSet controller.

### 7.3. HPA is not drift to "fix" every minute

When a `HorizontalPodAutoscaler` owns `Deployment.spec.replicas`, stop GitOps from resetting replicas continuously. Either omit static replica counts on HPA-managed Deployments or ignore solely that specific field.

Example ignoring only one field on **a single Deployment**:

```yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: order-api
      namespace: order-production
      jsonPointers:
        - /spec/replicas
  syncPolicy:
    syncOptions:
      - RespectIgnoreDifferences=true
```

Apply only after verifying exact resource ownership and Argo CD version behavior. `ignoreDifferences` governs diff comparison; `RespectIgnoreDifferences=true` instructs sync to honor ignored fields where supported. Never ignore the entire `spec`, which would hide unauthorized changes to images, permissions, networking, or security contexts.

## 8. Alibaba Cloud Config: change tracking and compliance

### 8.1. What does Cloud Config add to IaC?

**Alibaba Cloud Config** monitors supported **resource configurations**, captures configuration/relationship timelines, and evaluates compliance rules. It excels at catching issues **outside Terraform/ROS/Argo CD**, such as a newly created ad-hoc OSS bucket or an unmanaged Security Group.

Key capabilities:

- **Global Resources:** search assets by ID, region, type, and account group.
- **Historical Configuration Changes:** inspect before/after core configurations, relationship diffs, and linked ActionTrail Operation Logs.
- **Compliance Timeline:** chronological rule evaluation pass/fail records.
- **Rule Evaluation:** enforce standards like no public-write OSS buckets, safe RAM policies, and RDS backups.
- **Remediation:** certain rules offer remediation templates via **Operation Orchestration Service (OOS)** or custom remediation via **Function Compute (FC)** when configured and permitted.

**Important:** Cloud Config **tracks only resource types inside its active monitoring scope**. Unselected or unsupported types generate no change history.

### 8.2. Timing limits and evidence

Per June 2026 Cloud Config docs, configuration and relationship checks run on roughly a **10-minute polling cycle**. A configuration altered and reverted **within a single check interval** may produce no history node. Never treat Cloud Config as strictly real-time event capture; pair it with **ActionTrail**, event alerts, preventive controls, and audits.

Distinguish:

1. **Configuration history** shows how a resource was **observed differently at specific snapshots**.
2. **Compliance history** shows **when rules evaluated pass/fail**, not every attribute diff.
3. **ActionTrail** records API calls and identities, capturing evidence even when Config misses rapid flip-flops.
4. **Terraform/ROS/GitOps** measure divergence against each owner's declared desired state.

### 8.3. Investigation workflow from Cloud Config

1. Open **Cloud Config → Resources → Global Resources** and choose the right account group/region.
2. Locate the physical ID and check **Monitoring** status and current attributes.
3. Open **Historical Configuration Changes** to inspect core config/relationship changes and UTC timestamps.
4. Open **Operation Log** or linked ActionTrail events attached to the change node if present.
5. Inspect the **Compliance Timeline** and violating rules.
6. Check the owner's HCL/template/Git revision to establish desired state at that point in time.
7. File a finding with full evidence: physical ID, property, expected/actual values, actor, ticket/change window, timestamps, and risk tier.
8. If Config missed a history node while ActionTrail logged an API call, verify polling-window limits, monitoring scope, and quick manual reverts.

### 8.4. Auto-remediation can cause outages

Cloud Config supports OOS template remediation and Function Compute custom remediation, yet enabling automatic fixes should never be the universal default.

For example, if an OSS bucket legitimately serves public assets under an approved exception, auto-remediating **Bucket ACL to Private** breaks live clients. Prioritize reviewing how to **block unauthorized exposure** while preserving approved traffic; for networking, identity, and stateful drift, favor **manual remediation** first.

**Recommendation:** limit auto-remediation to simple, narrow-scope, idempotent rules with testing, rollback paths, and owner sign-off. For rules capable of `destroy`, bulk SG/RAM edits, or ECS/RDS restarts, **never enable auto-remediation** merely to boost compliance percentages.

## 9. ActionTrail and root-cause attribution

**ActionTrail** audits control-plane API calls in Alibaba Cloud. Upon detecting drift, query:

- `eventTime` / UTC timestamp.
- `eventName` / relevant API action.
- `userIdentity` (RAM user/role/service identity).
- Resource ID, account, region, source IP, error code, and request ID where available.
- Events such as `UpdateSecurityGroupRule`, ACL edits, RAM policy updates, RDS backup edits, or tool-driven changes.
- Correlate with `Git PR`, deployment pipeline runs, ROS stack events, Terraform apply audits, and incident tickets.

**Note:** exact API event names vary by product; do not filter solely on `Modify*` while overlooking creation, deletion, or batch APIs. One RAM role may be shared across multiple workloads: cross-reference session/CI identities and timestamps to attribute actions accurately instead of guessing an individual from a role name alone.

Illustrative investigation timeline:

```text
09:01 UTC   CHG-471 approved for order-api rollback
09:04 UTC   ActionTrail logs Security Group update API
09:06 UTC   CloudMonitor records gateway traffic shift
09:10 UTC   Cloud Config captures node diverging from desired state
09:12 UTC   Scheduled Terraform plan reports diff
09:15 UTC   SRE confirms edit ties to CHG-471; expires at 10:00
09:35 UTC   IaC update PR or revert plan reviewed
10:05 UTC   Config/plan re-check and smoke tests pass
```

Timestamps are **simulated data**; real-world events experience delivery lag and clock skew. Never rely on a single source when reconstructing timelines.

## 10. Auditable drift remediation lifecycle

### 10.1. Standard workflow

```mermaid
flowchart TD
    A["Detection: plan / ROS / Argo / Config"] --> B["Create finding + deduplicate"]
    B --> C["Verify asset, owner, expected/actual, evidence"]
    C --> D["Cross-check change/incident and ActionTrail"]
    D --> E{"Valid authorized change?"}
    E -->|No| F["Assess severity, contain if dangerous"]
    E -->|Yes| G{"Should become new standard?"}
    E -->|Noise/controller-owned| H["Fix detector/owner mapping"]
    G -->|Yes| I["PR to update desired state"]
    G -->|No| J["Plan revert when exception expires"]
    F --> K["Review plan/change set + backups"]
    J --> K
    I --> L["Review Git + policy + approvals"]
    K --> M["Controlled apply/sync"]
    L --> M
    M --> N["Verify config + health + drift rescan"]
    H --> N
    N --> O["Close finding, audit, update playbook"]
```

Internal finding state machine:

```text
NEW -> TRIAGED -> ACKNOWLEDGED -> PLAN_APPROVED
    -> IN_REMEDIATION -> VERIFYING -> RESOLVED

Exceptions: FALSE_POSITIVE / ACCEPTED_RISK_WITH_EXPIRY / BLOCKED
If verification fails: REOPEN -> TRIAGED
```

**Never auto-close a finding simply because someone clicked Ignore, Correct Template, or observed an empty plan.** Require verification proof that managed configuration matches or a valid approved exception remains active.

### 10.2. Three reconciliation paths

| Path | Meaning | When to choose | Controls |
| --- | --- | --- | --- |
| **Actual → desired** | Run Terraform apply, ROS change set, or Argo sync to restore live resources to approved config | Unauthorized edits, expired break-glass | Blast radius, backups/rollback, approval, health checks |
| **Desired → actual** | Open a PR updating HCL/ROS/Kustomize to match an approved live state | Beneficial incident fix kept permanently | Security review; never legalize policy violations |
| **Transfer ownership** | Remove attribute/resource management from one controller and assign to another | New ASG/HPA/controller takes over | Explicit handoff; prevent orphaned resources |

Choose remediation based on **authoritative source and risk-owner sign-off**, not whichever button turns a dashboard green fastest.

### 10.3. Drift ticket template

```yaml
finding_id: DRIFT-2026-0042
detected_at_utc: 2026-11-29T09:12:00Z
source: terraform-refresh-plan
account: prod-example
region: ap-southeast-1
resource_type: alicloud_security_group_rule
physical_id: <scoped-resource-id>
config_owner: network-platform
business_owner: order-api
desired_revision: <git-commit-sha>
property: cidr_ip
expected: 10.20.0.0/16
actual: 0.0.0.0/0
risk: HIGH
change_reference: CHG-471
decision: revert_after_approved_window
approver: <role-name>
expiry_utc: 2026-11-29T10:00:00Z
verification:
  - terraform-plan
  - cloud-config-state
  - application-smoke-test
```

This illustrates a schema; keep full state files, secrets, AccessKeys, and sensitive data out of general tickets. Store plan/state attachments in RAM-restricted repositories.

## 11. Break-glass and emergency changes

Not every incident allows waiting for a full CI/CD pipeline. During an active attack on an administrative port, security responders may need to block traffic immediately via console under an **approved emergency change procedure**.

Minimum break-glass workflow:

1. **Activate:** record incident ID, commander, target resources, rationale, and risk level.
2. **Permissions:** use an emergency RAM role with MFA/just-in-time elevation and audited sessions; never share root credentials.
3. **Expiry:** define `exception_until` and who owns restoring or reconciling IaC afterward.
4. **Scope:** modify strictly the attribute needed for containment—no opportunistic edits.
5. **Notify:** alert IaC/Argo CD owners beforehand if `selfHeal` or pipelines could overwrite the emergency fix.
6. **Preserve evidence:** ActionTrail logs, minimal metadata/screenshots, event IDs, CloudMonitor/SLS metrics.
7. **Post-incident:** within the post-incident window, merge a PR updating desired state or revert live back to standard; peer-review and re-scan drift.
8. **Revoke:** strip temporary break-glass access on expiry, close the exception, and hold a postmortem as needed.

**Special hazard:** if Config/OOS auto-heal, Argo CD, or Terraform automation stays active, it may immediately undo an emergency fix. Provide a **time-bounded, owner-tracked, audited pause** before live edits. Never "turn off all monitoring" or delete detectors simply to quiet alerts.

## 12. Automating detection while separating remediation

### 12.1. Periodic job architecture

```mermaid
flowchart LR
    SCH["Scheduler / CI schedule"] --> ENUM["Inventory by account, region, owner"]
    ENUM --> READ["Read-only Terraform/ROS/Argo/Config"]
    READ --> NORM["Normalize & deduplicate"]
    NORM --> RISK["Severity + policy + exception check"]
    RISK --> TICKET["Ticket, alert, dashboard"]
    TICKET --> APPROVE["Change review"]
    APPROVE --> APPLY["Separate IaC/GitOps remediation pipeline"]
    APPLY --> CHECK["Verify + rescan + business SLO"]
    CHECK --> TICKET
```

Between the two pipelines:

- **Detection identity:** read-only access to Cloud APIs/Kubernetes, Git state/ROS drift, and configs; zero mutation rights.
- **Remediation identity:** scoped mutation rights triggered conditionally under approval, logged to ActionTrail/Git/CI audit.
- **Scheduler:** tiered by criticality (e.g., critical prod checked more often than staging), using jitter to prevent API bursts.
- **Alert routing:** security drift pages security on-call; availability/cost drift routes to SRE and app owners.
- **Data storage:** store finding summaries in SLS/DB or ticketing with proper retention and ACLs; never write binary Terraform state to open logs.

### 12.2. Avoiding race conditions

Scanning while a Terraform apply, ROS stack update, or Argo rollout is mid-flight catches transient diffs and generates false positives. Safeguards:

1. Honor Terraform remote **state locks** and avoid interfering with active applies.
2. For ROS, wait until stacks settle into stable states before `DetectStackDrift`.
3. For ACK GitOps, inspect operation/sync status before triggering rollbacks mid-rollout.
4. Add debounce/"pending verification" for low-severity drift, while **never delaying** Critical exposure alerts.
5. Record scan timestamps and consistency windows; do not erase evidence of transient drift.

**Never use one global timer** for every API. Rate limits, features, and regional capabilities differ—batch calls and apply bounded exponential backoff.

### 12.3. Why not auto-run `terraform apply` on exit code 2?

Exit code 2 only says **a diff exists**; that diff might involve:

- Replacing an ECS `instance_type`.
- A Security Group port opened intentionally for a live approved incident.
- An RDS/OSS property change carrying downtime or data-loss risk.
- Reviewed HCL waiting for its scheduled rollout window.
- Provider schema normalization noise.

An auto-apply loop turns a drift detector into an unreviewed production mutation engine. Require human approval on critical resources and restrict auto-remediation strictly to **safe, idempotent, easily reversible** actions in narrow scope.

## 13. Runbooks: three concrete scenarios

### 13.1. Security Group leaves SSH open broadly

**Symptoms:** Cloud Config flags public administration exposure; Terraform plan shows altered inbound CIDR; ActionTrail shows a rule-update API call.

**Steps:**

1. Identify physical SG ID, attached ECS instances, region, business owner, and change timestamp.
2. Check whether the port is genuinely reachable from the Internet via network topology, SG/NACL rules, and EIP/ALB/bastion—**never infer solely from one rule**.
3. If unauthorized and dangerous, declare a security incident/containment under authority; restrict SSH ingress to approved management CIDRs.
4. Query ActionTrail for actor and ticket; check for valid break-glass authorization.
5. Compare all SG rules against owning HCL; distinguish newly added out-of-band rules from Terraform-managed rules.
6. Review the plan/change set to avoid deleting valid rules or replacing resources that drop app connectivity.
7. Apply fix via IaC or emergency path; verify bastion SSH still works alongside API traffic and CloudMonitor.
8. Re-run Terraform plan and Cloud Config rules; update owner, ticket, and preventive policies.

**Do not:** run `terraform destroy`, open all inbound ports to "test", or edit HCL to `0.0.0.0/0` just to clear the diff.

### 13.2. ACK Deployment repeatedly reports `OutOfSync`

**Symptoms:** Argo CD flags `OutOfSync` every few minutes while the workload remains `Healthy`.

**Steps:**

1. Run `argocd app diff` to pinpoint exact differing JSON pointers/fields.
2. If `/spec/replicas` differs with HPA active, confirm HPA desired policy and separate field ownership.
3. If `image`, `securityContext`, `serviceAccountName`, or `NetworkPolicy` differs, treat as drift requiring review—**never ignore**.
4. Correlate Git SHA, Argo sync history, Kubernetes audit/events, and `kubectl` operators.
5. Fix via Git PR, cluster sync, or minimal scoped ignore config; inspect ApplicationSets if used.
6. Run health/smoke tests; confirm sustained `Synced` and genuine `Healthy` state.

**Do not:** set `ignoreDifferences` over all of `spec` or permanently disable auto-sync over a single HPA-managed field.

### 13.3. OSS bucket exposed publicly outside IaC

**Symptoms:** Cloud Config marks bucket `NON_COMPLIANT` while Terraform plan reports zero diff.

**Steps:**

1. Identify bucket/account/region and inspect public access across **ACLs, bucket policies**, and related settings—never check just one flag.
2. Confirm whether public access is business-approved under data classification.
3. Inspect Cloud Config history and ActionTrail to identify the API call and identity.
4. Check Terraform scope: is the bucket unimported, does the provider omit that field, or is policy managed elsewhere?
5. If unauthorized, block public access per policy/incident plan while checking if apps legitimately need read access to avoid breaking production.
6. Update HCL/ROS/cloud policies so desired state **fully** governs bucket ACL/policy/public-access controls; add compliance tests.
7. Verify private/authorized bucket reads work, SLS/CloudMonitor stay clean, and Cloud Config re-evaluation passes.

**Do not:** run `terraform plan -refresh-only` alone and declare "safe". Empty plans and passing compliance are independent checks.

## 14. Drift and risks to data/stateful services

Not every setting can be rolled back simply by reapplying an old manifest. Examples:

- **RDS:** changing encryption, backups, or instance families may require migrations, restarts, backups, and compatibility checks.
- **OSS:** altering ACLs/policies can cut application access; deleting buckets or lifecycle rules can cause irreversible object loss.
- **ECS:** changing instance types, disks, or networking can trigger reboots/replacements impacting IPs and volumes.
- **ACK:** pruning PVCs, CRDs, or operators can destroy storage or workloads; `git revert` cannot resurrect deleted data.
- **RAM/KMS:** revoking permissions or disabling keys can lock apps out of secrets and encrypted data.

Assess **blast radius** before modifying:

| Change group | Required backups/checks | Verification method |
| --- | --- | --- |
| SG/VPC routing | Routes/allowlists, bastion, health checks | Network reachability and 5xx/latency |
| ECS node/instance | Snapshots/AMIs/backups, SLB health, ASG capacity | Instance state, traffic, data persistence |
| OSS policy/lifecycle | Bucket versioning/backups per policy and read rights | Object access, app behavior, compliance |
| RDS config | Snapshots, recovery points, replica/migration plan | DB health, query latency, app stability |
| ACK Deployment | Manifest revision, image digest, readiness probes | Rollout, `Healthy`, business smoke test |
| RAM/KMS | Key/policy recovery path and backup identities | Authorized flow & audit, zero data leaks |

Running **correct template** can clear drift while leaving the system non-compliant. Conversely, running **apply** back to Git can break production if Git has not yet absorbed an incident hotfix. Always identify the true source of truth, evaluate dependencies, and test rollback first.

## 15. Access control and security of the drift governance system

- **RAM:** grant detection roles strictly `Describe/Get/List` scoped by resource/account where supported; isolate remediation roles behind approval gates.
- **Kubernetes RBAC:** limit Argo/Flux service accounts to managed namespaces/kinds; never default developers to `cluster-admin`.
- **Git:** enforce branch protection, CODEOWNERS, PR checks, and audits; updating desired state is a latent production change even prior to apply.
- **Terraform state:** keep OSS backends private with encryption, versioning, locking, and short-lived credentials; state and plans can contain secrets.
- **ROS:** restrict stack update/delete permissions; separate drift detectors from change-set executors.
- **Cloud Config remediation:** OOS/FC wield live mutation power; govern service-linked roles and remediation scope tightly.
- **ActionTrail/SLS:** restrict access to events holding IPs/identities; verify retention and tamper resistance.
- **Secrets/KMS:** keep AccessKeys, DB passwords, and plaintext Secrets out of HCL/YAML/plan outputs.
- **Cross-account:** use Resource Directory/account groups and scoped delegated roles rather than one omnipotent central admin credential.

If a detector loses read permissions or hits state errors, it must report **`DETECTION_FAILED`** and alert on lost observability—never default to `No drift`.

## 16. Key KPIs and SLOs

### 16.1. Measure coverage using the right denominator

Suppose there are **200 critical production resources**:

- 150 reside in Terraform/ROS/GitOps with healthy detectors.
- 20 are checked by Cloud Config rules outside IaC.
- 15 have owners, yet detectors fail or lack support.
- 15 lack clear ownership.

```text
Detected coverage per internal goal:
  = (150 + 20) / 200 = 85%

Detection gap:
  = (15 + 15) / 200 = 15%

Never claim "100% drift-free" from the
150 resources visible to IaC tools alone.
```

**Examples of distinct definitions:** "IaC-managed coverage" equals `150/200 = 75%`, whereas "baseline-monitored coverage" includes Cloud Config. Publish explicit definitions and avoid double-counting assets scanned by two tools.

### 16.2. Operational KPIs

| KPI | Formula/meaning | Used to |
| --- | --- | --- |
| **Asset detection coverage** | Successfully checked resources / total in-scope resources | Expose blind spots |
| **Critical drift open count** | Open unresolved Critical drift findings | Prioritize security response |
| **Mean time to detect (MTTD)** | First detection time − estimated change time | Measure monitoring latency |
| **Mean time to acknowledge (MTTA)** | Owner ack time − alert time | Measure operational responsiveness |
| **Mean/median time to remediate (MTTR)** | Verified resolution − detection | Measure remediation speed |
| **SLA compliance** | Findings resolved on time / total due findings | Track process discipline |
| **Recurring drift rate** | Findings repeating from the same root cause | Expose controller conflicts/process gaps |
| **Unauthorized changes** | Out-of-IaC edits lacking tickets | Track hygiene/break-glass discipline |
| **Detection failure ratio** | Failed scans / total scheduled detector runs | Measure detector reliability |
| **Exception expiry violation** | Expired exceptions still unreconciled | Prevent permanent exceptions |
| **Remediation incident rate** | Incidents caused by remediation / total fixes | Balance compliance and availability |

Illustrative learning SLOs: confirm and triage **Critical internet exposure** rapidly via playbook, review Medium findings within one business cycle, and enforce auto-expiring exceptions with named owners. **Never impose one rigid threshold across every team**; align SLAs with risk appetite and 24/7 staffing.

### 16.3. Cost of drift management

Costs extend beyond licensing:

- Read API quotas and CI runner CPU for frequent Terraform/ROS/Config scans.
- Cloud Config rule evaluations/remediation, ActionTrail/SLS retention, and CloudMonitor/ARMS metrics where metered.
- GitOps controller reconciliation and Kubernetes API request volume.
- Pre-remediation backups/snapshots/DR and staging/canary environments.
- Engineering hours spent on false positives and outages from faulty auto-fixes.

Optimize by **tiering check frequencies**, deduplicating findings, avoiding needless churn on controller-owned fields, storing summaries instead of full state snapshots, and tracking spend per account. Never slash scan frequency on Critical security assets just to save API calls without compensating controls.

## 17. Designing recurring operational schedules

Example schedule (intervals are illustrative only):

| Activity | Suggested cadence | Accountable role | Output |
| --- | --- | --- | --- |
| Cloud Config compliance checks | Per supported rule/trigger | Security | Violations and historical timeline |
| Terraform read-only drift plan | Daily or higher frequency for critical stacks | Platform/IaC owner | Plan summary, detection status |
| ROS stack drift detection | Post-change / daily or weekly by risk | ROS stack owner | Drift status and details |
| Argo CD sync/health check | Continuous controller; alert per SLO | Application SRE | OutOfSync/Degraded alerts |
| Review Critical findings | Immediately on alert via on-call | Security + service owner | Ticket/incident action |
| Review exceptions/break-glass | Daily for open exceptions | Change manager | Expiry tracking and reconcile plan |
| Review unmanaged assets | Weekly | Cloud governance | Owner mapping and gap backlog |
| Drift & rollback staging drill | Monthly/quarterly | Platform + SRE | Evidence and runbook updates |

**Schedule coordination:** avoid running drift scans during active maintenance applies unless checking for Critical incidents. Use state locks, operation status checks, and API backoff to prevent false positives and throttling.

## 18. Hands-on exercise: end-to-end drift detection and remediation

**Lab goal:** build a staging environment containing a VPC, Security Group, one ECS or OSS bucket, and optionally an ACK workload. Make changes strictly inside sandbox/authorized resources. If cloud access is unavailable, use simulated JSON fixtures/snapshots and explicitly mark the lab as **simulated** without claiming live Alibaba Cloud execution.

### Part A — Build inventory and ownership

1. Pick at least **5 resources** and record account/region/physical ID/owner/desired revision.
2. Label which belong to Terraform/ROS, GitOps, controllers like HPA, or unmanaged inventory.
3. Build a field-owner table—e.g., SG ingress owned by `network-team`, Deployment image by GitOps, replicas by HPA.
4. Define 3 compliance rules (private OSS, non-public admin ports, RDS backups) and list measurement tools.

### Part B — Terraform drift

1. Use a workspace managing **one staging resource** with secured remote state and read-only credentials.
2. Run `terraform plan -refresh-only` and `terraform plan`, recording timestamp and Git SHA.
3. Modify **one non-sensitive tag** on the lab resource via console (never test opening dangerous ports).
4. Re-run both commands and document the diff and its state vs. desired meaning.
5. Reconcile actual back to desired via a reviewed change, or update HCL to the new state if approved.
6. Verify a clean plan and zero application impact.

### Part C — ROS and Cloud Config

1. Select a staging ROS stack with a supported resource type.
2. Run **DetectStackDrift**, wait for completion, and save expected/actual properties.
3. Inspect the same resource in **Cloud Config Historical Configuration Changes** and compliance rules; compare both sources.
4. For a valid console edit, choose between **Correct template** and **Update stack** after review and justify why.
5. Document one resource monitored by Cloud Config yet unsupported by ROS drift detection to highlight coverage gaps.

### Part D — ACK GitOps

1. On staging ACK with Argo CD/ACK One GitOps, choose a Git-managed Deployment.
2. Inspect `argocd app get/diff` and Kubernetes health.
3. Simulate editing a non-sensitive annotation via authorized API; observe `OutOfSync` and self-heal policy behavior.
4. With HPA enabled, simulate load-driven replica scaling; compare proper controller ownership declarations against ownership conflicts.
5. Resolve via PR/sync or scoped ownership config without blindly ignoring all fields.

### Part E — Change management workflow

1. Open a **finding ticket** modeled on Section 10.3 with actor, change ID, evidence, severity, owner, and deadline.
2. Pick one reconciliation path (actual → desired, desired → actual, or ownership handoff) and draft backups/rollback/verification checklists.
3. Simulate a 30-minute break-glass exception and verify expiry enforcement so exceptions never linger open.
4. Measure KPIs: detector coverage, detect/triage/reconcile times, and detector failure count.
5. Write a short incident report stating **root cause** and preventive controls (RAM least privilege, PR gates, policy-as-code, release workflow).

**Pass criteria:** learners demonstrate **what drift is and is not**, detect it using right-fit tools, trace actors via ActionTrail/Git/ROS events, separate policy compliance from IaC plans, enforce change approvals/rollbacks, verify post-fix health, and explicitly document **detector blind spots**.

## 19. Operational rollout checklist

- [ ] Inventory complete across account/region/resource type with assigned owners.
- [ ] Every resource/field has one authoritative writer; Terraform/ROS/GitOps/ASG/HPA never fight over properties.
- [ ] Every desired config links to a traceable Git revision or ROS stack version.
- [ ] Detection roles are separated from remediation roles, with zero static root AccessKeys.
- [ ] Terraform state/plans protected via OSS backend with encryption, locking, and scoped permissions.
- [ ] ROS drift checks treat `IN_SYNC` as valid only for supported resource types/fields.
- [ ] Argo CD separates `Synced` from `Healthy` and governs `selfHeal`/`prune` risks.
- [ ] Cloud Config monitoring scope and compliance rules verified, with polling intervals and blind spots documented.
- [ ] ActionTrail and logs have adequate retention and access controls for forensics.
- [ ] Critical drift is prioritized; exceptions require owner, ticket, and expiry.
- [ ] Auto-apply disabled for plans containing replace/destroy or major network/data/identity changes.
- [ ] Every remediation includes peer review, backup/rollback, smoke tests, and drift rescan.
- [ ] Alerts fire on detector failures or unowned resources.
- [ ] Coverage, MTTD, MTTR, recurrence, and drift-management costs tracked.
- [ ] Break-glass and recovery drills practiced periodically in staging.

## 20. Review questions

1. Why does `terraform plan: No changes` fail to guarantee an OSS bucket complies with policy?
2. How does `terraform plan -refresh-only` differ from `terraform apply -refresh-only`?
3. Does an `IN_SYNC` ROS stack prove all ECS/VPC properties are secure?
4. Why might Cloud Config miss a configuration edit that was made and reverted within a few minutes?
5. When Argo CD goes `OutOfSync` because HPA scaled replicas, should you fix desired ownership or immediately sync?
6. What happens if Cloud Config auto-remediation and Terraform manage the same Security Group rule?
7. Why is ActionTrail needed alongside the Cloud Config timeline when investigating incidents?
8. If a production console change was a valid break-glass action, should you revert the resource or update Git?
9. Why can a PR aligning an ROS template to live state be dangerous even if drift turns green afterward?
10. Why is removing a resource from Terraform state not a valid fix for configuration drift?
11. How do you distinguish a detection failure from "no drift" in governance reporting?
12. Which KPI exposes **blind spots** in drift monitoring better than closed-finding counts?

## Official documentation references

- [HashiCorp Terraform — `terraform plan`](https://developer.hashicorp.com/terraform/cli/commands/plan): refresh-only, detailed exit codes, and planning modes.
- [HashiCorp Terraform — `terraform refresh`](https://developer.hashicorp.com/terraform/cli/commands/refresh): why the legacy command is deprecated and state-overwrite risks.
- [Alibaba Cloud ROS — Detect drift on a stack](https://www.alibabacloud.com/help/en/ros/user-guide/detect-drift-on-a-stack): stack states, prerequisites, and drift operations.
- [Alibaba Cloud ROS — Detect drift on a resource](https://www.alibabacloud.com/help/en/ros/user-guide/detect-drift-on-a-resource): prerequisites, logical resources, and limits.
- [Alibaba Cloud ROS — Detect drift on a stack group](https://www.alibabacloud.com/help/en/ros/user-guide/detect-drift-on-a-stack-group): evaluating drift across stack groups.
- [Alibaba Cloud ROS — `UpdateStackTemplateByResources`](https://www.alibabacloud.com/help/en/ros/developer-reference/api-ros-2019-09-10-updatestacktemplatebyresources): aligning templates with live resources after drift detection.
- [Alibaba Cloud Config — Overview](https://www.alibabacloud.com/help/en/cloud-config/latest/what-is-cloud-config): monitoring cloud resources, change history, and compliance.
- [Alibaba Cloud Config — Monitoring scope](https://www.alibabacloud.com/help/en/cloud-config/latest/monitoring-scope-overview): monitored vs. unmonitored resource types.
- [Alibaba Cloud Config — Configuration change history](https://www.alibabacloud.com/help/en/cloud-config/latest/view-the-configuration-timeline-of-a-resource): change nodes, polling intervals, and ActionTrail links.
- [Alibaba Cloud Config — Compliance timeline](https://www.alibabacloud.com/help/en/cloud-config/latest/global-resources-view-the-compliance-timeline-of-a-resource): rule evaluations and compliance status.
- [Alibaba Cloud Config — Remediation overview](https://www.alibabacloud.com/help/en/cloud-config/latest/remediation-settings-overview): OOS/Function Compute remediation and business impact.
- [Alibaba Cloud ActionTrail — Query events](https://www.alibabacloud.com/help/en/actiontrail/user-guide/query-events-in-the-alibaba-cloud-management-console): auditing API changes across ECS/Cloud Config.
- [Argo CD — Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/): `selfHeal`, `prune`, and auto-sync conditions.
- [Argo CD — Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/): field-level diff ignores and ownership.

*Prepared for the `CLOUD_PROVIDERS_ALIBABA` module referencing documentation current as of **2026-11-29**. Supported API names, feature flags, billing, regions/editions, and resource types are subject to change; verify against live consoles and docs for your environment before production operations. This completes content authoring; technical Content QA is a separate step in the curriculum workflow.*
