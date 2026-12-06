# Designing Stable Identifiers and Relationships Between Platform Entities

In an **Internal Developer Platform (IDP)**, developers can create services from templates, request databases via self-service APIs, deploy to environments along golden paths, and find everything related in a service catalog. Those operations can only stay connected when the platform knows **which entity is which**, **what the relationships between them mean**, and **what must remain true after names, repositories, clusters, or configurations change**.

This lesson belongs to the **Resource Model** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. Its focus is designing **stable identifiers** and **typed relationships** across systems, services, software components, resources, and environments. These decisions directly affect APIs, the catalog, provisioning workflows, authorization, operations, and how developer experience is measured. This is a reference design for an internal IDP, not a mandatory format of Backstage, Kubernetes, or a specific cloud provider.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the differences between an **immutable ID**, **display name**, **slug**, **alias**, **revision**, and **instance ID**.
2. Choose uniqueness scopes, ID generation rules, and reference formats so entities do not lose identity when renamed or relocated.
3. Design **belongsTo**, **implementedBy**, **dependsOn/requires**, **deployedIn/provisionedIn**, and **bindsTo** relationships with clear direction and cardinality.
4. Propose constraints to prevent invalid references, disallowed cycles, duplicate resources, and cross-environment wiring.
5. Design APIs, state synchronization mechanisms, and safe rename/deletion workflows built on those identifiers and relationships.
6. Validate the model against concrete scenarios: retried requests, repository moves, cluster replacements, service splits, and resource retirement.

## 2. Why Are Names and Locations Not Enough as Identifiers?

Consider a platform with a **booking** service:

- The repository starts as <code>rental-app/booking</code>, and is later moved to <code>rental-platform/reservations</code>.
- The portal display name changes from “Booking API” to “Reservations API”.
- The staging workload moves from cluster <code>dev-east-1</code> to cluster <code>shared-staging</code>.
- The database is upgraded and reprovisioned with a new instance name.
- Multiple pipelines, dashboards, alerts, and policies still need to locate that exact same service.

If the system uses the repository URL, display name, or cluster name as the primary key, every change triggers cascading updates, and links are easily missed. Worse, creating a new entity with an old name can cause historical references to point to the wrong target.

**Design principle:** an entity's identity is determined by the **logical entity managed by the platform**, not its current location or human-facing label.

Suppose an ID is assigned once:

~~~text
Service ID:        8e03b2d6-a452-4c5a-951b-b25a4b7e10af  (unchanged)
Old display name:  Booking API
New display name:  Reservations API
Old slug:          booking
New slug:          reservations
Old repository:    rental-app/booking
New repository:    rental-platform/reservations
~~~

Relationship records continue pointing to the **unchanged service ID**. The old slug can be kept as an alias for redirects or compatibility handling. Thus, renaming does not create a brand-new service from a business standpoint.

### 2.1. Identifier Vocabulary

| Term | Meaning | Should it change? | Example |
| --- | --- | --- | --- |
| **Canonical ID** | Platform-issued entity identifier key | Usually no; never reused | <code>8e03b2d6-...</code> |
| **Slug** | Short, readable technical name used in URLs or manifests | Can change via workflow | <code>booking</code> |
| **Display name** | Human-facing UI label | Can change more freely | “Booking API” |
| **Namespace/tenant** | Isolation and governance scope for entities | Depends on ownership transfer strategy | <code>org-rental</code> |
| **Qualified reference** | Reference containing full scope and entity kind | Depends on which fields form the ref | <code>service:org-rental/booking</code> |
| **Alias** | Former reference name kept for lookup | Added on rename, retired per policy | <code>booking → reservations</code> |
| **Revision** | Version of a specification, source code, or artifact | Changes when content changes | commit SHA, artifact digest |
| **Instance ID** | Identifier of a specific provisioning/deployment instance | Kept stable across the instance lifecycle | staging database instance ID |

Do not confuse **revision** with **identity**: a service may have hundreds of revisions while remaining the same service. Conversely, the same image can run across multiple deployments with different identities and operational states.

## 3. Choosing Uniqueness Scopes and ID Generation Strategies

### 3.1. What Scope Must an ID Be Unique Within?

In an IDP, clearly define three levels:

- **Tenant/organization**: governance, isolation, and authorization boundary. Two tenants may both have the slug <code>booking</code>.
- **Entity kind**: <code>System</code>, <code>Service</code>, <code>Component</code>, <code>Resource</code>, <code>Environment</code>, along with instance kinds such as <code>Deployment</code> or <code>ResourceInstance</code>.
- **Entity ID**: a stable string/UUID assigned at registration time.

A common design: **the canonical ID is a globally unique UUID within the registry**, while the slug is unique by tuple <code>(tenant, kind, scope, slug)</code>. <code>scope</code> can be a parent system or parent service depending on the entity kind. Using UUIDs does not replace tenant-level permission checks; an ID is a means of identification, not proof of authorization.

Examples:

| Entity | Canonical ID (illustrative) | Human-readable lookup key |
| --- | --- | --- |
| Booking system | <code>71d6f5e0-589c-4d58-9283-61683922bb08</code> | <code>system:org-rental/rental-core</code> |
| Booking service | <code>8e03b2d6-a452-4c5a-951b-b25a4b7e10af</code> | <code>service:org-rental/booking</code> |
| Component booking-api | <code>f2470380-6416-4ff9-865a-a472b6e5a765</code> | <code>component:org-rental/booking-api</code> |
| Logical resource booking-db | <code>bcbe4ce7-4106-4cff-96ae-f5932f11faf3</code> | <code>resource:org-rental/booking-db</code> |
| Environment staging | <code>9d7bdb19-9687-4de8-bbd4-847d9d4a806e</code> | <code>environment:org-rental/staging</code> |

The UUIDs in the table are hypothetical data. They illustrate the **separation between immutable keys and readable references**, not a requirement to use this exact format.

### 3.2. UUID, ULID, Sequential ID, or Composite Key?

| ID generation approach | Strengths | Limitations to consider |
| --- | --- | --- |
| **Random UUID (usually UUIDv4)** | Minimal dependency on a central ID allocator; low collision risk when generated properly | Hard to read, storage/index overhead |
| **Time-ordered UUID (e.g., UUIDv7)** | Supports rough sorting by creation time, friendlier for certain indexes | Requires compliant library; do not use ID as business timestamp |
| **ULID** | Time-sortable, compact readable representation | Requires valid generation; monotonicity not guaranteed across all machines by default |
| **Sequential integer** | Easy to read, storage-efficient | Hard to allocate independently across regions; can leak entity counts |
| **Name-based composite key** | Easy to understand when reading manifests | Fragile references on rename, system move, or tenant transfer |

For an IDP with multiple APIs, pipelines, and asynchronous controllers, **an opaque, immutable, server-generated ID** is a useful default. UUIDv4, UUIDv7, or another format are all acceptable as long as conventions and tooling are consistent.

Do not embed **mutable attributes** such as team name, repository, cloud region, or current environment into the canonical ID. Prefixes can be used for observability convenience (e.g., <code>svc_</code>), but prefixes only aid visual identification and do not replace the <code>kind</code> field or schema validation.

### 3.3. Invariants to Protect

An **invariant** is a condition that must always hold true after every valid operation.

1. **IDs never change** over the entity's entire lifecycle; renaming does not create a new ID.
2. **Deleted IDs are never reused** for other entities, even after detailed records are purged.
3. **One ID points to exactly one entity kind**; do not turn a <code>Service</code> into an <code>Environment</code> by editing a field.
4. **Human-readable names are secondary lookup keys only**, with collision detection and rename history tracking.
5. **Every reference resolves to a specific entity**, never guessing among colliding strings.
6. **Tenant boundaries and access permissions** are verified before returning results or creating relationships.
7. **Do not treat IDs as secrets**; a URL containing an ID does not automatically grant access to callers.

For instances, IDs are tied to **an existence lifetime**: if a database is deleted and recreated, the new instance needs a new ID, even if it reuses the same slug and belongs to the same logical resource. This keeps incident logs and audit trails from accidentally conflating two separate provisioning events.

## 4. Designing References for Both Machines and Humans

A catalog record needs two ways of referencing to serve two contexts:

- **Canonical ID** for storing relationships, enforcing integrity, and making exact API calls.
- **Scoped name** for developers declaring intent in templates or manifests, when related entities do not yet have UUIDs or manifests need readability.

Illustrative configuration example:

~~~yaml
apiVersion: idp.example/v1
kind: Service
metadata:
  id: 8e03b2d6-a452-4c5a-951b-b25a4b7e10af # Registry-issued ID
  tenant: org-rental
  slug: booking
  displayName: Booking API
spec:
  systemRef:
    kind: System
    id: 71d6f5e0-589c-4d58-9283-61683922bb08
  ownerRef:
    kind: Team
    name: team-rentals
  componentRefs:
    - kind: Component
      id: f2470380-6416-4ff9-865a-a472b6e5a765
  resourceRefs:
    - kind: Resource
      id: bcbe4ce7-4106-4cff-96ae-f5932f11faf3
~~~

The schema above is a **reference contract only**. In a real system, the registry can assign <code>metadata.id</code> upon record creation; the initial template only submits <code>slug</code>, tenant, and parent reference. The system resolves them to IDs before persisting relationships. Developers should not arbitrarily assign IDs to system-owned entities.

### 4.1. Scoped Name Resolution Flow

Suppose the self-service API receives <code>service:org-rental/booking</code>. Resolution should proceed sequentially:

1. Authenticate the caller and verify the tenants they are authorized to access.
2. Parse kind, tenant, scope, and slug according to the published grammar.
3. Look up the active record; if it is an alias, locate the valid target and optionally report the current canonical name.
4. Check read or usage permissions on the target entity.
5. Return the canonical ID to persist the relationship; return a clear error if not found or ambiguous.

