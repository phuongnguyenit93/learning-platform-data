# Linking Provisioning Outputs to Service Identity and the Catalog

> **Chapter:** Infrastructure Provisioning  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Context:** Designing an Internal Developer Platform (IDP) as an internal product: developers create services, request resources, and deploy via the service catalog, templates, self-service APIs, and standardized paths, while the platform team maintains guardrails, operability, and developer experience.

## 1. The Problem: Once Provisioning Succeeds, Who Owns the Resource?

A developer uses the **web-api** template to create **invoice-api**, then requests an object store and a database for staging. The provisioning workflow successfully creates the cloud resources. The provider may return:

- Physical bucket name: `obj-stg-42b72`.
- Database instance identifier: `db-stg-4e70`.
- Internal endpoint: `invoice-api.staging.example.internal`.
- A workload identity granted permission to access those resources.

If the IDP only prints these strings in job logs, three critical questions remain unanswered: **which service owns the resource, which workload is authorized to use it, and where can developers find the results again?**

Months later, operations notices the bucket still exists while the repository was renamed. Without a reliable link from the bucket to a service or owner, they cannot tell whether to keep it or treat it as orphaned. A security investigation likewise struggles to determine which runtime identity has read access to the data. New team members end up digging through Terraform logs to locate endpoints.

**Linking provisioning outputs** turns backend-created resources into objects with **identity, ownership relationships, access permissions, status, and discoverability** inside the IDP product. Beyond creating a bucket or database, the platform must know:

1. **Which service owns the resource?** Use a stable service identifier, not just a display name or repository path.
2. **Which environment uses it?** Distinguish dev, staging, production, and applicable regions/tenants.
3. **Who is accountable?** Verified owner/team, support channel, costs, and change history.
4. **Which workload is authorized to use it?** Authorize through runtime identity and policies.
5. **How do developers find and consume outputs?** Catalog, API, output references, connection guides, and Ready conditions.
6. **What happens on updates or retirement?** Links are updated, permissions adjusted, and leftover resources detected.

### Learning Objectives

After this lesson, learners can:

- Distinguish **service ID**, **workload identity**, **owner identity**, **resource ID**, and **operation ID**.
- Design provisioning output contracts using **typed resource references**, conditions, and binding records.
- Model the relationship graph among services, environments, workloads, resources, and the catalog.
- Bind access permissions to the right runtime identity without distributing long-lived credentials.
- Sync state from provisioners to the catalog idempotently, handling failures and eventual consistency.
- Design lifecycles for renames, ownership transfers, updates, deletions, retention, and orphan cleanup.
- Build test criteria, audits, and developer experience metrics for resource registration.

## 2. Distinguishing Five Commonly Confused Identities

The phrase "service identity" can refer to multiple concepts. In an IDP, each must be named precisely to avoid false assumptions during authorization or tracing.

| Concept | Represents | Illustrative Example | Role |
|---|---|---|---|
| **Catalog service identity** | Software/product entity, stable across deployments | `service://billing/invoice-api` | Anchors ownership, docs, environments, and resources |
| **Environment identity** | An instance of a service in a specific environment | `environment://billing/invoice-api/staging` | Separates dev/staging/prod resources and policies |
| **Workload/runtime identity** | Principal used by running processes to authenticate | `workload://billing/invoice-api/staging` | Grants resource access under least privilege |
| **Resource identity** | Infrastructure resource ID issued by platform/provider | `storage://billing/invoice-api/staging/invoices` | References endpoints, status, configuration, and lifecycle |
| **Owner/principal identity** | Person, team, or automation accountable/requesting | `team://billing`, `user://dev-42` | Authorization, accountability, cost allocation, support |

An **operation ID** like `op-2981` identifies a single request-processing run. It is important for auditing and retries, yet **must not be used as a durable resource identifier**: many operations can create, update, or delete the same resource.

A provider's name, address, or ARN/ID may also differ from the IDP's **logical resource ID**. If the backend recreates a bucket or switches providers, the logical ID can remain intact when the contract permits, while the physical ID changes under controlled tracking.

### Catalog Identity Is Not Runtime Authentication

A catalog entry named `invoice-api` shows that the IDP registered an entity; it **does not prove** that a running process is genuinely `invoice-api`. Authenticating a workload requires proof issued by a trusted identity mechanism—such as a workload-bound service-account token, workload identity federation, or certificates with a valid trust chain.

Likewise, someone editing `owner: billing` in a catalog file does not automatically become a member of the billing team. **The catalog describes relationships; the identity/authorization system verifies permissions.**

### Two Key Relationship Types

- **Management relationships:** team `billing` **owns** `invoice-api`; `invoice-api` **runs-in** `staging`; environment **has-resource** `invoices-storage`.
- **Access relationships:** the workload identity of `invoice-api/staging` **may-read/write** `invoices-storage` per policy; another workload does not inherit access merely by belonging to the same team.

A resource can be **owned by service A** yet **consumed by service B**. For example, a shared database managed by `data-platform` may allow `billing-api` to access an authorized schema. Model **owner**, **consumer**, and **access grants** separately so permissions are never inferred from ownership alone.

## 3. Provisioning Outputs as a Contracted Product

An output like `bucket_name = "obj-stg-42b72"` may help a script, but is not sufficient as a developer contract. Provisioning outputs should provide **usable capabilities** along with metadata needed for discovery and operations.

| Output Group | Question Answered | Example |
|---|---|---|
| Resource reference | How is the provisioned resource referenced consistently? | `storage://billing/invoice-api/staging/invoices` |
| Resource type/capability | What resource type is this and what behaviors are supported? | `object-storage/standard-private` |
| Relationships | Which service/environment does it belong to; who owns and uses it? | Service: `invoice-api`; owner: `billing` |
| Access binding | Which workload may call it and with what permissions? | `workload://billing/invoice-api/staging`: read/write |
| Connection reference | Where does the application obtain connection details? | `connection://billing/invoice-api/staging/invoices` |
| Conditions | Are the resource and policies truly ready? | `Provisioned=True`, `AccessBound=True` |
| Provenance | Which tool and version created it? | Provisioner `object-store@v3`, operation `op-2981` |
| Governance | What retention, region, owner, cost tag, and TTL apply? | Retention 90 days, region-a, team billing |
| Support links | Who handles incidents and where are dashboards? | Runbook, metrics, audit trail, platform owner |

