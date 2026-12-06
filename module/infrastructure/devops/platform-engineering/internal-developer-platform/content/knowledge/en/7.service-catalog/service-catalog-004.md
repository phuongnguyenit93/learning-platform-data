# Modeling Dependencies Across Applications, APIs, and Infrastructure Resources

## Learning Objectives

After this lesson, you will be able to:

1. Explain why a software catalog needs a **directed dependency graph** rather than just a list of applications or repositories.
2. Distinguish the entities **Component, API, Resource, System, Group** and the relationships **dependsOn, providesApi, consumesApi, partOf, ownedBy**.
3. Design representations for application-to-application, application-to-API, and application-to-resource dependencies, including dependency direction and environment context.
4. Declare catalog examples using the Backstage model, distinguishing user-declared relationships from data auto-discovered via integrations and telemetry.
5. Use the graph to find owners, perform change impact analysis, handle incidents, build guardrails, and measure the reliability of an Internal Developer Platform (IDP).

## 1. The Problem: Knowing Which Services Exist Is Not Enough to Understand the System

Suppose an e-commerce system has:

- **web-checkout**: customer UI for confirming orders.
- **checkout-api**: application handling order creation requests.
- **pricing-api**: application calculating prices and discounts.
- **checkout-public-api**: HTTP API contract between `web-checkout` and `checkout-api`.
- **orders-db**: database storing orders.

A list of these names tells you what components exist in the organization, yet fails to answer: In which direction does `checkout-api` call `pricing-api`? Which application provides which API? If `orders-db`'s schema changes, which services are at risk of impact? Who handles errors in `pricing-api` and which teams must be notified?

A **software catalog with a dependency model** adds well-defined relationships to every entity. Developers can trace relationships to understand boundaries, operations can scope investigations, and the platform can attach policy checks to service creation, resource provisioning, and deployment journeys.

This topic belongs to the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module: designing an Internal Developer Platform as an **internal product**, supporting templates, self-service APIs, golden paths, guardrails, and developer experience. The dependency graph is the shared knowledge layer enabling those capabilities to act on the right components in the right context.

**Key limitation:** The catalog describes relationships that have been declared or discovered. It is not automatically a complete real-time map of every network call, data flow, or health state.

## 2. The Dependency Graph: Nodes, Edges, and Direction

A catalog can be modeled as a graph:

- **Nodes (vertices):** entities with a stable identifier, kind, metadata, and links to information sources.
- **Edges:** relationships with a **type** and **direction**, e.g., component A depends on component B.
- **Context:** evidence source, observation timestamp, applicable environment, verification state, and extra info when needed.

Compact representation:

~~~text
Component checkout-api --dependsOn--> Component pricing-api
Component checkout-api --dependsOn--> Resource  orders-db
Component checkout-api --providesApi--> API checkout-public-api
Component web-checkout --consumesApi--> API checkout-public-api
Component checkout-api --ownedBy--> Group checkout-team
Component checkout-api --partOf--> System commerce
~~~

One convention must be strictly agreed upon: **A dependsOn B means A needs B to perform part of A's behavior**, not that B needs A. Consequently:

- Traversing **forward** along `dependsOn` from A finds A's dependencies.
- Traversing **backward** along `dependsOn` from B finds entities **declared as depending on B**—that is, candidates affected when B fails or changes.

For example, `checkout-api → orders-db`: an `orders-db` outage can cause errors in `checkout-api`; one cannot conclude every `checkout-api` error is caused by `orders-db`.

~~~mermaid
flowchart LR
    W["Component: web-checkout"] -->|consumesApi| A["API: checkout-public-api"]
    C["Component: checkout-api"] -->|providesApi| A
    C -->|dependsOn| P["Component: pricing-api"]
    C -->|dependsOn| D["Resource: orders-db"]
    C -->|ownedBy| T["Group: checkout-team"]
    C -->|partOf| S["System: commerce"]
~~~

In the diagram above, **web-checkout consumes the API provided by checkout-api**. This allows **inferring** a consumer–provider relationship via the API, but does not automatically imply a direct `dependsOn` edge exists from `web-checkout` to `checkout-api`. When analyzing dependencies, inference rules and confidence levels must be stated explicitly.

