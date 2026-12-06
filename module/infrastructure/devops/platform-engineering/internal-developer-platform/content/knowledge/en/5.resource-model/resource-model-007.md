# Distinguishing Desired State, Observed State, and Effective State

A developer opens the **Internal Developer Platform (IDP)**, selects the <code>booking-api</code> service, requests PostgreSQL for staging, and clicks **Create**. The portal reports the request has been accepted; a few minutes later the cloud provider shows a database exists, yet the application still cannot connect because access permissions are not configured yet. At this moment, is the database “requested”, “existing”, or “ready”? The answer depends on **which kind of state is being asked about**.

An IDP is designed as an internal product so developers can self-create services, provision resources, and deploy along **golden paths**. Behind a single self-service action may sit a service catalog, policy engine, controllers, Kubernetes, IaC tools, a secret manager, and cloud providers. Those systems update at different times; some steps succeed while others fail. Therefore, the **Resource Model** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module must distinguish three layers:

1. **Desired state:** how the resource is *requested to be*.
2. **Effective state:** the target configuration *approved by the platform after applying defaults, policies, classes, and placement*.
3. **Observed state:** what controllers *actually confirm from infrastructure or workloads*.

These three layers can differ during provisioning, updates, migrations, or deprovisioning. Divergence is not automatically an error, but it must always be **explained and tracked**.

This lesson aims at designing reliable state contracts so the **service catalog**, **templates**, **self-service APIs**, guardrails, and platform operations remain consistent, while generating data to measure developer experience. All schemas, field names, and endpoints are **illustrative designs for a hypothetical IDP**, not official APIs of any specific product.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the differences among desired, effective, and observed state using resource provisioning examples.
2. Further distinguish **requested input**, **admitted desired**, **implementation plan**, **last-applied**, **runtime health**, and **operation result**.
3. Design schemas separating developer-declared fields from controller-authored fields.
4. Track generation, effective revision, observed generation, observation source, and timestamps to assess state trustworthiness.
5. Define Ready based on contract conditions rather than a single Boolean from a provider.
6. Design reconciliation loops, classify drift, and select safe remediation actions.
7. Analyze scenarios involving policy changes, slow providers, disconnects, partial outcomes, and out-of-order events.
8. Propose tests, runbooks, and metrics such as time to Ready, reconciliation lag, and stale observation rate.

## 2. Three States on the Same Resource

Team <code>team-rentals</code> manages **System** <code>rental-core</code>, **Service** <code>booking</code>, and **Component** <code>booking-api</code>. A developer requests a database in **Environment** <code>staging</code>:

- **Desired:** PostgreSQL 16, standard class, **minimum** 20 GiB storage, consumer <code>booking-api</code>.
- **Effective:** the platform selects 25 GiB due to backend tier increments, backup policy <code>staging-standard</code>, and a class-appropriate private network profile.
- **Observed:** the provider creates PostgreSQL 16 with 25 GiB; initially no binding exists, then the controller confirms permissions and connectivity.

| Timestamp | Desired | Effective | Observed | Ready? |
| --- | --- | --- | --- | --- |
| T0 — request just sent | User proposes parameters | Not yet resolved | No instance yet | No |
| T1 — admission succeeded | Target spec persisted | Class, backups, network, sizing selected | No instance yet | No |
| T2 — provider creates DB | Unchanged | Unchanged | Instance exists, binding not yet ready | No |
| T3 — configuration complete | Unchanged | Unchanged | Both instance and binding verified | Can be Ready |

At T3, **20 GiB desired** and **25 GiB effective/observed** do not conflict if the contract defines <code>minStorageGiB</code> as a floor. However, if desired requires PostgreSQL **16** while observed is **15**, the resource cannot be considered compliant.

### 2.1. Three Essential Questions

- **Desired:** Who requested this value? Was the caller authorized, and what did they declare?
- **Effective:** Which values did policies, classes, and capabilities resolve? Why?
- **Observed:** What did an authoritative component confirm, when, and for which version?

For example, <code>class=business-critical</code> is a service-tier choice in desired; <code>backupPolicy=production-recovery</code> can be effective; <code>lastSuccessfulBackupAt</code> is observed. Never interchange them simply because they all relate to recoverability.

### 2.2. “Effective” Does Not Mean “Successfully Applied”

In this lesson, **effective state** means the **concrete target approved after applying platform rules**, not runtime proof that the target has been reached.

In some systems, “effective configuration” refers to what is actually running. To avoid ambiguity, use:

- <code>effectiveSpec</code> for the resolved target configuration.
- <code>lastApplied</code> for the configuration a controller sent to a provider.
- <code>observedSpec</code> for the actual configuration read back.
- <code>conditions</code> for evidence-backed conclusions on contract requirements.

A controller successfully sending a command **is not enough** to declare observed state converged.

## 3. Distinguishing Related Concepts

| Concept | Purpose | Authoritative source | Proven usable? |
| --- | --- | --- | --- |
| **Requested input** | Original payload sent by user | Authenticated caller | No |
| **Admitted desired** | Target spec accepted and stored by API | API/registry | No |
| **Effective target** | Target after defaults, policy, and capabilities | Admission/planner | No |
| **Implementation plan** | How to realize the target on the backend | Planner/workflow | No |
| **Last-applied** | Configuration or command last sent by controller | Controller | Not necessarily |
| **Observed state** | Attributes read/verified from the backend | Controller/adapter/telemetry | Partial evidence |
| **Readiness** | Usage conditions satisfied per product contract | Authoritative controller/aggregator | Yes, if observation is fresh |
| **Operation result** | Outcome of a single create/update/delete run | Workflow/operation store | Historical record, not ongoing health |
| **Runtime health** | Ability to serve right now | Runtime/observability | Not synonymous with lifecycle |