This is the **output contract**. Clients can consume it via portal, API, or GitOps; it must stay semantically stable even if physical resource names change. The IDP can expose physical locators to authorized tools, but should not force applications to depend on provider identifiers when the contract promises a platform-level reference.

### Separating Requests, Outputs, and Observed State

Maintain three clear data domains:

1. **Desired state:** which storage profile, bindings, and environment the developer requested.
2. **Resolved/provisioned state:** which implementation the platform selected, created, and which references it generated.
3. **Observed state:** backend confirmation that the resource exists, effective policies match, and bindings work.

A workflow may have created a bucket while still waiting to grant workload permissions. In that state, **ResourceProvisioned=True** while **AccessBound=False**; never report **Ready** for the overall capability if the contract requires working access for readiness.

## 4. Durable Identifiers: Decide Before Creating Resources

Stable identifiers are a prerequisite so resource-to-catalog links do not break across renames, team transfers, or migrations.

### Four Principles

**First, generate IDs from a trusted system.** Use UUIDs/ULIDs or platform-issued immutable resource keys. Friendly service names can still change while the primary ID persists across renames. In the examples below, `service://...` URIs are used for readability; a real system may map those URIs to opaque immutable internal IDs.

**Second, define uniqueness scopes.** `invoice-api` might exist in multiple teams or tenants. Service IDs must clearly scope namespace/tenant, while environment IDs separate staging and production.

**Third, separate logical IDs from provider IDs.** `storage://billing/invoice-api/staging/invoices` is a platform-level reference; `obj-stg-42b72` is a provider-assigned physical resource. During migration, the `logicalRef -> physicalLocator` link must preserve history and state transition rules.

**Fourth, do not reuse IDs with broken semantics.** If a service is completely deleted, creating a new service with the same name must not automatically inherit old data access permissions or old resources. Clear lifecycles, retention, tombstone states, and handover policies are needed.

### Minimum Relationship Model

~~~mermaid
flowchart TB
    TEAM["Team: billing"] -->|owns| SERVICE["Service: invoice-api"]
    SERVICE -->|has-environment| STAGING["Environment: staging"]
    SERVICE -->|has-environment| PROD["Environment: production"]
    STAGING -->|runs-as| IDENTITY["Workload identity: invoice-api/staging"]
    STAGING -->|has-resource| STORAGE["Object storage: invoices"]
    STAGING -->|has-resource| DATABASE["Managed database: invoice-db"]
    IDENTITY -->|allowed-to-use| STORAGE
    IDENTITY -->|allowed-to-use| DATABASE
    STORAGE -->|provisioned-by| OP["Operation: op-2981"]
    DATABASE -->|provisioned-by| OP
~~~

In real systems, edges usually carry metadata: source, version, timestamp, permission scope, approval, and verification status. **Avoid storing all relationships inside an unqueryable string blob** if you need dependency detection, auditing, and orphan detection.

## 5. Example Self-Service Contract Involving Service Identity

Suppose the `billing` team uses the **web-api** template to create a staging environment for `invoice-api`, needing object storage and a database connection. The manifest below **is strictly an illustrative schema**, not a standard format of Kubernetes, Backstage, or any specific cloud tool.

~~~yaml
apiVersion: platform.example.org/v1
kind: ServiceEnvironment
metadata:
  name: invoice-api-staging
spec:
  serviceRef: service://billing/invoice-api
  environment: staging
  template:
    name: web-api
    version: "2.0"
  compute:
    profile: small
    replicas: 2
  storage:
    objects:
      - logicalName: invoices
        profile: standard-private
        retentionDays: 90
  connectivity:
    requests:
      - targetRef: service://data-platform/shared-orders-db
        capability: database-access
        permissionProfile: read-only
~~~

Key takeaways:

- **serviceRef** must already exist or be created through an authorized registration process. The backend never trusts arbitrary `serviceRef` strings typed by users.
- **environment** selects matching policies and runtime identities; the same service in staging and prod must have distinct identities and access scopes.
- **logicalName: invoices** is a stable name scoped to the environment, not permission to pick arbitrary cloud bucket names.
- **connectivity.requests** expresses only *intent to request access* to a shared resource; the target resource owner may need to approve per policy.
- **permissionProfile: read-only** is a catalog-published capability; it must map to specific backend permissions rather than being interpreted as "read every database."

### What Should the Service Catalog Record?

A service entry should include at minimum:

| Attribute | Purpose |
|---|---|
| Stable service ID | Anchors relationships across renames and migrations |
| Display name/description | Helps developers discover and recognize services |
| Verified owner team | Support routing, accountability, and cost allocation |
| Repository/template/deployment links | Connects golden paths from code to environments |
| Environment references | Traces dev, staging, prod, and each environment's status |
| Runtime identity references | Identifies which principals represent workloads in each environment |
| Owned resources & consumers | Tracks owned resources and consumed resources |
| Runbooks, dashboards, SLOs | Supports operations and incident response |
| Lifecycle status | Active, deprecated, archived, or deleted per contract |
| Last reconciled/version | Shows whether displayed data is up to date |

Depending on design, the catalog may hold display metadata while a dedicated **resource inventory** stores detailed infrastructure state. For applications, both should link via stable IDs and clear APIs; never force the portal to read Terraform state directly or call cloud admin APIs just to render a page.

## 6. Provisioner Outputs Must Be Normalized into Typed References

Every backend returns results differently. Terraform produces outputs; Kubernetes returns objects with metadata/status; cloud APIs return resource IDs and operation statuses; managed services may return URLs or connection profiles. The platform needs an **output normalization step**.

For example, a storage Terraform adapter might return an internal payload:

~~~json
{
  "backend": "terraform",
  "resourceAddress": "module.invoices.object_store",
  "providerResourceId": "obj-stg-42b72",
  "outputs": {
    "bucketRef": "provider://object/obj-stg-42b72",
    "region": "region-a"
  },
  "observed": {
    "exists": true,
    "privateAccess": true,
    "encrypted": true
  }
}
~~~

The platform should not return this raw output directly to every developer. A **normalizer** binds the result to the authenticated request and service identity, translates backend status into the public contract, checks policies, and creates durable references:

~~~yaml
apiVersion: platform.example.org/v1
kind: ProvisionedResource
metadata:
  resourceRef: storage://billing/invoice-api/staging/invoices
  serviceRef: service://billing/invoice-api
  environmentRef: environment://billing/invoice-api/staging
spec:
  capability: object-storage
  profile: standard-private
  ownerTeamRef: team://billing
  lifecyclePolicy: staging-data-retention-90d
status:
  phase: Ready
  provisionedBy:
    operationRef: operation://op-2981
    implementationRef: implementation://object-store/v3
  outputs:
    storageRef: storage://billing/invoice-api/staging/invoices
    connectionRef: connection://billing/invoice-api/staging/invoices
  conditions:
    - type: ResourceProvisioned
      status: "True"
    - type: PolicyVerified
      status: "True"
    - type: AccessBound
      status: "True"
  lastObservedAt: "2026-12-01T08:15:00Z"
~~~

Both snippets are **modeling examples**; paths, versions, and status fields must be specified for a real IDP.

### Information That Must Not Be Exposed in the Catalog

- Access keys, database passwords, tokens, private keys, or raw secrets.
- Terraform state/saved plan contents that may hold sensitive data.
- Full provider IAM rules, unless the viewer has valid permissions and need.
- Internal account identifiers or topology unnecessary for using the capability.
- Unverified outputs labeled as Ready.

A **reference** is not a credential. Think of `connectionRef` as a pointer allowing authorized runtimes or users to retrieve connection details via an appropriate API/secret manager. The reference itself must still enforce authorization when dereferenced; knowing a URI string never grants access.

## 7. From Service ID to Secure Workload Identity

For an application to use storage or a database, the platform must **bind the right runtime identity to the resource**.

The flow must start from the requester's authenticated identity, never from an unverified `ownerTeam` string.

1. A user or automation submits a request with an authenticated identity.
2. The Platform API verifies that this principal has permission to act for the service and environment.
3. The IDP resolves the stable service ID, namespace/tenant, and owner from a trusted data source.
4. The workload identity controller creates or resolves the environment-scoped runtime identity strictly within allowed bounds.
5. The provisioner creates the resource and ensures it carries owner/ref metadata.
6. The access controller applies the binding from the verified workload identity to the granted resource.
7. The system verifies effective access policies before publishing `AccessBound=True`.

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant API as Platform API
    participant ID as Identity Authority
    participant Prov as Resource Provisioner
    participant Bind as Access Controller
    participant Cat as Service Catalog
    Dev->>API: Create environment, serviceRef
    API->>ID: Verify permissions on service/environment
    ID-->>API: Confirmed principal and scope
    API->>Prov: Provision resource with stable resourceRef
    Prov-->>API: Resource locator, provisioning status
    API->>Bind: Bind workload principal -> resource
    Bind->>ID: Verify trusted workload identity
    ID-->>Bind: Valid workload principal
    Bind-->>API: Binding applied and verified
    API->>Cat: Upsert resource + relationships + status
    Cat-->>Dev: Service page, resourceRef, connectionRef
~~~

### Common Runtime Identity Mechanisms

- **Kubernetes workload identity:** binds pods to a service account in a controlled namespace; federation or token validation authenticates the workload when accessing APIs/secret services.
- **Cloud workload identity federation:** exchanges short-lived tokens from a trusted issuer for scoped access to cloud resources instead of storing static access keys in repositories.
- **SPIFFE-based workload identity:** uses SPIFFE IDs and certificates/tokens issued by trusted infrastructure to authenticate workloads across services.
- **Managed runtime identity:** serverless/managed compute can provide a service principal or role per workload with scoped access policies.

Mechanism names do not guarantee safety if mapped poorly. Verify **issuer, audience, subject, namespace, service account, tenant, environment, and token lifetime** per actual design. Never grant cloud access simply by trusting a client-supplied `serviceName` HTTP header.

### Do Not Share Long-Lived Identities Across Environments

Suppose staging and production share an IAM principal with write access to a production bucket. If a staging workload is compromised, access can cross into production data. The golden path should use **per-environment identities and policies** with least-privilege resource scopes.

A single service may have multiple workloads: API, worker, migration job. Not all of them need identical permissions. Create **separate workload principals per component** and specify corresponding access bindings explicitly.

## 8. Designing Access Bindings as Independent Lifecycle Objects

Do not bury access permissions inside a generated IAM policy snippet and forget about it. A binding should exist as **an identifiable, stateful relationship** so it can be modified, audited, and revoked.

Hypothetical internal contract example:

~~~yaml
apiVersion: platform.example.org/v1
kind: ResourceAccessBinding
metadata:
  bindingRef: binding://billing/invoice-api/staging/invoices-rw
spec:
  subjectRef: workload://billing/invoice-api/staging
  resourceRef: storage://billing/invoice-api/staging/invoices
  permissionProfile: object-read-write
  sourceServiceRef: service://billing/invoice-api
  scope: staging
status:
  phase: Active
  observedAt: "2026-12-01T08:16:00Z"
  conditions:
    - type: PolicyApplied
      status: "True"
    - type: AccessVerified
      status: "True"
~~~

**permissionProfile** is a semantic capability name published by the platform—such as object read, object write, or read-only; it must never let developers pass arbitrary IAM policies.

Define clearly:

- **Who requests the binding?** Are they authorized on the source service/environment?
- **Who owns the target resource?** For shared resources, is target owner approval required?
- **What is the permission scope?** Specific bucket/prefix, database/schema, topic, or entire account?
- **How long is the binding valid?** Tied to workload/environment lifecycle, or with a dedicated TTL?
- **When is it revoked?** Environment deletion, ownership change, dependency removal, exception expiry, or detected drift.
- **How is it verified?** Inspect effective policies or run controlled access tests; never rely solely on API success responses.

