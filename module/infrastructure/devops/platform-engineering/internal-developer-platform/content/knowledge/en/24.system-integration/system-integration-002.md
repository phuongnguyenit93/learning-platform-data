# Defining Authoritative Sources for Identity, Catalog, and Deployment State

When building an **Internal Developer Platform (IDP)**, a seemingly simple self-service flow—signing in, selecting a service from the catalog, clicking **Deploy**, and viewing status—actually has to combine information from multiple systems. The Identity Provider (IdP) knows who is signed in; the HR system or directory may know whether a person is still active; the service catalog stores who owns a service; Git stores the desired configuration; CI records build results; the container registry holds artifacts; and Kubernetes or cloud APIs report which real resources exist and how healthy they are.

Risk arises when copies of data conflict. The catalog lists `orders-api` under team A, while a file in the repository lists team B. The portal claims a new deploy succeeded because the pipeline finished, while the cluster still serves the old image. A login token remains valid for a while after production permissions are revoked. A callback from an external system reports a resource `Ready`, yet it belongs to a superseded revision.

If the IDP simply picks "the latest value received" without defining **who has authority to decide that value**, it may grant wrong permissions, overwrite ownership metadata, display inaccurate status, or modify infrastructure based on untrusted sources.

This lesson belongs to the **System Integration** chapter in the `DEVOPS_INTERNAL_DEVELOPER_PLATFORM` module. The goal is to design the IDP **as an internal product** enabling developers to create services, provision resources, and deploy via standard golden paths—combining **service catalog, templates, self-service API, policy guardrails, operations, and developer experience measurement** on top of verifiable authority boundaries.

> **Key idea:** an *authoritative source* is not necessarily the place that surfaces data fastest or emits the newest event. It is the system **granted authority to determine a specific truth**, complete with scope, versioning, change rules, and a verification path. Authority must be defined **per entity and attribute**, not merely by system name.

## 1. Authoritative Sources Differ from Stores and Read Replicas

Three concepts are often conflated into "source of truth":

| Concept | Function | Example in an IDP |
| --- | --- | --- |
| **Authoritative source** | Holds authority to determine or approve an attribute's value | Directory/IdP confirms membership; catalog confirms service owner; GitOps repo defines desired image |
| **System of record** | Officially records transactions/history for a domain | HRIS for employment lifecycle; release registry for promotion history |
| **Projection/cache/index** | Copy optimized for search, display, and linking | Portal search index, catalog UI cache, deploy status dashboard |
| **Observed system** | Provides evidence of real resource state | Kubernetes API for Pod/Deployment; cloud provider for database |
| **Event producer** | Emits signals that a change or event occurred | CI webhooks, catalog events, Kubernetes watch |
| **Decision authority** | Evaluates policy against current context and facts | IDP Policy Decision Point (PDP) |

A single system can play multiple roles, but **those roles do not automatically share the same guarantees**. For example, the catalog can be authoritative for `service.ownerTeamId`, while holding only a **projection** for `deployment.currentImage`; it cannot replace reading live state from Kubernetes.

### Five Questions to Assign Authority

For every data field displayed or used in decision-making, document:

1. **Who is allowed to change it?** User, team owner, governance system, controller, or an approved workflow?
2. **Where is the change made official?** A catalog transaction, a merged commit, a policy decision, or a resource version?
3. **Where do we read to verify?** Authoritative API, replica with freshness guarantees, or a real observation system?
4. **How are disagreements resolved?** Source version, compare-and-set, review flow, quarantine, or manual resolution?
5. **What happens when the source is unreachable?** Read cache with warning, block privileged operations, or wait and retry?

Without answers to these five questions, cross-system synchronization easily devolves into an uncontrolled "last write wins" race.

## 2. End-to-End Scenario: Deploying a Service Across Multiple Data Sources

Suppose a developer requests to deploy `orders-api` to `production`:

| Information Needed | Appropriate Source / Deciding Authority | What Must Be Reconciled |
| --- | --- | --- |
| Who is the caller? | Identity provider issuing the token, validating issuer/audience | `issuer + subject`, token validity, and time |
| Does the user still have production deploy rights? | Current policy/authorization system using verified groups/entitlements | Approval, service owner, environment, revoked rights |
| Which team owns this service? | Service catalog with ownership governance | Stable `serviceId → ownerTeamId` |
| Which services/resources belong to the team? | Catalog linked to resource registry | Never trust caller-declared labels |
| Which image was built and verified? | CI/build attestations + container registry | Immutable digest, provenance, scan/policy |
| Which image is **desired** in prod? | Designated GitOps repo/CRD or release desired-state store | Approved commit/generation |
| Which image is the cluster running? | Kubernetes API/controller status | Pod/ReplicaSet/Deployment, generation, digest |
| Is the application truly Ready? | Kubernetes conditions + contract-aligned probes | Current revision, replicas/endpoints |
| What does the portal show? | Aggregated projection with source/time/version | Never call a `green` pipeline `Ready` deployment |

~~~mermaid
flowchart TD
    DEV["Developer logs in and requests Deploy"] --> API["IDP self-service API"]
    IDP["Identity provider / directory"] --> AUTH["Authentication + subject"]
    API --> AUTH
    CAT[("Service catalog: owner and service identity")] --> PDP["Policy decision"]
    AUTH --> PDP
    API --> PDP
    PDP -->|Allow per scope| WF["Release workflow"]
    CI["CI + registry: artifact digest"] --> WF
    WF --> DS[("Desired deployment revision: Git/CRD")]
    DS --> CTRL["GitOps / Kubernetes controller"]
    CTRL --> CL["Cluster and workload"]
    CL --> OBS["Observed state + health"]
    DS --> REC["Status reconciler"]
    OBS --> REC
    CAT --> REC
    REC --> UI["Portal: desired vs observed vs verified"]
~~~

The key takeaway is that **no single component is the source for every question**. The IDP API should aggregate answers while preserving each answer's authority and version, avoiding turning the aggregated view into an ungoverned new source of truth.

## 3. Building an Attribute-Level Authority Matrix

A design can start with an **authority matrix**. This is an organizational/technical contract, not a list of endpoints:

| Entity / Attribute | Authoritative Source | Replicas / Consumers | Valid Change Mechanism |
| --- | --- | --- | --- |
| Person employment status | HRIS or organization-designated HR source | IdP/directory, onboarding | HR process; never edited from IDP portal |
| Login subject / authentication | IdP per specific issuer | IDP API, gateway | Identity governance, token/session lifecycle |
| Team/group membership | Directory/IdP or IAM governance per org | Policy cache, catalog projection | Group management/SCIM with audit |
| Service canonical ID | Catalog registry | Templates, CI, observability | Governed catalog create/update |
| Service owner | Catalog governance or Git metadata **if designated as source** | Policy, portal, inventory | Ownership transfer workflow |
| Template approved revision | Governed template registry/Git repository | Workflow/job snapshot | Review/merge and policy |
| Build artifact digest | Container registry and CI provenance | Release workflow, deployments | Trusted pipeline publishing artifact |
| Release approval | Release/change management system | Policy, job store | Time- and scope-bound approval flow |
| Desired deployment config | GitOps main/release branch or CRD/API desired store | GitOps/controller, portal | PR/merge or CAS update of desired generation |
| Actual Deployment/Pod state | Kubernetes API/controller status | Reconciler, dashboard | Controller/watch/read; never write status from portal |
| Database actual state | Cloud provider resource API | Inventory, workflow verifier | Provider lifecycle/observe |
| Resource logical owner mapping | Catalog + resource registry with governance | Workers, cleanup, policy | Managed provisioning/adoption/transfer |
| Policy rules | Governed policy repository/service | PDP and workers | Policy review/version/rollout |
| Current permission decision | PDP on current context | API admission, workers | Evaluated live; do not cache `ALLOW` forever |
| Secret value | Authorized secret manager or vault | Scoped workloads | Rotate/revoke via governed source |
| Job progress / attempts | Durable workflow/job store | Portal, metrics | Conditional transition per attempt/version |