For instance, a <code>ProvisionDatabase</code> operation may have <code>Succeeded</code> yesterday, while today the database loses connectivity: **the operation remains Succeeded**, whereas resource health shifts to <code>Degraded</code>. Likewise, a service in lifecycle <code>active</code> can experience a production outage without transitioning its lifecycle to <code>retired</code>.

### 3.1. A Request Is Not Automatically Desired State

A payload failing schema validation or rejected by permissions/policy is not an **admitted desired state**. The platform can log rejected requests to audits while keeping them separate from managed logical entities.

### 3.2. Effective Is a Bounded Commitment

When effective selects class <code>standard</code>, the platform commits to explaining class behavior: supported engines/versions, backups, networking, quotas, Ready conditions, and operations. If an actual provider cannot fulfill it, the controller must report <code>Blocked</code> or a clear error rather than quietly weakening the contract.

## 4. Control Loop Architecture of an IDP

~~~mermaid
flowchart TD
    DEV["Developer / Template / CI"] --> API["Self-service API"]
    API --> AUTH["Schema + Authz + Policy admission"]
    AUTH --> DES["Desired: spec + generation"]
    DES --> RES["Default + Capability + Placement"]
    RES --> EFF["Effective target + provenance"]
    EFF --> CTRL["Planner + Reconciler"]
    CTRL --> ADAPTER["Provider Adapter / IaC / Delivery"]
    ADAPTER --> REAL["Cloud / Kubernetes / Database"]
    REAL --> OBS["Observed: actual + conditions"]
    OBS --> CTRL
    DES --> VIEW["Catalog / Portal"]
    EFF --> VIEW
    OBS --> VIEW
~~~

This is not merely a one-way pipeline; it is a **reconciliation loop**: the controller observes reality and decides whether further actions are needed to bring it in line with the target.

### 4.1. Write Permissions per Layer

| Layer | Who can write | Rule |
| --- | --- | --- |
| Desired <code>spec</code> | Authorized users or automation, via API | Protected by tenant, role, environment, policy |
| Effective <code>effectiveSpec</code> | Policy engine / planner | Record policy version and decision source |
| Operation phase | Workflow engine | Never confuse with readiness |
| Observed <code>status</code> | Authoritative controller/adapter/telemetry | Evidence, timestamp, generation |
| Audit/provenance | Authorized platform components | Who did what, when, and why |

Never let callers submit <code>status.phase=Ready</code> in create/PATCH requests. Hiding the field in the portal does not replace server-side authorization.

## 5. Designing Desired State in User Intent Terms

Example self-service request:

~~~yaml
# Example schema idp.example/v1, not a built-in Kubernetes CRD
apiVersion: idp.example/v1
kind: DatabaseClaim
metadata:
  name: booking-data
  tenant: org-rental
spec:
  serviceRef: service:org-rental/booking
  environmentRef: environment:org-rental/staging
  engine:
    family: postgresql
    majorVersion: "16"
  class: standard
  capacity:
    minStorageGiB: 20
  data:
    classification: internal
  consumers:
    - component:org-rental/booking-api
~~~

The developer specifies **capability**, **compatibility**, **service tier**, **minimum capacity**, **environment**, and **consumers**. The platform decides cloud account, subnet, provider SKU, identity, backup implementation, and controller mechanics.

### 5.1. Admission Before Writing Desired

The API must:

1. Authenticate the caller and verify tenant context.
2. Validate JSON/YAML schema, data types, enums, and required fields.
3. Resolve service/environment/component refs to valid logical IDs.
4. Check permissions, quotas, data classification, residency, and lifecycle.
5. Ensure at least one execution path is feasible or document asynchronous planning steps.
6. Persist desired state with ID and generation inside an appropriate transaction.
7. Return an operation ID if provisioning proceeds asynchronously.

**202 Accepted** does not mean the database is Ready. It only signals that the request was recorded for processing.

### 5.2. Preserve Original Intent and Record Defaults

If the user omits a backup policy, class <code>standard</code> can supply a default. To audit field origins, store sanitized requested input alongside canonical desired spec, or attach provenance to critical fields.

Never mislabel platform-chosen values as “user-specified”. If defaults change later, you need to distinguish user choices from platform-populated defaults.

## 6. Effective State: Resolving the Target via Policy

After admission, the platform evaluates class, environment, policy, capabilities, quotas, and placement. The resolved target might look like:

~~~yaml
effectiveSpec:
  resolvedDesiredGeneration: 1
  engine:
    family: postgresql
    majorVersion: "16"
  class: standard
  capacity:
    allocatedGiB: 25
  backup:
    policyRef: backup-policy:staging-standard
  network:
    profileRef: network-profile:private-staging
  placement:
    backendRef: provider-backend:db-standard-a
    region: region-approved-a
  policyVersion: database-policy-v2
  capabilitySnapshot: capability-snapshot-82
  resolvedAt: "2026-12-01T08:00:15Z"
~~~

The **25 GiB** value is chosen to satisfy the desired minimum of 20 GiB under backend tiering. This is a **planning decision**, not yet proof that the provider has provisioned 25 GiB.

### 6.1. When Is It Valid for Effective to Differ from Desired?

| Request | Effective value | Valid? |
| --- | --- | --- |
| Minimum 20 GiB storage | Allocates 25 GiB per tier | Yes, if within quota/cost contract |
| PostgreSQL major version 16 | Version 15 | No, breaks compatibility |
| Data residency in approved region group | One region within allowed group | Yes |
| Data residency in approved region group | Region outside allowed group | No |
| Standard class | Standard backup policy for the class | Yes, if published |
| No public access requested | Public network | No, unless intent changes with approval |

An **unsatisfiable effective target** must be surfaced clearly rather than quietly relaxing critical constraints.

### 6.2. Provenance of Effective Values

A resolved field can be explained with:

~~~json
{
  "field": "effectiveSpec.backup.policyRef",
  "value": "backup-policy:staging-standard",
  "source": "platform-policy",
  "policyVersion": "database-policy-v2",
  "resolvedAt": "2026-12-01T08:00:15Z"
}
~~~

Provenance matters for security, cost, compatibility, and debugging “why did the portal provision something different from my request?”. You do not need full history on trivial fields, but keep clear evidence for impactful decisions.

### 6.3. Effective Can Change Without Desired Changing

Suppose the platform migrates from backend A to B while maintaining the same PostgreSQL 16, standard class, and residency contract. Logical desired state stays unchanged; effective placement, instance, and bindings transition through a migration workflow.

Similarly, suppose the default backup policy updates from v2 to v3. The platform must define whether **existing resources keep creation-time policy**, **auto-update**, or **require approval**. Never unexpectedly alter production database effective settings when downtime, retention, data, or costs are impacted.

### 6.4. Do Not Confuse Effective with Last-Applied

A controller may have called the provider's create API while the provider is still working. <code>lastApplied=effectiveSpec</code> only indicates the command was sent, not that the provider finished. Re-observation remains mandatory.

## 7. Observed State: What Has Actually Been Verified

Observed state is evidence of reality gathered from cloud provider APIs, Kubernetes runtimes, delivery controllers, secret/workload identity integrations, or authoritative connection checks.

A high-quality observation includes:

- Identifier of the observed instance/deployment/binding.
- Tenant, service, and environment scope.
- Actual attributes relevant to the contract.
- Observation source and timestamp.
- Which desired generation / effective revision the observation corresponds to.
- Condition status: <code>True</code>, <code>False</code>, or <code>Unknown</code>.
- Reason codes and access-scoped diagnostics.

### 7.1. Instance Exists, Not Yet Connectable

~~~yaml
status:
  phase: Configuring
  observedGeneration: 1
  lastObservedAt: "2026-12-01T08:04:00Z"
  resourceInstanceRef: resource-instance:org-rental/ri-a125
  observed:
    engineMajorVersion: "16"
    storageGiB: 25
    backendPhase: available
  conditions:
    - type: Provisioned
      status: "True"
      reason: ProviderConfirmed
    - type: BackupPolicySatisfied
      status: "True"
      reason: BackupConfigurationVerified
    - type: ConsumerAccessReady
      status: "False"
      reason: BindingPending
~~~

The provider reports <code>available</code>, yet the claim is not Ready because consumer bindings are not verified yet. If the platform's Ready definition includes connectivity permissions, that condition cannot be skipped.

### 7.2. When All Conditions Are Met

~~~yaml
status:
  phase: Ready
  observedGeneration: 1
  lastObservedAt: "2026-12-01T08:06:00Z"
  resourceInstanceRef: resource-instance:org-rental/ri-a125
  observed:
    engineMajorVersion: "16"
    storageGiB: 25
    activeBindingCount: 1
  conditions:
    - type: Provisioned
      status: "True"
      reason: ProviderConfirmed
    - type: BackupPolicySatisfied
      status: "True"
      reason: BackupConfigurationVerified
    - type: ConsumerAccessReady
      status: "True"
      reason: ConnectionCheckPassed
~~~

**Ready is not permanent**. If backups are later disabled or bindings break, current status can transition to <code>Degraded</code> while the earlier provisioning operation retains its historical <code>Succeeded</code> status.

### 7.3. Confidence Level of Observations

A provider reporting “backup configured” does not automatically prove data can be restored within the target RPO. An existing secret object does not prove the workload can read it; a Running pod does not guarantee its endpoint serves business transactions. Ready definitions should specify **which checks ran**, the **evidence source**, and **check limitations**.

## 8. Example Integrating All Three Layers in One Resource

~~~yaml
apiVersion: idp.example/v1
kind: DatabaseClaim
metadata:
  id: claim-7f2a
  tenant: org-rental
  name: booking-data
  generation: 2
spec:
  serviceRef: service:org-rental/booking
  environmentRef: environment:org-rental/staging
  engine:
    family: postgresql
    majorVersion: "16"
  class: standard
  capacity:
    minStorageGiB: 40
effective:
  resolvedDesiredGeneration: 2
  policyVersion: database-policy-v2
  capacity:
    allocatedGiB: 50
  backupPolicyRef: backup-policy:staging-standard
  networkProfileRef: network-profile:private-staging
status:
  phase: Provisioning
  observedGeneration: 1
  lastObservedAt: "2026-12-01T08:15:00Z"
  resourceInstanceRef: resource-instance:org-rental/ri-a125
  observed:
    storageGiB: 25
  conditions:
    - type: SpecReconciled
      status: "False"
      reason: CapacityIncreasePending
    - type: ResourceAvailable
      status: "True"
      reason: ProviderAvailable
~~~

Desired **generation 2** requests at least 40 GiB; effective generation 2 selects 50 GiB; observed state still reflects 25 GiB from **generation 1**. The resource may keep serving on the previous configuration, yet **it must not be reported as converged on the new request**.

A good portal can display **“Increasing capacity; still serving with previous configuration”** instead of a blunt “OK” or “Error”.

### 8.1. Generation Is Not ETag

- **Generation:** typically increments when desired spec changes.
- **Resource version/ETag:** may change whenever any part of the record updates; used for optimistic concurrency.

Never assume they are identical. When callers PATCH spec, use <code>If-Match</code> to prevent overwriting concurrent updates.

### 8.2. Generation Does Not Replace Effective Revision Either

If desired stays unchanged while a new policy version alters the effective backup policy, <code>observedGeneration</code> may already match desired generation even though **the backend has not yet applied the new effective target**. Hence you also need <code>effectiveRevision</code>, <code>policyRevision</code>, or an equivalent correlation field.

