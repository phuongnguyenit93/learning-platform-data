# Detecting Out-of-Band Resources and Configuration Drift

> **Chapter:** Infrastructure Provisioning  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Direction:** Designing an Internal Developer Platform (IDP) as an internal product: developers self-create services, provision resources, and deploy using the service catalog, templates, and self-service APIs; the platform team ensures policy compliance, platform operations, and developer experience measurement.

## 1. The Problem: Actual Resources No Longer Match What the IDP Recorded

The **billing** team created a staging environment for `invoice-api` through the developer portal. The IDP applied an IaC module creating a private bucket, internal connectivity policies, and cluster workloads. In the service catalog, the environment is marked **Ready**.

One week later, three changes occur outside the standard workflow:

1. An engineer opens the cloud console and creates an extra bucket `billing-export-temp` to test data. That bucket does not appear in the service catalog.
2. An administrator edits permissions on the `invoice-documents` bucket, accidentally allowing broader access than the approved configuration.
3. The autoscaler increases `invoice-api` replicas from two to four under load. Runtime data differs from initial values, yet **this may be a completely valid change**.

If the system merely compares every runtime value against a static YAML file, it may raise false alarms about autoscaling while missing the bucket created outside the IDP. If it only reads Terraform state, the console-created bucket is absent from Terraform's managed resource list. If it blindly trusts self-declared `owner` tags, users could assign resources to another team to evade accountability.

The IDP must detect, explain, and handle two related yet distinct problems:

- **Out-of-band / unmanaged resources:** resources existing in the live environment without a verified management relationship from the platform.
- **Configuration drift:** a platform-managed attribute whose actual state differs from desired state per contracts and policies at evaluation time.

The goal **is not to automatically delete every unfamiliar resource or revert every difference**, but to maintain a trustworthy picture of *what exists, who owns it, what is allowed, and what safe action comes next*.

### Learning Objectives

After this lesson, learners can:

- Distinguish `desired state`, `IaC recorded state`, `observed state`, `resource inventory`, and `catalog projection`.
- Design discovery for out-of-band resources across multiple cloud accounts, clusters, and managed services.
- Classify real drift, permitted runtime variation, out-of-sync states, and unresolved-owner cases.
- Build an evidence-backed detection workflow with impact assessment, reconciliation, and exception management.
- Choose among `reconcile`, `adopt/import`, updating declarations, controlled retention, quarantine, or retirement.
- Protect data, service identities, and IaC state consistency during remediation.
- Build tests, operational metrics, and developer experience for drift detection.

## 2. Five Information Sources to Distinguish

A multi-layered system has no single file holding "absolute truth" about infrastructure.

| Layer | Description | How Can It Be Wrong? |
|---|---|---|
| **Desired state** | Requirements per product contracts, templates, and platform-approved baselines | Not yet applied; may be an older or expired version |
| **IaC recorded state** | Mapping between IaC resource addresses and provider objects plus stored metadata | May miss console edits or partial outcomes |
| **Observed actual state** | What cloud, Kubernetes, database, or other APIs return at check time | Subject to lag, missing read permissions, pagination, ephemeral fields |
| **Platform resource inventory** | List of resources and ownership, environment, provisioner, and lifecycle links managed by the IDP | May miss out-of-band resources or lag in sync |
| **Service catalog projection** | Developer-friendly view for finding services, owners, dependencies, and resources | May show stale status due to event/projector lag |

For example, a bucket may appear in **observed actual state**, while absent from **IaC state** and **inventory**. That makes the bucket an *unmanaged candidate*; it is not yet sufficient evidence to conclude the bucket must be deleted or lacks a valid owner.

In another case, Terraform state records a bucket policy as `private`, while the backend observes `public`. That signals serious drift **if that attribute is governed by the IDP and the backend observed it accurately**.

### Three Comparisons That Must Not Be Collapsed Into One

1. **Declared ↔ recorded:** how does IaC code differ from current state? Used to generate meaningful plans for IaC-managed resources.
2. **Recorded ↔ observed:** was backend state modified outside IaC? Requires refresh/reconciliation and explaining discrepancies.
3. **Inventory ↔ discovered:** beyond registered resources, what else exists in the account/cluster? Used to catch unmanaged or orphan candidates.

Conceptual diagram:

~~~mermaid
flowchart LR
    D["Desired state: contracts + baseline"] --> M["IaC / controller"]
    M --> S["Recorded state"]
    M --> R["Observed resources"]
    S <-->|refresh / plan| R
    R --> DISC["Discovery scanner + event feeds"]
    DISC --> RECON["Reconciliation engine"]
    D --> RECON
    S --> RECON
    INV["Resource inventory + ownership"] --> RECON
    RECON --> FIND["Findings + evidence + actions"]
    INV --> CAT["Service catalog"]
    FIND --> CAT
~~~

**An observed difference does not automatically equal a policy violation.** Drawing a conclusion requires knowing who owns the attribute, what state is desired, whether an exception or active operation applies, and whether the observation data is fresh enough.

## 3. Classifying Situations Before Remediating

Using a shared taxonomy across APIs, dashboards, audits, and alerts helps the platform team avoid wrong reactions.

| Finding Type | Signal | Example | Typical Response |
|---|---|---|---|
| `UNMANAGED_RESOURCE` | Backend has a resource without a verified management source | Bucket created in console | Identify owner, evaluate policy and lifecycle |
| `ORPHAN_CANDIDATE` | Record/resource lacks a valid owner or active service | Volume attached to a decommissioned service | Verify consumers/retention before retirement |
| `CONFIGURATION_DRIFT` | Platform-owned attribute differs from desired | Bucket opened to public | Inspect evidence; prioritize restoring policy |
| `POLICY_VIOLATION` | Actual state breaks guardrails regardless of source | Encryption removed, overly broad IAM | Prioritize by risk and authority |
| `EXPECTED_RUNTIME_VARIATION` | Attribute changed via authorized automation | Replicas scaled up by HPA | Do not revert to a fixed number |
| `IN_PROGRESS_CHANGE` | Accepted operation has not yet completed | DNS migrating across regions | Monitor operation and wait thresholds |
| `APPROVED_EXCEPTION` | Deviation permitted within scope and TTL | Temporary firewall rule via break-glass | Track TTL, conditions, and revocation |
| `OWNERSHIP_CONFLICT` | Two sources claim management of the same resource | Two Terraform states manage one bucket | Block conflicting writers and resolve ownership |
| `UNKNOWN_OR_STALE` | Insufficient evidence, API error, or stale data | Scanner lacks list permissions | Report coverage gap; never conclude safe |
| `CATALOG_SYNC_LAG` | Resource/inventory accurate while catalog lags | Newly provisioned bucket missing in portal | Resync projection; never create a duplicate resource |