Never automatically “pick the first match” when names collide. The API should distinguish **not found**, **insufficient permissions**, **ambiguous reference**, and **deprecated/retired**, in line with policies to avoid leaking sensitive information via error messages.

### 4.2. Relationship to Environments and Instances

Keep these distinct:

- Logical <code>Resource</code>: requirement for an infrastructure capability, with a stable definition-level ID.
- <code>ResourceInstance</code>: specific provisioning instance, carrying a different ID, tied to an environment and provider.
- <code>Component</code>: definition of a software unit.
- <code>Deployment</code>: actual running deployment of a component in an environment.

For example, the <code>booking-db</code> resource can have two instances: one in staging, one in production. These two instances must not be uniquely identified solely by the string <code>booking-db</code>. Similarly, changing a deployment's image digest does not change the component's ID.

## 5. Typed Relationships: Structure of the Resource Model

A **typed relationship** is a directed edge connecting two entities with explicit semantics:

~~~text
source --[relationship type]--> target
~~~

Each relationship type should declare **source kind**, **target kind**, **direction**, **cardinality** (one or many), **lifecycle rules**, **tenant boundary**, and **create/modify permissions**. A generic field like <code>relatedTo: [...]</code> is only sufficient for displaying links; it cannot tell which relationships have impact during deployment or deletion.

### 5.1. Recommended Relationship Set

| Relationship (source → target) | Typical cardinality | Meaning and rules |
| --- | --- | --- |
| <code>Service → belongsTo → System</code> | Each service has one primary system | Determines ownership scope; cross-system dependencies are separate edges |
| <code>Service → implementedBy → Component</code> | One service may have multiple components | Do not infer “every container is a service” |
| <code>Service → dependsOn → Service</code> | Many-to-many | Describes functional dependencies, may cross systems |
| <code>Service → requires → Resource</code> | One-to-many or many-to-many | Expresses logical infrastructure needs; clarify shared resources |
| <code>ResourceInstance → instanceOf → Resource</code> | Many instances to one logical resource | Records provisioning origin |
| <code>ResourceInstance → provisionedIn → Environment</code> | An instance belongs to a designated operational scope | Multi-region or shared resources require more detailed scoping |
| <code>Deployment → instanceOf → Component</code> | Many deployments to one component | Separates logical software from running instances |
| <code>Deployment → deployedIn → Environment</code> | A deployment belongs to one logical environment | Do not infer cluster or region from the environment name |
| <code>Deployment → bindsTo → ResourceInstance</code> | Controlled many-to-many | Marks the actual instance consumed by a workload |
| <code>Service → ownedBy → Team</code> | One primary owner, optional supporting roles | Used for authorization, operations, and escalation |

These cardinalities are **initial design policies**, not universal truths for every organization. If a service genuinely spans multiple product groups, model a **primary system** and separate **contributes-to / consumed-by** relationships; do not use multiple “primary owners” to avoid accountability decisions.

### 5.2. Complete Graph Example

~~~mermaid
flowchart TD
  SYS["System: rental-core"] -->|"contains"| SVC["Service: booking"]
  TEAM["Team: team-rentals"] -->|"owns"| SVC
  SVC -->|"implementedBy"| API["Component: booking-api"]
  SVC -->|"requires"| DB["Resource: booking-db"]
  API -->|"hasDeployment"| DEP["Deployment: booking-api@staging"]
  DEP -->|"deployedIn"| ENV["Environment: staging"]
  DBI["ResourceInstance: booking-db@staging"] -->|"instanceOf"| DB
  DBI -->|"provisionedIn"| ENV
  DEP -->|"bindsTo"| DBI
~~~

The <code>contains</code> and <code>hasDeployment</code> labels in the diagram represent **reverse view directions** of <code>belongsTo</code> and <code>instanceOf</code>. In the storage layer, you can choose one canonical edge and compute the inverse at query time. Storing both directions is unnecessary and risks data drift.

### 5.3. Categorizing Relationships to Prevent Semantic Confusion

**Structural relationships:** <code>belongsTo</code>, <code>implementedBy</code>, <code>instanceOf</code>. They establish what level an entity belongs to and its scope.

**Dependency relationships:** <code>dependsOn</code>, <code>requires</code>. They indicate the blast radius when an entity degrades, fails, or stops providing its capability.

**Runtime binding relationships:** <code>deployedIn</code>, <code>provisionedIn</code>, <code>bindsTo</code>. They show which instances are running and which connections are currently applied.

**Governance relationships:** <code>ownedBy</code>, <code>operatedBy</code>, and <code>approvedBy</code> if needed. They support accountability, approvals, and policy enforcement.

Categorization lets the API distinguish which relationships are declared by developers, which are verified by controllers from actual state, and which may only be modified by governance teams.

## 6. Enforcing Cardinality, Scope, and Cycle Constraints

### 6.1. Entity Type Constraints

The API must reject edges with invalid entity kinds, for example:

- <code>Deployment → belongsTo → System</code> if <code>belongsTo</code> is restricted to service–system.
- <code>Service → deployedIn → Environment</code> if the model tracks deployment state at the component/deployment level.
- <code>Component → bindsTo → Resource</code> if <code>bindsTo</code> must point to a resource **instance**, not a logical resource.

Mistyped relationships may look harmless in a catalog UI while silently breaking authorization, impact queries, or deletion workflows.

### 6.2. Cardinality Constraints

Ask explicit questions:

- Does a service have **exactly one primary system**, or can it be unassigned during catalog onboarding?
- Can one component implement multiple services? If so, is it shared as a library or a workload?
- Can one deployment belong to two logical environments? If not, the API must forbid it.
- Can a shared resource instance be consumed by multiple deployments? If so, deprovisioning must check every binding.

**Optional** vs. **required** constraints should also tie to lifecycle states. For instance, a draft service might lack an owner initially; however, before allowing a production deployment, policy must require a valid owner.

### 6.3. Controlling Cycles in the Right Places

Do not apply a blanket “every relationship must form a DAG” rule across the entire graph:

- **Containment / parent–child relationships** generally must not contain cycles. A system cannot be its own ancestor in a hierarchy defined that way.
- **Service–service dependencies** can legitimately form cycles in reality, such as two services calling each other. The platform should **detect and warn** because cycles increase startup, deployment, and outage risks; banning them outright depends on architectural policy.
- **Runtime relationships** must prevent nonsensical self-bindings, references to deleted instances, or mismatched environments.

If the model allows nested systems, adding a parent–child edge must check for cycles across the **entire reachable subgraph**, not just the two submitted nodes.

### 6.4. Preventing Cross-Environment Wiring

Suppose deployment <code>booking-api@staging</code> requests a binding to <code>booking-db@production</code>. Even though both records have valid IDs, this may be prohibited.

Sample constraint:

~~~text
bindTo(deployment, resourceInstance) is valid only if:
- deployment and resourceInstance exist, and the caller is authorized to use them;
- resourceInstance matches the resource type declared by the workload;
- environments are compatible under organizational policy;
- resourceInstance is in a usable state;
- secrets and network permissions are provisioned through dedicated mechanisms;
- no quota or data-classification constraints are violated.
~~~

Org-wide resources may exist, such as a shared identity service. In those cases, model **permitted sharing scopes** explicitly rather than silently bypassing environment checks.

## 7. Example Representation of Relationships in Manifests

One design approach uses **separate edge records** to simplify history tracking, reverse queries, declaration source attribution, and resolution status.

~~~yaml
# Example custom schema, not a built-in Kubernetes CRD
apiVersion: idp.example/v1
kind: Relationship
metadata:
  id: 07478568-4525-48b0-894e-d7a6f701f8e8
  tenant: org-rental
spec:
  type: implementedBy
  from:
    kind: Service
    id: 8e03b2d6-a452-4c5a-951b-b25a4b7e10af
  to:
    kind: Component
    id: f2470380-6416-4ff9-865a-a472b6e5a765
  declaredBy: catalog-manifest
~~~

For relationships from a deployment to a resource instance, include a **verification source** and observed information:

~~~yaml
apiVersion: idp.example/v1
kind: ResourceBinding
metadata:
  id: 06bb27da-5708-4c92-adba-18b34b68a7c3
  tenant: org-rental
spec:
  deploymentRef:
    id: e0857eef-2df8-46e4-940a-5e26a1f83e1d
  resourceInstanceRef:
    id: 630b38ca-c28a-4b7c-a677-2d8b90385908
  purpose: primary-database
status:
  phase: Ready
  observedBy: platform-controller
  observedGeneration: 3
~~~

In this example, <code>status</code> is **controller-updated data**, not a directive for a developer to manually edit to “Ready”. Using <code>Relationship</code> for logical edges and <code>ResourceBinding</code> for runtime edges is one valid separation; what matters is consistent ID usage and clear write rules.

### 7.1. Do Edges Need Their Own IDs?

There are two valid choices:

1. **Edges identified by the triple** <code>(fromId, type, toId)</code>. Suitable for simple relationships, preventing duplicates, and having no independent lifecycle.
2. **Edges with their own ID**. Suitable when bindings need approvals, state, audits, history, or multiple edges between the same source/target for different purposes.

If using dedicated IDs, still enforce an appropriate unique constraint (e.g., <code>tenant + from + type + to + purpose</code>) to avoid creating duplicate bindings on API retries. Do not allow two functionally identical edges simply because they have different UUIDs.

### 7.2. A Link Does Not Equal Control

A <code>Service → requires → Resource</code> edge describes a **requirement**. It does not prove the resource has been created.

A <code>Deployment → bindsTo → ResourceInstance</code> edge may reflect either a **binding request** or an **applied binding**. The API must distinguish between those two states, or use fields such as <code>desired</code>/<code>observed</code>. Never treat a simple relationship edge as proof that connection permissions have been successfully provisioned.