### Access Can Have Multiple Layers

A network policy permitting workload A to reach B does not prove workload A is authorized to read B's data. Similarly, attaching an IAM role does not mean a database endpoint accepts connections without proper authentication/authorization.

Therefore, a binding may depend simultaneously on:

1. Valid workload identity.
2. Permitted network path.
3. Applied resource-level permissions.
4. Application or data-service authentication/authorization mechanisms.
5. Appropriate secret/connection reference or token exchange.

The contract should publish the **promised end outcome** and which steps belong to application responsibility. For example, the IDP may guarantee creating the identity and object-store policy, while object-level business rules remain controlled by the application.

## 9. Linking Data into the Catalog: Entity and Relationship Graph

A service catalog holding only names and repository URLs is not enough to serve as the **resource discovery entry point** of an Internal Developer Platform.

### Suggested Entity Model

| Entity | Stable Key | Relationships to Represent |
|---|---|---|
| Team | `teamRef` | `owns` service, environment, or resource |
| Service | `serviceRef` | `owned-by`, `has-environment`, `depends-on` |
| Environment | `environmentRef` | `instance-of`, `runs-as`, `has-resource` |
| Workload identity | `workloadRef` | `runs-for`, `has-access-to` |
| Resource | `resourceRef` | `owned-by`, `provisioned-for`, `consumed-by` |
| Access binding | `bindingRef` | `subject`, `resource`, `permissionProfile` |
| Operation | `operationRef` | `changed`, `requested-by`, `resulted-in` |

An organization can adopt an existing catalog product or build an internal service catalog. Storage models vary, but **relationship semantics** must be consistent and traceable.

### What Should a Useful Service Page Display?

For example, the **invoice-api** page could include:

**Core info:** description, owner team, code repository, template, runbooks, dashboards, SLOs, and support contact.

**Environments:** staging/production, deployed versions, Ready/Degraded status, runtime identity references, and deployment links.

**Owned resources:** `invoices` object storage, private database, queues, domains; capability type, region, resource status, retention, and cost center.

**Consumed resources:** shared databases managed by other teams, internal APIs, topics; who approved access and current permission profiles.

**Operations:** recent operations, provisioning errors, drift, policy violations, backup status, and audit links under appropriate permissions.

Never display a "Delete resource" button simply because an entity appears on a service page. Every mutation must pass through **authorization, preview, and lifecycle policies**.

### The Catalog Is Usually Not the Single Source of Truth

There are at least three distinct truth layers:

- **Control-plane inventory:** authoritative source for desired state, owners, resource identities, and IDP-created relationships.
- **Provider/backend:** authoritative source for observing physical resource existence, permission state, and configuration.
- **Catalog projection:** developer-friendly view for discovery and navigation.

A catalog can temporarily **lag behind** after provisioning completes. Include `lastObservedAt`, `lastSyncedAt`, and sync status to distinguish resource failures from presentation lag. Never use a lagging catalog projection as the sole basis for authorization decisions.

## 10. End-to-End Flow from Provisioning to Catalog

Suppose an object-storage provisioning request runs through these logical steps:

~~~mermaid
flowchart TD
    A["ServiceEnvironment request"] --> B["Validate + confirm service/owner"]
    B --> C["Reserve stable logical resourceRef"]
    C --> D["Resolve mapping + policy + quota"]
    D --> E["Provision actual cloud resource"]
    E --> F["Normalize outputs and verify config"]
    F --> G["Create/update workload access binding"]
    G --> H["Verify identity + access + conditions"]
    H --> I["Commit resource inventory + binding relationships"]
    I --> J["Publish event / upsert catalog projection"]
    J --> K["Show outputs, links, and status in portal/API"]
    K --> L["Continuous reconciliation + lifecycle"]
~~~

**Reserving a logical ID** before or during provisioning helps retries find the exact resource. Ensure reservation prevents duplicates; retries must never mint a fresh `resourceRef` each time.

**Normalizing outputs** must not produce `Ready` just because IaC apply exited; policies and access bindings must be observed per capability criteria.

**Upserting the catalog** should be idempotent: the same `resourceRef` and generation must not create duplicate entities or duplicate edges when events are delivered multiple times.

### Example Inventory Record

~~~json
{
  "resourceRef": "storage://billing/invoice-api/staging/invoices",
  "serviceRef": "service://billing/invoice-api",
  "environmentRef": "environment://billing/invoice-api/staging",
  "ownerTeamRef": "team://billing",
  "capability": "object-storage",
  "physicalLocators": [
    {
      "provider": "provider-a",
      "region": "region-a",
      "locatorRef": "provider://object/obj-stg-42b72"
    }
  ],
  "provisioning": {
    "operationId": "op-2981",
    "desiredGeneration": 4,
    "observedGeneration": 4
  },
  "status": "Ready",
  "accessBindingRefs": [
    "binding://billing/invoice-api/staging/invoices-rw"
  ]
}
~~~

This is an example JSON payload; real implementations require schemas, data types, RBAC, and validation. **physicalLocators** may be sensitive depending on the system: the developer catalog can show `resourceRef`, while operations tooling keeps detailed locators in controlled inventory.

### Ensuring Events Are Not Lost

If a workflow writes `Ready` to the database and fails before emitting the catalog update event, the resource exists yet never appears in the catalog. One solution is the **transactional outbox** pattern if inventory and outbox share a transactional database: write the inventory update and outbound message in the same transaction, and have a worker dispatch events asynchronously. Consumers must deduplicate using `resourceRef` and version.

This is one viable implementation mechanism, not mandatory for every IDP. Another option is **periodic reconciliation** from inventory to catalog, or combining event-driven sync with periodic resync. Either way, the system must have a **self-healing path when events are lost or the catalog is temporarily unavailable**.

## 11. Events, Versioning, and Eventual Consistency