A single finding can carry **multiple labels**. An unmanaged bucket with public access is both `UNMANAGED_RESOURCE` and `POLICY_VIOLATION`; remediation priority must follow real risk, not merely the category name.

### Do Not Turn Every Difference Into Drift

In Kubernetes, controllers generate `status`, `resourceVersion`, `managedFields`, running pod counts, or autoscaler-adjusted values. Doing raw string diffs on YAML and alerting on every discrepancy creates massive noise.

A comparator must recognize fields across three groups:

- **Managed desired fields:** declared by the platform or authorized developers; divergence from the source of truth can be drift.
- **System/computed fields:** backend-generated; generally evaluated via conditions or ignored for routine diffs.
- **Shared or delegated fields:** managed by another controller, autoscaler, or authorized emergency mechanism; requires explicit ownership and semantic rules.

Avoid broad `ignoreChanges: "*"` lists to silence alerts—that can hide unauthorized privilege escalations. Every exclusion needs an owner, scope, and rationale.

## 4. From Service Catalog to Reconcilable Resource Inventory

The **service catalog** is the product surface where developers discover services, templates, owners, and environments. Detecting out-of-band resources requires a **resource inventory** queryable by account, region, cluster, provider type, environment, and physical locator.

Illustrative resource record model:

~~~yaml
apiVersion: platform.example.org/v1
kind: ResourceInventoryRecord
metadata:
  resourceRef: storage://billing/invoice-api/staging/invoices
spec:
  serviceRef: service://billing/invoice-api
  environmentRef: environment://billing/invoice-api/staging
  ownerTeamRef: team://billing
  capability: object-storage
  management:
    source: iac
    stateRef: state://billing/staging/invoice-api/storage
    implementationVersion: object-store-v3
    desiredRevision: "git:8d4e1f"
  physical:
    provider: provider-a
    accountRef: cloud-account://staging-a
    region: region-a
    locatorRef: provider-resource://object/obj-stg-42b72
status:
  lifecycle: Active
  observedGeneration: 12
  lastObservedAt: "2026-12-01T08:30:00Z"
  compliance: Compliant
~~~

This is a **schema for learning design**, not a standard format of a real tool. Fields like `accountRef` and `locatorRef` may be internal details shown only to authorized viewers. `desiredRevision` and `observedGeneration` must match true versioning semantics in real deployments; do not assume every API supplies them.

An out-of-band discovered resource may lack a trusted `serviceRef`. Instead of fabricating a link, create a **discovered resource record** with `OwnershipUnverified` status and discovery source evidence.

### Stable Identity and Matching

Use a **scoped physical identifier key** such as provider + account/tenant + region/cluster + resource type + provider resource ID. Display names or tags are usually insufficient because they can collide, change, or be edited manually.

Matching must guard against:

- Identical resource names in two accounts.
- Provider IDs reused after deletion if lifetimes are ignored.
- Two IaC states claiming to manage one physical locator.
- Service renames preserving the stable service ID.
- Migrated resources having a new physical ID while keeping the logical resource reference per contract.
- In-progress import/adoption where inventory and state are transitioning.

### Separate Owner and Consumer Relationships

A shared resource may be managed by `platform-data` while consumed by multiple teams' services. Never treat a resource as orphaned simply because its direct owner is not the consuming team; check **verified owner**, **consumer bindings**, and **lifecycle dependencies**.

~~~mermaid
flowchart TB
    TEAM["Team: platform-data"] -->|owns| DB["Shared database"]
    DB -->|registered as| INV["Platform resource inventory"]
    C1["checkout-api/prod"] -->|consumes| DB
    C2["report-worker/prod"] -->|consumes| DB
    INV --> CAT["Service Catalog"]
    SCAN["Discovery scanner"] -->|observes| DB
    SCAN --> F["Finding if relationship or policy diverges"]
    CAT --> C1
~~~

## 5. Two Primary Detection Sources: State Scans and Change Events

An IDP can combine **periodic reconciliation** with **event-driven discovery**.

### 5.1. Periodic Scanning

A scanner uses read identities within granted scopes to list resources across cloud accounts, regions, clusters, and service types.

Strengths:

- Discovers resources created before the IDP existed.
- Catches resources created via consoles or external pipelines.
- Verifies current state even if earlier events were lost.
- Suits full periodic inventory reconciliation.

Limitations:

- API pagination, rate limiting, quotas, eventual consistency.
- Some resource types cannot be listed via a single API.
- Multi-account/multi-region scanning takes time and money.
- Insufficient read permissions cause missing data, producing **false negatives**.
- Periodic scans carry detection latency bounded by interval and runtime.

**Never treat an empty result as "no resources exist" if the scanner lacked permissions or failed on a page.** The system must record coverage per account/region/type and scan status.

### 5.2. Change Events and Audit Feeds

Cloud activity logs, API audit events, Kubernetes audits, or other event streams can report when resources are created, modified, or deleted.

Strengths:

- Fast detection of out-of-process activity.
- Adds context such as principal, timestamp, API action, and request source.
- Valuable for alerting on sensitive edits like public policies or IAM permissions.

Limitations:

- Events can arrive late, duplicated, or be dropped due to forwarding misconfigurations.
- An "API request accepted" event does not prove resource creation finished.
- Audit retention is finite; different event sources vary in detail.
- Events often carry identifiers requiring normalization and inventory correlation.

A **pragmatic architecture** uses events for rapid detection and periodic scans to verify final state and recover from missed events.