~~~text
desiredGeneration         = 2
effectiveRevision         = 5
observedGeneration        = 2
observedEffectiveRevision = 4

Conclusion: application's desired spec has been processed,
but effective policy revision 5 is not yet verified.
~~~

## 9. Reconciliation Loop: Bringing Reality Closer to Target

~~~mermaid
flowchart TD
    EVENT["Spec change / policy change / periodic scan"] --> LOAD["Read desired + revision"]
    LOAD --> RES["Resolve effective + policy"]
    RES --> READ["Observe provider and bindings"]
    READ --> DIFF{"Matches effective contract?"}
    DIFF -->|"Yes"| READY["Update Ready/conditions for revision"]
    DIFF -->|"No"| CLASS["Classify divergence and risk level"]
    CLASS -->|"Safe auto-remediate"| PLAN["Create idempotent plan"]
    PLAN --> APPLY["Execute + re-observe"]
    APPLY --> READ
    CLASS -->|"Needs approval"| WAIT["Blocked / WaitingForApproval"]
    CLASS -->|"Infeasible"| FAIL["Unsatisfiable + reason"]
    READY --> NEXT["Wait for next event or cycle"]
    WAIT --> NEXT
    FAIL --> NEXT
    NEXT --> EVENT
~~~

The goal of reconciliation is **semantic convergence on the contract**, not byte-for-byte JSON equality.

### 9.1. Conceptual Pseudocode

~~~typescript
// Illustrative pseudocode, not a production SDK or controller
async function reconcile(claimId: string): Promise<void> {
  const claim = await registry.getClaim(claimId);
  const desiredGeneration = claim.metadata.generation;
  const effective = await policy.resolve(claim.spec, claim.context);

  if (!effective.satisfiable) {
    await registry.setCondition(claimId, desiredGeneration, {
      type: "Ready",
      status: "False",
      reason: "UnsatisfiablePolicyOrCapability"
    });
    return;
  }

  const observed = await adapter.observe(claim.resourceInstanceRef);
  const comparison = compareContract(effective.target, observed);

  if (comparison.satisfied) {
    await registry.storeObservation(claimId, {
      desiredGeneration,
      effectiveRevision: effective.revision,
      observed,
      ready: true
    });
  } else if (comparison.requiresApproval) {
    await registry.setCondition(claimId, desiredGeneration, {
      type: "Ready",
      status: "False",
      reason: "ApprovalRequired"
    });
  } else {
    await adapter.applyIdempotently(effective.plan, claim.operationKey);
    await queue.reconcileLater(claimId);
  }
}
~~~

This outlines the logical flow without handling races, cancellation, retries, timeouts, concurrent controllers, or audits. Production implementations must guard those edge cases and never mark an old generation's observation as proof for a newer generation.

### 9.2. Semantic Comparison

~~~text
Desired:   minStorageGiB = 20
Effective: allocatedGiB  = 25
Observed:  storageGiB    = 25
=> Valid if class, quota, and contract allow it.

Desired:   engineMajorVersion = 16
Effective: engineMajorVersion = 16
Observed:  engineMajorVersion = 15
=> Compatibility unmet, not Ready.
~~~

Ignore harmless metadata differences while strictly checking constraints tied to data, permissions, and compatibility.

### 9.3. Controllers Must Re-Observe After Apply

A provider API returning success may only mean **the change request was accepted**. After <code>apply</code>, the controller must read back live state, confirm actual config, and mark Ready only when all contract conditions pass.

## 10. Readiness, Phases, Conditions, and Health

| Claim phase | Meaning | What to surface |
| --- | --- | --- |
| **Pending** | Insufficient evidence to proceed | Request received |
| **Planning** | Checking policies/placement | Not yet provisioned |
| **Provisioning** | Backend is creating/updating resource | Progress and operation link |
| **Configuring** | Applying backups/network/bindings | Provider instance may already exist |
| **Ready** | Product contract conditions verified | Usable per contract |
| **Degraded** | Part of commitment currently unmet | Reason and impact |
| **Blocked** | Needs spec change, approval, or capacity action | Remediation steps |
| **Deleting** | Deprovisioning in progress | Disallow new bindings |
| **Deleted** | Deprovisioned per policy | Audit/tombstone and retention |

A single **phase** cannot convey every detail. Pair it with **conditions**:

- <code>True</code>: evidence confirms the condition holds.
- <code>False</code>: evidence confirms the condition does not hold.
- <code>Unknown</code>: reliable current evidence is missing.

Never flip <code>Unknown</code> to <code>True</code> merely because the previous check passed, nor treat <code>Unknown</code> as proof the resource has definitely failed.

### 10.1. Defining Ready as a Product Contract

For a standard DatabaseClaim, Ready may require:

1. Provider confirms the instance exists and is in the required operational state.
2. Engine/version matches compatibility constraints.
3. Storage satisfies minimum request and effective class.
4. Backup, encryption, and network policies are met.
5. Consumer bindings are configured with matching identities.
6. Connection checks succeed within the published scope.
7. Observations correspond to the current desired/effective revision and are sufficiently fresh.

If you only check “provider resource available”, do not claim all of those guarantees are verified.

### 10.2. Workload Deployments Need Separate Conditions

For a Deployment, Ready may evaluate artifact digest, available replicas, probes, traffic routing, rollout progress, and dependency bindings. A service lifecycle of <code>active</code> does not mean every deployment is healthy. Each product class needs its own **Readiness definition and observation sources**.

## 11. Eventual Consistency and Observation Lag