## 3. Choosing the Right Entity Kinds

| Entity | What Does It Represent? | Examples | Pitfalls to Avoid |
|---|---|---|---|
| **Component** | A software unit with clear development/operational responsibility | `checkout-api`, `web-checkout`, `pricing-worker` | Equating every Pod with a Component |
| **API** | Communication contract: HTTP, gRPC, events, etc. | `checkout-public-api` | Treating an API merely as a running hostname |
| **Resource** | Infrastructure or data resource used by software | `orders-db`, `payment-queue`, `object-storage` | Putting connection passwords into the catalog |
| **System** | Collection of parts forming a technical/business capability | `commerce` | Treating a system as a deployment |
| **Domain** | Scope encompassing one or more systems | `sales` | Modeling business groupings as runtime call edges |
| **Group/User** | Owner and point of accountability | `checkout-team` | Inferring owner from the last committer |

In Backstage, these are standard entity kinds, though a company may use a custom schema. What matters is **defining entities that are stable and intuitive for users**.

### 3.1. Component as a Boundary of Responsibility

One monorepo may contain multiple Components because the software pieces have distinct lifecycles and responsibilities. Conversely, one Component may deploy as multiple workloads or versions across dev, staging, and production. Catalog identity should tie to the **logical component**; runtime details are environment-specific observations, not a reason to multiply components endlessly.

### 3.2. API as a Contract, Not Just an Endpoint Address

An API describes what one party **commits to provide** and another **is permitted to consume**. Separating API into its own entity helps:

- Find all declared consumers when modifying an endpoint or schema.
- Link to OpenAPI/AsyncAPI specs, version compatibility docs, and deprecation plans.
- Distinguish the **providing service** from the **many consuming clients**.
- Express dependencies via contracts even when the provider changes deployment architecture.

A URL may vary by environment while the logical API contract keeps a stable name. Therefore, API metadata and runtime endpoints should be managed separately.

### 3.3. Resource as Infrastructure Used by Components

A Resource can be a database, queue, topic, bucket, cache, or other platform resource. You do not need an entity for every low-level infrastructure object; choose **granularity suited to navigation, ownership, change analysis, and policy needs**.

For instance, a shared PostgreSQL cluster might host multiple logical databases. If teams manage schemas independently, the resource should identify the logical database/schema or relevant access boundary; do not attach every service to a generic "shared PostgreSQL" node and draw wrong blast-radius conclusions.

## 4. Classifying Relationships to Avoid Ambiguous Graphs

| Relationship | Example | Meaning | Do Not Infer |
|---|---|---|---|
| **dependsOn** | `checkout-api → pricing-api` | Checkout declares it needs the pricing service | Every request calls pricing; pricing failure totally stops checkout |
| **dependsOn** | `checkout-api → orders-db` | Component uses the database | Every table is used; database can be safely deleted if unused |
| **providesApi** | `checkout-api → checkout-public-api` | Component provides the API contract | All instances serve every version |
| **consumesApi** | `web-checkout → checkout-public-api` | Component uses the API contract | Full production endpoints/traffic are known |
| **partOf** | `checkout-api → commerce` | Component belongs to the system | This is a network call path or runtime dependency |
| **ownedBy** | `checkout-api → checkout-team` | Team responsible for maintenance | That team owns all infrastructure the component uses |

Some questions require attributes beyond the relation name:

- **Dependency kind:** synchronous HTTP/gRPC, asynchronous events, database access, build-time, runtime, or operational.
- **Criticality:** hard dependency (cannot function without it) or optional/degraded dependency (has fallback).
- **Environment:** staging only, production only, or all environments.
- **Contract and version:** API v1/v2, topic schema, database schema.
- **Data path:** direct call vs. via gateway, queue, proxy; producer vs. consumer.

These are extended metadata or integration data **depending on the implementation**; not all are standard fields in the Backstage model. Store only attributes that genuinely clarify decisions, avoiding excessive fields nobody can maintain.

### 4.1. Direct vs. Transitive Dependencies

Suppose **web-checkout → checkout API → checkout-api → pricing-api**. `web-checkout` may be indirectly affected if `pricing-api` fails. However, the actual impact depends on how `checkout-api` handles errors, caching, retries, circuit breakers, and fallbacks.