### Example Discovery Flow

~~~mermaid
flowchart TD
    EVENTS["Provider / cluster audit events"] --> INGEST["Event ingestion"]
    SCAN["Periodic inventory scan"] --> INGEST
    INGEST --> NORMALIZE["Normalize provider locator + scope"]
    NORMALIZE --> DEDUPE["Deduplicate, version, freshness"]
    DEDUPE --> MATCH["Match inventory, state, ownership"]
    MATCH --> DIFFER["Compare desired vs observed by field ownership"]
    DIFFER --> CLASSIFY["Findings: unmanaged, drift, violation, expected"]
    CLASSIFY --> RISK["Triage risk + evidence confidence"]
    RISK --> ACTION["Alert / review / reconcile / adoption / retention"]
    ACTION --> CATALOG["Catalog + operation + audit"]
~~~

Ingestion must handle **idempotency and event ordering**, because an older event may arrive after a newer scan. Never rely on timestamps from unsynchronized clocks as sole ordering proof; use provider resource versions, sequences, revisions, or the latest trusted observation mechanism when available.

## 6. Modeling Finding Data and Evidence

A useful finding for developers and platform operators needs more than a resource name.

| Finding Field | Meaning |
|---|---|
| `findingId` | Stable ID for deduplication and history |
| `resourceLocator` | Physical ID + provider/account/region/type for disambiguation |
| `resourceRef` | Logical IDP reference if verified |
| `serviceRef` / `ownerRef` | Verified relationships or unknown status |
| `category` | Unmanaged, drift, violation, stale, orphan candidate, etc. |
| `fieldPaths` | Divergent attributes and each attribute's ownership |
| `expected` / `observed` | Sensitive-filtered values or descriptions |
| `source` | Scanner, audit feed, Terraform plan, controller status, etc. |
| `firstSeen` / `lastSeen` | Initial detection and latest verification timestamps |
| `confidence` | Certainty of matching, freshness, and observation source |
| `severity` | Impact tier based on risk, data, environment, blast radius |
| `operationContext` | Whether a valid operation/migration/exception is active |
| `recommendedAction` | Investigate, fix declaration, reconcile, adopt, retire, quarantine |
| `status` | Open, Acknowledged, Investigating, ApprovedException, Resolved, etc. |

Example record **with sensitive data stripped**:

~~~yaml
apiVersion: platform.example.org/v1
kind: InfrastructureFinding
metadata:
  findingId: finding-2026-1201-027
spec:
  category: CONFIGURATION_DRIFT
  resourceRef: storage://billing/invoice-api/staging/invoices
  detection:
    source: provider-inventory-scan
    observedAt: "2026-12-01T08:32:00Z"
    desiredRevision: "git:8d4e1f"
    fieldPath: storage.publicAccess
    expected: blocked
    observed: enabled
  impact:
    dataClassification: internal
    severity: high
    confidence: verified
  context:
    activeOperation: none
    approvedException: none
status:
  phase: Open
  ownerTeamRef: team://billing
  recommendedAction: restore-private-access
~~~

This example illustrates structure only. **Never unconditionally expose** details like IAM policies, object lists, or internal account names on catalog pages without permission checks. Sensitive attributes can be shown as summarized diffs linking to a controlled investigation system.

### Quality Gate for Evidence

Before auto-remediating or retiring resources, ask:

1. Does the resource locator unambiguously identify the target object?
2. Did the observation source hold sufficient permissions and cover that resource type?
3. Is the check fresh and reflecting post-operation settled state?
4. Are the desired revision and policy version used for comparison still valid?
5. Is the field platform-managed?
6. Is there an active approved exception or emergency change?
7. Could the discrepancy be lag from eventual consistency?

When evidence is insufficient, transition the finding to `NeedsVerification` or `Unknown`. **Never treat missing data as safe or as justification for automated deletion.**

## 7. Drift Detection with Terraform/OpenTofu and IaC State

For resources managed by Terraform or OpenTofu, `plan`/`refresh` can highlight discrepancies caused by out-of-IaC edits within the tool's tracked resources.

An illustrative workflow in a **trusted runner**, with state backend and provider credentials configured:

~~~bash
terraform init -input=false

# Plan comparing configuration against refreshed state without applying changes.
terraform plan -input=false -lock-timeout=5m -out=drift-check.tfplan

# Extract machine-readable data into a strictly permissioned artifact store.
terraform show -json drift-check.tfplan > restricted-drift-check.json

# Inspect observed drift against state without altering configuration.
terraform plan -refresh-only -input=false
~~~

This **is not a complete production script** and should not be run from random personal workspaces. Protect state, raw plans, and JSON outputs as they can hold sensitive data. Tools, providers, and backends vary by version and behavior; verify against your deployed environment.

### Reading Results Accurately

- **Normal plan** compares desired config against current state (plus refresh data where applicable); it shows what changes would converge the resource toward target config.
- **Refresh-only plan** focuses on IaC state updates from observed remote state, yet *planning alone does not write state*. Applying a refresh-only update is a distinct action requiring control.
- **State-only inspection** shows resources known to state, but cannot detect resources completely absent from state.
- **No-op plan** within IaC scope does not prove an account/cluster lacks unmanaged resources or that application policies are sound.
- **Replace or delete** proposed by a plan can destroy data. Drift remediation must still pass through preview, policy, and approvals.

### Example: Drift from Console Edit

The bucket's desired configuration is `publicAccess = blocked`. An administrator edits the policy to open access. The plan may show restoring private permissions; the scanner may also emit a finding if it reads effective policy.

If the cloud API responds that the policy update was accepted while not yet active on all requests, `PolicyApplied` and `PolicyVerified` may need to be separated. **Never declare risk resolved simply because `apply` exited 0.**

### What Can Terraform Miss?

Terraform normally does not manage resources outside its config/state unless supplementary lookups/checks exist. It also does not inherently know whether external consumers depend on a resource, whether business data is irreplaceable, or whether security just granted an exception.

Therefore, **inventory scanning outside IaC is a complementary capability**, not a replacement for `plan`/`refresh`.

## 8. Drift Detection with Kubernetes, GitOps, and Controllers