## 8. Database Storage: Integrity Before Query Speed

For a registry backed by a relational database, you can start with two tables: **entity** and **relationship**. Simplified PostgreSQL example:

~~~sql
CREATE TABLE idp_entity (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    kind TEXT NOT NULL,
    slug TEXT NOT NULL,
    display_name TEXT NOT NULL,
    deleted_at TIMESTAMPTZ,
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, kind, slug)
);

CREATE TABLE idp_relation (
    tenant_id UUID NOT NULL,
    from_id UUID NOT NULL,
    relation_type TEXT NOT NULL,
    to_id UUID NOT NULL,
    PRIMARY KEY (tenant_id, from_id, relation_type, to_id),
    FOREIGN KEY (tenant_id, from_id)
        REFERENCES idp_entity (tenant_id, id),
    FOREIGN KEY (tenant_id, to_id)
        REFERENCES idp_entity (tenant_id, id),
    CHECK (from_id <> to_id)
);
~~~

This is a **minimal sketch**, not a full production migration. It demonstrates two verifiable constraints:

- Both source and target references must exist within the same tenant. If an organization allows cross-tenant relationships, a dedicated cross-tenant authorization model is required.
- Identical edge tuples cannot be inserted twice. Edges with lifecycles, attributes, or distinct purposes may need a richer structure.

Other invariants **are not guaranteed by this SQL snippet** and must be enforced via constraints, transactions, or business logic: valid source/target kinds; one-to-one or one-to-many cardinalities; cycle detection; environment compatibility checks; access control; slug/alias history; soft deletes; and resource-sharing rules.

Depending on traffic, you can add an index on <code>(tenant_id, to_id, relation_type)</code> to speed up queries for **entities depending on X**, since the primary key already optimizes lookups by <code>from_id</code>. As the system scales, graph projections or search indexes can be built from the source data; sync lag must be handled while preserving the source of truth for each field.

### 8.1. Is Storing Reverse Edges Necessary?

Usually not. If <code>Service A → dependsOn → Service B</code>, the system can query in reverse to find services impacted when B fails. Writing an additional independent <code>B → dependedOnBy → A</code> edge risks the two sides drifting out of sync during updates.

Reverse edges should be a **query convention** or an automatically generated projection. If the product truly requires storing bidirectional edges, updates must be atomic or backed by clear reconciliation.

## 9. Self-Service API: Resolving IDs, Preventing Duplicates, and Protecting Operations

Proper identity must flow throughout the API lifecycle. Example service creation flow:

~~~mermaid
sequenceDiagram
  actor Dev as Developer
  participant API as Self-service API
  participant Registry as Entity Registry
  participant Policy as Policy Engine
  participant Worker as Platform Controller
  Dev->>API: Create service booking + request key
  API->>Policy: Check tenant, owner, template
  Policy-->>API: Allowed
  API->>Registry: Create entity and check slug
  Registry-->>API: Stable serviceId
  API-->>Dev: serviceId + operationId
  API->>Worker: Request provisioning by serviceId
  Worker-->>Registry: Record instance/binding and observed status
  Dev->>API: Query status by ID
  API-->>Dev: Spec and progress from authoritative source
~~~

### 9.1. Entity Creation Must Be Idempotent

On network failures, users or CI pipelines may retry the same request. If the server issues a new ID on every attempt, the portal can end up with two logical services or two provisioned databases.

A reference API contract:

~~~http
POST /api/v1/services
Idempotency-Key: create-booking-team-rentals-001
Content-Type: application/json

{
  "tenant": "org-rental",
  "slug": "booking",
  "displayName": "Booking API",
  "systemRef": "system:org-rental/rental-core",
  "ownerRef": "team:org-rental/team-rentals",
  "template": "http-service"
}
~~~

The server should:

1. Verify the caller and service creation rules within the tenant.
2. Record the idempotency key scoped by **appropriate caller context/scope** along with a fingerprint of the request payload.
3. For the same key and same payload, return the **same logical result** or the same operation ID.
4. For the same key with a different payload, return a conflict error; never silently create a second entity.
5. Enforce slug uniqueness via data-store constraints, not just pre-write checks.

The returned ID/operation ID must be sufficient for clients to continue tracking. If infrastructure work is asynchronous, the response can be **202 Accepted** with an operation ID; if only creating a synchronous catalog entity, a successful response can be **201 Created**. Avoid promising that resources are ready immediately upon acceptance.

### 9.2. Updating and Deploying by Stable ID

Example API:

~~~http
PATCH /api/v1/services/8e03b2d6-a452-4c5a-951b-b25a4b7e10af
If-Match: "generation-7"
Content-Type: application/json

{
  "displayName": "Reservations API",
  "slug": "reservations"
}
~~~

The <code>If-Match</code> condition illustrates **optimistic concurrency** to prevent two concurrent edits from overwriting each other. On rename, the server keeps the ID and manages aliases. ID-based URLs avoid slug coupling, while friendly URLs can redirect to the canonical path.