**No single matrix fits every enterprise.** For instance, one organization manages catalog owners from `catalog-info.yaml` in Git; another allows portal updates backed by the catalog database as the primary source. You must **choose one primary write path per field**, define its review mechanism, and test synchronization accordingly.

### Authority Contract Example

~~~yaml
# Illustrative schema, not a mandatory Backstage/SCIM/GitOps format.
authorityContracts:
  - field: service.ownerTeamId
    authority: catalog-governance
    key: [tenantId, serviceId]
    writePath: catalog-reviewed-change
    readPath: catalog-authoritative-api
    projectionConsumers: [idp-portal, policy-cache, resource-inventory]
    conflictPolicy: reject-stale-version
    evidence: [catalogRevision, changedBy, approvedAt]

  - field: deployment.desiredImageDigest
    authority: gitops-approved-revision
    key: [serviceId, environment]
    writePath: reviewed-git-commit
    readPath: gitops-desired-state
    projectionConsumers: [deployment-dashboard, release-workflow]
    conflictPolicy: generation-or-commit-precondition
    evidence: [commitSha, desiredGeneration, releaseId]

  - field: deployment.actualReadiness
    authority: kubernetes-observation
    key: [clusterId, namespace, deploymentUid]
    readPath: kubernetes-api
    projectionConsumers: [idp-portal, slo-metrics]
    conflictPolicy: reject-stale-observation
    evidence: [resourceVersion, observedGeneration, observedAt]
~~~

These fields aid architecture reviews and onboarding new adapters; they do not need to be a single runtime config. What matters is **who holds decision authority, who only copies, and how to prove a used value is still valid**.

## 4. Human Identity: HRIS, Directory, and IdP Have Distinct Responsibilities

In many organizations, people data flows through layers:

~~~mermaid
flowchart LR
    HR["HRIS: employment lifecycle"] --> DIR["Directory / identity governance"]
    DIR --> IDP["IdP: accounts, groups, authentication"]
    IDP --> TOKEN["OIDC/SAML token / session"]
    TOKEN --> API["IDP API"]
    DIR --> PDP["Entitlement/group inputs"]
    API --> PDP
    CAT["Service catalog owner mapping"] --> PDP
    PDP --> DEC["Permission decision per service/env/action"]
~~~

However, you must **verify against your organization's actual systems**:

- HRIS is usually authoritative for hiring/termination and certain HR attributes, **not necessarily** where production technical roles are granted.
- Directory/identity governance may manage account lifecycles and memberships; some groups are granted by team admins or via approval workflows.
- IdP is authoritative for **authenticating tokens/sessions it issues**, and does not automatically know a service's catalog owner unless reliably synced.
- Policy engine is authoritative for **allowing an action in a given context**, without altering identity or ownership facts.

### Stable Identifiers—Do Not Use Email as Primary Key

An email address can change due to name changes, domain changes, company mergers, or reuse. Avoid storing:

~~~text
service.owner = "alice@example.com"
authorization: "email == ownerEmail"
~~~

Instead, use the `(issuer, subject)` pair from the IdP or an organization-issued **canonical principal ID**, with an explicit mapping table. In OIDC, `sub` is unique only within the scope of `iss`; an IdP may also issue pairwise subjects differing across clients. Never assume identical `sub` values under two issuers refer to the same person.

~~~json
{
  "principal": {
    "issuer": "https://identity.example.internal",
    "subject": "00u-user-419",
    "canonicalPrincipalId": "person-419",
    "type": "HUMAN"
  },
  "display": {
    "name": "Internal User",
    "email": "alias@example.internal"
  },
  "provenance": {
    "source": "identity-directory",
    "lastSyncedAt": "2026-12-01T08:00:00Z"
  }
}
~~~

This is **illustrative data**. `canonicalPrincipalId` must be generated and linked by a trusted governance process; do not hash an email address and treat it as an immutable canonical identity. Name and email are display attributes, not the sole basis for authorization.

### Distinguishing Four Identity Types

| Type | Example | Used For |
| --- | --- | --- |
| Human principal | `person-419` | Requesting/approving actor, audit |
| Team/group | `team-payments` | Ownership, delegation, entitlements |
| Service identity | `service:orders-api` | Resource mapping/service exposure |
| Workload principal | Worker ServiceAccount/workload identity | Actual cloud/Kubernetes API calls |

A developer clicks Deploy under a human identity, while the worker executes using a scoped workload identity. **Never conflate workload privileges with requester privileges.** The IDP must verify both user authorization and worker scope; a highly privileged workload token does not make a policy-violating request valid.

## 5. Action Permissions Cannot Be Inferred Directly from a Single Group Claim

Being in the `team-payments` group may be a necessary condition to deploy `orders-api`, yet not sufficient. Production may additionally require:

- The service genuinely belongs to that group in the governed catalog.
- The user holds the `deploy-production` entitlement or equivalent role.
- The release artifact was built from an approved source and pipeline.
- The change window/approval is still valid.
- No active freeze or security policy blocks it.
- The environment/account mapping is accurate.
- The operation is not canceled and the desired revision has not been superseded.

A policy decision should rest on a context with explicit sources:

~~~json
{
  "subject": "person-419",
  "action": "DEPLOY",
  "resource": {
    "tenantId": "tenant-a",
    "serviceId": "orders-api",
    "environment": "production"
  },
  "facts": {
    "identityMembershipRevision": "dir-r105",
    "catalogOwnershipRevision": "cat-r82",
    "releaseApprovalId": "approval-718",
    "desiredRevision": "release-143"
  },
  "decision": "ALLOW",
  "policyVersion": "deploy-policy-v9",
  "evaluatedAt": "2026-12-01T08:05:00Z"
}
~~~

This is an illustrative model; a PDP need not return all these fields. Still, persisting `policyVersion`, source references/constraints, and timestamps enables auditing "why a request was once allowed."

**Never store an `ALLOW` decision from admission and reuse it indefinitely.** When a worker begins a side effect after hours of waiting, sensitive conditions—owner, entitlement, approval, and current policy—must be rechecked. If unable to verify, privileged actions should **fail closed** or defer per contract, rather than turning an expired cache into permission.

## 6. Identity Sync via SCIM, Directory Events, and Token Claims

Identity data can be provisioned via **SCIM** (user/group sync), governance webhooks, directory APIs, or claims read at login. Each path carries different latency and risk.

| Mechanism | Best Fit | What to Guard Against |
| --- | --- | --- |
| SCIM provisioning/deprovisioning | Creating/disabling accounts, syncing groups | Delayed events, duplicates, missing ID mappings |
| OIDC token claims | Authentication and select claims at token issuance | Claims can be stale until token expiry |
| Directory lookup | Checking live membership when needed | Outages/latency/rate limits |
| Event-driven identity projection | Fast search, UI prefill | Needs versions, event replay, and resync |
| Periodic reconciliation | Detecting missed events and drift | Avoid overwriting based on stale snapshots |

**SCIM is an identity sync protocol, not a guarantee that every system receives updates simultaneously.** When permissions are revoked, consider:
- Validity window of already-issued tokens;
- Session revocation policy;
- IDP policy/group membership caches;
- Pending approvals or queued jobs;
- Independent workload/service account credentials;
- Residual permissions in Git/CI/cloud if provisioned separately.

Disabling an employee in a directory does not automatically prove an active access token was immediately invalidated; downstream systems need TTLs, revocation, short-lived credentials, or extra authorization checks commensurate with risk.

### When Synced Information Conflicts

For example:
- Directory API shows the user is no longer in the group.
- A token issued 40 minutes ago still contains the old group.
- Catalog projection has not yet received the owner change event.