In Kubernetes, multiple controllers create and update objects concurrently. Understand **field ownership** before diffing.

| Object / Attribute | Common Desired Source | What to Watch Out For |
|---|---|---|
| Deployment image, resources, env config | GitOps/CI or platform deployment controller | Avoid direct edits that controllers overwrite |
| Deployment replicas | GitOps or HPA depending on design | When HPA controls scaling, runtime counts validly vary |
| Pod/status, timestamps | Kubernetes control plane | Do not treat status/computed fields as drift |
| NetworkPolicy | Platform/network controller or GitOps | Permissive drift can be severe |
| ServiceAccount/workload identity binding | Identity/platform controller | Verify issuer, scope, and effective permissions |
| Managed CRD | Dedicated operator | A CRD may manage external cloud resources |
| Admission-generated defaults | Admission/defaulting controller | Compare effective policy rather than raw YAML strings |

Some GitOps tools report `OutOfSync` or diff manifests against live objects. However, **OutOfSync does not automatically mean a policy violation**, and synced status does not prove external dependencies are ready.

### HPA Example

Suppose a Deployment initially specifies two replicas while an HPA is authorized to scale between 2 and 6. When runtime shows five replicas, that is likely **EXPECTED_RUNTIME_VARIATION**. If an administrator edits HPA `maxReplicas` from 6 to 100 in violation of policy, that is drift on a different managed field.

The right approach compares:

- Desired HPA policy: min/max replicas, metric targets, ownership.
- Actual HPA state: spec and status.
- Running pod count: operational telemetry, not necessarily config drift.

### Direct Edits Outside GitOps

An engineer edits a NetworkPolicy directly in the cluster to restore connectivity during an emergency. GitOps may revert it on the next reconcile loop, fighting the operator.

Establish an **authorized emergency override path**: scope, justification, expiration, approver, audit, and policy for returning to desired state. Avoid asking SREs to mitigate incidents while controllers silently overwrite every fix unannounced.

### CRDs Provisioning External Resources

A `ManagedDatabase` custom resource in-cluster may instruct an operator to provision a cloud database. Diffing only the CRD spec against Git is insufficient: the external database could have been altered or deleted.

The IDP must combine **operator conditions**, backend inventory, service identity, and the resource relationship graph to know the true end state of the provisioned capability.

## 9. Finding Resources Created Outside the Platform

A scanner can identify unmanaged candidates by subtracting **verified managed inventory** from **observed resources**.

~~~text
discoveredPhysicalKeys = listAllSupportedResources(scope)
managedPhysicalKeys = verifiedInventory.activePhysicalLocators(scope)

unmatched = discoveredPhysicalKeys - managedPhysicalKeys

for resource in unmatched:
    if discoveryCoverageIncomplete(resource.scope):
        createFinding(UNKNOWN_OR_STALE, resource)
        continue

    if isInKnownProvisioningWindow(resource):
        createFinding(IN_PROGRESS_CHANGE, resource)
        continue

    createFinding(
        UNMANAGED_RESOURCE,
        physicalLocator = resource.key,
        evidence = observedMetadataAndAuditEvents(resource),
        ownership = "unverified"
    )
~~~

This pseudocode **does not** automatically remediate, grant access, or retire resources. Real implementations must account for uniqueness, aliases, migrations, multiple states, provider eventual consistency, and temporary resources managed by other systems.

### Tags and Naming Conventions Help, But Are Not Enough

Labels such as `owner`, `service`, `environment`, `managed-by`, and `cost-center` aid filtering and lookup. However, they can be:

- Mistyped or omitted by the creator.
- Copied from another resource.
- Edited out-of-band after creation.
- Unsupported by the provider on some resource types.
- Referencing an outdated team name.
- Spoofed by any principal permitted to write tags.

**Tags are secondary evidence, never sole proof of authorization or ownership.** Governance rights come from verified identities, inventory, and workflows. When tags conflict with audit/provider ownership, investigate.

### Distinguishing Three Types of Unmanaged Resources

1. **Authorized but not yet onboarded to the IDP:** e.g., legacy infrastructure managed separately by an infrastructure team.
2. **Created out-of-band with a valid owner:** e.g., a team spun up a test resource directly; needs review, adoption, or retirement.
3. **Unknown owner or policy violation:** requires priority triage, quarantine, or retirement based on risk and contained data.

Do not equate `managed-by != IDP` with `unauthorized`. Organizations often operate legacy IaC systems, SaaS, data platforms, or infrastructure validly governed under another source of truth.

## 10. Verifying Ownership and Resolving Source of Truth

When a bucket is found outside inventory, the first question is not "delete or keep?" but **"who has authority to decide and which system currently manages it?"**

An ownership-verification workflow can inspect:

1. Audit events recording which principal created the resource, when, and how.
2. Cloud account/project identity and principal permissions.
3. Tags, naming conventions, and billing metadata as supporting signals.
4. Other repositories/CI/IaC states declaring the same resource, within authorized lookup scope.
5. Workloads and access bindings referencing the resource.
6. Service catalog, approved changes, incident records, and exceptions.
7. Confirmation from appropriate owners when evidence is incomplete.

If **two states both claim management of one resource**, never blindly let both keep applying. That is `OWNERSHIP_CONFLICT`; block potentially colliding writers, designate one authoritative desired-state source, and run a controlled handover.

If a resource sits outside the catalog yet belongs to a validly managed legacy system, the right solution may be **registering a discovery link** to the owning system rather than forcing an import into IDP Terraform state.

### Trust Boundaries

A developer must not slap `serviceRef: team-b/prod` onto team B's resource to gain administrative control through the IDP. Claiming resource ownership must verify provenance, requester authority, and consent from the current owner where needed.

Similarly, a scanner with read access across many accounts should not simultaneously be a cloud admin able to delete everything it finds. Separate **discovery identity**, **policy evaluation identity**, and **remediation identity** under least privilege.

## 11. Policy-Driven Comparison to Avoid False Alarms

A drift engine should consume **capability contracts** and **field ownership** to know which differences matter.

For example, the `standard-private` storage profile may specify:

- Encryption mandatory.
- Public access blocked.
- Versioning configured per request.
- Retention per class and data policy.
- Physical bucket name determined by provider/platform.
- Object count and data volume vary freely with workload.

| Field | Expected | Observed | Conclusion |
|---|---|---|---|
| `storage.publicAccess` | blocked | enabled | Policy violation / security drift |
| `storage.encryption` | enabled | disabled | Policy violation |
| `storage.versioning` | enabled | disabled | Managed-field drift |
| `storage.objectCount` | Unconstrained | 18,000 | Operational metric, not drift |
| `storage.providerId` | Provider-assigned | Changed after approved migration | Verify migration status |
| `storage.retentionDays` | 90 per contract | 30 | Drift or retention violation; check semantics |
| `compute.currentReplicas` | HPA allows 2–6 | 5 | Valid runtime variation |
| `network.allowedCallers` | `checkout-api` | `checkout-api` + anonymous | Severe security drift |

**"Expected" values must be evaluated against the right versioned policy snapshot**, because defaults and baselines evolve over time. If a new security baseline mandates encryption, define a rollout plan and compliance deadline for older resources rather than assuming every resource complies instantaneously before migration.

### Unknown Fields and Incomplete Observation

A provider API may omit full IAM permissions, or backend encryption may not reduce to a simple boolean. When the system cannot observe a critical condition, conclude `Unknown` or `NeedsVerification`, never `Compliant`.

For sensitive guardrails like public access and identity privileges, verify **effective permissions** rather than reading one layer's field while ignoring account-level, org-level, gateway, or resource-share policies.

## 12. Assessing Risk and Prioritizing Remediation

Do not process queues strictly by discovery timestamp. An unowned public database in production outranks an expired dev object store awaiting verification.

A risk model should weigh:

| Factor | Example | Impact on Priority |
|---|---|---|
| Environment and criticality | Production payment API | Higher priority |
| Data classification | PII, financial, irreplaceable data | Data and regulatory protection |
| Exposure and permissions | Public internet, anonymous access, admin role | Potential high-severity security incident |
| Blast radius | VPC gateway / shared DB used by many services | Requires multi-owner coordination |
| Age and lifecycle | Long-lived resource with no owner | Cost creep and support risk |
| Cost/usage | Idle high-cost test instance running 24/7 | Budget-control priority |
| Confidence/freshness | Sufficient read permissions and recent scan? | Avoids acting on weak evidence |
| Reversibility | Would deletion lose data? Valid backups exist? | Guides review, quarantine, or retention |
| Active operation/exception | Ongoing migration, valid emergency override | Avoids disrupting legitimate work |

Severity tiers (`critical/high/medium/low`) and response SLAs are internal policies that must be published. **Never let a single numeric risk score automatically authorize data destruction**; mandatory approvals and retention checks must remain hard policy gates.

### Difference Between Security Remediation and Cleanup

For a bucket accidentally opened publicly, **immediately blocking public access via an authorized security workflow** may be warranted even before the owner is fully confirmed. However, **deleting the bucket** could wipe data actively used by another system. The two actions carry vastly different impacts: blocking unauthorized access versus destroying resources.

If quarantining risks breaking operations, balance urgency, blast radius, and operator authority. Never assume every quarantine is zero-impact to applications.

## 13. Choosing the Right Remediation: Not Just "terraform apply"

Depending on finding category and ownership, the platform has multiple remediation paths.

| Remediation Path | When Appropriate | Required Controls |
|---|---|---|
| **Reconcile to desired state** | IDP-managed field edited out-of-band | Plan, policy, lock, disruption assessment |
| **Accept change and update declaration** | Valid change intended to persist | Review, contract/config update, audit |
| **Register externally owned resource** | Another system is authoritative manager | Verified owner, external ref, support runbook |
| **Adopt/import into IaC** | Valid resource moving under IDP management | No competing writer, non-destructive plan, handover approval |
| **Approved exception** | Temporary justified deviation | Scope, approver, TTL, review, and revocation |
| **Quarantine/restrict access** | Dangerous, unauthorized resource | Impact and recoverability check |
| **Retire/delete** | No consumers left and eligible for deletion | Backups, retention, preview, owner approval |
| **Investigate** | Ownership, freshness, or impact unclear | Preserve evidence and assign appropriate reviewer |

### Illustrative Decision Flow

~~~mermaid
flowchart TD
    F["New finding"] --> V{"Evidence trustworthy enough?"}
    V -->|Not yet| A["NeedsVerification + rescan"]
    V -->|Yes| P{"Severe guardrail violation?"}
    P -->|Yes| S["Security triage / controlled quarantine"]
    P -->|No| M{"Verified source of truth exists?"}
    M -->|Yes| D{"Differs from desired on managed field?"}
    D -->|No| N["Ignore valid variation / update info"]
    D -->|Yes| R["Preview reconcile or update desired state"]
    M -->|No| O["Find owner, audit, consumers, retention"]
    O --> T{"Ownership verified?"}
    T -->|Yes| H["Adopt / register external / retire per policy"]
    T -->|No| Q["Quarantine candidate + review"]
    S --> X["Verify effective policy + audit"]
    R --> X
    H --> X
    Q --> X
    X --> C["Update inventory, catalog, finding status"]
~~~

Any branch capable of altering access permissions or resources must enforce authorization. Just because a system *can* auto-remediate technically does not mean internal policy *permits* every action.

## 14. Automated Reconciliation: When Is It Safe Enough?

**Auto-remediation** shines for repetitive, easily verified, bounded-impact drift—for instance, restoring a mandatory platform governance tag or reapplying a verified baseline network policy.

Before enabling auto-repair, verify:

1. **Field owner:** platform is the verified desired-state source.
2. **Desired revision:** source configuration holds valid version/approval.
3. **Observation quality:** data is fresh, without permission errors or partial scans.
4. **Conflict detection:** no active operation, migration, or emergency override is touching the resource.
5. **Risk guardrail:** action neither deletes data nor replaces resources outside policy.
6. **Idempotency:** retries create no duplicate resources or permissions.
7. **Concurrency:** operation locks and state locks apply within scope.
8. **Verification:** effective state is checked post-action; failures escalate.
9. **Rate limits and circuit breakers:** prevent tug-of-war loops when another controller/actor disagrees.
10. **Audit and ownership:** record which mechanism decided, applied, and verified.