Therefore, impact analysis must distinguish:

1. **Declared direct dependencies:** edges directly declared by owners.
2. **Inferred dependencies:** edges deduced from API consumer/provider, configs, and other relationships.
3. **Observed dependencies:** edges derived from telemetry or runtime tools within a time window.
4. **Transitive candidates:** nodes reachable by traversing backward from a changed component—**only candidates to verify**, not a guaranteed failure list.

### 4.2. Dependency ≠ Ownership ≠ Directory Structure

Two services in the same system or owned by the same team do not necessarily call each other. Sharing a repository does not prove a runtime dependency. A database owned by the infrastructure team does not mean all services using it are owned by the infrastructure team.

When building the graph, keep relationship types independent so search, scorecards, and impact analysis do not misinterpret them.

## 5. Metadata Contract for Dependency Relationships

An edge containing only source and target suffices to draw a diagram, but is not reliable enough for operations. For important relationships, consider:

| Metadata | Role | Example Value |
|---|---|---|
| Source entity ref | Who depends/provides/consumes | `component:default/checkout-api` |
| Relation type | Direction and semantics | `dependsOn` |
| Target entity ref | Target of the relation | `resource:default/orders-db` |
| Scope | Environment or applicability scope | `production / region-a` |
| Dependency mode | Hard requirement or has fallback | `hard / optional` |
| Interaction | Communication channel | `SQL`, `HTTP`, `gRPC`, `publish event` |
| Contract/version | Relevant contract | `checkout-public-api v1` |
| Source of evidence | Where the relation came from | `catalog descriptor`, `trace`, `IaC` |
| Verified/observed time | Freshness | `2026-12-01T08:00:00Z` |
| Owner or verifier | Who confirmed it | `checkout-team` |
| State | Confirmed, inferred, needs review | `verified / inferred / stale` |

Not every catalog has a built-in place on entity relations to store all these fields. You can keep an **extended relationship schema in a graph store or integration**, syncing only core relationships into the catalog. Publish mapping rules so meaning is not lost in translation.

### Naming and Identifier Rules

In Backstage, full entity references take the form **kind:namespace/name**. Examples:

~~~text
component:default/checkout-api
component:default/pricing-api
api:default/checkout-public-api
resource:default/orders-db
group:default/checkout-team
system:default/commerce
~~~

Referenced entities must be registered or discovered by integrations. If a target does not yet exist, the catalog should surface an **unresolved reference** for the owner to add or fix, rather than silently dropping the edge.

**Note on namespaces and renames:** changing a display name does not necessarily change the canonical ID. When renaming an ID, all refs pointing to it must be handled; aliases, redirects, or controlled migrations can be used depending on tool capabilities.

## 6. Declaration Example with Backstage

Below is an **illustrative example** in Backstage catalog YAML format, declaring entities with clear relationships. Details such as `example.org` and team names are placeholders; replace them with real organizational values in production.

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: checkout-team
  description: Team responsible for the checkout flow
spec:
  type: team
  children: []
---
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: commerce
  description: Applications serving commercial transactions
spec:
  owner: group:default/checkout-team
---
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: web-checkout
  description: Order confirmation user interface
  tags: [frontend, checkout]
spec:
  type: website
  lifecycle: production
  owner: group:default/checkout-team
  system: commerce
  consumesApis:
    - checkout-public-api
---
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  description: Creates orders and orchestrates payment steps
  annotations:
    github.com/project-slug: example-org/checkout-api
  links:
    - url: https://example.org/runbooks/checkout-api
      title: checkout-api Runbook
spec:
  type: service
  lifecycle: production
  owner: group:default/checkout-team
  system: commerce
  providesApis:
    - checkout-public-api
  dependsOn:
    - component:default/pricing-api
    - resource:default/orders-db
---
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: pricing-api
  description: Calculates prices and applies promotions
spec:
  type: service
  lifecycle: production
  owner: group:default/checkout-team
  system: commerce
---
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: orders-db
  description: Orders database
spec:
  type: database
  owner: group:default/checkout-team
  system: commerce
---
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: checkout-public-api
  description: HTTP API contract for order placement