In distributed systems, after desired state is written, controllers and providers take time to catch up. Temporary divergence is normal as long as the API represents it clearly.

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as Self-service API
    participant Store as Desired Registry
    participant Ctrl as Controller
    participant Prov as Provider
    Dev->>API: PATCH storage min 20 -> 40
    API->>Store: Save generation 2
    API-->>Dev: Accepted + operationId
    Ctrl->>Store: Read generation 2
    Ctrl->>Prov: Request 50 GiB allocation
    Prov-->>Ctrl: Accepted, processing
    Dev->>API: GET DatabaseClaim
    API-->>Dev: desired g2, effective 50, observed g1=25
    Prov-->>Ctrl: Allocated 50 GiB
    Ctrl->>Store: observedGeneration=2, Ready
    Dev->>API: GET DatabaseClaim
    API-->>Dev: Converged at generation 2
~~~

Even while the older configuration keeps serving, indicate that the **new target version is not yet complete**.

### 11.1. Freshness Is Per-Field

A repository owner rarely changes, whereas replica health can shift every second. Backup restore tests run on their own schedule. Therefore, <code>observedAt</code> and <code>stale</code> thresholds must fit each evidence type rather than using one global TTL for every condition.

### 11.2. Never Use Events as the Sole Source of Truth

If an event drops, controllers must still discover desired state via periodic scans or reliable delivery (e.g., an outbox). Events should trigger **re-reconciliation**; the authoritative source of truth for desired and observed state must be explicitly stored.

### 11.3. Guarding Against Stale Updates

If a controller is processing generation 2 while a developer already submitted generation 3, late results from generation 2 **must not** flip <code>Ready=True</code> for generation 3. You may store the backend's actual observation while keeping readiness pinned to its exact version.

## 12. Drift: Distinguishing Harmless Differences from Actionable Drift

**Drift** is a meaningful divergence between live reality and the effective contract. Not every difference is drift.

| Difference type | Example | Handling |
| --- | --- | --- |
| **Normal convergence lag** | Storage just increased; provider still resizing | Track operation with appropriate timeout |
| **Allowed normalization** | Min 20 GiB requested; provider allocates 25 GiB | Do not flag as drift if allowed by contract |
| **Configuration drift** | Backups disabled out-of-band | Safe auto-remediate or alert |
| **Policy drift** | Region no longer complies with new policy | Assess impact and plan migration |
| **Capability drift** | Provider retires support for a version | Check support roadmap and migrate |
| **Runtime degradation** | Instance properly configured, yet connections fail | Incident/health issue, not necessarily desired change |
| **Stale observation** | Provider API stops returning fresh status | Condition Unknown, restore observability |
| **Unsatisfiable intent** | Constraints cannot all be met simultaneously | Blocked, with reason and valid alternatives |

### 12.1. Should Every Drift Be Auto-Remediated?

No. A change can affect data, availability, security, or cost. Before reconciling, verify:

1. Does the difference genuinely violate the contract or stay within allowed bounds?
2. Is the observation fresh and trustworthy?
3. Is the remediation idempotent and safe?
4. Does it require backups, approvals, a change window, or migration?
5. Is an authorized manual override currently active?
6. If unable to fix, does the controller report clear reasons and next actions?

During an incident, operators sometimes modify configurations directly. If a controller immediately reverts an emergency fix, it can worsen the outage. Support **emergency overrides** with owner, scope, rationale, expiration, and audit logs.

### 12.2. Handling Transient Errors

Providers can rate-limit, time out, or run out of quota. Controllers should apply backoff, bounded retries, re-observation, and avoid spawning duplicate resources when prior create outcomes are uncertain. When blocked from making progress, surface <code>Blocked</code> conditions or operation errors with reasons rather than leaving users waiting blindly.

## 13. Policy Changes Without Desired Spec Changes

This critical case is easy to overlook. Suppose a developer keeps requesting <code>class=standard</code> while the platform team upgrades the class backup policy from version 2 to 3. Desired spec has not changed, yet the effective target has.

Publish one of two strategies:

- **Pinned:** existing resources stay on the creation-time policy version until explicitly migrated.
- **Continuously managed:** resources roll forward to the new policy through defined workflows and guardrails.

For changes impacting data, downtime, or cost, policy may require owner approval. The system must track which **effectiveRevision** is active and which revision the backend has confirmed.

~~~text
desiredGeneration         = 2
effectiveRevision         = 5
observedGeneration        = 2
observedEffectiveRevision = 4

=> Desired generation has been processed,
   but the new policy revision is not yet confirmed.
~~~

**Comparing only desiredGeneration and observedGeneration is insufficient** to verify convergence when the platform can update effective configurations independently of user specs.

### 13.1. Fields Worth Tracking

| Field | Meaning |
| --- | --- |
| <code>desiredGeneration</code> | Current user request revision |
| <code>effectiveRevision</code> | Target revision resolved by policy/planner |
| <code>policyVersion</code> | Policy bundle used for resolution |
| <code>observedGeneration</code> | Desired version observed/processed by controller |
| <code>observedEffectiveRevision</code> | Effective revision confirmed applied |
| <code>lastObservedAt</code> | Timestamp of evidence |
| <code>conditions</code> | Met / unmet / unknown conditions |

Actual field names may vary; what is mandatory is clear, testable semantics.

## 14. Partial Failures, Uncertain Outcomes, and Operation State

Common edge cases:

- Provider rejects for quota before creating the instance.
- Instance creation succeeds, yet IAM/binding configuration fails.
- Adapter sends a create call and times out: uncertain whether the provider completed it.
- Resource becomes Ready, then later suffers backup or network drift.
- Deletion begins, while retention holds data for an extra window.

### 14.1. Response When a Change Is Blocked

~~~json
{
  "resourceId": "claim-7f2a",
  "desiredGeneration": 3,
  "effectiveRevision": 6,
  "observedGeneration": 2,
  "phase": "Blocked",
  "conditions": [
    {
      "type": "SpecReconciled",
      "status": "False",
      "reason": "QuotaExceeded",
      "message": "Backend lacks sufficient quota to allocate the new capacity."
    }
  ],
  "nextActions": [
    { "action": "REQUEST_QUOTA", "label": "Request quota increase" },
    { "action": "REVISE_CAPACITY", "label": "Adjust requested capacity" }
  ],
  "operationId": "op-capacity-03"
}
~~~