For risky production actions, do not let it pass just because "the token has the group." The PDP must apply a defined **freshness and authoritative lookup** policy; if a live lookup cannot be performed, deny/defer per risk tier. For merely displaying a team name, stale cache can temporarily be used if marked `stale` and never used to grant permissions.

## 7. Catalog: Authority Over Service Identity and Ownership

The service catalog is the hub linking **service – owning team – repository – runtime – resources – APIs – documentation**. Yet the catalog is not automatically authoritative over every field it stores.

Sample entity:

~~~yaml
# Example catalog entity model; not tied to a specific product schema.
apiVersion: internal.platform/v1
kind: Component
metadata:
  name: orders-api
  namespace: tenant-a
  annotations:
    git.repository: "git://source.example.internal/payments/orders-api"
spec:
  type: service
  lifecycle: production
  ownerTeamId: team-payments
  systemId: commerce-platform
  repositoryRef: repo-uid-123
  runtimeRefs:
    - clusterId: prod-cluster-a
      namespace: payments
      resourceUid: deployment-uid-456
~~~

With this architecture, choose authority per section:

- `serviceId`: issued and kept stable by the catalog, never randomly derived from the repo URL on each sync.
- `ownerTeamId`: catalog governance or a Git file **designated as the primary source**.
- `repositoryRef`: verified link to the Git provider; the catalog manages the mapping, while the Git API verifies the real repo.
- `runtimeRefs`: resource registry/control plane records associations; Kubernetes verifies UID and runtime state.
- `lifecycle`: governance workflow; never auto-mark as "production" merely because a Deployment appears in a prod cluster.

### Stable Service ID Matters More Than Display Name

If a service is renamed from `orders-api` to `checkout-api`, do not create a brand-new service identity and lose deploy/ownership history. Use an **immutable canonical service ID** or an audited alias/migration mechanism; display names and repo URLs can change.

All resource refs must be **namespaced by tenant and provider scope**: `team-a/orders-api` and `team-b/orders-api` are not the same entity just because their display names match.

## 8. Catalog from Git or Catalog from Database: Pick One Primary Write Path

Two common models:

### Model A — Git Metadata Is Authoritative

~~~mermaid
flowchart LR
    G["Reviewed metadata in Git"] --> ING["Catalog ingestion"]
    ING --> DB[("Catalog read model")]
    DB --> UI["Portal/search"]
    DB --> PDP["Policy read projection"]
    UI -->|Change request| PR["PR / review"]
    PR --> G
~~~

Pros: commit audit trail, reviewed alongside code, declarative state. Cons: changing owner requires a PR; sync has latency; metadata across many repos needs standardization and governance; who can merge metadata must be controlled.

In this model, the portal must **not** directly edit `ownerTeamId` in the catalog database only to have the Git importer overwrite it later. The portal opens a change request/PR, displaying `PENDING` until the commit is approved and ingestion converges.

### Model B — Catalog API/Database Is Authoritative

~~~mermaid
flowchart LR
    UI["Portal/API"] --> GOV["Catalog governance + authz"]
    GOV --> DB[("Catalog authoritative DB")]
    DB --> EVT["Outbox/entity changed event"]
    EVT --> G["Git metadata projection if needed"]
    EVT --> SEA["Search index/projections"]
    DB --> PDP["Policy read API"]
~~~

Pros: changes happen via structured transactional workflows with fast UI feedback. Cons: requires audit, review, idempotency, and projection management; if Git files remain, they must be clearly marked as **generated/projection**, not an independent writer.

**Rule:** both models can work; what is wrong is letting a Git importer and portal API **both write to the same field from uncoordinated sources**. If an organization needs multiple initiation points, they must still flow through **a single authoritative commit process**.

## 9. Ownership Is More Than a Label: Transfers, Orphans, and Accountability

Ownership can change during reorganizations. Handing off a service from team A to team B shouldn't just swap the `ownerTeamId` string while neglecting resources, cloud permissions, on-call rotations, and pending workflows.

A transfer workflow can include:

1. Verify canonical service ID and current owner.
2. Verify team B exists in a trusted identity/organization source.
3. Obtain approval from designated owners/authorities.
4. Update ownership in the **primary source**, producing a new revision.
5. Sync Git/CI permissions, cloud IAM, Kubernetes namespace bindings, alerting/on-call, and inventory per plan.
6. Reconcile incomplete steps and pending operations; block stale workers holding pre-transfer policy contexts from executing unauthorized actions.
7. Verify effectiveness and provide an audit trail linking revision/approval/actor.
8. If part of the sync fails, record `TRANSFER_IN_PROGRESS/PARTIAL` rather than reporting completion.

~~~mermaid
stateDiagram-v2
    [*] --> OWNED_BY_A
    OWNED_BY_A --> TRANSFER_PENDING: Initiate transfer request
    TRANSFER_PENDING --> APPROVED: Confirm sufficient permissions
    APPROVED --> REBINDING: Commit catalog revision and sync
    REBINDING --> OWNED_BY_B: Mandatory bindings verified
    REBINDING --> TRANSFER_PARTIAL: A system has not converged
    TRANSFER_PARTIAL --> REBINDING: Reconcile / remediate
    TRANSFER_PENDING --> REJECTED: Insufficient permissions or conditions
~~~

Never auto-assign unowned resources to whichever team happens to view them in the portal. **Orphans** require investigation, checking provider identity, catalog history, operation journals, and retention before adoption or cleanup.

## 10. Desired Deployment State: GitOps, CRD, or Release Store?

An IDP can pick one of the following as the **authoritative source for desired deployment**:

| Option | Authoritative Commit Point | Observation Mechanism |
| --- | --- | --- |
| GitOps repository | Merge/commit to protected branch/path | Git revision + GitOps controller sync |
| Kubernetes CRD desired state | Approved API write with resourceVersion/generation | CRD status/observedGeneration and workload |
| Release/config database | Transaction/CAS updating desired release | Controller reads revision and reconciles to cluster |
| Dedicated deployment service | Release API with explicit revision/approval | Deployment engine and runtime observers |

Git does not always have to be the primary source. However, **one field/resource must have one clear writer authority at a time**. For example:
- If Git is the desired source, the portal/CI updates via PR/commit; workers should not patch `spec.image` directly expecting GitOps to figure it out.
- If a CRD is the desired source, related Git manifests must be treated as projections or applied by a single pipeline; avoid two controllers fighting.
- If a release store is primary, durable reconciliation and revision ordering are required to restore state after restarts.

### Desired vs. Applied vs. Observed vs. Healthy

| Level | Meaning | Question |
| --- | --- | --- |
| `DESIRED` | Revision approved and committed at primary source | Which image do we want running? |
| `SUBMITTED/APPLIED` | Controller/cluster received desired revision | Has config reached the target system? |
| `OBSERVED` | Which generation/revision the controller sees | Has the change been observed? |
| `READY` | Resources of the desired revision meet criteria | Is the workload ready per contract? |
| `HEALTHY` | Ongoing operational condition afterward | Is the app currently healthy? |
| `DEGRADED/DRIFTED` | Runtime diverges from desired/health | What fix or intervention is needed? |

**A passing CI pipeline does not prove production is deployed.** CI can build an image and produce a release candidate, yet only the desired-state authority confirms which version is selected for rollout, and only the runtime observer confirms what is actually running/Ready.

## 11. CI, Artifact Registry, and Release Approvals Have Different Authorities

A safe golden path typically follows:

~~~mermaid
flowchart LR
    SRC["Source Git commit"] --> BUILD["CI build/test"]
    BUILD --> REG[("Artifact registry: immutable digest")]
    BUILD --> AT["Provenance / attestations"]
    REG --> VERIFY["Artifact policy / signature verification"]
    AT --> VERIFY
    VERIFY --> APP["Approval / release authority"]
    APP --> DS[("Desired deployment revision")]
    DS --> CTRL["Deploy controller"]
    CTRL --> K8S["Runtime"]
    K8S --> STATUS["Observed status"]