### Example Bounded Auto-Reconcile

~~~text
remediate(finding):
    require(finding.category == "CONFIGURATION_DRIFT")
    require(finding.evidence.isFreshAndComplete)
    require(finding.resource.ownerVerified)
    require(finding.changedFieldsArePlatformOwned)
    require(noActiveConflictingOperation(finding.resource))
    require(noValidException(finding.resource, finding.fields))

    proposal = buildChangePreview(finding)
    if proposal.isDestructiveOrHighRisk:
        return requestApproval(proposal)

    if not policy.allowsAutomaticRepair(proposal):
        return manualReview(proposal)

    acquireOperationLock(finding.resource)
    try:
        revalidateResourceAndDesiredRevision(proposal)
        applyIdempotently(proposal)
        verifyEffectiveState()
        recordAuditAndCloseFinding()
    finally:
        releaseOperationLock()
~~~

This pseudocode illustrates concepts only. Production backends require state machines, retries, fencing, provider error handling, and failure-window controls.

### Avoiding Drift Loops

If an HPA adjusts replicas while GitOps keeps forcing a static count, both systems act "correctly" per their own sources while causing pointless churn. The fix is **clarifying field ownership**, not cranking up reconciliation frequency endlessly.

When an SRE uses break-glass to adjust policy, the IDP must see a valid exception/handover. When the exception expires, follow explicit rules for restoration, notification, and dependency checks rather than blindly triggering a risky action unverified.

## 15. Adoption/Import: Bringing Out-of-Band Resources Under Management

A resource absent from IaC state does not become Terraform-managed simply by adding a line to the catalog.

### Before Adopting

Verify:

- Exact physical resource locator, not already claimed by another state/controller.
- Owner, team, service, environment, and who is authorized to request adoption.
- Stored data, retention, backups, RPO/RTO, and dependent consumers.
- Current access permissions, compliance state, encryption, and region.
- Corresponding IaC configuration can express current state without forcing replacement.
- Target module, provider, and state key; isolation and permission boundaries.
- Migration/transfer of ownership approved by the legacy system.

### A Safe Adoption Workflow

1. **Discover:** scanner creates a resource discovery record with evidence.
2. **Verify:** owner and current managing system are confirmed.
3. **Plan:** author desired configuration matching the live resource and product contract.
4. **Prevent conflicts:** halt the legacy writer or schedule controlled management handover.
5. **Import/adopt:** use the mechanism supported by your tool and version; Terraform supports state resource import when properly configured.
6. **Post-import plan:** inspect diff, especially replace/delete, security drift, permission shifts, and costs.
7. **Review/approval:** disruptive or data-bearing adjustments must follow policy.
8. **Verify:** observe resources and outputs; verify access bindings.
9. **Publish:** create logical `resourceRef`, link owner/service/environment, version, and runbook in inventory/catalog.
10. **Decommission legacy permissions:** only after successful handover and confirming no legacy writer remains active.

### Pitfalls to Avoid During Import

Import binds a physical resource to an IaC address. It **does not automatically generate secure policies**, populate every resource attribute into config, or guarantee the application won't suffer downtime on the next plan.

Never use import to "grab" another team's resource merely because its ID showed up in a scan. Adoption must be an **authorized ownership transition**.

### When a Resource Remains Managed by Another System

For example, a legacy database operated by the data team via its own workflow while the IDP only needs services to discover it and create connections. The clean solution is creating an **external-managed resource reference** with owner, SLA, policies, and access bindings. Do not force the database into IDP state if doing so introduces two competing controllers.

## 16. Retiring Unfamiliar or Orphaned Resources: Preserving Data and Dependencies

A resource tagged `environment=dev` is not automatically safe to delete. It may hold irreplaceable test data, support internal tooling, or carry mandatory retention.

### Safe Steps Before Deletion

1. **Identify resource and owner:** physical ID, logical ID if any, creation source, and confidence level.
2. **Check consumers:** network connections, workload bindings, storage clients, service catalog dependencies.
3. **Verify data:** data classification, retention, backups, legal hold, restore capability.
4. **Assess impact:** delete/replace preview, cost, downtime, blast radius.
5. **Approve:** owner/data owner/platform operator as required.
6. **Schedule execution window:** notify consumers, define recovery plan and timeouts.
7. **Retire in order:** revoke permissions, dependencies, or workloads per lifecycle; never sever connections unplanned.
8. **Verify:** provider confirms deleted/retained status; permissions, billing, and inventory match.
9. **Audit/tombstone:** preserve history per policy; prevent unauthorized reuse of old IDs.

**Retain** is also a valid outcome. Compute environments can be deleted while keeping object storage until retention expires, assigning a clear owner and blocking old workloads.

### Resources Deleted Out-of-Band

If the scanner finds a resource vanished in the provider while IaC state still expects it, that is not an "orphan needing cost cleanup"—it is a **missing managed resource**. Evaluate whether to recreate, restore data, or update desired state. Blindly recreating an empty database can mask a data-loss incident.

## 17. End-to-End Example: Out-of-Band Bucket and Publicly Exposed Bucket

Suppose an IDP tracks two resources in a staging cloud account:

- `invoice-documents`: registered under `service://billing/invoice-api`, IaC-managed, contract requires private.
- `billing-export-temp`: created via console during testing; no inventory record.

The latest scan reports:

| Resource | Inventory | Observed | Initial Conclusion |
|---|---|---|---|
| `invoice-documents` | Managed, private expected | Public access enabled | Security drift + policy violation |
| `billing-export-temp` | No record found | Private, contains objects | Unmanaged candidate, owner unverified |

### Handling `invoice-documents`

1. Match provider locator and approved desired revision.
2. Confirm whether public access is effectively active across policy layers.
3. Check for active operations or valid exceptions; if none, treat as a high-severity security finding.
4. Apply the appropriate protection workflow, potentially restricting access urgently under authorized privileges.
5. Generate a plan/operation restoring the `private` contract; avoid replacing the bucket or deleting data.
6. Verify effective permissions, audit root cause, and close the finding with evidence.

