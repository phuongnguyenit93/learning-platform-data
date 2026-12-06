# Supporting Multi-Provider Integrations Without Hiding Real Limitations

> **Chapter:** Infrastructure Provisioning  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Context:** An Internal Developer Platform (IDP) is designed as an internal product enabling developers to create services, provision resources, and deploy via the service catalog, templates, and self-service APIs. The platform team maintains golden paths, guardrails, operations, and developer experience improvements.

## 1. The Problem: "Multi-Provider" Does Not Mean "Identical Everywhere"

An organization runs some workloads on cloud A, some on cloud B, and stores part of its data on-premises. A developer opens the portal and asks: **"Create a private production database for `invoice-api`, encrypted, backed up, recoverable within committed windows, and accessible only to this workload."**

If the IDP offers a single form with a `provider: any` dropdown and silently maps it to any backend, the design can conceal critical differences:

- Cloud A supports a specific **point-in-time recovery** (PITR) model with defined limits and retention; cloud B only offers scheduled snapshots on the selected tier.
- Cloud A provides a vendor-managed database service; the on-premises platform uses an operator maintained by the internal platform team. The two products have very different **operational responsibilities**.
- Private connectivity differs in network topology, DNS, IAM, latency, and availability scope.
- Cost models differ: one bills by reserved capacity, another by usage or I/O volume.
- Moving across providers can require copying data, changing endpoints, updating access controls, and scheduling downtime.

An abstraction that is too thin forces developers to learn every provider detail. An abstraction that is too thick creates an **illusion of equivalence**, leading users to assume the same selection delivers identical safety, cost, latency, and recoverability everywhere.

**An IDP's goal is not to erase every difference across providers. Its goal is to turn common needs into clean product contracts while transparently documenting each implementation's capabilities, limits, conditions, costs, and operational responsibilities.**

### Learning Objectives

After this lesson, learners can:

1. Distinguish portability at the product contract, API, IaC, runtime, and data layers.
2. Design service-catalog capabilities with provider-agnostic semantics that do not overpromise.
3. Build feature matrices capturing support, limits, conditions, unknowns, and commitment tiers.
4. Design resolvers selecting implementations by policy, region, quota, data class, cost, and real needs.
5. Publish unsupported features, provider-specific extensions, and migration plans transparently.
6. Design guardrails, state management, operation statuses, and cross-provider contract tests.
7. Evaluate real portability, vendor lock-in, and developer experience.

## 2. Understanding the Layers of Multi-Provider Integration

"Multi-provider" can mean several things. Be precise about which layer is being unified.

| Layer | Examples | What Can Be Standardized | Risk If Treated as Equivalent |
|---|---|---|---|
| **Developer experience** | Portal, CLI, templates, service catalog | Forms, workflows, statuses, docs | Identical forms mask different limits |
| **Product capability** | Private object storage, relational database, queue | Business requirements and conditional guarantees | "Database" differs in transactions/PITR |
| **Provisioning interface** | IaC modules, API adapters, Kubernetes operators | Validate, preview, apply, observe, delete | Some backends lack true dry-run or undo |
| **Infrastructure primitives** | VPC, subnet, load balancer, disk | Subset of parameters and relationships | Same names carry different semantics |
| **Runtime execution** | Container orchestration, managed compute, VMs | Deployment contracts, health, identity | Schedulers, autoscaling, cold starts differ |
| **Data/service protocol** | S3-compatible API, SQL, AMQP, HTTP | Subset of protocol operations | Protocol match ≠ identical durability/behavior |
| **Operations** | Backups, monitoring, key rotation, failover | SLO expectations, alerts, runbooks | Different on-call owners, RPO/RTO, fault domains |
| **Financial/governance** | Pricing, tagging, auditing, residency | Chargeback tags, policy decisions | Price sheets and billing rules differ |

An IDP might unify **multiple cloud providers** behind one capability, or unify **multiple backend types within one cloud** (Terraform, managed APIs, Kubernetes controllers). The two challenges are related, not identical.

### A Verifiable Promise

Suppose the platform publishes capability `relational-database/standard`. If the contract promises only "SQL endpoint and scheduled backups," both A and B may qualify. If the contract promises "7-day PITR, max 5-minute RPO, and automated failover," **only implementations proven to meet those conditions** may appear as valid candidates.

**Identical interfaces do not prove identical behavior.** Separate what has been tested, what the vendor commits to under a specific tier, and what the platform team must still operate.

## 3. Thinking "Capability First, Provider Second"

Developer inputs should answer **what capability do I need?**, not necessarily **which cloud's resource API should be called?**

Example product need:

> I need private document storage for the billing service, 90-day retention, workload-identity read/write access, inside permitted data residency regions, and cost-trackable.

The IDP can publish `object-storage/private-standard/v1`. Backends might be cloud A object storage, cloud B object storage, or a platform-operated on-premises system.

This does not mean the IDP must always choose automatically. **Provider can be a hard constraint** when tenant contracts, data residency, existing datasets, topology, or application needs mandate a specific destination.

### Architectural Model

~~~mermaid
flowchart TB
    D["Developer Portal / CLI / GitOps"] --> API["Platform API + identity"]
    API --> CAT["Service catalog: capability contracts"]
    API --> POL["Policy: tenancy, security, residency, quota"]
    CAT --> RES["Capability resolver"]
    POL --> RES
    RES --> MATRIX["Implementation registry + constraints"]
    MATRIX --> A["Adapter A: Cloud A IaC/API"]
    MATRIX --> B["Adapter B: Cloud B IaC/API"]
    MATRIX --> C["Adapter C: On-prem operator"]
    A --> INV["Resource inventory + observed conditions"]
    B --> INV
    C --> INV
    INV --> CAT
    INV --> DX["Preview, status, outputs, costs, runbooks"]
~~~

The **capability contract** is the promise developers can rely on. The **implementation registry** records which backends satisfy that promise and under what conditions. The **resolver** picks an appropriate implementation or explains why provisioning cannot proceed. **Adapters** perform actual operations and report results alongside confidence and limitations.

Avoid scattering logic like "if cloud A, attach public subnet" across individual service templates. That leads to inconsistent security rules and makes governance hard to maintain.

## 4. Separating Product Invariants from Valid Differences

A sound abstraction defines **invariants**: conditions that must hold across every implementation certified to support the contract.

### Platform-Level Invariants