~~~

**Separation:**
- Source repository records source commits.
- CI proves which pipeline ran, which tests passed, and which artifact was produced via a trusted workflow.
- Registry holds **artifact digests/bytes**, and does not decide whether an artifact is permitted for production deployment.
- Policy/approval decides whether a release candidate is valid for an environment.
- Desired-state authority decides which revision is **requested for deployment**.
- Runtime observer verifies which revision/image is **actually running**.

Use immutable image digests rather than just a `latest` tag. Tags can be repointed; verified artifacts must tie to digests, provenance, and policy. A `BuildSucceeded` webhook must correlate to the exact build/run, commit, and digest, not just service name. Never trust a `productionReady=true` payload from an unauthenticated CI job unrelated to release approval.

### Release ID Differs from Deployment Revision

One release candidate may be promoted sequentially through dev, staging, and production. Each environment has its own **desired revision** and history. Never use a single global "latest release" timestamp to infer every environment has updated.

## 12. Actual Deployment State: Kubernetes Is an Observation Source, Not Every Truth

In Kubernetes, actual state spans multiple layers:

- `Deployment.spec`: configuration stored in the API;
- `metadata.generation`: spec generation on the resource;
- `status.observedGeneration`: generation observed by the controller;
- `updatedReplicas, readyReplicas, availableReplicas`, and conditions;
- ReplicaSet/Pod status: actual revision, image, and readiness;
- Service/Ingress/DNS/TLS: reachability depending on the IDP's promise.

Abbreviated snapshot example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  namespace: payments
  name: orders-api
  uid: deployment-uid-456
  generation: 23
spec:
  replicas: 3
  template:
    spec:
      containers:
        - name: app
          image: registry.example.internal/orders@sha256:<digest-B>
status:
  observedGeneration: 23
  updatedReplicas: 3
  readyReplicas: 3
  availableReplicas: 3
~~~

These fields provide useful evidence, yet **are insufficient for every completion contract**. A Deployment with three Ready Pods may still have a misconfigured Ingress or an old ReplicaSet not yet fully replaced. You must reconcile the exact revision/image and rollout conditions per the real Kubernetes API, plus endpoint health if the golden path promises a working URL.

### Kubernetes Status Is Point-in-Time

If a deploy job is verified `Ready` at 09:00 and a Pod enters `CrashLoopBackOff` at 09:30, two facts exist:

1. **The deploy job reached its terminal condition at 09:00** — operation history should be preserved.
2. **The workload is currently degraded at 09:30** — lifecycle/health projection needs updating.

Do not rewrite history to say "the job never succeeded." The portal should show **last verified at** and **current health** separately, with observation source and freshness.

## 13. Resource Inventory Differs from Runtime State and Service Catalog

A cloud API is authoritative for **whether a resource exists and which account/region it resides in**, while the IDP needs to know which service/tenant that resource was provisioned for under governance. A resource registry/inventory can link:

~~~json
{
  "resourceKey": "tenant-a/orders-api/prod/database",
  "serviceId": "orders-api",
  "ownerTeamId": "team-payments",
  "providerScope": {
    "provider": "cloud-a",
    "account": "prod-account-1",
    "region": "region-1"
  },
  "resourceRef": {
    "providerResourceId": "db-uid-219",
    "resourceType": "ManagedPostgres"
  },
  "managedByOperation": "op-719",
  "desiredProfile": "postgres-ha-v3",
  "observedState": "AVAILABLE",
  "observedAt": "2026-12-01T09:00:00Z",
  "catalogOwnerRevision": "cat-r82"
}
~~~

This is an illustrative schema. **Resource ID/UID** is generally more reliable than display name. When a resource is deleted and a new one reuses the same name, old callbacks and cleanups **must not** mistake the new resource for the old one.

| Record | Primary Authority |
| --- | --- |
| Catalog entity | Service identity and ownership |
| Resource registry | Logical resource ↔ provider resource ↔ operation association |
| Cloud/Kubernetes API | Actual existing resources and state at observation time |
| Desired-state store | Resource configuration to converge toward |
| Job/effect journal | Which operations were sent, what evidence exists, which attempt holds ownership |
| Audit/event log | Who changed what and when within the relevant scope |

**Do not delete a database just because a catalog entry disappears.** The catalog is the governance source; database existence and data/retention must be verified with the provider. Cleanup requires policy, owner, resource UID, backups, and active consumers—not merely noticing a missing name in the catalog.

## 14. Authority Mapping Requires a Canonical Linking Key Model

Connecting systems via `name` fields is insufficient. An IDP should define standard keys:

| Key | Scope / Meaning |
| --- | --- |
| `principalId` / `(issuer, sub)` | Verified human/workload actor |
| `teamId` | Governed canonical group |
| `tenantId` | Data and authorization isolation boundary |
| `serviceId` | Canonical service, stable across renames |
| `environmentId` | Environment with policy and provider bindings |
| `operationId` | A self-service request |
| `releaseId` | Approved artifact/release candidate |
| `desiredRevision` | Desired configuration version for a service/env |
| `providerRequestId` | Asynchronous command in target system |
| `providerResourceId`/`resourceUid` | Observed physical resource |
| `correlationId` | Links logs/traces/events; not an authz key |

A linking record might look like:

~~~json
{
  "tenantId": "tenant-a",
  "serviceId": "orders-api",
  "environmentId": "production",
  "desiredRevision": "release-143",
  "resource": {
    "clusterId": "prod-cluster-a",
    "namespace": "payments",
    "kind": "Deployment",
    "name": "orders-api",
    "uid": "deployment-uid-456"
  },
  "catalogOwnershipRevision": "cat-r82",
  "lastObservedAt": "2026-12-01T09:10:00Z"
}
~~~

**Relationships must be verified at creation and whenever ownership changes.** Never allow a client to send arbitrary `teamId` or `clusterId` values causing the IDP to use privileged workload credentials against out-of-scope resources.

## 15. A Synchronization Architecture: Authority APIs, Events, Projections, and Reconcilers

An IDP could query every source directly on every request, but that increases latency and runtime coupling across systems. **Projections** can power fast portal searches, provided there is a path back to the authority when safe decisions are required.

~~~mermaid
flowchart TD
    ID["IdP / directory authoritative"] --> IE["Identity events / SCIM"]
    CAT["Catalog authoritative"] --> CE["Catalog outbox/events"]
    GIT["Git desired state"] --> GE["Approved revision events"]
    K8S["Kubernetes runtime"] --> KE["Watch / observations"]
    CLOUD["Cloud resources"] --> PE["Provider events / inventory scans"]
    IE --> ING["Validate + normalize + dedup"]
    CE --> ING
    GE --> ING
    KE --> ING
    PE --> ING
    ING --> PR[("IDP projections + provenance")]
    PR --> UI["Portal/search/status APIs"]
    PR --> REC["Reconciliation scheduler"]
    REC --> ID
    REC --> CAT
    REC --> GIT
    REC --> K8S
    REC --> CLOUD
    REC --> AUD["Drift / conflicts / audit"]
~~~

Ingestion design should cover:

1. **Source binding**: which trusted system emitted the event, and for which tenant/account?
2. **Schema/version**: can the payload be decoded and understood?
3. **Identity correlation**: which user/service/resource UID does the event belong to?
4. **Deduplication**: `source + eventId` and semantic dedup where needed.
5. **Ordering**: sequence/generation **within aggregate scope**; do not assume global ordering.
6. **Freshness**: when the source observed/committed vs. when the projection received it.
7. **Conflict rules**: only the authorized source may write the corresponding attribute.
8. **Resync**: if events are dropped or callbacks arrive duplicated/out-of-order, re-read the authority.
9. **Audit**: record decisions to apply, ignore, or quarantine—not merely raw webhooks.

### Events Are Usually Change Signals, Not Permanent Authoritative Values