Failures occurring **after Accepted** belong in operation/resource status. Never rewrite an already-accepted API intake into a fake “invalid schema” error.

### 14.2. A Timeout Does Not Prove Failure

If a provider times out on a create call, the controller must match operation tokens/external IDs/labels or read inventory before retrying creation. While outcome remains uncertain, <code>Unknown</code> is far more accurate than <code>Ready=True</code> or assuming no instance exists.

### 14.3. Terminal Operations vs. Resource Health

Operations ending in <code>Succeeded</code>, <code>Failed</code>, or <code>Cancelled</code> capture a single execution run. Resources keep evolving afterward. Never flip yesterday's Succeeded operation to Failed because the backend hit an outage today; update observed health and incidents instead.

## 15. API Contract: Clearly Displaying Requested, Effective, and Observed

A response can look like:

~~~http
GET /api/v1/database-claims/claim-7f2a HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~json
{
  "id": "claim-7f2a",
  "metadata": { "name": "booking-data", "generation": 2 },
  "spec": {
    "engine": { "family": "postgresql", "majorVersion": "16" },
    "class": "standard",
    "capacity": { "minStorageGiB": 40 }
  },
  "effective": {
    "resolvedDesiredGeneration": 2,
    "capacity": { "allocatedGiB": 50 },
    "backupPolicyRef": "backup-policy:staging-standard",
    "policyVersion": "database-policy-v2"
  },
  "status": {
    "phase": "Provisioning",
    "observedGeneration": 1,
    "observed": { "storageGiB": 25 },
    "conditions": [
      { "type": "SpecReconciled",
        "status": "False",
        "reason": "CapacityIncreasePending" }
    ],
    "lastObservedAt": "2026-12-01T08:15:00Z"
  },
  "links": {
    "operation": "/api/v1/operations/op-capacity-02"
  }
}
~~~

A portal can explain: “You requested at least 40 GiB; the platform chose 50 GiB; the backend currently confirms 25 GiB. The previous configuration remains active while the update proceeds.”

### 15.1. Separating Read and Write Permissions

Developers can edit permitted <code>spec</code> fields. Policy/planners write effective; controllers write observed. Fields such as provider IDs, subnets, and error diagnostics must be filtered by tenant/role. Never return plaintext secrets in status; use secret references and protected workload identities.

### 15.2. Reporting Unknown States Honestly

If a provider is unreachable, never display stale observations labeled as “real-time”. Expose <code>lastObservedAt</code>, an <code>Unknown</code> condition, or a staleness flag. Current status may genuinely be unknown even if the previous poll succeeded.

### 15.3. Errors and Next Actions

A helpful self-service contract provides machine-readable error codes (e.g., <code>CAPABILITY_UNAVAILABLE</code>, <code>POLICY_CONSTRAINT_VIOLATION</code>, <code>PROVIDER_OBSERVATION_UNAVAILABLE</code>) plus suggested actions. Never dump raw provider errors that expose internal details or force developers to understand backend architecture.

## 16. Changes Requiring Dedicated Workflows

Minor metadata updates can execute synchronously; larger changes span multiple phases.

| Operation | Desired | Effective | Observed |
| --- | --- | --- | --- |
| Rename service display name | New name | Naming/alias rules applied | Reflected in catalog; runtime need not change |
| Increase replicas | New bounds or replica intent | Policy min/max, workload class | Available replicas and actual rollout |
| Increase database storage | New minimum | Tiered/quota-checked allocation | Actual storage, completion time |
| Upgrade database version | New target version | Upgrade plan and compatibility checks | Provider engine version, data validation |
| Migrate backend | Logical requirement unchanged | New placement, migration plan | New instance/bindings verified |
| Retire resource | Decommission request | Retention and deprovision plan | Consumers detached, resource removed |

### 16.1. Migrating Backends Does Not Mean Changing Logical IDs

If PostgreSQL moves from provider A to B, the **logical Resource ID** of <code>booking-data</code> can stay the same. However, the new **ResourceInstance ID** must be distinct. During migration, both old and new instances can coexist. Model runtime bindings, data source, cutover progress, and retirement conditions for the old instance.

~~~mermaid
flowchart LR
    WANT["Desired: booking-data PostgreSQL 16"] --> EFF["Effective: backend B"]
    OLD["Instance A: currently serving"] --> MOVE["Copy/replicate & validate"]
    EFF --> NEW["Instance B: provisioning"]
    NEW --> MOVE
    MOVE --> CUT["Switch bindings and traffic"]
    CUT --> VERIFY["Observe and verify"]
    VERIFY --> DELETE["Deprovision A per retention"]
~~~

Never overwrite the old provider ID as soon as B is created while A is still serving traffic or holding retained data.

### 16.2. Deletion Also Flows Through Desired/Effective/Observed

Developers can request claim deletion, yet the platform must verify active bindings, retention, backups, and permissions. Effective specifies a valid deprovisioning plan; observed confirms the provider deleted the resource and handled data per policy. A <code>202 Accepted</code> deletion response does not mean the resource vanished immediately.

## 17. Sources of Truth in Multi-System Architectures

| Data | Reference source | Pitfall |
| --- | --- | --- |
| Desired spec | Git or registry API per chosen model | Two sources editing the same field without rules |
| Effective target | Versioned policy/planner | Provider console manually overriding policies |
| External ID & mapping | Reconciled controller inventory | Using resource names instead of instance IDs |
| Runtime observation | Provider/runtime APIs and telemetry | Hand-entered status fields in the catalog |
| Operation progress | Workflow/operation store | Treating HTTP 202 as completion |
| Owner/organization | Team directory and ownership workflow | Personal email as source of truth |
| Policy | Policy repository/service | Not recording which version made a decision |