Provisioning infrastructure and updating the catalog cannot easily form a single atomic transaction across multiple systems. Design for **eventual consistency** with explicit intermediate states.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Provisioning
    Provisioning --> ResourceCreated
    ResourceCreated --> BindingAccess
    BindingAccess --> Verifying
    Verifying --> Ready: Resource and access meet contract
    Verifying --> Degraded: Recoverable condition missing
    Ready --> Updating: Change requested
    Updating --> Ready: Sync complete
    Ready --> Deleting: Retire
    Degraded --> Deleting: Controlled retire
    Deleting --> Retained: Data resource still within retention
    Deleting --> Deleted: Deletion complete
    Retained --> Deleted: Eligible for deletion
    Deleted --> [*]
~~~

**Publication status** is a separate dimension. A resource can be **Ready** while `catalogSync=Pending`; the portal should note this and link directly to authoritative operation/inventory views when authorized, rather than letting users create a second resource because the catalog entry has not appeared yet.

### Preventing Stale Events from Overwriting Newer State

For example, a generation 4 `Ready` event arrives after a generation 5 `Updating` event. The catalog must not accept the stale event and revert status back to `Ready`.

A projector can enforce rules like:

~~~text
onResourceEvent(event):
    validateSourceAndSignature(event)
    record = catalog.findByStableResourceRef(event.resourceRef)

    if event.generation < record.lastAppliedGeneration:
        acknowledgeAndIgnore(event)

    if event.generation == record.lastAppliedGeneration:
        applyIdempotentlyIfEventVersionNewer(event)
    else:
        upsertResourceAndRelationships(event)

    record.lastAppliedGeneration = max(
        record.lastAppliedGeneration, event.generation
    )
~~~

This pseudocode simplifies ordering conditions; real implementations may require **per-stream resourceVersion/sequence numbers, monotonic versions, and missing-event handling**. Never assume machine timestamps across systems are synchronized well enough to determine exact event ordering.

### Avoiding Orphan Catalog Entries

A `ResourceCreated` event may arrive before `ServiceRegistered`. The system should wait for resolution or perform bounded retries rather than fabricating a new service entity from an unverified string.

When ingesting data from cloud scanners, tag metadata alone is insufficient to prove ownership. A resource tagged `owner=billing` should enter a **candidate matching + verification** workflow rather than automatically granting deletion or access permissions to the billing team.

## 12. Service Ownership, Security, and Trust Boundaries

Linking resources to services affects **permissions and accountability**, so the platform must guard against misattributed ownership, forged service IDs, and backend privilege abuse.

### Checks That Must Not Be Skipped

| Step | Check | Risk If Skipped |
|---|---|---|
| Request intake | Principal is authorized on the service and environment | Users create resources under another team |
| Logical reference creation | ID is unique and inside an authorized namespace | Overwriting/hijacking another service's resource |
| Provisioning | Runner is scoped to account/region/scope | Service gains access to another environment |
| Binding creation | Runtime principal exists and is attested | Binding permissions to a spoofed principal |
| Target resource linking | `ResourceRef` and owner are verified | Connecting to out-of-scope resources |
| Catalog publication | Projector accepts only trusted events | Forged metadata displayed as truth |
| Catalog/API queries | RBAC on data and output references | Exposing another team's topology or details |
| Deletion/owner transfer | Approval, retention, revocation, and audit | Data loss or lingering old permissions after handover |

**Never treat service names as secrets.** Names like `invoice-api` are usually guessable. Authorization must rely on authenticated identities, ownership relationships from trusted sources, and target resource policies.

**Do not let clients pick high-privilege principals.** Developers can request a capability such as `object-read-write`; the backend generates the corresponding binding. The API must not accept arbitrary `iamRoleArn`, `serviceAccountToken`, or `cloudAdminIdentity` values from standard requests.

**Separate read scope from management scope.** Permission to view the service catalog does not grant permission to modify resources, retrieve secrets, approve deletions, or grant access. The portal must enforce permissions per action.

### Mitigating Confused Deputy Risks

A **confused deputy** issue arises when a platform controller holds broader cloud privileges than a user and is tricked into acting on their behalf. For example, developer A requests team B's `resourceRef`, and the controller uses admin privileges to grant workload A read policy on bucket B.

Prevention requires checking **the requester's permission on the source**, **granting authorization from the target resource owner**, **matching namespace/tenant**, and **validating permission profile** before using controller privileges. Validating YAML syntax alone is never enough.

### Never Infer Permissions from Sharing a Team

Two services owned by the same team may still be prohibited from reading each other's data. The `ownedBy` relationship tracks accountability; access bindings require separate approvals or policies. This is especially critical when a team manages multiple environments, sensitive data, or third-party workloads.

## 13. Turning Provisioning Outputs into Usable Connections

Developers do not want to inspect ten screens to hunt down URLs, secrets, or bucket usage instructions. A golden path can return **connection profiles** and integrate them with runtime templates.

For example, after provisioning object storage, the portal can display:

> **Storage "invoices" — Ready**  
> Used by: `invoice-api/staging`  
> Permissions: workload `invoice-api/staging` can read and write objects within granted scope  
> **Connection reference:** `connection://billing/invoice-api/staging/invoices`  
> **Status:** `ResourceProvisioned=True`; `AccessBound=True`; `PolicyVerified=True`  
> **Docs:** How to configure the SDK with workload identity

### Never Embed Long-Lived Credentials in Templates

A sample application can fetch connection details at runtime via an SDK or config service, authenticating with workload identity. Illustrative code:

~~~text
serviceIdentity = RuntimeIdentity.current()

connection = PlatformConnections.resolve(
    ref = "connection://billing/invoice-api/staging/invoices",
    identity = serviceIdentity
)

storageClient = ObjectStorageClient(
    endpoint = connection.endpoint,
    credentials = serviceIdentity.shortLivedCredentialsFor(connection)
)

storageClient.putObject("2026/12/invoice-001.pdf", content)
~~~

This is **conceptual pseudocode**, not a real SDK. In production systems, clients might receive endpoints via environment config while cloud SDKs fetch credentials automatically via workload identity. The core rule is **never copying access keys into YAML, images, Git repositories, logs, or the catalog**.

When an application runs multiple replicas, replicas can share a runtime principal per policy or use distinct principals per component. Access scope must be defined by workload/tenant/environment, never by node location or ephemeral IP address.