A `ServiceOwnerChanged` event can speed up cache updates, yet if it arrives late after another owner change, it **must not** overwrite with the older value. When data has reliable revisions, apply only matching revisions; when reliable ordering is unavailable, events should **wake the reconciler** to read the latest state from the authority.

## 16. Projections: Store Provenance, Revision, and Data Freshness

Read replicas must retain enough metadata to evaluate trustworthiness:

~~~sql
-- Illustrative PostgreSQL; requires tenant isolation, indexes, and audit.
CREATE TABLE authoritative_projections (
    tenant_id          TEXT NOT NULL,
    entity_type        TEXT NOT NULL,
    entity_id          TEXT NOT NULL,
    attribute_name     TEXT NOT NULL,
    authority_source   TEXT NOT NULL,
    authority_key      TEXT NOT NULL,
    source_revision    TEXT,
    value_json         JSONB NOT NULL,
    source_observed_at TIMESTAMPTZ,
    ingested_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    verification_state TEXT NOT NULL DEFAULT 'UNVERIFIED',
    PRIMARY KEY (tenant_id, entity_type, entity_id, attribute_name)
);

CREATE TABLE authority_contracts (
    entity_type       TEXT NOT NULL,
    attribute_name    TEXT NOT NULL,
    authority_source  TEXT NOT NULL,
    contract_version  INTEGER NOT NULL,
    conflict_policy   TEXT NOT NULL,
    PRIMARY KEY (entity_type, attribute_name)
);
~~~

**Do not** query "pick the row with the largest `ingested_at`" to determine authoritative values. An older event arriving late has a newer ingestion time despite a lower source revision. If source revisions are only ordered within a single aggregate, compare strictly within that scope.

A safe projection update must check the source:

~~~sql
-- SQL pseudocode: illustrates authority + version checks.
BEGIN;

-- Look up authority_contracts for entity_type/attribute;
-- allow only the designated source to update the field.
-- Then compare source_revision per that source's rules,
-- verify row version/CAS, and record decision/audit event.

COMMIT;
~~~

Avoid representing every system's `source_revision` as strings compared via arbitrary lexicographical sorting. Kubernetes `resourceVersion` is an API token, Git commit SHAs have no "greater than" operator, and directory revisions may belong to distinct streams. Adapters must supply an appropriate **comparator or freshness strategy**; when comparison is impossible, prefer **re-reading the authority**.

### ObservedAt vs. IngestedAt

- `sourceObservedAt`: when the real source or observer recorded the state.
- `ingestedAt`: when the projection received and saved it.
- `verifiedAt`: when the IDP verified the contract against a sufficiently trusted source.
- `effectiveAt` (if applicable): when a business change takes effect.

These timestamps are not interchangeable. **Source machine clocks can skew**, and an older timestamp does not necessarily invalidate data; what matters are versions/contracts and freshness guarantees.

## 17. Lag-Bounded Synchronization and Stale Data Policies

A portal displaying a service list from a search index updated a few minutes ago may be acceptable. However, **approving deletion of a production database** cannot rely on an owner cache from hours ago.

Define a **risk-based freshness policy**:

| Scenario | When Authority Is Temporarily Unreadable | Design Approach |
| --- | --- | --- |
| Display service name and description | Can use cache if staleness is shown | `stale` badge/observedAt, never used for authz |
| Search documentation | Uses potentially delayed index | Documented eventual consistency |
| Click Deploy dev | Based on policy/risk; may defer if ownership unverified | Never exceed tenant scope |
| Deploy production | Requires valid entitlement, catalog owner, approval | Fail closed/defer when critical data untrusted |
| Delete database or rotate secret | Must verify current UID/owner/policy | Never rely on stale cache |
| View rollout status | Show last observed + source | Explicitly indicate "unverified currently" |
| Edit catalog owner | Go through authority write path | Never write to cache instead of committing |

Cache TTL thresholds must reflect organizational requirements and sensitivity; there is no universal TTL for all fields. A **cache miss** does not prove a principal or resource does not exist. A **cache hit** does not prove an entitlement is still valid.

## 18. Conflict Resolution: Do Not Use "Last Write Wins" as a Default Rule

Suppose:
- `ownerTeamId` at the catalog authority is team B, revision 12.
- An old webhook from Git metadata reports team A, unrelated revision.
- An operator updates the portal cache to team C.

If the catalog has been granted authority, neither of the other sources **may** directly overwrite `ownerTeamId`. They may:
1. Create a **proposed change** for the authority to review;
2. Emit a drift/conflict alert;
3. Update a separate attribute, such as `repositoryDeclaredOwner`, for comparison;
4. Trigger the reconciler to re-read the catalog and repair the projection.

### Three Distinct Conflict Types

| Conflict Type | Example | Resolution |
| --- | --- | --- |
| **Authority conflict** | Git and portal both edit owner | Only one primary writer; others create change requests |
| **Version conflict** | Two PRs edit desired image for one environment | CAS/merge/rebase/review; do not overwrite stale revisions |
| **Observation conflict** | K8s Ready callback for generation 21, desired generation 22 | Do not complete release 22; keep observing/reconciling |

### Authority First, Time Second

An update evaluation flow:

~~~mermaid
flowchart TD
    E["Receive event / update"] --> A{"Source has authority for field?"}
    A -->|No| P["Proposal / drift event, do not overwrite"]
    A -->|Yes| V{"Revision/generation still valid?"}
    V -->|Stale| D["Ignore stale; record audit"]
    V -->|Incomparable| R["Read authoritative state"]
    V -->|Valid| C["CAS/update projection + audit"]
    R --> C
    C --> N["Notify consumers and reconcile"]
~~~

Do not combine identity group versions, catalog owner versions, and deployment generations into a single incrementing counter. They are **independent facts with distinct lifecycles**; policies should record which combination of revisions was used when making a decision.

## 19. Workflow/Job State Authority Differs from Runtime Health

The workflow engine or job store holds authority over **execution progress**: which step is running, which attempt holds the lease, when to retry, and at which milestone an operation was verified successful.

However, the job store does **not** inherently know whether Kubernetes or a DB is currently healthy without observing the real system.

| Field | Authoritative Source |
| --- | --- |
| `job.status, step.status, attempt, lease` | Durable workflow/job store |
| `operation.requestedImage` | Immutable request snapshot |
| `deployment.desiredImage` | Desired-state authority for service/environment |
| `deployment.observedImage` | Kubernetes/cloud runtime observer |
| `deployment.lastVerifiedReadyAt` | Verification ledger with evidence |
| `deployment.currentHealth` | Observability/runtime health per contract |
| `service.ownerTeamId` | Catalog governance |
| `user.canDeploy` | Policy decision against current identity/owner/context |

A job that `SUCCEEDED` at 09:00 need not turn into `FAILED` just because the app degrades at 10:00. Instead, lifecycle health transitions to `DEGRADED` via a new event. If the IDP manages the full lifecycle, a reconciler must handle drift; if the IDP handles provisioning only, ownership of runtime incidents must be explicitly assigned.

## 20. Status APIs Should Return Desired, Observed, and Evidence Sources

An IDP status contract can expose **intent**, **reality**, and **observation time** together rather than an ambiguous single status.

~~~http
GET /v1/services/orders-api/environments/production/status HTTP/1.1
Authorization: Bearer <user-access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "service-status-r108"

{
  "serviceId": "orders-api",
  "environment": "production",
  "owner": {
    "teamId": "team-payments",
    "source": "service-catalog",
    "catalogRevision": "cat-r82"
  },
  "deployment": {
    "desired": {
      "releaseId": "release-143",
      "imageDigest": "sha256:<digest-B>",
      "source": "gitops",
      "commit": "git-commit-B"
    },
    "observed": {
      "imageDigest": "sha256:<digest-B>",
      "generation": 23,
      "observedGeneration": 23,
      "readyReplicas": 3,
      "desiredReplicas": 3,
      "source": "kubernetes",
      "observedAt": "2026-12-01T09:12:30Z"
    },
    "verification": {
      "result": "MATCHED_READY",
      "verifiedAt": "2026-12-01T09:12:31Z"
    }
  },
  "dataFreshness": "CURRENT_AS_OF_LAST_OBSERVATION"
}
~~~