- Resources have a stable logical ID and verified owner/service/environment.
- Access is granted solely through runtime identities with clear trust boundaries.
- Mandatory encryption per data classification.
- Private resources are never public, with effective-access verification.
- Auditing captures create/update/delete, policies, and requesters.
- Operation statuses and `Ready`/`Degraded`/`Retained` conditions are accurately reported.
- Data stays inside approved locations; deletion honors retention/legal holds.
- Every provider implementation has an assigned operational owner and runbook.

These are **required outcomes**, not identical configuration flags across every cloud.

### Differences That Must Be Surfaced

| Difference | Example | How to Publish |
|---|---|---|
| **Availability model** | Single zone, multi-zone, region pair | Explicit topology, failure domains, commitment tier |
| **Durability/backups** | Versioning, snapshots, PITR, replication | Windows, frequency, RPO/RTO, and limits |
| **Network model** | Private endpoint, VPC peering, service mesh | Connectivity requirements and network costs |
| **Identity** | Native cloud roles, federation, mTLS | Binding model, permission scope, verification method |
| **Capacity/limits** | IOPS, sizes, replica counts, throttling | Min/max, quotas, and capacity-exhaustion behavior |
| **Data semantics** | Object lock, consistency, transaction behavior | Supported, conditional, or unsupported |
| **Operations** | Provider-managed vs. self-operated operator | On-call owner, maintenance, upgrades, incident response |
| **Deletion behavior** | Soft delete, retention, async deletion | Remaining states/charges post-request |
| **Costs** | Throughput, requests, egress, instance hours | Units, assumptions, and coverage |
| **Regional coverage** | Regions supporting/lacking a feature | Versioned constraints, never hardcoded in forms |

**Good portability starts with choosing clear shared semantics**, not dumping every distinct feature into an uncontracted "advanced options" bag.

## 5. Building the Capability Catalog and Implementation Registry

A capability needs a **stable name, version, supported needs, and commitment levels**. An implementation needs **provider, regions, adapter, features, limits, policies, operational status, and cost model**.

### Public Contract for Developers

~~~yaml
# Illustrative internal schema, not a specific cloud/provider API
apiVersion: platform.example.org/v1
kind: CapabilityContract
metadata:
  name: object-storage/private-standard
  version: "v1"
spec:
  resourceType: object-storage
  guarantees:
    publicAccess: blocked
    encryptionAtRest: required
    ownerMetadata: required
    lifecycleOperations: [create, update-policy, retire]
  input:
    retentionDays:
      type: integer
      min: 30
      max: 365
    regionPreference:
      type: string
      optional: true
  requiredOutput:
    - resourceRef
    - connectionRef
    - conditions
  limitsDocument: docs/capability-object-storage-v1
~~~

This is a **product-level promise**: blocking public access and mandatory encryption must be verified, not merely saved as booleans. If a contract allows 30–365 day retention, clarify whether that means lifecycle expiration, minimum immutable retention, or backup retention; never rely on a field name alone.

### Platform-Owned Implementation Registry

~~~yaml
apiVersion: platform.example.org/v1
kind: CapabilityImplementation
metadata:
  id: object-store-cloud-a-v4
spec:
  provides:
    contract: object-storage/private-standard
    versions: ["v1"]
  provider: cloud-a
  provisioner:
    kind: terraform
    moduleRef: module://platform/object-store-cloud-a/v4
  supportedRegions: [region-a1, region-a2]
  constraints:
    allowedDataClasses: [public, internal]
    supportsImmutableRetention: true
    maxObjectSizeGiB: 5
    lifecycle:
      changeRegion: migration-only
      delete: asynchronous
  operations:
    preview: supported
    updatePolicy: supported
    importExisting: conditional
  operational:
    ownerTeam: platform-storage
    maturity: production-approved
    documentation: docs/implementation-cloud-a
~~~

Cloud names, regions, modules, and limits here **are strictly hypothetical** to illustrate a registry, not real provider specs. `maxObjectSizeGiB: 5` is purely an example value. Real deployments need metadata verified against authoritative sources, tested, and reviewed whenever providers change.

Never allow developers to submit `supportsImmutableRetention: true` to "upgrade" a provider. The registry and policies belong strictly to the platform team.

### Two-Tier Catalog Views

- **Capability page:** developers see which needs are served, examples, parameters, general SLOs/limits, and support criteria.
- **Implementation page:** when needed and authorized, shows which provider executes it, applicable regions, specific limits, maintenance windows, portability, and changelogs.

Account IDs, subnet IDs, key management internals, and sensitive topologies need not be shown to every developer. **Hiding risky implementation internals** differs from **hiding product limitations**.

## 6. Feature Matrix: Support, Limits, and Conditions

A binary yes/no matrix is rarely enough. Use at least:

- **Supported:** provided within tested scope and configuration.
- **Conditional:** provided when published conditions hold (e.g., certain regions or tiers).
- **Unsupported:** absent or fails to satisfy contract semantics.
- **Unknown/Unverified:** lacks sufficient evidence or testing; never treat as Supported.
- **Deprecated:** previously supported but closed to new workloads; existing resources remain maintained.

### Illustrative Matrix Across Three Backends

| Capability | Cloud A Managed | Cloud B Managed | On-Prem Operator |
|---|---|---|---|
| Private endpoint | Supported | Conditional: needs network profile | Conditional: internal cluster only |
| Encryption at rest | Supported | Supported | Supported if key service available |
| Immutable object retention | Supported | Unsupported in example profile | Unknown: semantics unverified |
| Multi-zone availability | Supported in region A1 | Conditional by region/plan | Conditional by cluster topology |
| Cross-region replication | Conditional | Supported for dedicated profile | Unsupported |
| Auto-scaling storage | Supported | Conditional by class | Conditional by capacity pool |
| Preview before apply | Native IaC plan | Partial native API | Partial operator diff |
| In-place region move | Unsupported | Unsupported | Unsupported |
| Managed backups | Provider-operated | Provider-operated | Platform-team-operated |
| Cost estimate | Partial | Partial | Internal: allocation-based |

**The table above is a learning scenario**, reflecting no real cloud provider's actual capabilities. In practice, tie feature matrices to provider versions, regions, instance/storage classes, verification dates, and evidence sources.

### Features Can Depend on Other Features

For example, `privateEndpoint` may be Supported only when an account has a matching network attachment; `backup` may require minimum retention per data class; `autoscale` works only with quota and monitoring. Resolvers must evaluate **combinatorial constraints**, not isolated checkboxes.

**Never infer "same API" means "same SLA."** An "S3-compatible" service can still differ in read-after-write consistency, object lock, multipart upload, metadata, event notifications, authentication, and data durability.

## 7. Developer Requests: Separating Hard Requirements from Preferences