### Handling `billing-export-temp`

1. Check creation audit logs to find the creating principal and timestamp, mapping to team/owner.
2. Inspect objects in the bucket, access grants, consumers, retention, and costs.
3. If the team confirms it is needed, choose between registering an external resource or adopting into the IDP per policy.
4. If no longer needed, generate a retire/delete preview; check backups and data before approval.
5. If no owner is identified yet, leave as `OwnershipUnverified` and continue investigation or quarantine per risk policy.
6. Update inventory, service catalog, and audit trails after final resolution.

**Never use a single "Fix all" button** to both restore private access on a critical bucket and delete an unverified-owner bucket containing data.

## 18. Operating Across Many Accounts, Clusters, and Providers

As resource counts grow, the main challenge shifts from writing a scan loop to **data coverage and trustworthiness**.

### Scanning Scope

Maintain a **coverage matrix**:

| Axis | Example | Why It Matters |
|---|---|---|
| Account/project/subscription | Dev, staging, prod, shared | Prevents missing organizational boundaries |
| Region/zone | Permitted deployment regions | Spots resources in unintended regions |
| Provider/service type | Compute, object storage, IAM, DB, network | Listing APIs and policies vary |
| Cluster/namespace | IDP-supported clusters and namespaces | Separates IDP-managed workloads from others |
| Scan mode | Event, periodic, on-demand | Tracks freshness and lost-event behavior |
| Permission coverage | Has list/get/policy-read permissions? | Prevents "not seen" from being read as "does not exist" |
| Last success | Timestamp of complete error-free scan | Flags stale findings |
| Ownership domain | Team, platform, legacy, external | Prevents mis-scoped adoption/cleanup |

### Scaling Discovery

- Use pagination and backoff retries for provider rate limits.
- Bound concurrency per account/region and API quota.
- Maintain checkpoints to resume partial failures.
- Record `lastSuccessfulScan`, `lastPartialScan`, record counts, and error codes.
- Deduplicate events and advance versions only on newer evidence.
- Track hard-to-scan or unsupported resource types in capability backlogs with clear status.
- Control discovery API costs and scanner telemetry.
- Never use write-privileged cloud-admin provisioning credentials for read-only discovery.

Scans may require **consistent snapshot logic** or at least handling resources created/deleted mid-scan. Never claim inventory at a single timestamp is 100% exact if different APIs are queried at different times.

### Balancing Fast Detection and Alert Noise

Newly created events may fire before the IDP workflow finishes registering a resource. A **grace period** or correlation with active operation IDs helps, with exceptions for urgent security risks. Never delay alerts on opening public access just because a "resource is new" if policy demands immediate blocking.

## 19. Developer Experience: Findings Must Lead to Action

For developers, a generic `Drift detected` alert helps very little. The portal should answer:

- Which resource and service/environment are affected?
- Which field diverged and why is that field controlled?
- How old is the evidence and what is its confidence?
- What is the impact on cost, permissions, data, and availability?
- Is an operation or exception already pending?
- Does the user have permission to fix it, or must they contact platform/security?
- After remediation, what condition proves the resource returned to desired state?

### Example Notice on a Service Page

> **Finding: Private access drift — `invoice-documents`**  
> Environment: staging · Owner: billing  
> Desired state: private access only.  
> Latest observation: public access policy enabled; effective exposure check required.  
> Severity: High per illustrative internal policy.  
> Actions: View filtered diff, check active operations/exceptions, request restoring private access.  
> Evidence: latest scan with permission-scoped audit link.

Developers do not need raw IAM policies or Terraform state to grasp the problem. When users lack permission to fix it themselves, the UI must provide a **clear support path** and track the finding.

### Discovery and Remediation Status API

~~~http
GET /v1/services/invoice-api/findings?environment=staging

HTTP/1.1 200 OK
Content-Type: application/json

{
  "findings": [
    {
      "findingId": "finding-2026-1201-027",
      "category": "CONFIGURATION_DRIFT",
      "resourceRef": "storage://billing/invoice-api/staging/invoices",
      "fieldPath": "storage.publicAccess",
      "severity": "high",
      "phase": "Open",
      "lastObservedAt": "2026-12-01T08:32:00Z",
      "recommendedAction": "restore-private-access"
    }
  ]
}
~~~

This API is a **design illustration**, not a live endpoint. Enforce authorization on both finding lists and audit details. A `Resolved` finding can recur; detectors should store `firstSeen`, `lastSeen`, `resolvedAt`, recurrence count, and evidence.

## 20. Measuring Detection Reliability and Platform Quality

Counting total drift events is insufficient. More findings may reflect a better scanner rather than deteriorating infrastructure.

| Metric | Suggested Definition | Decision Supported |
|---|---|---|
| **Discovery coverage** | Share of in-scope account/region/type partitions scanned cleanly | Finds blind spots and missing permissions |
| **Inventory linkage coverage** | Share of observed resources with verified owner/management source | Reduces unowned resources |
| **Unmanaged resource count/age** | Count and age of resources lacking clear management source | Prioritizes legacy/shadow investigations |
| **Drift detection latency p50/p95** | From actual change to finding creation | Improves event pipelines / scan cadence |
| **False positive rate** | Share of findings determined not to be actionable drift | Tunes normalization / field ownership |
| **Critical policy exposure duration** | Time risky state persists until verified remediation | Shrinks exposure windows |
| **Time to acknowledge / resolve** | From finding open to triage / verified resolution | Optimizes owner routing and runbooks |
| **Recurrence rate** | Same root-cause finding repeating after fix | Spots controller clashes or manual habits |
| **Auto-remediation success rate** | Share of auto-repairs verified and policy-safe | Measures automation safety |
| **Unverified ownership backlog** | Resources missing verified owner or management source | Guides cleanup and provisioning/tagging |
| **Catalog freshness** | Lag from inventory to catalog projection | Developer experience and display trust |
| **Developer satisfaction** | Clarity of findings, self-remediation, and support paths | Guides IDP product iteration |