This is an illustrative contract, not a public standard. Not every revision or provider ID must be exposed in the UI. Still, the API/portal should provide enough:

- **Source** of critical data.
- Corresponding **version/revision**.
- **Observed/verified time**.
- **Statuses when evidence is insufficient**: `UNKNOWN`, `STALE`, or `VERIFYING`.
- **User actions**: wait, fix input, request permission, or contact platform.

An ETag on a **status projection** does not turn the projection into an authority. If a client uses `If-Match` to update desired state, preconditions must be checked at the **desired-state authority**, not just in the UI cache.

### Read API Authorization

A user knowing `serviceId` is not automatically authorized to view secret refs, resource IDs, or production details of another tenant. Status APIs must enforce tenant/team/environment permissions; **never rely on hard-to-guess IDs as the sole security control**.

## 21. Webhooks and Events: Authenticate Sources Before Delegating Authority

A webhook might report `OwnerChanged`, `BuildSucceeded`, or `DeploymentReady`. If a consumer trusts the payload simply because it contains a valid service ID, an attacker or misconfigured system could overwrite projections and trigger unauthorized workflows.

Controls:

1. Verify HMAC/mTLS/token signatures per provider contract.
2. Check timestamps/nonces or replay protection mechanisms supported by the provider.
3. Look up `providerRequestId` and registered mappings; do not trust arbitrary `operationId` values declared in the body.
4. Map event sources to the appropriate **authority contract**.
5. Verify tenant, account, resource UID, and service mapping using trusted data.
6. Validate schema/event version; unknown enums must not auto-convert to `SUCCEEDED`.
7. Use a `source + eventId` inbox against duplicates; still enforce semantic dedup/versions.
8. Do not let stale callbacks roll back desired/observed generations.
9. Commit event ingestion and state transition decisions in an appropriate transaction; ACK only after durable commit.
10. Quarantine/safely audit conflicts or forgeries; never put raw secrets in logs.

### Authentic Events Can Still Be Stale or Unauthorized

A validly signed Git provider callback about a repository proves a trusted sender, yet carries no authority to change the service owner if catalog governance is the primary source. **Authenticity differs from authority.** That is a foundational boundary in system integration.

## 22. Constructing a Safe Policy Decision Across Multiple Sources

An authorization decision must synthesize identity, ownership, environment, and release context. Execution rules can be expressed as:

~~~python
async def authorize_deploy(actor, service_id, environment, release_id):
    principal = await identity.resolve_verified_principal(actor)

    # Read authoritative source or projection within policy-accepted freshness.
    memberships = await identity.get_current_entitlements(principal)
    service = await catalog.get_authoritative_service(service_id)
    release = await releases.get_approved_release(release_id)
    desired = await deployment_desired.get_current(service_id, environment)

    context = {
        "principalId": principal.id,
        "teamMemberships": memberships.team_ids,
        "serviceOwnerTeam": service.owner_team_id,
        "environment": environment,
        "releaseApproval": release.approval,
        "desiredRevision": desired.revision,
    }
    decision = await policy.evaluate("DEPLOY", context)

    if not decision.allowed:
        raise PermissionDenied(decision.safe_reason)

    return {
        "decisionRef": decision.id,
        "policyVersion": decision.version,
        "identityRevision": memberships.revision,
        "catalogRevision": service.revision,
        "desiredRevision": desired.revision,
    }
~~~

This is **pseudocode**. Real implementations require timeouts, policy caching, data protection, and TOCTOU prevention. When a workflow begins execution after waiting or before privileged side effects, it must **re-evaluate** that conditions remain valid. A policy decision is not permanently valid just because the initial request was admitted.

### Distinguishing Read Access from Write Authority

An engineer might have permission to **view** a catalog entity without permission to **change its owner**. A worker might read Deployment states across a cluster to render dashboards, yet only patch approved namespaces/services. A verifier can use a read-only role; a mutating reconciler uses a distinct role with preconditions and auditing.

## 23. Reconciliation When Sources Drift or Events Are Lost

You cannot assume webhooks, SCIM deltas, Git change events, and Kubernetes watches always arrive once and in order. You need a mechanism to **re-read authoritative sources** and repair projections.

~~~mermaid
sequenceDiagram
    participant SRC as Authority
    participant EVT as Event/notification
    participant ING as IDP ingestion
    participant PROJ as Projection store
    participant REC as Reconciler

    SRC->>EVT: Record changed at source revision r12
    EVT->>ING: Event r12
    ING->>PROJ: Apply if authoritative + valid revision
    Note over ING: Event r11 arrives late
    EVT->>ING: Event r11
    ING->>PROJ: Ignore stale r11 + audit
    REC->>SRC: Periodic authoritative read
    SRC-->>REC: Current revision r12
    REC->>PROJ: Compare and repair if needed
~~~

### Three Types of Reconciliation

| Type | Goal | Example |
| --- | --- | --- |
| **Projection repair** | Bring cache/search/catalog read model back to authoritative value | Owner team in portal cache differs from catalog |
| **Desired vs. observed convergence** | Bring infrastructure to approved desired state | Kubernetes runtime runs different image than Git desired |
| **Resource inventory reconciliation** | Detect missing/extra/orphaned and mislinked resources | Provider has DB lacking operation/resource mapping |

**Do not reuse the same privileges for all three.** Projection repair only touches caches; deployment reconciliation can modify workloads; inventory cleanup might delete data. Each type must have its own policy, scope, and approvals.

### Pseudocode for Reconciling a Projection

~~~python
async def reconcile_catalog_owner(service_id):
    authoritative = await catalog_authority.get_service(service_id)
    local = await projection_store.get(service_id, "ownerTeamId")

    if local is None or local.source_revision != authoritative.revision:
        await projection_store.upsert_if_current(
            entity_id=service_id,
            attribute="ownerTeamId",
            authority_source="catalog-governance",
            source_revision=authoritative.revision,
            value=authoritative.owner_team_id,
        )
        await audit.record_projection_reconciliation(
            service_id, authoritative.revision
        )
~~~

Pseudocode; `upsert_if_current` must verify concurrency/version, tenant scope, and authority inside a transaction. Comparing `local.source_revision != authoritative.revision` does not assume revisions are ordered; here we **read directly from the authoritative source**, without comparing versions across unrelated systems.

## 24. Failure States to Distinguish in Integration

| Scenario | Recommended Classification | What Not to Do |
| --- | --- | --- |
| Identity provider unreachable | `IDENTITY_SOURCE_UNAVAILABLE` | Grant access from email or expired cache |
| Catalog owner missing | `CATALOG_OWNER_UNKNOWN` | Assign first owner found |
| Catalog projection lagging | `CATALOG_PROJECTION_STALE` | Treat stale cache as current authorization data |
| Owner in Git differs from catalog authority | `OWNERSHIP_PROPOSAL_CONFLICT` | Last write wins |
| Build artifact exists but unapproved | `RELEASE_NOT_APPROVED` | Mark production deploy valid |
| Desired commit merged, controller not synced | `DEPLOYMENT_PENDING_SYNC` | Report Ready just because CI is green |
| Deployment spec synced, Pods not Ready | `DEPLOYMENT_NOT_READY` | Treat 2xx patch as complete |
| Runtime running digest differing from desired | `DEPLOYMENT_DRIFT` | Patch from stale job without version check |
| Provider read returns `404` after create | `RESOURCE_NOT_FOUND_PENDING` if eventual consistency | Blindly retry Create |
| Same-named resource has different UID/owner | `RESOURCE_IDENTITY_CONFLICT` | Adopt or delete without checking |
| Valid callback for older generation | `STALE_RESULT` | Overwrite current status |
| Policy/approval expired | `AUTHORIZATION_RECHECK_REQUIRED` | Reuse cached ALLOW forever |
| Irreconcilable identity/catalog conflict | `NEEDS_GOVERNANCE_ACTION` | Randomly pick one source |