A product request should distinguish **hard requirements** from **preferences**:

- **Hard requirement:** reject if unmet; e.g., data residency boundaries, encryption, RPO, or private connectivity.
- **Preference:** platform may pick another option with explanation; e.g., preferring a region near the team or lower cost.
- **Optional capability:** application works without the feature, provided differences are disclosed and accepted per contract.

Example:

~~~yaml
apiVersion: platform.example.org/v1
kind: ResourceRequest
metadata:
  name: invoices-store
spec:
  serviceRef: service://billing/invoice-api
  environment: production
  capabilityRef: object-storage/private-standard@v1
  requirements:
    dataClass: internal
    encryptionAtRest: required
    privateConnectivity: required
    retention:
      mode: immutable-minimum
      days: 90
  preferences:
    preferredRegion: region-a1
    preferredProvider: cloud-a
  usage:
    expectedStoredGiB: 500
    expectedMonthlyEgressGiB: 50
~~~

**This contract and schema are examples only.** If `private-standard@v1` does not actually commit to immutable retention, the request exceeds the capability and must be rejected or redirected to an appropriate capability; never silently swap `immutable-minimum` for lifecycle expiration.

Values like `preferredProvider` **do not grant** provider access and never override data residency policies. The resolver relies on permissions, policies, and the platform-controlled registry.

### Never Silently Downgrade Hard Requirements

If a developer requires 7-day PITR while a backend only has daily snapshots, return **CapabilityNotSatisfied**, stating which requirement failed. Never fall back to snapshots and report Provisioned, because that alters recovery commitments.

For preferences, the platform may choose another valid option, yet must store and display the **actual selected provider and rationale**, ensuring users never mistakenly believe a workload sits in region A when it was provisioned elsewhere.

## 8. Resolver: Selecting an Implementation Backed by Evidence

The resolver verifies **semantic contract compliance**, not just a `provider == X` lookup.

### Selection Pipeline

~~~mermaid
flowchart TD
    REQ["Request + requester identity"] --> AUTH["AuthZ, service owner, environment"]
    AUTH --> CONTRACT["Lookup contract/version"]
    CONTRACT --> CANDIDATES["Implementation registry candidates"]
    CANDIDATES --> POLICY["Filter: region, residency, security, tenant"]
    POLICY --> FEATURES["Filter: required features + semantics"]
    FEATURES --> OPERATIONS["Filter: lifecycle, capacity, quota, maturity"]
    OPERATIONS --> EVIDENCE["Verify conformance / evidence freshness"]
    EVIDENCE --> DECIDE{"Valid candidate exists?"}
    DECIDE -->|No| FAIL["CapabilityNotSatisfied + reasons"]
    DECIDE -->|Yes| RANK["Rank by preference/cost/latency"]
    RANK --> PLAN["Preview plan, impact, cost, provider"]
    PLAN --> APPROVE["Policy + approval if needed"]
    APPROVE --> APPLY["Apply/observe + inventory/catalog"]
~~~

**Filter first, rank second.** Never pick the cheapest option first and then weaken security requirements to make it fit. When two providers both satisfy all hard requirements, rank by developer preferences, latency, availability, estimated cost, and operational ownership.

### Pseudocode

~~~text
resolve(request, principal):
    authorize(principal, request.serviceRef, request.environment)

    contract = getContract(request.capabilityRef)
    validateRequestAgainstContract(request, contract)

    candidates = registry.listFor(contract.name, contract.version)

    rejected = []
    eligible = []

    for candidate in candidates:
        reasons = []
        reasons += evaluateResidencyAndDataPolicy(candidate, request)
        reasons += evaluateFeatureSemantics(candidate, request)
        reasons += evaluateLifecycleAndMaturity(candidate, request)
        reasons += evaluateQuotaCapacityAndTenancy(candidate, request)
        reasons += evaluateEvidenceCoverage(candidate, request)

        if reasons is not empty:
            rejected.append({candidate.id, reasons})
        else:
            eligible.append(candidate)

    if eligible is empty:
        return CapabilityNotSatisfied(
            requestedContract = contract.id,
            rejectedReasons = sanitize(rejected)
        )

    selected = rankEligible(eligible, request.preferences)
    return previewWithProviderDisclosure(selected, request)
~~~

This is pseudocode, not runnable library code. Capacity can shift between preview and apply; add revalidation and error handling rather than guaranteeing provisioning from a lookup alone.

### Example Rejection Output

~~~json
{
  "code": "CAPABILITY_NOT_SATISFIED",
  "capabilityRef": "object-storage/private-standard@v1",
  "fieldPath": "spec.requirements.retention.mode",
  "requested": "immutable-minimum",
  "reason": "No approved implementation satisfies immutable retention in allowed regions",
  "availableAlternatives": [
    {
      "capabilityRef": "object-storage/compliance-retention@v1",
      "action": "select-different-capability"
    }
  ]
}
~~~

Expose only information the requester is authorized to view. Rejection reasons must never leak sensitive accounts, topologies, or provider configurations.

## 9. Avoiding Blind "Lowest Common Denominator" Abstractions

Avoid two extremes:

1. **Keeping only the lowest common features:** every database shrinks to "endpoint + username + password," sacrificing PITR, failover, transaction semantics, and protections.
2. **Pretending every provider has every feature:** a form displays a "high availability" checkbox, and backends lacking it silently ignore it or simulate something weaker.

A better design uses **capability tiers or profiles with clear contracts**.

| Example Profile | Product Commitment | Where Deployable? |
|---|---|---|
| `database/dev-basic` | Test data, backups optional, no HA promise | Many valid backends |
| `database/prod-standard` | Encryption, private access, scheduled backups, operation status | Approved backends |
| `database/prod-pitr` | PITR with specific retention/RPO and verifiable conditions | Only contract-compliant implementations |
| `database/regulated` | Residency, auditing, encryption, deletion protection, proven recovery | Very restricted list |

All profiles above are **design examples**. When publishing a profile, the platform team must define SLOs, conditions, responsibilities, limits, and how non-compliance is detected.

**An IDP can stay easy to use while offering multiple profiles.** UX should help developers pick the right tier for their needs rather than forcing them to become provider experts to uncover hidden differences.

## 10. Adapter Interfaces and Normalized Operations

Implementation adapters translate semantic capabilities to concrete APIs while **reporting limits they cannot guarantee**.