For deployments, the API accepts **component ID**, **environment ID**, **artifact digest**, and deployment configuration. It should not guess that “production is the cluster named prod”. The controller resolves the environment to its configured infrastructure and corresponding policies.

### 9.3. Access Control Anchored to Relationships

A plausible policy: developers on the service's owning team can request deployments to staging, whereas production requires an additional role or approval workflow.

To evaluate this, the platform must resolve:

~~~text
User -> belongsTo Team
Service -> ownedBy Team
Component -> implementedBy (Service in reverse)
Deployment -> instanceOf Component
Deployment -> deployedIn Environment
Environment -> policyProfile
~~~

The existence of a relationship **does not automatically grant permission**. Policies must evaluate caller identity, role, tenant, action, environment, and entity attributes. In particular, a caller knowing another resource's ID does not entitle them to read its secrets or create bindings to it.

## 10. Renaming, Transferring Ownership, and Changing Infrastructure While Preserving History

### 10.1. Controlled Renames

Suppose <code>booking</code> changes its slug to <code>reservations</code>:

1. A user requests a rename on the service ID.
2. The registry checks permissions, the new slug, and any reserved names/aliases.
3. The registry updates the slug while keeping the ID, foreign keys, and ID-based relationships intact.
4. The old name can become an alias with creation timestamp, usage status, and expiration policy.
5. The portal, API, and search return the current canonical name; logs may retain the name at event time for traceability.

**Risk:** if an old slug is reused for a new entity too soon, links in old docs or scripts will point to the wrong target. Therefore, enforce a **no-alias-reuse** policy or an adequate reservation window, along with clear redirect rules.

### 10.2. Transferring Team or System

Changing the owner updates a **governance relationship** on the same service ID. Changing the primary system updates a **structural relationship** on the same service ID. Both may require approvals and audit logs to track before/after accountability.

Do not treat an ownership transfer as creating a new service, as that severs deployment history, operational metrics, and cost records. Only when genuinely **splitting one service into two distinct capabilities** should you mint a new logical ID for the new service and optionally model predecessor/successor relationships for traceability.

### 10.3. Replacing Clusters or Reprovisioning Resource Instances

If the staging environment moves clusters, the **environment ID** stays the same as long as the environment's purpose and policies remain unchanged. Relocated deployments receive new runtime details and instance records depending on the model, while the component ID remains intact.

If a database is recreated from backup after the old instance is destroyed:

- The **logical Resource ID** can remain unchanged because the business requirement is unchanged.
- The **ResourceInstance ID** must be new because this is a separate provisioning event.
- Bindings must transition from the old instance to the new instance through a controlled workflow.
- Audit logs preserve the historical relationship, transition timestamp, and status of both instances.

This is especially critical during incident investigations or MTTR calculations, where dashboards must distinguish “same service” from “same database instance”.

## 11. Safe Deletion and Lifecycle Management

Deleting an entity from the catalog can have far greater impact than removing a single row. Define each action clearly:

- **Archive/retire**: the entity accepts no new operations, while preserving its ID, historical relationships, and required documentation.
- **Deprecate**: the entity remains active but includes a migration notice and planned end-of-support date.
- **Delete logical entity**: stop managing the definition; must check dependencies, bindings, and data retention requirements.
- **Deprovision runtime instance**: destroy the actual infrastructure resource; requires appropriate backup, retention, and approval policies.

A resource instance deletion flow should check **reverse dependencies**:

~~~mermaid
flowchart TD
    REQ["Request to delete database instance"] --> FETCH["Query bindings pointing to instance"]
    FETCH --> HAS{"Active consumers remaining?"}
    HAS -->|"Yes"| BLOCK["Block or require consumer migration"]
    HAS -->|"No"| POLICY["Check retention, backup, permissions"]
    POLICY --> OK{"Conditions met?"}
    OK -->|"No"| REJECT["Return reason and required steps"]
    OK -->|"Yes"| DELETE["Deprovision asynchronously"]
    DELETE --> AUDIT["Record tombstone, audit, and final status"]
~~~

Never apply unconditional **cascade delete** from a service down to its database: resources may be shared, hold retained data, or serve other workloads. When active dependencies exist, the API must require resolving them first or produce an explicit migration plan.

A **tombstone** is a minimal record marking that an ID previously existed and is no longer active, preventing reuse, supporting audits, and returning clear errors for stale references. How long data is retained must comply with organizational retention and privacy policies; it does not mean keeping every detailed field forever.

## 12. Syncing Data Between the Catalog and Live Systems

IDPs typically integrate Git, CI/CD, Kubernetes, cloud providers, IAM, observability, and cost management. Each system has its own IDs. Maintaining a **mapping table** connects internal IDs to external IDs:

| IDP ID | Source system | External ID | Meaning |
| --- | --- | --- | --- |
| <code>componentId</code> | Git provider | Repository ID + component path | Locate source code and pipelines |
| <code>deploymentId</code> | Delivery controller | Workload UID / rollout ID | Receive deployment status |
| <code>resourceInstanceId</code> | Cloud provider | Provider resource ID | Verify provisioning and cost |
| <code>environmentId</code> | Platform config | Cluster/namespace/account mapping | Select target infrastructure under policy |