A read-state error is not necessarily a failure of a previously completed job. APIs should separate **historical job outcomes**, **desired state**, and **current resource health** so history never loses its meaning.

## 25. Lifecycle: Onboarding, Transfers, Offboarding, and Resource Deletion

Authority contracts must cover the **entire lifecycle**, not just Creation:

### Onboarding

1. Identity/team has a primary source and valid canonical ID.
2. Catalog service ID is issued per governance.
3. Templates and repositories link using stable resource/provider IDs.
4. Resource provisioning paths record inventory and owner.
5. Desired release revision is committed via the write authority.
6. Runtime is verified before declaring the service Ready.

### Transferring Ownership

1. Propose/approve owner change through catalog authority.
2. Verify the new team still exists/qualifies in the directory.
3. Rebind Git/CI/cloud/Kubernetes permissions and on-call.
4. Block pending jobs holding older owner revisions when they prepare side effects.
5. Reconcile and publish transfer status as complete or partial.

### Offboarding/Archiving

1. Mark service lifecycle `DECOMMISSIONING` in the governance source.
2. Identify resource inventory, active consumers, retention, and data.
3. Block new deploys per policy.
4. Execute archive/revoke/deprovision operations individually with approval, UID/version, and audit.
5. Observe provider deletion/retention before recording `REMOVED`.
6. Retain tombstones and link history in case late callbacks or incidents need lookup.

**Do not treat deleting a catalog entry as proof that all cloud resources have been deleted.** Conversely, deleting a resource at the provider does not automatically close catalog lifecycle; explicit events and cross-boundary reconciliation are needed.

## 26. Security and Cross-System Trust Models

Because an IDP may hold credentials to create/delete resources, a mistake in authority handling can become **privilege escalation**. Safeguards:

- **Authentication:** accept tokens only from trusted issuers; validate signature, audience, expiry, issuer, and nonce/PKCE as applicable.
- **Authorization:** base policy on verified subject, catalog owner, resource scope, and current approval; never on display names.
- **Least privilege:** workers/adapters use workload identities per provider/account/namespace and action class.
- **No client-supplied authority:** tenant ID, cloud account, cluster, and groups must never be trusted simply because they appear in a request body.
- **Secret boundaries:** secret managers are authoritative for storing secrets; job stores keep references and never log raw credentials.
- **Webhook trust:** verify source, replay, correlation, and authorization; do not let events declare themselves authoritative.
- **Audit:** record policy decision reference, source revision, action/result, actor, and operation ID; control retention and read access.
- **Cross-tenant isolation:** API reads/writes, inventory, projections, and search must all enforce tenant checks; hard-to-guess IDs are not access control.
- **Reconciliation safety:** verifiers stay read-only where possible; mutations enforce expected versions, owner checks, and dedicated policies.
- **Risk-based fail-closed:** never rely on stale caches to delete DBs or deploy to production when authorization sources are unclear.

**Authenticity (valid sender), authorization (permitted to act), and authority (authorized to decide this attribute)** are three distinct questions. A validly signed webhook still has no authority to alter a service owner if catalog governance is the primary source.

## 27. Contract Tests and Fault Injection to Verify Authority Boundaries

An integration test suite must validate both **schemas** and **authoritative source semantics**:

| Scenario | Required Outcome |
| --- | --- |
| IdP token holds old group, directory revoked rights | Deny production deploy against current policy |
| User changes email, subject/canonical ID unchanged | Audit and ownership do not split into a new user |
| Two IdPs issue same `sub` with different `iss` | Do not merge principals erroneously |
| SCIM deprovision event arrives late | Reconciliation/authz flow still revokes per policy |
| Git metadata and catalog owner differ | Only designated authority writes field; conflict audited |
| Two concurrent owner transfer proposals | CAS/revision prevents lost updates |
| Owning team deleted/disabled | Catalog flags owner-invalid/orphan; does not auto-pick another |
| Git desired revision 20, cluster observed revision 19 | Portal reports not converged, not Ready |
| CI job passes, image unapproved | Release cannot promote to production |
| Image tag repointed to different digest | Verification relies on immutable digest/provenance |
| `Ready` callback for old revision arrives after new revision | Does not mark new revision successful |
| Kubernetes Pod Ready, Ingress 502 | Does not report URL usable if contract requires endpoint health |
| Cloud DB same name, different account/UID | Never misadopted or deleted out of scope |
| Catalog cache stale while authority API fails | UI flags stale; privileged actions do not use stale cache |
| Validly signed event from non-authoritative source for field | Does not overwrite projection |
| Forged or replayed webhook | Reject/quarantine; no unauthorized job triggered |
| Ingestion crashes after commit before ACK | Dedup/replay recovers without duplicating side effects |
| Older revision event arrives after newer revision | Ignore stale, preserve audit |
| Watch disconnected/events dropped | Periodic authoritative resync repairs projection |
| Scheduler restarts between approval and deploy | Uses durable workflow, rechecks policy |
| Partial owner transfer | Portal reflects state; workers cannot arbitrarily use old owner revision |
| Offboarding deletes catalog entry only | Inventory still detects surviving resources |
| Resource deleted/recreated with same name | UID/tombstone prevents old callback applying to new resource |
| New adapter changes Ready semantics | Contract version/tests detect false success |
| Cross-tenant API query | No leakage of another tenant's data/secret refs/resource IDs |

**PASS criteria** must check real provider observations, authorization decisions, and projection states, rather than merely asserting HTTP 200 from an adapter. Fault injection should cover identity/catalog outages, out-of-order events, network partitions, and rolling upgrades.

## 28. Metrics and SLOs for Integration Data Quality

A catalog that "has data" with wrong or stale owners can cause worse harm than a catalog temporarily unavailable. Monitor **accuracy, freshness, and convergence**:

| Metric | Meaning |
| --- | --- |
| `identity_entitlement_lookup_errors_total` | How often permissions could not be verified |
| `identity_projection_lag_seconds` | Synchronization lag for memberships/profiles |
| `catalog_owner_conflicts_total` | Number of owner discrepancies between authority and projection |
| `catalog_projection_age_seconds` | Age of catalog read copies |
| `catalog_orphan_services_total` | Services lacking valid owner/team mapping |
| `deployment_desired_observed_drift_total` | How many resources diverge from desired |
| `deployment_convergence_seconds` | From desired revision commit to verified Ready |
| `deployment_stale_callback_ignored_total` | Number of stale outcomes properly blocked |
| `resource_inventory_orphans_total` | Provider resources unmapped in inventory |
| `authority_reconciliation_total{result}` | Rate of reconcile match/repair/conflict |
| `policy_decision_deferred_total{reason}` | Decisions deferred due to missing trusted facts |
| `source_read_failures_total{source}` | Availability of each authority |
| `self_service_time_to_ready_seconds{template}` | When developers receive usable resources |

Metric labels must stay low-cardinality; do not put emails, `principalId`, `serviceId`, or `resourceUid` into high-cardinality labels. Appropriately access-controlled logs/traces carry correlation IDs, source revisions, and resource references.

Illustrative SLOs might be: "95% of service owner changes propagate to policy projections within 2 minutes" or "95% of valid dev releases reach Ready on the target revision within 5 minutes." These are **examples only**; define start timestamps, outage/approval exclusions, and actual measurability before committing.

Do not optimize propagation speed by skipping authority checks. A fast projection that grants wrong permissions is not product success.

## 29. Runbook When Sources Report Conflicting Information

Suppose the portal shows owner team A; the directory/team registry shows team B; GitOps reports desired release 143; Kubernetes runtime still runs release 142. Do not blindly "sync everything to the newest value."