~~~text
interface ProvisionerAdapter {
    describeCapabilities(context) -> CapabilityEvidence
    validate(request, context) -> ValidationResult
    preview(request, observedState) -> ChangePreview
    estimateCost(changePreview, assumptions) -> CostEstimate
    apply(approvedPlanRef, idempotencyKey) -> OperationRef
    observe(resourceRef, operationRef) -> ObservedState
    update(resourceRef, desired, context) -> OperationRef
    retire(resourceRef, deletionPolicy) -> OperationRef
}
~~~

This is an illustrative interface, not a ready-made SDK. Not every backend provides detailed `preview` or synchronous state. Adapters can return **Partial/Unknown** with evidence and bounds, which the control plane factors into policy decisions.

### What Should Be Normalized?

- Logical IDs/`resourceRef`, and access-controlled provider locators.
- Action categories: create, update, replace, delete, retain, no-op, unknown.
- Operation states: Requested, Planning, AwaitingApproval, Applying, Verifying, Ready, Failed, RecoveryRequired.
- Readiness conditions: ResourceReady, PolicyApplied, AccessBound, BackupVerified.
- Error codes: UnsupportedFeature, PolicyViolation, QuotaExceeded, CapacityUnavailable, StalePlan, ProviderUnavailable.
- Cost estimates: period/currency, recurring/one-time, coverage, unknowns.
- Provenance: contract version, selected implementation, adapter version, state/plan revision.

### Do Not Normalize by Throwing Away Information

If provider A supports PITR while provider B only has snapshots, a single `backupEnabled: true` flag fails to express the difference. Outputs should report **backup mode**, retention, and actual contract compliance.

If provider C has no dry-run API, the adapter **must not fabricate a detailed resource plan**. It can report "forecasted from capability contract; backend does not confirm per-resource diffs," prompting policy to require extra approval.

## 11. Policies and Guardrails Must Be Consistent in Intent, Not Identical Commands

An organization may mandate encryption, private access, ownership, and auditing for every production workload. Each provider enforces those controls across different services and layers: organization policies, account-level policies, resource IAM, network gateways, admission controllers, or operators.

Therefore, define **outcome-level policies** and map them to backend enforcement mechanisms. Setting `encrypted: true` in a request does not prove data is actually encrypted.

### Three Enforcement Layers Working Together

| Layer | Responsibility | Example Checks |
|---|---|---|
| **Product/API admission** | Authenticate caller, service owner, request, and bounds | Developer cannot modify another team's resources |
| **Plan/implementation policy** | Inspect selected plan and backend guardrails | Bucket non-public; resource inside allowed regions |
| **Runtime/compliance verification** | Observe effective state post-apply and in operation | Permissions truly constrained; encryption active |

One provider may enforce private networking via a specific gateway type; another via an internal policy equivalent. If both satisfy the contract, developers see a unified capability, while **connectivity limits and cost impacts must still be disclosed**.

### Policies Are Never Optional Flags

Routine requests must never pass `skipSecurityChecks: true`, self-populate `approvedBy`, or edit the registry to bypass guardrails. Exceptions require an authorized workflow: resource scope, justification, approver, TTL, audit, revocation conditions, and live-state verification.

### Never Trade Data Residency for Availability

If policy requires data in region A and provider A runs out of capacity, the resolver **must not automatically fail over to region B in violation of residency** simply to raise provisioning success rates. It must reject or suggest policy-approved alternatives.

## 12. Provider-Specific Extensions: Usable Without Breaking Contracts

Not every valuable feature fits a shared contract. Occasionally a developer genuinely needs a provider-exclusive capability, such as a specialized backup mode or hardware accelerator.

Three design options exist:

1. **Create a dedicated capability/profile:** when the difference alters the product's core nature, e.g., `database/pitr-7d` vs. `database/basic`.
2. **Allow governed extensions:** when an additive feature preserves all shared invariants, backed by typed schemas, owners, and policies.
3. **Provide a documented specialized path:** when a workload cannot honestly fit the shared abstraction.

### Versioned Extension Pattern

~~~yaml
# Illustrative structure; keys are not real provider names
apiVersion: platform.example.org/v1
kind: DatabaseRequest
spec:
  capabilityRef: relational-db/production@v2
  requirements:
    privateConnectivity: required
    backupMode: scheduled
  providerExtension:
    provider: cloud-a
    schemaVersion: "v1"
    settings:
      specializedIndexFeature: enabled
~~~

Extensions must satisfy:

- **Cannot override** security, identity, retention, residency, or quota invariants of the base contract.
- Typed schema, validation, documentation, tests, and clear mapping versions.
- Usable only with compliant implementations; never silently moved to another provider.
- Status clearly displays **provider-specific / reduced portability**.
- Evaluated during migration assessments; never silently dropped when changing providers.

**Never allow blobs like `rawTerraformVariables` or `arbitraryCloudPolicy` on routine self-service paths**, as they turn the abstraction into a backdoor for full backend privileges.

### Principle of an "Owned Escape Hatch"

Special cases can route to a support path or platform engineering review. The platform still tracks resource owner, source of truth, audits, and costs. **Never force rare edge cases into a single generic form** if doing so breaks security or operational control.

## 13. Networking and Identity: Two Areas Prone to False Equivalence

### "Private" Networking Has No Single Shape

Two providers may both advertise "private endpoints," yet connectivity paths differ:

- Endpoint lives inside a specific VPC/VNet, network segment, or cluster namespace.
- Does it need peering, routing, split DNS, service gateways, or agents?
- Does traffic traverse the public Internet (even encrypted) or stay strictly on private networks as defined by the organization?
- Are there per-endpoint, traffic, or data-transfer fees?
- Is cross-account/region/tenant connectivity supported?
- Do network policies block unauthorized callers and unauthorized egress?

Contracts should define **access scope and network conditions** rather than a single `private: true` boolean—for example: "Only approved workload identities within the staging network domain may connect; no public ingress; DNS managed per contract."

### Workload Identities Cannot Be Copied Verbatim

Cloud A may federate to an IAM role; cloud B may use managed identities; on-premises may use mTLS or an internal identity provider. These can be **different execution mechanisms** fulfilling a shared requirement: "workload receives short-lived credentials scoped to resource and environment."

Keep clear distinctions:

- **Service catalog identity:** describes service, owner, and environment; grants no access by itself.
- **Runtime principal:** identity attested by trusted infrastructure.
- **Resource access binding:** specific permissions between principal and resource.
- **Provider credentials:** outcome of token exchange/authorization; never published in the catalog.
- **Authorization outcome:** whether backend permissions are actually applied and verified.

A developer request stating `serviceRef: billing-api` does not prove a running process is `billing-api`. Resolvers and adapters must use verified identity mappings from trusted authorities.