### When Permissions Are Still Propagating

If a bucket has been provisioned while the access policy has not yet propagated across all backends, status should show **BindingAccess** or `AccessBound=False`, along with retry policies and an operation link. Never issue an overly broad "temporary" credential just to force the application to work.

Readiness here means the resource exists, policies are applied, and access is verified within granted scope. It **does not automatically guarantee** that application business logic—such as invoice processing or transactions—is bug-free.

## 14. Integrating into Service Templates and Golden-Path Deployments

In an IDP, resource linking often begins at **service template** instantiation when creating a repository and extends through deployment.

A golden path can execute:

1. **Register service:** create stable service ID, verified owner, catalog entry, and links to repository/template.
2. **Create environment:** bind environment ID to service ID and select deployment profile.
3. **Provision runtime identity:** create the workload's runtime principal scoped to the environment.
4. **Request resources:** manifest declares capabilities and logical resource names.
5. **Bind access:** permissions are defined as explicit relationships between principal and resource.
6. **Publish connection references:** service templates/Helm charts/deployment manifests receive safe references.
7. **Deploy:** pipeline uses an automation identity with deploy permissions, distinct from the application's runtime permissions.
8. **Verify and update catalog:** resources, access, and deployments carry status and investigation links.

**Pipeline identity differs from workload identity.** A pipeline may need permission to update a Deployment without needing permission to read all invoices; the application needs read/write access to the bucket without needing permission to alter network policies. Merging those two principals creates excessive privilege scope.

### Versioning Templates Without Breaking Identity

Upgrading a template from `web-api@v2` to `web-api@v3` does not mean creating a new service ID. If only deployment manifests or CI pipelines change, resource references and access bindings can persist. If v3 alters workload identity structure, perform a controlled migration/rotation so permissions are neither dropped nor duplicated excessively long.

## 15. Lifecycle Changes: Rename, Move, Replace, and Delete

Correct linking at creation time is not enough. An IDP must maintain relationships throughout the service and resource lifecycle.

### 15.1. Renaming a Service or Repository

A display name may change from **invoice-api** to **billing-docs-api**. The IDP should preserve the stable internal ID, update aliases and catalog URLs, and alter external references only when necessary. If public logical URIs embed the old name, provide alias/redirect mechanisms or clear versioned migrations.

Never create a brand-new service and delete the old one merely because a repository was renamed; doing so easily loses owner history, resources, and permissions.

### 15.2. Transferring Ownership

When transferring a service from team `billing` to team `finance`:

- Verify transfer authority and acceptance by the target owner.
- Update catalog metadata, operational support routing, and cost center.
- Review user, pipeline, and workload permissions across both teams.
- Do not automatically transfer data or IAM permissions if doing so violates policy.
- Revoke legacy administrative permissions once no longer needed.
- Record audit logs of who transferred, why, and when.

**Transferring ownership does not automatically imply moving regions, accounts, or physical resources.** Those changes may require separate migration plans.

### 15.3. Replacing Resources

If storage moves to another backend, the logical reference can be preserved so applications avoid depending on physical names; however, **data migration and endpoint changes** must comply with the contract. Track `old physical locator`, `new locator`, sync state, cutover, and retention window for the old resource.

If a replacement cannot preserve semantics (e.g., failing retention or latency commitments), never claim the two backends are compatible merely because both are object storage.

### 15.4. Deleting an Environment

Retirement must follow dependency order. A workflow can:

1. Block new requests or mark the environment as `Deleting`.
2. Evaluate impact, ownership, retention, backups, and consumers.
3. Stop workloads/ingress per policy.
4. Revoke runtime access bindings and associated secrets/credential leases.
5. Retire compute, routes, and eligible resources.
6. Retain data resources per retention obligations if applicable.
7. Mark resources as `Retained`/`Deleting`/`Deleted` in inventory and catalog.
8. Publish `Deleted` only when lifecycle conditions are satisfied; keep audits/tombstones per policy.

If a bucket must be retained for another 90 days, compute can be deleted while keeping a **data resource record** with an owner and deletion schedule. Never let the catalog show a bucket as deleted while it still exists, nor leave old workload permissions active during retention without valid justification.

### 15.5. Orphaned Resources

A resource is considered a **suspected orphan** when no valid owner/service can be found in inventory, or relationships remain unreconciled. Never delete immediately simply because a tag is missing or a catalog entry is temporarily absent.

Safe cleanup workflow: classify the resource, inspect provider inventory, attempt to recover relationships from operations/audit logs, identify data policies, contact appropriate owners, and retire only through an approved process if needed.

## 16. Multi-Environment, Multi-Cluster, and Shared Resources

### One Service, Multiple Environments

The same `serviceRef` can have three environments. Each should have separate `environmentRef` values and independent runtime identities, for example:

~~~text
service://billing/invoice-api
  environment://billing/invoice-api/dev
    workload://billing/invoice-api/dev
    storage://billing/invoice-api/dev/invoices

  environment://billing/invoice-api/staging
    workload://billing/invoice-api/staging
    storage://billing/invoice-api/staging/invoices

  environment://billing/invoice-api/prod
    workload://billing/invoice-api/prod
    storage://billing/invoice-api/prod/invoices
~~~

This list is an **illustrative identity model**. Production must never read/write staging data or vice versa merely because they share a parent `serviceRef`.

### One Service, Multiple Clusters/Regions

A production service may run across multiple clusters or regions. Then `environmentRef` can map to multiple `deploymentRef` or `workloadInstanceRef` entries with corresponding runtime principals. The IDP must define whether identities live at the shared service level or per workload instance, and which permissions may be shared across instances.

For instance, a workload in `region-a` may require object storage inside `region-a`; granting read access to a `region-b` bucket may be restricted by data residency. Catalog relationships should reflect region and scope so developers do not misunderstand usage boundaries.

### Shared Resources

A managed database service may be owned by the platform team and serve multiple consumers. Appropriate model:

- **Owner:** `platform-data` or the database operations team.
- **Resource:** stable database `resourceRef`.
- **Consumers:** list of approved services/environments.
- **Bindings:** per-consumer principal and permission profile.
- **Deletion protection:** disallow deletion while bindings/consumers remain unless policy permits.

If one consumer deletes its environment, the IDP revokes only **that consumer's binding**. Never automatically delete a shared database just because one service stops using it.

## 17. Observability and Handling Linking Failures

A workflow may succeed at IaC provisioning yet fail at identity binding or catalog publication. Clear errors and independent statuses are essential.

| Situation | Status to Surface | Platform Action |
|---|---|---|
| `ServiceRef` does not exist | `SERVICE_NOT_FOUND` | Prompt registering the service or fixing the reference |
| User lacks permissions on service | `SERVICE_SCOPE_FORBIDDEN` | Halt before provisioning; direct to valid owner |
| Resource created but binding failed | `ACCESS_BINDING_FAILED` | Retain `resourceRef`/operation, retry safely, keep non-Ready |
| Workload principal not yet ready | `WORKLOAD_IDENTITY_PENDING` | Wait/create properly scoped identity; verify issuer |
| Catalog temporarily unavailable | `CATALOG_SYNC_PENDING` | Retain inventory; replay events/resync |
| Stale event arrives late | `STALE_EVENT_IGNORED` | Never overwrite a newer generation |
| Two resources share logical ID | `RESOURCE_ID_CONFLICT` | Block updates; investigate ownership and idempotency |
| Permissions remain after revocation | `ACCESS_REVOCATION_FAILED` | Alert at appropriate severity, retry, and escalate |
| Provider has resource with unverified owner | `RESOURCE_OWNERSHIP_UNRESOLVED` | Quarantine or candidate inventory; manual review |
| Storage retained after environment deletion | `RESOURCE_RETAINED` | Keep record, owner, retention deadline, and access protections |

### Distinguishing Three Observable States

- **Provisioning state:** was the physical resource created/updated successfully?
- **Access state:** does the principal hold exact permissions and does access actually work?
- **Catalog synchronization state:** are relationships and metadata published at the latest revision?

Do not collapse these three outcomes into a single boolean `success`. A resource can be usable even while the catalog projection lags, or the catalog may show an entry before access is ready. The UI must communicate accurately so users know whether to retry, check a runbook, or wait for sync.

### Telemetry and Logging

Every operation should carry a **correlation ID** across API, provisioner, identity controller, access controller, and catalog projector. Record:

- Stable service/environment/resource/binding references.
- Authenticated requester, owner team, and approval justification.
- Operation ID, desired generation, and observed generation.
- Backend implementation version, output normalization version.
- Policy decision, linked runtime principal, and access verification outcome.
- Event ID, projector version, sync timestamp, and retry count.

Restrict audit log read permissions. Never log tokens, private keys, secrets, or full IAM credentials just to ease debugging.

## 18. Testing Linking Contracts and Invariants

To ensure the catalog accurately reflects infrastructure, test **identity**, **authorization**, **actual state**, and **resilience under failure**.

### Test Matrix

| Scenario | Expected Outcome |
|---|---|
| Valid service/environment creation | Stable references generated and visible in catalog |
| Retrying provisioning with same request | No duplicate resources or relationship edges created |
| Changing display name/repository | Stable service ID and links remain intact |
| Requester uses another team's `serviceRef` | Rejected before provisioning |
| Client supplies `approvedBy` or runtime principal | Never treated as authoritative |
| Bucket created while access binding unapplied | Capability not yet marked Ready |
| Binding points to wrong environment | Rejected; no cross-environment access granted |
| Valid workload identity requests overly broad access | Policy restricts to allowed permission profile |
| Duplicate or out-of-order catalog events | Projector is idempotent; newer versions not overwritten |
| Catalog downtime post-provisioning | Inventory remains accurate; resync restores catalog |
| Resource modified out-of-band | Drift detected; compliance/conditions updated |
| Team owner transferred | Admin permissions, cost allocation, and audit updated safely |
| Deleting one consumer of a shared resource | Only that consumer's binding revoked; shared resource kept |
| Environment deleted while storage in retention | Storage marked Retained with owner preserved |
| Resource deletion completed | Catalog/inventory and runtime policies reflect revocation |
| Physical resource migrated | Logical reference and history handled per contract |

### Architectural Invariants to Uphold

1. **Every IDP-managed resource has a stable `resourceRef` and verified owner.**
2. **One `resourceRef` must not map simultaneously to two conflicting physical resources**, unless the contract specifies multi-target/migration mechanics.
3. **Never grant permissions solely from a service name string or client-edited catalog metadata.**
4. **A binding must have a verifiable source principal, target resource, permission profile, and scope.**
5. **Deleting an environment must trigger evaluation/revocation of related bindings**, even if data resources remain under retention.
6. **The catalog must not overwrite newer state generations with stale events.**
7. **Never publish Ready until mandatory resource and permission conditions are met.**
8. **All sensitive outputs are access-controlled and never broadcast through the catalog.**

Implement **unit tests** for schemas/refs/graphs and policies; **contract tests** for provisioner + normalizer + identity adapters; **integration tests** to verify real runtime access; and **failure-injection tests** for lost events, duplicates, stale generations, provider timeouts, and partial failures.

A high-value test uses an actual staging workload to attempt accessing production storage and verifies **denial**, while confirming the staging workload has proper access to staging storage. Merely seeing an IAM policy created does not prove the policy takes effect as intended.

## 19. Measuring Developer Experience and Operational Quality

Resource-linking quality should not be measured merely by how many entities are written to the catalog. Measure whether developers can **find, understand, and use resources** after requesting provisioning.