spec:
  type: openapi
  lifecycle: production
  owner: group:default/checkout-team
  system: commerce
  definition: |
    openapi: 3.0.3
    info:
      title: Checkout API
      version: 1.0.0
    paths:
      /checkout:
        post:
          responses:
            '202':
              description: Order creation request accepted
~~~

In the example above:

- **web-checkout** declares `consumesApis` and **checkout-api** declares `providesApis` pointing to the **same** API entity.
- **checkout-api** declares `dependsOn` for two targets of different kinds: **Component pricing-api** and **Resource orders-db**.
- Components and Resources can belong to System `commerce`; the owner is simplified to one team here, though real products may have different owners for pricing and databases.
- Owner, API, Component, and Resource refs must resolve to existing entities in the catalog for relationship pages to be complete.

`providesApis`, `consumesApis`, and `dependsOn` on a Component represent **declared logical topology**, not live request rates, database states, or access policies. Catalog ingestion must also be configured to read these documents; placing YAML files in a repo does not guarantee entities appear in the portal.

### 6.1. Choosing Where to Store the Source of Truth

A common practice is storing descriptors in the service repository and reviewing them via pull requests (**catalog-as-code**). However, not all relationships should be entered by hand:

| Information | Trustworthy Source | Update Cadence/Trigger |
|---|---|---|
| Owner, system, description, and intentional architectural dependencies | Descriptor approved by service owner | When design or accountability changes |
| REST/event contracts and versions | OpenAPI/AsyncAPI, API registry | When publishing contracts |
| Provisioned databases, queues, resources | IaC/state, cloud inventory, platform provisioning | When adding/changing resources |
| Apps, workloads, deployment targets | Kubernetes/cloud/GitOps providers | On runtime sync cadence |
| Observed inter-service calls | Distributed tracing, service mesh, logs | Per time window and telemetry coverage |
| Group identity, ownership | Group directory and owner reviews | When org/members change |

Authoritative sources can be chosen **per field**; there is no need to declare a single system as the source of truth for the entire graph.

## 7. Dependencies Across Different Environments

The logical graph answers **"what is the software designed to depend on?"** The environment graph answers **"which target is this deployment using?"** The two questions often have different answers.

Examples:

- In **dev**, `checkout-api` uses a dedicated dev database and a pricing mock.
- In **staging**, `checkout-api` uses staging `pricing-api` and staging `orders-db`.
- In **production**, `checkout-api` calls `pricing-api` via an internal gateway and connects to database primary/replicas per policy.

Having only a single `checkout-api dependsOn orders-db` edge without scope helps understand architecture, but is insufficient to identify the **specific production database**.

An extended deployment relation record might look like:

~~~json
{
  "source": "component:default/checkout-api",
  "relation": "dependsOn",
  "target": "resource:default/orders-db",
  "scope": {
    "environment": "production",
    "region": "ap-southeast-1",
    "deploymentId": "checkout-prod-a"
  },
  "evidence": {
    "source": "platform-iac-inventory",
    "type": "declared",
    "observedAt": "2026-12-01T08:00:00Z"
  }
}
~~~

**This is an illustrative JSON contract that an IDP might design**, not a default Backstage REST API or entity schema. The organization must define how deployment ID, environment, region, account/project, and evidence sources map. Never store connection strings or secrets in the graph.

For multi-region infrastructure, define **target granularity**: logical database, database instance, replication group, or cluster. Without defined boundaries, even a very detailed graph can yield wrong conclusions during impact analysis.

### 7.1. Time-Bounded Dependencies

Consider a system migrating from **orders-db-v1** to **orders-db-v2**. During parallel operation, both relationships may exist. Once migration finishes, the v1 dependency must be retired through a process; do not simply overwrite it and lose history if the business requires audit trails.

For traceability, maintain **snapshots or validity periods** of relationships, and define "in use" based on **observed sources** with concrete timestamps. Do not rely on an automatic expiration date as proof that all clients have finished migrating to v2.

## 8. Combining Declared, Discovered, and Observed Data

A good graph combines multiple data streams:

~~~mermaid
flowchart TD
    G["Catalog descriptor / Git"] --> N["Normalize entity references"]
    A["OpenAPI / AsyncAPI / API gateway"] --> N
    I["IaC / Cloud / Kubernetes"] --> N
    T["Tracing / Service mesh / Logs"] --> N
    N --> R["Classify relation and provenance"]
    R --> V["Validation / conflict reconciliation"]
    V --> C["Software catalog & dependency graph"]
    C --> D["Search / Impact / Incident / Self-service"]
    D -.->|Report wrong or missing relation| V
~~~

### 8.1. Declared

Service owners or standard templates declare intended relationships. The strength is reflecting **design intent**, including rarely invoked dependencies. The limitation is that teams may forget to update them.

### 8.2. Discovered from Infrastructure

IaC, provisioning APIs, and cloud inventories show which services were provisioned a database, queue, topic, or access permissions. However, **having permissions** or **having a provisioned resource** does not automatically prove the application still uses that resource.

### 8.3. Observed at Runtime

Distributed tracing, service meshes, or client/server metrics show actual calls within an observation window. This is useful for finding edges missing from descriptors or checking production call flows.

Yet telemetry also has limitations:

- Sampling may miss low-frequency flows.
- Batches, scheduled jobs, or seasonal/error-handling code paths may not appear.
- Tracing does not always capture interactions via databases, topics, or third-party systems.
- Proxies/gateways can obscure the true provider identity.
- A one-off call does not prove a durable architectural dependency.

Therefore, **never automatically delete a declared relationship merely because no traces appeared in a short observation window**. Instead, compare declared and observed, flag discrepancies, and ask the owner to confirm or check additional evidence.

### 8.4. Reconciliation: When Two Sources Conflict

A pragmatic reconciliation flow:

1. Normalize `kind:namespace/name` identities alongside repo aliases, DNS names, workloads, and APIs.
2. Attach provenance to every relation: source, `observedAt`, owner/verifier, confidence level.
3. Apply precedence rules per type: e.g., owners approve **architectural intent**; controllers own **active deployments**.
4. For missing or conflicting relations, display `unverified` or `needs-review` with a link to where to fix it.
5. Periodically reconcile and audit relationship changes.

For example, tracing shows `checkout-api` calling **fraud-api**, which is not declared in the descriptor. Raise a finding for the checkout team to verify; it could be a new flow, an unmapped gateway, or an instrumentation artifact. Only after verification should it become an accepted relationship for enforcing critical policies.

## 9. Change Impact Analysis on the Graph

One of the greatest values of a dependency graph is answering: **"If component X changes, who needs to check?"**

### 9.1. Traverse Forward for Dependencies, Backward for Potential Impact

Given edge **A dependsOn B**:

- Check **dependencies(A)**: what A needs.
- Check **dependents(B)**: what declares a need for B.
- Traverse multiple hops **backward** to find indirect impact candidates.

Example of a breaking change on **pricing-api**:

1. Find components with **dependsOn pricing-api**: in the example, **checkout-api**.
2. Inspect APIs provided by `checkout-api` (**checkout-public-api**) and registered consumers (**web-checkout**).
3. Check if any gateway, feature flag, cache, or fallback prevents impact propagation.
4. Verify whether edges apply in **production** and for the specific deployed versions.
5. Contact owners of affected candidates, run contract tests, and roll out in a controlled manner.

An output stating "`checkout-api` and `web-checkout` **may** be affected" is appropriate. Do not claim both will definitely go down solely because a path exists in the graph.

### 9.2. Simple Algorithm for Direct `dependsOn` Edges

To find direct or indirect dependents of a target, traverse the graph along **reverse edges**. The illustrative pseudocode only handles `dependsOn`; when factoring in API consumers/providers, intentional inference rules must be added.

~~~python
from collections import defaultdict, deque

# Directed relation A -> B means A dependsOn B
edges = [
    ("checkout-api", "pricing-api"),
    ("checkout-api", "orders-db"),
    ("order-worker", "orders-db"),
]

reverse = defaultdict(set)
for consumer, dependency in edges:
    reverse[dependency].add(consumer)

def candidate_dependents(target):
    visited = set()
    queue = deque([target])
    while queue:
        node = queue.popleft()
        for dependent in reverse[node]:
            if dependent not in visited:
                visited.add(dependent)
                queue.append(dependent)
    return visited