These mappings can be one-to-many and evolve over time. For instance, one environment may span multiple clusters; one component may have multiple pipelines; one logical deployment may have multiple replicas or rollout revisions.

### 12.1. Desired State and Observed State

Separate:

- **Desired state**: accepted declaration, e.g., a logical resource needing PostgreSQL, 14-day retention, and the staging environment.
- **Observed state**: controller-reported facts on which instance exists, in which scope, with which configuration, and whether it is ready.
- **Condition**: reasons why convergence is incomplete, such as <code>PendingQuota</code>, <code>Provisioning</code>, <code>Ready</code>, or <code>Failed</code>.

Do not treat the existence of an edge in the catalog as definitive proof that a runtime connection is working. Integrated systems have lag; record the **observation source**, **check timestamp**, **generation/revision**, and staleness indicators.

### 12.2. Asynchronous Sync Without Breaking References

A self-service request can span multiple steps: the registry saves the entity, an infrastructure workflow receives the job, the provider returns an instance ID, a controller writes the binding, and delivery deploys the workload. If a service loses connectivity mid-flight, the system must handle retries safely.

Typical safeguards:

1. **ID/operation ID generated once** and propagated across the entire workflow.
2. **Idempotency key** prevents duplicate creation of the same logical entity.
3. **Outbox or reliable event delivery** ensures tasks are dispatched only after data transactions commit.
4. **Reconciliation controllers** compare desired with observed state and retry safely on transient errors.
5. **Entity version/generation** discards stale observations that do not belong to the current request.
6. **Events with ID, timestamp, and correlation ID** link audits, state transitions, and operation history.

Not everything must be built on day one. However, the ID and relationship model should be stable enough to add these mechanisms without renaming entities later.

## 13. Validating Model Quality Through Queries

A sound design must support both forward and reverse queries:

| Practical question | Relationship query required | Action enabled |
| --- | --- | --- |
| “Which system does this service belong to?” | <code>Service → belongsTo → System</code> | Catalog navigation and scope identification |
| “Which components make up this service?” | <code>Service → implementedBy → Component</code> | Locate repositories, builds, and pipelines |
| “If this queue fails, which services are affected?” | Reverse query on <code>requires</code> and bindings | Incident impact assessment |
| “Which revision is running in staging?” | <code>Environment ← deployedIn ← Deployment → instanceOf → Component</code> | Deployment tracking |
| “Can this database be deleted yet?” | Reverse query on <code>bindsTo</code> plus owner/policy | Prevent disruptive deletions |
| “Will renaming the service break links?” | Relationships reference canonical IDs | Safe renaming |
| “Who can provision resources in production?” | Owner/Team + Environment policy + action | Authorization and approvals |

If a catalog only contains loose descriptive fields without canonical IDs and typed relationships, answers may be accurate only at creation time and break once renames or infrastructure moves occur.

### 13.1. Technical Checklist Before Exposing the API to Developers

- [ ] Canonical IDs are issued once, immutable, and never reused.
- [ ] Tenant/scope boundaries and slug uniqueness rules are enforced.
- [ ] Every relationship declares source/target kinds, direction, cardinality, and write permissions.
- [ ] The API resolves human-readable refs to IDs and rejects ambiguous refs.
- [ ] Structural relationships prevent cycles, and runtime bindings prevent cross-environment wiring.
- [ ] Mechanisms exist to prevent retried requests from creating duplicate entities.
- [ ] Renames preserve IDs; old names follow an alias policy.
- [ ] Deletions verify all reverse relationships and retention policies.
- [ ] Actual state includes observation source and timestamp; users cannot self-mark Ready.
- [ ] Queries for operations, authorization, and cost attribution work in both directions.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using display name as primary key | Renaming breaks pipelines, dashboards, and links | Immutable IDs; displayName is metadata |
| Using repository URL as service ID | Moving Git organizations makes the service “disappear” | Repository is a link on the component |
| Merging logical resource and instance | Cannot distinguish staging, production, or reprovisioned databases | Separate IDs for definition and instance |
| Assuming environment equals namespace | Changing clusters or spanning regions breaks identity | Environment is a logical entity mapped to infrastructure |
| Using a generic <code>relatedTo</code> edge for everything | Cannot evaluate dependencies, permissions, or deletion impact | Typed relationships with explicit rules |
| Storing user-editable forward and reverse edges | Both sides drift out of sync after updates | One canonical edge, reverse computed at query time |
| Allowing callers to set <code>Ready</code> | Catalog state diverges from infrastructure | Controllers write observed state |
| Omitting tenant constraints on foreign keys | Risk of cross-scope references | Enforce tenant checks in data, API, and policy |
| Issuing a new ID on every retried request | Creates duplicate services or databases | Idempotency keys and unique constraints |
| Cascade-deleting all dependent resources | Can wipe shared resources or retained data | Check reverse dependencies, retention, and approvals |
| Reusing an old slug immediately after rename | Old scripts may target the wrong entity | Aliases, tombstones, and reservation policies |