In a GitOps model, Git can be the source of desired state once changes are approved, with the registry acting as a projection. In an API/registry-first model, Git can be a submission channel or export. Always establish **per-field ownership rules** so controllers and users never overwrite each other in an endless loop.

### 17.1. Two Reconciliation Levels

- **Catalog reconciliation:** services, components, owners, resource refs, and logical metadata.
- **Infrastructure reconciliation:** instances, placement, permissions, bindings, deployments, and live health.

Each level can have distinct lag and conditions. On failure, APIs should indicate which level requires attention.

## 18. Debugging Process When the Three States Diverge

When a developer reports “the portal accepted my request, yet I cannot use the database,” check in order:

1. **Identity:** are service, environment, claim, operation, and instance IDs aligned?
2. **Desired:** what did the user request, and what is the current generation?
3. **Effective:** what did the platform approve/normalize, under which policy version and placement?
4. **Observed:** what did the controller verify—source, timestamp, generation/revision?
5. **Conditions:** are Provisioned, Backup, Network, and ConsumerBinding True/False/Unknown?
6. **Operation:** still running, retrying, awaiting approval, or terminal?
7. **Dependencies:** are service/component bindings properly configured?
8. **Provider:** do external ID, quota, IAM, networking, and backups match the contract?
9. **Action:** wait, retry, replan, fix spec, request quota, open approval, or file incident?
10. **Record:** update runbooks, reason codes, and metrics to enable self-service next time.

### 18.1. Quick Diagnostic Table

| Symptom | Interpretation | Remediation |
| --- | --- | --- |
| New desired, no effective yet | Admission/planner not yet resolved | Inspect schema, policy, capabilities |
| Effective exists, older observedGeneration | Still converging or observation lag | Monitor operation/controller |
| 20 GiB desired, 25 GiB observed | Potentially valid normalization | Check contract and provenance |
| Wrong observed engine version | Compatibility violation | Not Ready; investigate backend |
| Instance exists, BindingReady=False | Not yet usable | Check IAM/network/identity |
| Stale observed state | Missing current status evidence | Mark stale; restore observer |
| Ready recorded for older generation | Does not prove new spec | Display update-in-progress status |
| New policy version, older observed revision | Effective target not yet converged | Reconcile to new policy version |
| Operation Succeeded, runtime fails later | New operational incident | Handle as health/incident issue |
| Active manual override exists | Do not blindly revert | Inspect scope, expiry, and risk |

## 19. Contract Test Suite for the IDP

| Scenario | Expected outcome |
| --- | --- |
| Valid claim created | API persists desired, assigns generation/operation ID |
| Cloud lacks instance yet | Observed Pending/Unknown, not Ready |
| Instance exists without binding | Provisioned=True, BindingReady=False |
| Min 20 GiB, actual 25 GiB per class | No drift reported if contract permits |
| Engine 16 desired, actual 15 | Not Ready; compatibility reason |
| Desired gen 2, observed gen 1 | Must not claim gen 2 Ready |
| Policy updates, desired unchanged | Tracked independently via effective revision |
| Provider timeout on create | Check inventory before creating; no duplicates |
| Provider unavailable during observe | Condition Unknown/stale with timestamp |
| Late observation from older generation | Does not overwrite newer generation's conclusions |
| Manual override during incident | Audited/time-boxed, controlled reconciliation |
| Delete claim with active consumer | Blocked or awaits migration |
| Backend migration | Keeps logical ID, issues new instance ID |
| Client submits status Ready | API rejects observed-only field |
| Another tenant queries provider mapping | Denied by authorization |
| Backup/network drift | Alert, auto-remediate, or gate approval by risk |

Beyond schema tests, run **contract tests**, controller/adapter tests, and a real end-to-end golden path journey from template to resource-consuming workload. Simulate partial failures in staging to verify status surfaces them faithfully.

## 20. Measuring Convergence and Developer Experience

| Metric | Reference measurement | Meaning |
| --- | --- | --- |
| **Time to Ready** | From Accepted until Ready conditions are verified | Real self-service speed |
| **Reconciliation latency** | From new desired/effective revision until observed converges | Control loop efficiency |
| **Generation lag** | Gap between latest generation and observedGeneration | Spec catch-up rate |
| **Effective revision lag** | % of resources awaiting new policy revision confirmation | Policy rollout progress |
| **Stale observation rate** | % of observations exceeding freshness threshold per type | Backend visibility quality |
| **Drift rate** | % of resources violating effective contract | Compliance and stability |
| **Auto-remediation success** | % of drift resolved safely without tickets | Automation effectiveness |
| **Blocked operation rate** | % of requests halted by quota, capability, approval | Self-service friction |
| **False Ready incidents** | Times Ready was reported while consumers failed to use it | Ready contract accuracy |
| **Time to diagnosis** | Time from failure detection to identifying reason | Supportability quality |
| **Developer satisfaction** | Feedback after provisioning/updating/deleting resources | Perceived user value |

Segment metrics by **resource class, environment, provider, and operation type**—do not directly compare approval-gated production databases with preview sandboxes. Pair durations and percentages with reason codes to distinguish legitimate policy pauses from controller bugs.

## 21. Practice: Tracking a DatabaseClaim Across Generations

**Context:** the booking service has component <code>booking-api</code> in staging. A developer creates a standard-class PostgreSQL database; the platform allocates storage in tiers and manages backups/networking.