### Identity Portability Matrix

| What Stays Shared | How Backends May Differ | How to Verify |
|---|---|---|
| Workload bound to right owner/environment | Token issuers, service accounts, managed identities | Subject, audience, tenant, and trust boundaries |
| Least privilege per resource | Native IAM, resource policies, DB roles | Effective access: allowed and denied test cases |
| Short-lived credentials | Federation, mTLS, secret brokers | Rotation, expiration, and revocation |
| Staging/production isolation | Accounts, projects, namespaces, principal scopes | No policy-violating cross-environment access |
| Traceable auditing | Cloud audits, Kubernetes audits, identity logs | Correlation IDs to operations/services |

**Never claim "identical workload identity across all providers"** just because a string name is reused while trust mechanics and scopes differ or remain untested.

## 14. Storage and Data: API Compatibility Does Not Equal Behavioral Compatibility

Object storage, queues, and databases are often chosen for familiar protocols/APIs. However, client library portability is far from **data, backup, and operational semantics portability**.

### Object Storage

An S3-compatible API may support GET/PUT objects, yet still differ on:

- Consistency of read-after-write, listing, and overwrites.
- Conditional requests, object versioning, and retention/lock semantics.
- Metadata handling, multipart uploads, tagging, and event notifications.
- Object size limits, request rates, storage classes, and retrieval latency.
- Identity integration, encryption keys, and auditing.
- Version deletion, legal holds, and data-transfer costs.

If a product capability only promises private object GET/PUT, multiple backends may qualify. If the application needs **verified immutable retention** or specific event delivery guarantees, the registry must check each feature individually.

### Databases

Even when two backends share a SQL dialect or engine family, distinguish:

- Versions/extensions, collation, and timezone semantics.
- Transaction isolation, replication, failover, and write consistency.
- Connection limits, connection pooling, TLS, and identity auth.
- Backups/snapshots/PITR: retention, recovery granularity, and supported regions.
- Performance/IOPS, storage growth, maintenance windows, and patching.
- Export/import, schema migrations, CDC, observability, and migration cutover.

For example, an application requiring **recovery to any point within seven days** cannot use a provider offering only nightly snapshots, even if both expose `backupEnabled: true`.

### Queues and Event Streaming

Attributes that diverge easily: ordering, retention, duplicate delivery, visibility timeouts, max payload sizes, throughput, dead-letter handling, transaction semantics, and consumer offsets. An `event-queue/basic` capability must not promise exactly-once delivery based solely on vendor marketing; define guaranteed application-layer semantics and test thoroughly.

## 15. IaC State and Cross-Provider Dependency Graphs

A multi-provider path does not mean cramming every resource into one giant Terraform root module and single state file.

### State Boundaries and Ownership

- Partition state by owner, lifecycle, environment, and permission scope.
- Shared infrastructure like networking or identity federation can use separate state and owners.
- Every physical resource and field has **one authoritative desired-state source**, preventing multiple modules/controllers from colliding.
- Avoid turning backend A's raw state outputs into a shared API for backend B; publish typed outputs via IDP inventory or capability APIs.
- All state files need versioning/backups, encryption, locking, and RBAC matching data sensitivity.
- Runner provider credentials hold minimum required scope, never one admin identity across all clouds/tenants.

### Example Flow

~~~mermaid
flowchart TB
    REQ["Service request"] --> RES["Resolved implementation + versions"]
    RES --> PLAN["Backend plan/API validation"]
    PLAN --> GATE["Policy, approval, cost, and risk"]
    GATE --> OP["Platform operation record"]
    OP --> LOCK["Operation lock / state lock"]
    LOCK --> APPLY["Adapter-specific apply"]
    APPLY --> OBS["Read actual state and conditions"]
    OBS --> INVENTORY["Stable resourceRef + provider locator"]
    INVENTORY --> CAT["Service catalog projection"]
~~~

Not every backend locks state identically. Terraform backend state locks, Kubernetes reconciliation, and managed API optimistic concurrency behave differently. A **platform-level operation queue** coordinates duplicate requests while each adapter applies backend-appropriate concurrency controls.

### Do Not Pretend Multi-Provider Flows Are One Atomic Transaction

A workflow might create compute on cloud A, a queue on cloud B, and an identity binding in system C. No ACID transaction spans all of them. If the queue succeeds and networking fails, record partial failure states, checkpoints, idempotency keys, compensation, and runbooks. **Never auto-delete data during rollback just to return the operation to a clean slate.**

## 16. Lifecycle: Creating Successfully Does Not Mean Updating, Replacing, or Deleting Works the Same

Portability must be evaluated across the **entire lifecycle**, not just the Create API.

| Lifecycle Action | Common Differences | Catalog / Preview Requirement |
|---|---|---|
| Create | Quotas, instance classes, async provisioning | Capacity limits and time-to-Ready |
| Update in-place | Which attributes are immutable varies by provider | Per-implementation mutability |
| Scale | Auto-scaling, rate limits, sizing steps | Limits and availability impacts |
| Backup/restore | Snapshots, PITR, retention, restore duration | RPO/RTO, evidence, and testing |
| Replace | ForceNew, DNS, identity, data migration | Clear replace/delete classification |
| Region move | Almost always a data/dependency migration | Cross-region policy, cost, cutover |
| Retire | Access revocation, backups, retention | Distinct resource/operation statuses |
| Delete | Soft delete, finalizers, delayed deletion | Real deletion conditions and lingering charges |
| Import/adoption | Backend support for onboarding existing resources | Handover, state/owner, inspection plan |
| Recover | Backup guarantees and operator runbooks differ | Never promise rollback unproven in practice |

### Example: Storage Replacement Due to Semantic Differences

A developer switches `invoice-api`'s bucket from provider A to B. If the application only relies on a logical `storageRef`, code changes may be minimal. Yet the platform must still:

1. Verify contract equivalence across retention, encryption, and identity.
2. Provision the destination in a permitted region and verify policies.
3. Copy data, object versions, and metadata as required, verifying integrity.
4. Point apps/consumers to the new endpoint and credential path.
5. Observe cutover, handling in-flight writes/reads per strategy.
6. Retain source during safety and retention windows; revoke legacy grants on schedule.
7. Delete source only when all conditions are satisfied and no holds/consumers remain.

**Keeping a logical URI unchanged does not migrate data automatically.** Clarify points of no return and recovery strategies once workloads write to the destination.

### Provider C Does Not Support In-Place Changes

If a user requests a storage-class change where provider C requires replacement, the resolver must return a `ReplaceRequired` preview with data/disruption impacts and required approvals. Never fake an in-place update in the UI just because provider A supports it in-place.