### Step 1 — Identify the Disputed Question

Is the issue **ownership**, **entitlement**, **desired revision**, **observed deployment**, or **cache display**? One incident may involve multiple independent issues.

### Step 2 — Check the Authority Matrix and Contract Versions

Do not guess. Look up the field's decision authority, write path, conflict rules, revision/sequence semantics, and policy risk tier.

### Step 3 — Gather Evidence Per Source

Record source, provider/resource ID, tenant, owner, source revision, observedAt, verification time, and operation/correlation ID. Avoid placing unnecessary PII/secrets in tickets.

### Step 4 — Never Turn Uncertainty into Permission

If identity/owner/approval cannot be verified, defer privileged operations. If only the portal display cache is stale, showing the latest copy with a staleness label and source link is fine.

### Step 5 — Compare Desired and Observed Using Exact Revisions

If Git desired is 143 and Kubernetes observed is 142, inspect controller sync/rollout; do not edit Git to 142 merely because the cluster currently runs 142. If the cluster holds a valid newer desired revision from another source, resolve the authority conflict before writing.

### Step 6 — Fix at the Authoritative Source

Change owners via catalog governance; change memberships via identity governance; change releases via the desired-state write path. Fix projections via resync/replay—never create a rogue writer to override authority.

### Step 7 — Reconcile Dependent Systems

After owner transfers, inspect Git/CI/cloud/Kubernetes permissions; after release changes, verify runtime readiness; after resource deletions, verify inventory and retention.

### Step 8 — Close the Incident with Verified State

Record final source revisions, verifiedAt, policy decisions, and any fields remaining stale/partial. The portal and audit trail must distinguish "cache repaired" from "actual permissions/resources changed."

## 30. Hands-On Exercises

### Exercise 1 — Email Change

A developer's email changes due to a company domain change; the catalog uses email as the owner key. What consequences can occur, and how should it be fixed?

**Hint:** creates a phantom new user/owner, loses history, and misroutes permissions. Switch to a canonical subject/team ID issued by identity governance, keep email as a display attribute, and run an audited alias migration.

### Exercise 2 — Two Sources Claiming Owner Authority

A Git file lists owner team A, the portal catalog allows changing it to team B, and the Git importer runs again and reverts it to A. Choose a design.

**Hint:** establish a single authoritative write path for `ownerTeamId`. If Git is primary, the portal opens a PR; if the catalog API is primary, Git metadata is a projection/proposal. Enforce revisions and audits—no last-write-wins.

### Exercise 3 — Green Pipeline, Red Deployment

CI successfully builds image digest D. Git desired state merges digest D, yet the Kubernetes Deployment still runs digest C and Pods are not Ready. Should the portal display "Deploy succeeded"?

**Hint:** completion contract is not yet met. CI verifies the artifact; Git verifies desired; Kubernetes/runtime verifies applied/observed/Ready on the target revision. The UI shows `WAITING_CONVERGENCE` and evidence.

### Exercise 4 — User Permissions Revoked

A user is removed from the production group, yet an earlier token remains valid and the policy cache has not received the SCIM event. A worker is about to deploy after waiting 30 minutes for approval. What is the safe action?

**Hint:** recheck current entitlement/owner/approval before side effects; if unverifiable, defer/fail closed per risk policy. Do not honor stale `ALLOW` decisions indefinitely.

### Exercise 5 — Orphan Resource

Cloud inventory detects a DB named `orders-api-prod` with no catalog mapping. Can it be assigned to the current owner team and deleted for lacking desired state?

**Hint:** no. Check account/resource UID, creator/operation key, data/backups, and retention. Quarantine/triage, adopt, or clean up via dedicated governance; a name alone is insufficient proof.

### Exercise 6 — Valid Event Without Authority

A validly signed CI webhook sends `serviceOwner=team-x` in build metadata. Catalog authority lists owner team-y. Should ownership be updated?

**Hint:** no. Signature proves event origin, not authority to alter the catalog. Record separate metadata or a conflict proposal; only catalog governance decides ownership.

### Exercise 7 — Non-Comparable Revisions

A catalog importer receives two different Git commit SHAs. The handler picks the lexicographically "larger" SHA as newer. Is this correct?

**Hint:** no. Git SHAs have no chronological/linear string ordering. Use branch history, approved refs, and the authoritative source; or read current state from Git.

### Exercise 8 — Owner Changes While Job Is Queued

`op-A` was approved by team A and is waiting for quota. The catalog transfers the service to team B. Once quota frees up, should `op-A` execute under the old approval?

**Hint:** re-evaluate current permissions/owner revision and policy. Reapproval, cancellation, or another transition may be needed; never treat admission-time authorization as permanently immutable.

## 31. Checklist for Defining Authoritative Sources in an IDP

1. **Build a per-field authority matrix:** identity, groups, service ID, owner, templates, releases, desired, observed, inventory, and policy.
2. **Distinguish authorities from caches/indexes/event producers:** convenient copies must never become unapproved primary writers.
3. **Use canonical IDs:** `issuer+subject` for principals, canonical team/service IDs, and provider resource UIDs.
4. **Enforce authorization on current facts:** identity, entitlements, catalog ownership, approvals, and environment.
5. **Never rely on stale token claims alone** for privileged operations; have a freshness/revocation strategy.
6. **Pick one primary write path for ownership:** reviewed Git metadata or catalog governance API; never let two writers battle.
7. **Protect desired state with revisions/CAS:** Git commits/CRD generations/release stores with clear owners.
8. **Separate CI outcomes from deploy status:** digest/provenance differs from desired release and from runtime Ready.
9. **Read observed state from real systems:** Kubernetes/cloud APIs/health checks per completion contracts.
10. **Link a resource registry:** tenant/service/environment ↔ account/cluster ↔ resource UID ↔ operation.
11. **Record provenance and freshness:** source revision, observedAt, ingestedAt, verifiedAt, decision code.
12. **Avoid default last-write-wins:** source authority and version semantics resolve conflicts.
13. **Authenticate webhooks:** authenticity, correlation, replay, tenant, and source authority.
14. **Run reconciliation and periodic resync:** tolerate dropped, duplicated, out-of-order events, and stale caches.
15. **Define policies for unavailable sources:** distinguish read-only display from deletions or production mutations.
16. **Protect ownership lifecycles:** onboarding, transfers, offboarding with audits and checks for surviving resources.
17. **Separate worker privileges:** least-privilege workload identities; never trust client-supplied accounts/namespaces.
18. **Keep job history separate from current health:** do not rewrite historical successes when runtime later degrades.
19. **Design transparent APIs:** desired/observed/status sources, last verified time, and valid actions.
20. **Contract tests and fault injection:** stale tokens, Git/catalog conflicts, stale callbacks, outages, and resource UID mismatches.
21. **Measure data quality:** projection lag, owner conflicts, drift, reconciliation, authorization deferrals, and time-to-ready.
22. **Maintain conflict resolution runbooks:** fix at the authority, then reconcile projections/dependencies.

## Key Takeaways

**There is no single "source of truth" for an entire Internal Developer Platform.** The authoritative identity source authenticates principals and governs memberships per organizational design; the catalog holds authority over service identity and ownership per governance; Git/CRD/release stores define **desired deployment**; CI and registries prove artifacts; Kubernetes/cloud APIs describe **real resources**; the policy engine decides authorization against current context; and the job store records progress and historical outcomes.

A trustworthy IDP **assigns decision authority per attribute**, preserves canonical IDs, provenance, revisions, and freshness, prevents replicas from overwriting primary sources, reconciles discrepancies, and refuses to execute privileged actions on stale data. As a result, the portal displays accurately what developers need to know—**who owns a service, who is authorized to change it, which version was requested to deploy, and how it is actually running**—while maintaining self-service speed, auditability, and safe operations across multiple systems.