### Sample Definition

If required scope has **20 account-region-type partitions** and the scanner completes 18 cleanly, report **discovery coverage = 18/20 = 90%** under that definition. This is a mathematical example; define weights and "success" clearly before operational use.

A target such as **95% of drift on standard dev resources detected within 10 minutes** is an **illustrative SLO**, not a universal standard. Segment targets by criticality, provider type, event availability, and security requirements.

### Preventing Metric Gaming

If a team closes findings by removing fields from checks, alert counts drop while reliability drops. Track **coverage, false negatives found in audits, exceptions, exposure duration, and verified outcomes** rather than ticket closure counts alone.

## 21. Exercise: Designing Detection and Handling for a Multi-Team Environment

An IDP manages three environments:

- **checkout-api/prod** using a managed database service and a private API gateway.
- **report-worker/staging** using object storage and a queue.
- **frontend-preview/dev** using TTL-bounded container compute.

The scanner reports five events:

1. The production gateway gets a new rule allowing a broader CIDR than policy permits.
2. An object store appears in the staging account tagged `owner=reporting`, with no inventory record.
3. HPA scales `frontend-preview/dev` from one to three replicas within its approved min/max bounds.
4. The production database disappears from one API scan result because the scanner's permissions expired in that region.
5. A volume from a deleted environment still exists, with snapshots and unexpired retention.

### Analysis Questions

1. Assign the right taxonomy label to each event and explain why all five cannot be called `CONFIGURATION_DRIFT`.
2. Which event needs top-priority security triage? What evidence confirms whether permissions actually opened?
3. Why is the `owner=reporting` tag insufficient to grant the reporting team deletion rights on that storage?
4. If the scanner API returned access denied, can `database missing` be treated as proof the resource was deleted?
5. Should HPA scaling replicas within bounds be auto-reconciled back down to one replica?
6. For the volume under retention, which owner/data/lifecycle details must be recorded before retirement?
7. Propose an adoption workflow for the storage if the team confirms it is valid and wants it under managed IaC.
8. Which API statuses, audits, and metrics should each finding expose for developers to follow progress?

### One Solution Approach

| Event | Initial Classification | Action |
|---|---|---|
| Prod gateway rule widened | Security drift / policy violation | Verify effective policy, check exceptions, protect per workflow, reconcile or rollback safely |
| Uninventoried staging storage | Unmanaged candidate / ownership unverified | Audit creator, owner, data, permissions; adopt/register/retire |
| HPA scale 1 → 3 | Expected runtime variation if contract-compliant | Monitor metrics; do not force back to 1 |
| DB absent due to scan auth failure | Unknown / coverage gap | Restore scanner permissions, rescan; never declare DB deleted |
| Volume post-environment deletion | Retained resource or orphan candidate depending on data | Verify retention, snapshots, consumers, owner; never delete early |

Extend the exercise by designing a **findings** table with `category`, `confidence`, `ownerRef`, `resourceRef`, `firstSeen`, `lastObservedAt`, `status`, and `recommendedAction`. Strong designs enforce **verification before action**, especially for data-bearing resources and security changes.

## 22. Acceptance Checklist for Resource and Drift Detection

- [ ] Service catalog and resource inventory hold stable IDs, owners, environments, capabilities, and lifecycles.
- [ ] Discovery covers all published supported accounts, regions, clusters, and resource types.
- [ ] Every scan records timestamp, permissions, scope, completeness, and errors; missing data is never treated as safe.
- [ ] Event-driven discovery and periodic scan/resync combine according to latency requirements.
- [ ] Physical locators are normalized with full scope; handling renames, migrations, and resource ID conflicts.
- [ ] Inventory is reconciled against providers to surface unmanaged, orphan candidates, and missing resources.
- [ ] Desired, IaC recorded, and observed states are compared using accurate sources and versions.
- [ ] Field ownership distinguishes platform-managed, developer-managed, and system-generated fields.
- [ ] Autoscaling, controller statuses, and valid runtime variations do not flood false positives.
- [ ] Findings record category, evidence, freshness, confidence, severity, owner, and clear status.
- [ ] Out-of-band resources do not gain owners/permissions solely from tags or names.
- [ ] Ownership conflicts between different IaC states/controllers have an explicit resolution path.
- [ ] Policy guardrails read effective permissions, public access, encryption, and mandatory controls.
- [ ] Approved exceptions specify scope, approver, expiration, and evidence to prevent unintended reconciliation.
- [ ] Auto-remediation enforces field boundaries, revalidation, concurrency locks, idempotency, and verification.
- [ ] Data-bearing or shared resources are never auto-deleted prior to backup/retention/approval checks.
- [ ] Adoption/import verifies ownership and post-import plans; never creates dual desired-state sources.
- [ ] Provider-deleted resources trigger missing-resource recovery evaluation rather than blindly recreating empty databases.
- [ ] Reconciliation updates inventory, catalog, statuses, and audits post-verification.
- [ ] Portal/API/CLI/GitOps present actionable findings and permission-appropriate support channels.
- [ ] Contract/integration/security tests cover missing scan permissions, duplicate events, stale snapshots, drift, and adoption.
- [ ] Failure-injection tests cover provider timeouts, scanner outages, partial scans, and state conflicts.
- [ ] Dashboards track coverage, detection latency, MTTR, recurrence, orphan backlog, and developer satisfaction.
- [ ] Platform team owns the scanner/policy engine and runbooks; resource owners carry responsibility per published contracts.

### Conclusion

**Detecting out-of-band resources and configuration drift** keeps an Internal Developer Platform consistent as live infrastructure evolves via cloud consoles, external pipelines, autoscalers, controllers, and incident recovery. It bridges **live resource observation** with **desired state, ownership, and internal product policies**.

A mature IDP separates genuine violations from legitimate runtime variation, discloses evidence confidence, identifies true owners, and offers safe remediation paths. When discovery, policies, IaC reconciliation, the service catalog, and auditing work together, developers can self-serve resources while knowing what is managed, what drifted, and how to bring systems safely back into compliance.