## 17. Multi-Provider Costs: Compare Under Equal Assumptions and Disclose Gaps

Cost is a frequent driver for provider choice. However, hourly compute prices or storage GiB rates alone are **rarely sufficient** for a fair comparison.

### Cost Dimensions to Separate

| Group | Examples | Why Hard to Compare |
|---|---|---|
| Compute | vCPU, RAM, GPU, serverless duration | Pricing models, baselines/limits, utilization |
| Storage | GiB-months, storage tiers, replicas | Retrieval fees, IOPS, replication |
| Network | Ingress, egress, inter-region/inter-AZ | Units, traffic direction, gateways |
| Managed services | Backups, HA replicas, support tiers | Configuration fees and support coverage |
| Monitoring | Logs, metrics, traces | Retention, sampling, and ingestion |
| Security | KMS, identity, private endpoints | Per-key, per-request, gateway fees |
| Migration | Data copy, dual-run, export/import | One-time charges and cutover duration |
| Operations | On-call staffing, patching, incident handling | Not always visible on cloud invoices |
| Commitments/discounts | Reserved capacity, enterprise agreements | List prices differ from actual net spend |

### Illustrative Cost Calculation with Assumptions

Suppose two **completely hypothetical options**, unrelated to any real provider price list:

- Option A: steady compute 120 currency units/month, backups 20, networking 15; total **155/month**.
- Option B: steady compute 100/month, backups 35, private endpoint 25, networking 30; total **190/month**.
- Migrating A to B incurs 80 in data transfer and 40 in one-time parallel-run cost; total migration **120**.

B looks cheaper on one compute line item (100 vs. 120) yet is **more expensive across the fuller scope**: 190 vs. 155 monthly, before counting migration. Comparisons require identical currency, time horizon, and usage assumptions.

Where usage or egress is unknown, show `PartialEstimate` or `Unknown`. Never zero out missing data. Comparisons relying on list prices without committed discounts, taxes, or platform operating costs must explicitly state those limits.

### Never Optimize Cost by Breaking Hard Requirements

Lower price never justifies dropping encrypted storage, private networking, retention, or mandatory data residency. Ranking algorithms must evaluate only implementations that **already passed policy and semantic filters**.

## 18. Migration and Exit Strategy: Measure Portability by Real Work

Portability is not a boolean flag. It spans multiple levels:

1. **Request portability:** keep the product-contract manifest unchanged across supported providers.
2. **Provisioning portability:** same API/control plane with a different adapter.
3. **Application portability:** most application code and deployments stay unchanged.
4. **Data portability:** data can be exported, transferred, verified, and imported with intact semantics.
5. **Operational portability:** backups, alerts, incident response, access, SLOs, and on-call remain viable.
6. **Exit portability:** leaving a provider is achievable within acceptable downtime, cost, permissions, and time.

A workload with high request portability but low data portability can still be exceedingly hard to move when datasets are large or tied to provider-specific features.

### Provider Migration Assessment Table

| Question | Required Evidence |
|---|---|
| Do required features exist at destination? | Conformance matrix and tests in target region/plan |
| Can data be exported/imported? | Formats, quotas, API limits, tools, dry-run migration |
| How long will transfer take? | Dataset size, bandwidth, replication lag, downtime window |
| Can cutover happen safely? | Identity/DNS/network paths, dual-read/write semantics |
| Are RPO/RTO targets met? | Backup/replication tests and runbooks |
| What are one-time costs? | Egress, snapshots, dual-run, engineering effort |
| What remains on the old provider? | Retention, legal holds, audits, backups, billing |
| Is rollback possible post-cutover? | Reverse-sync capability and points of no return |

**Leaving a provider must be rehearsed under control, not left on a slide diagram.** A platform program can select critical capabilities and run test-data migration drills to uncover realities before incidents or strategic shifts hit.

## 19. Observability and Operations Must Not Be "Neutralized" by Stripping Context

A common status like `Ready` helps, yet during backend incidents developers and SREs need to know **what is Ready, what is not, and where observation limits lie**.

### Illustrative Status Contract

~~~yaml
apiVersion: platform.example.org/v1
kind: ProvisionedCapability
metadata:
  resourceRef: database://billing/invoice-api/prod/invoices
  serviceRef: service://billing/invoice-api
spec:
  capabilityRef: relational-db/production@v2
status:
  phase: Degraded
  implementation:
    id: db-cloud-b-v3
    provider: cloud-b
    region: region-b1
    adapterVersion: "3.4"
  observedAt: "2026-12-01T08:45:00Z"
  conditions:
    - type: ResourceProvisioned
      status: "True"
    - type: PrivateConnectivity
      status: "True"
    - type: BackupVerified
      status: "False"
      reason: RestoreTestMissing
    - type: ContractSatisfied
      status: "False"
      reason: BackupGuaranteeNotVerified
  observability:
    dashboardRef: dashboard://billing/invoice-api/prod/db
    runbookRef: runbook://platform/db-cloud-b
~~~

This is a hypothetical model. If a provider reports "backup enabled" while the platform has never verified restore against commitments, do not equate it with `BackupVerified=True`. Distinguish **configured**, **provider reported**, and **tested** under contract semantics.

### SLOs Should Track Per Capability, Not Only Per Cloud

Shared metrics to measure:

- Time from accepted request to usable resource (p50/p95).
- Share of create/update/delete operations meeting all conditions.
- Share of requests rejected for unsupported capabilities vs. quotas/policies.
- Adapter/provider error rates and recovery times.
- Drift and compliance on mandatory guardrails.
- Share of `Unknown`/observation-failure states on critical features.
- Variance between cost estimates and actuals under explicit units/usage.
- Completeness of catalog entries, runbooks, owners, and self-service completion.
- Developer satisfaction: do they understand why a provider was chosen and its limits?

Also **break metrics down by implementation/provider/region** so an aggregate success rate does not mask a consistently failing backend. Omit provider names from public UIs if restricted by policy, while giving authorized operations teams full diagnostic visibility.

### Permissions and Sensitive Data

Display physical locators, accounts, logs, and resource attributes strictly per authorization. Raw Terraform state/plans, access keys, tokens, database passwords, or sensitive policy contents **are never public catalog data**.

## 20. Cross-Provider Contract Testing: Verifying Promises, Not Just HTTP 200s

An implementation should not earn `production-approved` status merely because a single resource creation succeeded once. Maintain a **conformance suite** verifying published invariants and limits.

### Test Matrix