| Event | Desired | Effective | Observed |
| --- | --- | --- | --- |
| T0: claim created | PostgreSQL 16, min 20 GiB, gen 1 | Not yet resolved | No instance |
| T1: admission | Gen 1 | 25 GiB, standard backup/network | No instance |
| T2: provider creates | Gen 1 | Same as T1 | PostgreSQL 16, 25 GiB, binding False |
| T3: binding done | Gen 1 | Same as T1 | 25 GiB, binding True, observed gen 1 |
| T4: storage increase requested | Min 40 GiB, gen 2 | 50 GiB | Still 25 GiB, observed gen 1 |
| T5: provider finishes | Gen 2 | 50 GiB | 50 GiB, observed gen 2 |
| T6: backup policy changes | Still gen 2 | New policy revision | Backups still on old revision |
| T7: provider timeout | Still gen 2 | New policy | Cannot read new backup status |

### 21.1. Tasks

1. Across T0–T7, identify when the claim can show Ready **for the latest target**.
2. At T2, explain why an existing instance does not mean the consumer can use it.
3. At T4, write a portal status message showing the resource still serves on the old config while the update is pending.
4. At T6, explain why <code>observedGeneration=2</code> is insufficient to prove compliance with the new policy.
5. At T7, should condition status be <code>Unknown</code> or <code>False</code>? When is each appropriate?
6. Write comparison rules for minimum storage, engine version, and effective backup policy.
7. Propose a mechanism for when an operator temporarily disables backups during an emergency.
8. Select three metrics that detect convergence delays and stale states.

### 21.2. Reference Solution

- T0–T2 are not Ready due to missing observations/bindings. T3 can be Ready once all gen 1 conditions pass.
- T4 is not Ready for gen 2; can display **Serving previous generation** if the old config safely serves traffic. T5 is Ready for gen 2.
- T6 requires tracking effectiveRevision/policyVersion because desired generation did not change.
- T7 is typically <code>Unknown</code> when status cannot be read; use <code>False</code> only when evidence confirms backups actually violate policy.
- Storage converges when observed meets desired minimum **and** effective contract; engine major version must match exactly; backups must verify against the active policy revision.
- Emergency overrides require owner, scope, audit, expiry, and rules for resuming reconciliation.
- Useful metrics include time to Ready, reconciliation latency, and stale observation rate.

### 21.3. Mini-Exercise: Reading a Response

~~~json
{
  "resourceId": "claim-7f2a",
  "desiredGeneration": 2,
  "effectiveRevision": 5,
  "observedGeneration": 2,
  "observedEffectiveRevision": 4,
  "phase": "Updating",
  "conditions": [
    {
      "type": "BackupPolicySatisfied",
      "status": "Unknown",
      "reason": "ProviderObservationUnavailable"
    }
  ],
  "nextActions": [
    {
      "action": "VIEW_OPERATION",
      "label": "View backup policy rollout progress"
    }
  ]
}
~~~

Conclusion: desired gen 2 has been processed, yet policy revision 5 **has not been observed and verified**; never declare the whole resource Ready merely because observedGeneration equals desiredGeneration.

## 22. Self-Check Questions

**Question 1.** The API returns 202 Accepted. Does that mean the cloud provider already provisioned the resource?  
**Answer:** Not necessarily. The API accepted the request; track the operation and observed state.

**Question 2.** Desired minimum is 20 GiB, effective and observed are 25 GiB. Is this always drift?  
**Answer:** No, if the minimum contract allows tiered allocation.

**Question 3.** The controller recorded last-applied equal to the effective target. Is the resource guaranteed Ready?  
**Answer:** No. Re-observe the backend and usage conditions.

**Question 4.** ObservedGeneration is less than desired generation, yet Ready=True. Can that be trusted for the new request?  
**Answer:** No. The evidence may only apply to the previous generation.

**Question 5.** Backup policy changed while desired stayed constant. What should be tracked?  
**Answer:** Effective/policy revision and matching observations.

**Question 6.** A provider times out when reading status. Does that mean the instance failed?  
**Answer:** No. It may only be an observability outage; record Unknown/stale and retry.

**Question 7.** The database instance exists, yet bindings are unconfigured. Is the claim Ready?  
**Answer:** No, if the Ready contract requires consumer connectivity.

**Question 8.** Can developers submit status Ready inside manifests?  
**Answer:** No. Status belongs to authoritative observation sources.

**Question 9.** Must controllers auto-fix every drift immediately?  
**Answer:** No. High-risk changes may need approvals, change windows, or emergency overrides.

**Question 10.** Service lifecycle is active, yet production deployment is Degraded. Should the service become retired?  
**Answer:** No. Lifecycle and runtime health are separate layers.

**Question 11.** Is comparing raw effective and observed JSON sufficient to detect drift?  
**Answer:** No. Compare by contract semantics, allowed ranges, and generation/revision.

**Question 12.** Why are lastObservedAt and source needed?  
**Answer:** To know where evidence came from, whether it is fresh, and whether it matches the current target.

## 23. Summary

**Desired state** records what a developer or authorized actor asks to achieve. **Effective state** records the concrete target approved by the platform after defaults, policies, and capabilities. **Observed state** records what is actually confirmed from providers, runtimes, and bindings. Keep all three distinct, anchored to logical/instance IDs, generations and effective revisions, provenance, conditions, and observation timestamps.

Divergence between them can represent **legitimate convergence lag**, a **published default**, an **approval-pending change**, **configuration drift**, a **policy update**, or **loss of observability**. Good controllers classify each accurately, auto-remediate only when safe, and return actionable reasons and next actions. Portals and APIs must never conflate **Accepted** with **Ready**, nor pass off old-generation observations as proof for new intent.

With this model, the **service catalog** accurately reflects intent and reality, **templates** produce standardized declarations, **self-service APIs** expose trustworthy state, guardrails are enforced and verified, and platform teams gain telemetry on convergence speed, drift, failures, and developer friction from request to usable capability. That is a cornerstone for running an Internal Developer Platform as an internal product.