print(candidate_dependents("orders-db"))
# {'checkout-api', 'order-worker'}
~~~

This yields a list of **impact candidates based on declared relationships**, not a certain outage prediction. In a real system, the algorithm should filter by environment, validity window, relation type, confidence level, and handle cycles without infinite loops.

### 9.3. API Change Analysis

For APIs, do not look only for `dependsOn` components. You need to:

1. Identify the **API entity and contract version** changing.
2. Find declared **provider(s)** and **consumer(s)**.
3. Diff the change against OpenAPI/AsyncAPI or run contract compatibility checks.
4. Classify breaking vs. non-breaking, versioning plan, and deprecation timeline.
5. Contact consumer owners and track migration; support multiple versions during the transition window if needed.

A service serving API v1 and v2 across different environments needs proper metadata to avoid assuming all consumers are on the retiring version.

### 9.4. Infrastructure Change Analysis

For a database, queue, or bucket:

- Find components declaring `dependsOn` for the resource.
- Check actual access permissions, IaC bindings, and runtime usage in the **specific environment**.
- Identify critical flows and availability requirements.
- Prepare a change plan with appropriate rollback, backup, or migration steps.

The graph produces a **checklist for review**, while permissions to delete resources or deployment decisions must remain controlled by infrastructure management systems and approval workflows.

## 10. Dependency Cycles and Graph Depth

Graphs can contain cycles: service A calls B, B calls C, and C calls A. At runtime, cycles can complicate debugging, increase coupling, or amplify failures. For soft or asynchronous relationships, a cycle is occasionally intentional by design.

Useful checks:

- **Detect strongly connected components** to locate groups of nodes in circular dependencies.
- **Dependency depth:** number of hops from a component to foundational resources or services.
- **Fan-in:** number of consumers/dependents on a node; high fan-in suggests prioritizing change reviews.
- **Fan-out:** number of dependencies a component needs; high fan-out can increase operational complexity.
- **Potential single points of failure:** shared nodes relied upon by many business flows, though HA/fallback architecture must be verified before concluding.

Do not enforce a rigid edge-count cap across every service. An API gateway, orchestration component, or data processor may legitimately have many relationships. Graph metrics are **review signals** that must be cross-checked against actual behavior and business criticality.

## 11. The Dependency Graph in Self-Service Journeys and IDP Operations

| Journey | How the Graph Is Used | Accompanying Guardrails |
|---|---|---|
| **Create service from template** | Generate Component, owner, System, provided/consumed APIs, starter resources | Validate entity refs, valid owner, no duplicate ID |
| **Provision database/queue** | Attach new or existing resource to the requesting component | Check quota, permissions, data classification, environment |
| **Deploy** | Display critical dependencies and related services per environment | Check deploy permissions, readiness policies, prerequisites |
| **Change API** | Find consumers, owners, and contract versions | Contract testing, deprecation window, proper notifications |
| **Handle incident** | Navigate from failing node to dependencies, owner, runbooks, and telemetry | Verify timestamps, runtime sources, and access permissions |
| **Retire a resource** | Generate list of potentially affected services/applications | Verify usage, owner confirmation, and approval before deletion |
| **Onboard legacy service** | Detect missing dependencies and owners | Reconcile with declared data, mark unverified edges |

### Integrating into Golden Paths

When a developer creates **checkout-api** from a standard template, the workflow can require selecting **system**, **owner**, **intended APIs to consume**, and **resource types to provision**. The provisioning engine creates resources via self-service APIs, records resource IDs in catalog metadata, and creates links from the component to the resources.

Key backend checks: is the user authorized to use the resource, does the resource belong to the right environment, does the data meet security classification, and is the operation idempotent so retries do not create duplicates?

The catalog **does not enforce permissions itself**. It stores and displays relationships so the portal can guide users or assist policies; IAM, CI/CD, provisioning controllers, and deployment engines must still enforce authorization at action time.

### Integrating into Incident Response

When **orders-db** experiences elevated latency, SREs can find services declaring `dependsOn` or observed connecting to the database, then jump to owners, dashboards, logs, traces, and runbooks. Investigation views should show:

- Resource name and affected environment.
- Freshness of the status/graph and relationship evidence.
- Declared consumers, observed consumers, and their intersection.
- Owning team contact channels, priority, and related SLOs.

This cuts down information lookup time; it does not replace live diagnostics or system observation.

## 12. Common Design Mistakes

| Mistake | Why Is It Harmful? | Fix |
|---|---|---|
| Reversing `dependsOn` direction | Blast radius queries return inverted results | Define explicit A → B examples and verify direction with data tests |
| Mixing `partOf`, `ownedBy` with runtime dependencies | Graph shows massive false impacts | Keep relation types distinct and use separate traversal rules |
| Attaching every service to one generic shared DB | Loses precision on schema, region, or tenancy | Define sensible Resource boundaries |
| One Component per replica | Duplicate identities, bloated graph | Separate logical components from deployment instances |
| Treating an API as any running endpoint | Cannot isolate true consumers or versions | Tie to API contracts and environment/version when needed |
| Relying solely on declared data | Easy to forget new dependencies | Cross-check tracing, IaC, and inventory |
| Relying solely on tracing | Misses rarely executed dependencies | Retain declared relations and provenance |
| Auto-deleting edges when traffic stops | May drop backup paths or batch jobs | Mark stale; require verification before retirement |
| No owner for relationships | Nobody resolves data conflicts | Assign verification responsibility to service owners |
| Treating graph as execution authorization | Risks unauthorized actions | Separate metadata visibility from authorization |
| Rendering entire unfiltered graph | Users cannot locate needed relations | Filter by relation type, environment, depth, and search |

## 13. Data Quality, Automated Checks, and Measuring Experience

More edges do not equal a better graph. Quality metrics include:

| Metric | Suggested Definition | Meaning |
|---|---|---|
| **Valid ref rate** | Relations with resolvable source/target / total in-scope relations | Is the graph navigable? |
| **Dependency verification rate** | Critical relations confirmed by owners within cycle / total critical relations | Is the graph maintained? |
| **Runtime coverage** | In-scope workloads/resources in inventory with valid catalog mapping / total in-scope objects | Is the map missing entities? |
| **Unreconciled edge rate** | Relations with declared–observed conflict or overdue / total reconcilable relations | How many relations need review? |
| **Observed source freshness** | Runtime edges within freshness threshold / in-scope runtime edges | Can time-sensitive state be trusted? |
| **Time to determine impact scope** | Median time from entering changed node to getting owners/candidates to check | Impact analysis experience |
| **Task completion rate** | Share of developers/SREs finding right dependencies and contacts in realistic tests | Real value to users |

For example, suppose a system has **250 `dependsOn` relations in production scope**, of which **225 relations have both source and target resolving**. The valid ref rate is **225 / 250 = 90%**. Categorize the remaining 25 relations by missing entity, wrong namespace, rename, or lack of visibility permission before fixing.

**Watch your denominators:** independent inventories help measure coverage; using only already-cataloged data as the denominator hides undiscovered services and resources.

### Useful Automated Checks

In CI or ingestion pipelines, you can:

1. Validate YAML, kind, schema, namespace/name, and referenced relations.
2. Detect duplicate relations, abnormal self-dependencies, or missing targets.
3. Validate owner, lifecycle, and associated system.
4. Distinguish blocking errors (invalid identity, policy violation) from warnings (unverified edge).
5. Flag changes to critical APIs or resources requiring review by affected owners.
6. Report ingestion failures, missing telemetry, and declared–observed conflicts.

Do not **automatically block every deployment** simply because the catalog lacks a low-confidence relation. Base policies on criticality, evidence, impact scope, and clear exception paths.

## 14. Dependency Modeling Rollout Roadmap for a Platform Team