| Metric | Interpretation | Purpose |
|---|---|---|
| **Time to usable resource (p50/p95)** | From valid request to both resource and access binding reaching Ready | Evaluates actual time until users can consume it |
| **Catalog publication latency** | From inventory commit to relationships appearing in catalog | Detects projector/sync lag |
| **Resource-to-service linkage coverage** | Share of IDP-managed resources with valid service/environment/owner | Spots resources missing relationships |
| **Access binding success rate** | Share of valid bindings applied and verified successfully | Measures identity integration quality |
| **Orphan resource count/age** | Resources lacking verified owner or relationships past threshold | Improves cleanup and auditing |
| **Revocation latency** | From when access should end to backend revocation confirmation | Reduces lingering-permission risk |
| **Developer discovery success** | Users finding resources, owners, runbooks, and `connectionRef` without tickets | Measures catalog usefulness |
| **Manual support rate** | Share of requests needing platform engineers to hand over endpoints/permissions | Tracks self-service value |
| **Catalog accuracy** | Match rate across inventory, backend, and projection via sampling | Detects stale or wrong displays |
| **Developer satisfaction** | Feedback on finding resources, understanding access, and troubleshooting | Guides product improvements |

Separate **resource provisioning failure**, **access binding failure**, and **catalog projection delay**. Recording all three as "provisioning failed" hides root causes.

An illustrative internal target might be: for standard dev capabilities, **95% of eligible resources appear in the catalog within two minutes of inventory registration**. Actual numbers must reflect SLAs, event architecture, user needs, and real measurements; never treat this target as an industry standard.

## 20. Practical Scenario: Who Gets to Use a Shared Database?

In a hypothetical IDP, these entities exist:

- **team://data-platform** owns `resourceRef: database://shared/customer-profile`.
- **service://commerce/checkout-api** runs in `environment://commerce/checkout-api/staging`.
- **service://commerce/order-worker** runs in `environment://commerce/order-worker/prod`.
- `customer-profile` data is governed; the owning service allows eligible consumers to request **read-only** access.
- An engineer in `commerce` submits requests for both services to get database read access.

### Task

Design the flow from request to catalog and determine:

1. Which identities must be distinguished: requester, service, environment, runtime principal, resource owner, and provider resource?
2. If the requester is authorized to update `checkout-api` but lacks permission on `order-worker/prod`, which request proceeds?
3. Can read-only access be auto-granted to `checkout-api/staging` solely because it belongs to the same organization?
4. The resource owner permits read-only; why must the binding still check database/schema scope, identity, and network paths?
5. After `checkout-api/staging` is deleted, which relationships and permissions must be revoked? Should the shared database be deleted?
6. If Terraform creates the database successfully but the catalog projector loses connection, what status should users and the platform observe?
7. If the database migrates to another provider while still satisfying the contract, how should stable `resourceRef` and `physicalLocator` be managed?

### Solution Guidance

**On request authorization:** the Platform API must check the engineer's permissions on each source service/environment. The request for `order-worker/prod` is rejected if permissions are lacking; never execute simply because both belong to `commerce` or because the request fields look valid.

**On consumer authorization:** `data-platform`'s resource owner/policy must authorize `checkout-api/staging` for the `read-only` permission profile. The access binding should specify the **verified workload principal**, target database/schema, and validity/scope. A network policy may permit connectivity without being sufficient for database authorization.

**On the catalog:** record the database as owned by `data-platform`, and `checkout-api/staging` as a consumer once the binding is `Active`, linking to the right runbook and owner. When `checkout-api/staging` is deleted, revoke that consumer's binding and update the graph; **never delete the shared database** since it still belongs to its resource owner and may have other consumers.

**On eventual consistency:** if inventory shows the resource Ready and bindings verified while the catalog has not synced, display catalog status `Pending`/`Degraded` per contract, keep the operation ID, and replay/resync. Never create a second resource to "fix" a missing catalog entity.

**On migration:** preserve the logical `resourceRef` while product capabilities remain contract-compliant, record mapping versions and physical locator history, verify data/permissions/endpoints, and cut over only when compatibility conditions are met.

## 21. Acceptance Checklist for Provisioning, Identity, and Catalog Linking

- [ ] Services and environments have stable IDs; display names/repositories can change without breaking relationships.
- [ ] API checks requester permissions on the service/environment before provisioning resources.
- [ ] Every IDP-provisioned resource has a unique `resourceRef` and verified owner/team.
- [ ] Logical `resourceRef` is separated from physical provider IDs and remains traceable.
- [ ] Provisioner outputs are normalized under a versioned output contract.
- [ ] Access bindings use verified runtime principals, target resources, and least-privilege permission profiles.
- [ ] Permissions are never inferred from service names, owner tags, or untrusted catalog records.
- [ ] Staging and production have isolated identity/permission scopes to prevent unauthorized cross-environment access.
- [ ] Shared resources distinguish owners, consumers, and independent bindings.
- [ ] Resource provisioning, access binding, and catalog synchronization expose separate statuses/conditions.
- [ ] Ready is never returned before mandatory resource and permission conditions are met.
- [ ] Catalog maintains a graph of services, environments, resources, identities, bindings, and operations for discovery and tracing.
- [ ] Inventory/catalog sync is idempotent, versioned, resilient to duplicate/out-of-order events, and resyncable after failures.
- [ ] Connection references enforce access control; catalog never holds secrets or raw state.
- [ ] Rename, ownership transfer, migration, deletion, and retention have explicit relationship-update workflows.
- [ ] Upon environment deletion, access bindings are evaluated/revoked even when data resources remain retained.
- [ ] Orphaned resources are reconciled and reviewed before retirement; never deleted based on a single tag.
- [ ] Contract, integration, security, failure-injection tests, and live permission checks are in place.
- [ ] Telemetry, audits, runbooks, ownership, and metrics cover usability, catalog accuracy, and revocation.
- [ ] Results render consistently across portal, self-service API, CLI, and GitOps.

### Conclusion

**Linking provisioning outputs to service identity and the catalog** turns provisioned infrastructure into a usable, discoverable, and operable capability inside an Internal Developer Platform. A resource is not truly "developer-ready" until it is clear which service owns it, which workload may access it, where outputs live, and who is accountable across its lifecycle.

An IDP engineered as a product requires **durable identifiers, contracted output references, access bindings grounded in trusted runtime identities, synchronized catalog relationships, and verifiable status**. When those mechanisms work together, the service catalog, templates, and self-service API form a cohesive path—from developer intent to safely governed, traceable, modifiable, and retirable resources.