## 15. Practice: Designing a Registry for the Booking Capability

**Scenario:** a development group manages a system named <code>rental-core</code>. The <code>booking</code> service has two components, <code>booking-api</code> and <code>booking-worker</code>; both use a queue, while only the API uses PostgreSQL. The team wants to self-provision a staging database, deploy the API, and later rename the service to <code>reservations</code>. A month later, the staging environment is moved to a new cluster while the production database remains unchanged.

### 15.1. Tasks

1. Assign **canonical IDs** for the system, service, two components, PostgreSQL resource, queue resource, and staging environment. Specify slugs and scopes.
2. Declare the typed edges across the system, service, components, and logical resources. Indicate which cardinalities must be enforced.
3. Add a deployment of <code>booking-api</code> in staging and a staging PostgreSQL instance. Connect the <code>instanceOf</code>, <code>deployedIn</code>, <code>provisionedIn</code>, and <code>bindsTo</code> edges.
4. Write validation conditions so a staging deployment **cannot** accidentally bind to the production database.
5. Describe which IDs/relationships stay intact when renaming the service and moving staging to a new cluster; which instances need new IDs if reprovisioned?
6. Explain how to handle a client retrying a database creation request after a dropped connection.
7. List the reverse queries an operator must run before deleting a shared queue.

### 15.2. Reference Solution

- **Logical identities:** issue IDs for <code>rental-core</code>, <code>booking</code>, each component, each resource, and <code>staging</code>. Use IDs for internal relationships while keeping slugs for manifests and search.
- **Structural relationships:** <code>booking belongsTo rental-core</code>; <code>booking implementedBy booking-api</code> and <code>booking-worker</code>. Components belonging to a service must be tracked consistently under governance conventions.
- **Dependencies:** <code>booking requires booking-db</code> and <code>booking requires booking-queue</code>. If only the API uses the database, component-level dependency edges can be added; choose one clear query model rather than maintaining two out-of-sync records.
- **Runtime:** the staging API deployment has its own ID and edges to the component and environment; the staging resource instance has a distinct ID from the logical resource, with edges to the resource and environment; the binding links the two matching instances.
- **Guardrails:** policy checks tenant, owner, resource type, environment, classification, and permissions before admitting a binding.
- **Rename:** update slug <code>booking</code> to <code>reservations</code> while keeping the service ID; retain the old alias and all ID-based relationships. Moving clusters updates the environment's runtime/mapping without changing the environment ID as long as the logical scope stays the same.
- **Reprovision:** the new PostgreSQL instance gets a new ID; logical resource <code>booking-db</code> keeps its ID; bindings transition from old to new via a safe workflow while preserving history.
- **Retry:** return the same operation ID or created entity for the same idempotency key; never provision a second database.
- **Deleting the queue:** locate all consuming deployments/services, check retention policies, owners, and cutover plans before deprovisioning.

### 15.3. Self-Check Questions

**Question 1.** A service is renamed, yet the API still returns the same ID. How does this help?  
**Answer:** Relationships, audits, metrics, and references retain identity across renames.

**Question 2.** Can one ID be used for a logical resource and both dev/production database instances?  
**Answer:** No. The logical resource describes the requirement; each instance needs its own ID to distinguish infrastructure, state, and history.

**Question 3.** Does <code>A dependsOn B</code> mean B belongs to the same system as A?  
**Answer:** No. Dependency and ownership/membership are separate concepts.

**Question 4.** Why is knowing a resource instance ID insufficient to create a binding?  
**Answer:** Permissions, tenant, resource type, environment, status, and policies must also be checked.

**Question 5.** When a connection drops after a service creation call, what enables safe client retries?  
**Answer:** An idempotency key bound to the request payload, unique constraints, and a queryable operation ID.

**Question 6.** A service depends on two other services in a cycle. Must the catalog reject saving it?  
**Answer:** Not by default. Relationship types must be distinguished; ownership structures generally forbid cycles, whereas runtime dependencies require warnings and architectural policy checks.

## 16. Summary

**Stable identifiers** ensure every IDP entity preserves its identity when names, repositories, deployment environments, or underlying infrastructure change. **Typed relationships** turn a catalog into a queryable, verifiable model: knowing who owns a service, which components implement a capability, which resources a service needs, where workloads run, and which instances are actually bound.

Combining immutable IDs, scoped references, cardinality constraints, access checks, idempotency, desired/observed synchronization, and safe deletion lifecycles gives the platform a solid foundation for a consistent **service catalog**, **templates**, **self-service APIs**, and **golden paths**. Developers no longer need to understand the entire infrastructure topology just to create a service, request resources, and deploy; meanwhile, the platform team maintains protective guardrails, operability, and reliable data for measuring developer experience.