| Group | Scenario | Expected Outcome |
|---|---|---|
| Contract schema | Missing required field, invalid enum | Rejected with `fieldPath` and reason |
| Capability support | Requesting PITR on unsupported backend | `CapabilityNotSatisfied`, no silent downgrade |
| Conditional feature | Private endpoint missing network prerequisite | Rejected/explained setup requirement |
| Security | Private resource rejects anonymous access | Effective access blocked |
| Identity | Staging workload tries reading prod resource | Denied by trust boundary |
| Region | Resource requested outside allowed regions | Resolver rejects; no policy-violating fallback |
| Availability | Simulate zone failure in authorized test scope | Measure committed recovery conditions |
| Backup | Create backup, restore sample data | Recovery satisfies contract |
| Drift | Platform-owned field edited out-of-band | Finding/reconciliation follows policy |
| Cost | Missing egress pricing | Partial/Unknown, never displayed as 0 |
| Lifecycle | Immutable field changed | Preview replace/migration, never reports in-place |
| Deletion | Data resource still in retention | Never deleted early even when API accepts request |
| Stale plan | Request/state changes during approval | Never applies a plan differing from approved version |
| Retry | Provider times out after create | No duplicate resource created |
| Error normalization | Backend returns quota/rate limit | Clear code and remediation keeping needed detail |
| Observability | Backend reports success before policy activates | Not marked Ready prematurely |
| Catalog | Same `resourceRef` across retries/controlled migration | Owner/resource relationships stay consistent |

### Test Layering

1. **Unit tests:** resolver, policy filters, version compatibility, feature constraints, and ranking.
2. **Adapter contract tests:** verify input/output/error mapping, operation states, idempotency, and capability metadata.
3. **Integration tests:** provision real resources in sandboxes; verify permissions, encryption, networking, and statuses.
4. **Data tests:** backup/restore, retention, export/import, consistency, and cutover readiness.
5. **Lifecycle tests:** update, replace, retire, delete, and missing-resource handling.
6. **Security tests:** attempts to bypass registry, inject raw provider configs, spoof owners, cross-tenant access.
7. **Failure-injection tests:** API timeouts, capacity exhaustion, rate limits, duplicate events, stale state, and partial failures.
8. **Upgrade tests:** updating provider/module versions, policy baselines, and API contracts without breaking consumers.

Never run destructive experiments on live production data. Build test fixtures with sample datasets and policies to verify semantics safely without impacting customers.

### Recording Conformance Evidence

The registry should store test types, results, **provider/version/region/plan**, test timestamps, executing user/automation, and invalidation triggers. When a provider API changes or a new backend enters service, do not assume older certifications automatically cover every case.

**Unknown is not a shameful error to hide at all costs.** It is a signal requiring further testing or review; danger arises only when presenting Unknown as Supported.

## 21. Process for Onboarding a New Provider to the IDP

Adding an adapter impacts product, security, and operations—it is never just an API integration.

### Controlled Onboarding Steps

1. **Validate real demand:** which teams/workloads need the new provider? What are the hard requirements?
2. **Map against capability catalog:** which contracts can the backend fulfill, and which need new profiles?
3. **Design trust boundaries:** accounts/tenants, networking, workload identities, API credentials, and RBAC.
4. **Build implementation adapter:** validate, preview, apply, observe, update, retire; handle errors and timeouts.
5. **Document feature matrix:** per capability, region, size, limit, mutability, and support conditions.
6. **Establish state/operation model:** state backend, locking, idempotency, and disaster recovery.
7. **Define security baseline:** encryption, private access, auditing, data residency, and delete protection.
8. **Define cost model:** recurring/one-time, billing dimensions, price freshness, coverage.
9. **Author runbooks/on-call:** owner, SLOs, backup, restore, drift, migration, break-glass, and escalation.
10. **Run conformance tests:** security, lifecycle, data, failure-injection, compatibility.
11. **Canary with select workloads:** never open to the whole org without operational telemetry.
12. **Publish catalog and graduate:** maturity status, selection guides, risks, supported regions.
13. **Monitor effectiveness:** latency, errors, cost, user feedback; refine capabilities/registry.
14. **Plan deprecation:** notices, stop new intake, maintain existing resources, and provide exit paths.

### Do Not Judge Production-Readiness by Endpoint Count

An adapter having `create`, `update`, and `delete` methods does not prove backups, identity, retention, and compliance meet product commitments. Maturity tiers can be:

- `experimental`: trial only, disallowed for critical workloads.
- `preview`: restricted users and capabilities.
- `production-approved`: conformance passed, SLOs and runbooks in place.
- `deprecated`: closed to new requests; existing resources supported during transition.

Tiers require clear definitions and approval authority; never let an adapter author self-promote to `production-approved` skipping review.

## 22. End-to-End Example: Selecting a Database for Sensitive Data

An organization has three hypothetical implementations:

- **A-DB:** managed database in cloud A, private endpoint and 7-day PITR in `region-a1`; relatively higher estimated price.
- **B-DB:** managed database in cloud B, private endpoint in `region-b1`; current profile only offers daily snapshots.
- **C-DB:** database via operator on an internal cluster; meets private access, yet restore tests have not verified the required RPO.

The `billing` team requests a production database with:

~~~yaml
apiVersion: platform.example.org/v1
kind: ResourceRequest
metadata:
  name: billing-ledger
spec:
  serviceRef: service://billing/ledger-api
  environment: production
  capabilityRef: relational-db/production-pitr@v1
  requirements:
    dataResidency: region-a1
    privateConnectivity: required
    encryption: required
    pitrDays: 7
    recovery:
      rpoMinutes: 15
  preferences:
    lowCost: true
~~~

**All data and backend names here are illustrative.** Officially committing to a 15-minute RPO requires proven backup/replication capability and appropriate tests, not just an enabled PITR flag.

### How the Resolver Should Process This

| Candidate | Filter Outcome | Explanation |
|---|---|---|
| A-DB | Potentially eligible if quota/capacity/tests pass | In right region with PITR, though actual RPO compliance must still be verified |
| B-DB | Reject | Wrong region and fails PITR profile |
| C-DB | Reject or ReviewRequired | Lacks restore/RPO evidence; locality may fit yet conformance is unverified |

If A-DB satisfies all hard requirements, higher cost is no reason to downgrade to B's snapshots. If A-DB lacks capacity, the IDP must state **requirements cannot be met under current conditions**, or propose user-approved, policy-compliant alternatives. Never silently provision C-DB and weaken RPO commitments.

### Preview for the Developer