1. **Choose priority use cases.** E.g., identify owners and consumers when changing the checkout API; find potentially affected services when a production database fails.
2. **Lock down entity taxonomy.** Start with Component, API, Resource, System, and Group; standardize canonical IDs and namespaces.
3. **Standardize relation semantics and direction.** Publish examples for `dependsOn`, `providesApis`, `consumesApis`, `partOf`, and `ownedBy`. Separate declared, inferred, and observed edges.
4. **Build a small but complete graph.** Pick one real system, register services, APIs, and resources; verify owners and references.
5. **Integrate one automated source first.** E.g., IaC for databases or API registry for contracts; attach provenance and timestamps.
6. **Add runtime data as needed.** Join tracing and inventory via canonical IDs; tune false positives/false negatives before using for sensitive decisions.
7. **Embed into golden paths and change workflows.** Templates generate compliant relations; update relations when provisioning resources or changing APIs.
8. **Measure task success.** Have new developers and SREs run real scenarios: find providers, find consumers, scope impact; use feedback to refine the model.

In the responsibility model, the **platform team** owns the schema, ingestion, traversal, guardrails, and portal UX; **service owners** confirm logical dependencies and contracts; **operations teams** help reconcile runtime data. A graph sustains long-term value when updating relationships is a natural part of development and deployment.

## 15. Hands-On Exercise

**Context:** An organization has `web-checkout`, `checkout-api`, `pricing-api`, `fraud-api`, and `order-worker`. `web-checkout` uses `checkout-public-api` provided by `checkout-api`. `checkout-api` calls `pricing-api` synchronously, writes to `orders-db`, and publishes `order-created` events to an event bus; `order-worker` consumes events and writes to `reporting-db`. In staging, `fraud-api` is enabled for testing; it is not enabled in production. Some event consumers lack tracing.

**Requirements:**

1. Select Components, APIs, and Resources for the model, providing canonical references for each major entity.
2. Draw the direction of `dependsOn`, `providesApi`, and `consumesApi` edges and indicate which relations apply only to staging.
3. Explain why `web-checkout` does not strictly need a direct `dependsOn` to `checkout-api` once an API contract exists.
4. If `orders-db` experiences an incident in production, list **candidates to check** and distinguish direct from indirect dependencies.
5. Design two ways to verify relationships to the event bus when tracing does not capture all consumers.
6. Propose two CI rules and three metrics to evaluate graph quality.

**Suggested Solution:** `web-checkout` `consumesApi` `checkout-public-api`; `checkout-api` `providesApi` the same API; `checkout-api` `dependsOn` `pricing-api`, `orders-db`, and the event bus if publishing requires it. `order-worker` depends on the event bus and `reporting-db`; distinguish producer–consumer via API/event contracts or extended metadata if accurate propagation analysis is needed. The relation to `fraud-api` must be scoped to **staging**, not applied to production by default. When `orders-db` fails, `checkout-api` is a direct consumer; `web-checkout` may suffer indirectly via the API. Do not assume `order-worker` is definitely impacted if it only consumes events without needing `orders-db` directly. Use IaC, topic/subscription configs, broker metrics, and owner reviews to supplement tracing. Validate valid refs, owners, and environment scope; measure ref validity, edge freshness, and task success.

## 16. Self-Check Questions

1. Given `A dependsOn B`, when B goes down, which direction should you traverse to find candidate dependents?
2. Is belonging to the same System `commerce` enough to conclude two Components call each other? Why or why not?
3. Why should an API be modeled as a separate entity rather than just an endpoint URL?
4. When is it necessary to distinguish a logical resource from a database instance by region/environment?
5. Why does a dependency absent from tracing not prove that the dependency does not exist?
6. Does a relationship discovered from IaC prove the application is actively using that resource?
7. Which teams can an API change affect, and what metadata helps contact the right people?
8. Upon detecting a cycle `A → B → C → A`, what factors should you inspect before concluding it is an architectural flaw?
9. Why is the catalog alone insufficient basis to automatically authorize deployments or database deletions?
10. If the valid relation rate is 100% yet developers still cannot find the right production dependencies, which areas would you review?

## Conclusion

Dependency modeling turns a software catalog into a **semantic architecture map** rather than a mere service-name directory. Clearly separating Component, API, Resource, System, and Group—and accurately recording the **type, direction, scope, and evidence source of relationships**—lays the foundation for discovery, safe changes, and effective incident response.

In an **Internal Developer Platform**, the dependency graph links the **service catalog with templates, self-service APIs, resource provisioning, guardrails, and platform operations**. A valuable graph must be both easy to query and backed by sustainable update and verification workflows; every impact analysis must state its confidence level and runtime context before being used for decision-making.