~~~yaml
# Illustrative summary output
previewId: prev-ledger-db-019
selection:
  capability: relational-db/production-pitr@v1
  implementation: a-db-v3
  provider: cloud-a
  region: region-a1
  reason:
    - meets-data-residency
    - supports-private-endpoint
    - pitr-verified-for-requested-profile
constraints:
  - quota-and-capacity-must-be-valid-at-apply
  - backup-restore-conditions-must-be-verified
cost:
  currency: USD
  monthlyEstimate: partial
  exclusions:
    - network-egress
    - long-term-backup-growth
status: ApprovalRequired
~~~

This is an illustrative contract. The IDP still tracks plan integrity, policies/approvals, and observed conditions. Rejected candidates should be surfaced with non-sensitive reasons so developers understand why B-DB was excluded.

### What If Later Migrating to B-DB?

That is never a simple "toggle provider option." The team must confirm B-DB offers a matching new profile, then plan export/replication, cutover, backups, credentials, data residency, egress, and retention. If B still lacks PITR, **the migration violates the contract** and must be blocked or preceded by a formal product-requirement change.

## 23. Self-Design Exercise: Object Storage Portability

An IDP integrates three object-storage backends:

| Feature | A | B | C |
|---|---|---|---|
| Private access | Yes | Yes | Yes, requires network setup |
| Encryption at rest | Yes | Yes | Yes, uses internal KMS |
| Immutable retention | Yes | Not in current profile | Unverified |
| Cross-region replication | Yes, by region | Yes, by profile | No |
| In-place region move | No | No | No |
| Cost model | Storage + requests + egress | Storage + gateway + egress | Capacity + operations |
| Operational owner | Cloud provider + platform | Cloud provider + platform | Platform on-call |

A team wants to store records in a designated region, **prevent deletion before 180 days**, while retaining the ability to migrate from A to C later.

### Questions

1. What should the shared contract promise so developers are not misled about retention?
2. Which backends should be marked Supported/Unsupported/Unknown for immutable retention?
3. Can `object-storage/private-standard` be used, or is a dedicated `compliance-retention` capability needed?
4. Why should C not be chosen solely because its storage fee is lower?
5. What data, policy, and operational evidence does "easy migration from A to C" require?
6. What would a valid provider extension look like? What must be disallowed in extensions?
7. When a cost preview lacks egress, how should it be displayed?
8. If provider A reports resource creation succeeded while workload binding is not yet applied, what is the capability status?
9. When both A and C hold resources during migration, how must desired state and physical locators be managed?
10. Which tests prove a new backend is genuinely production-eligible?

### Solution Guidance

**Never** build a generic `retentionDays=180` abstraction and map it to lifecycle expiration on B or C; that is not immutable retention. Use a distinct contract/profile with explicit semantics checking effective retention and deletion rules.

A can be Supported within the example's tested region/scope; B is Unsupported under the current profile; C is Unknown until tests and documentation verify equivalent guarantees. Unknown must never be treated as Supported for data with mandatory retention obligations.

Portability from A to C depends on **data export/import, object versions, retention history, key management, access bindings, endpoint compatibility, cutover, rollback capability, and on-call accountability**. If C cannot satisfy retention, migration must be blocked or redirected to an approved compliant option; never weaken hard requirements just to justify a backend.

Cost previews must separate calculated scope from unknowns; capabilities become Ready only once resources and mandatory permission/policy conditions hold. During migration, logical `resourceRef` needs clear versioned mappings to source/destination; **never bind two unconstrained writers to the same desired state**.

## 24. Acceptance Checklist for Multi-Provider Integrations

- [ ] Service catalog publishes capabilities/profiles with clear semantics, versions, limits, and owners.
- [ ] Product invariants are separated from backend-specific implementation details.
- [ ] Implementation registry records provider, adapter version, regions, maturity, feature constraints, and evidence.
- [ ] Feature matrix distinguishes Supported, Conditional, Unsupported, Unknown, and Deprecated.
- [ ] Permissions, networking, data residency, quotas, and security are hard requirements never overridden by cost optimization.
- [ ] Developer requests separate requirements from preferences; hard requirements are never silently downgraded.
- [ ] Resolver filters by semantics/policies before ranking by cost, latency, and preferences.
- [ ] When no implementation qualifies, the API explains exact limits and next steps.
- [ ] Provider-specific extensions carry schemas, policies, versions, and reduced-portability warnings.
- [ ] Raw provider/IaC parameters cannot bypass guardrails through standard self-service paths.
- [ ] Adapters normalize operations, errors, output references, and statuses without hiding unknowns.
- [ ] Identity, private connectivity, and encryption are verified in effective live state.
- [ ] Protocol compatibility is distinguished from durability, consistency, backups, and operational semantics.
- [ ] IaC state, runner identities, resource ownership, and concurrency are properly partitioned.
- [ ] Plans/approvals bind to the right request revision, implementation, and state; stale plans cannot apply.
- [ ] Cost previews state currency, billing period, usage assumptions, one-time/recurring, coverage, and unknowns.
- [ ] Lifecycle matrices publish differences across mutability, replace, migration, backups, retire, and delete.
- [ ] Data migrations verify integrity, RPO/RTO, cutover, permissions, retention, and transfer costs.
- [ ] Logical URIs or SDK compatibility are never treated as proof of data portability.
- [ ] `Ready`/`Degraded`/`Unknown` statuses surface evidence sources and unmet conditions.
- [ ] Raw secrets, state, and plans are protected; the catalog exposes only authorized details.
- [ ] Conformance suites test schemas, security, identity, lifecycle, backups, costs, failures, and drift.
- [ ] Conformance evidence binds to provider/region/version and is reviewed upon changes.
- [ ] New providers have runbooks, on-call, SLOs, canaries, incident paths, and deprecation plans.
- [ ] Per-backend metrics track time-to-Ready, errors, unknown coverage, costs, and developer satisfaction.

### Conclusion

**Supporting multi-provider integrations without hiding real limitations** is a core product design requirement for an Internal Developer Platform. An IDP can unify how developers request resources, track operations, and find results in the service catalog, yet it must never turn differences in security, data consistency, recoverability, regional bounds, costs, and operational accountability into false promises.

The durable solution lies in **semantically clear capability contracts, evidence-backed implementation registries, transparent feature negotiation, resolvers that never downgrade hard requirements, adapters that report real limits, lifecycle/migration plans, and real conformance testing**. With those in place, golden paths can scale from a single backend to multiple providers while ensuring developers understand what they receive, what remains unsupported, and what trade-offs apply before putting resources into production.
