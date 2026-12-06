# Roles of the Catalog, Identity, Policy, and State Data

## 1. Four Capabilities Forming the Reliable Core of an IDP

An **Internal Developer Platform (IDP)** is an internal product that enables developers to self-serve services, provision resources, and deploy through **golden paths**. If a platform merely provides a portal with a "Create Service" button and a handful of infrastructure scripts, it quickly runs into hard questions: which team owns this service, who is authorized to request a database, where are provisioning limits enforced, has a task finished or was it only accepted, and when actual resources differ from portal info, which side should be trusted?

Within **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, the following four capabilities answer those questions:

- **Service catalog** tells *what objects exist and what they mean*: services, owners, repositories, documentation, dependent systems, environments, and operational links.
- **Identity** tells *who or which workload is performing an action*: developer, team, application, orchestration job, resource adapter, and target system identity.
- **Policy** decides *which actions are allowed and under what conditions*: authorization, quotas, environments, security baselines, approvals, and resource lifecycle.
- **State data** tells *what was requested, what happened, and what the system currently observes*: desired state, operation status, step progress, external resource IDs, and observed state.

These four components are tightly connected yet non-interchangeable. An owner field in the catalog does not by itself prove the caller's identity. A policy approving a request does not prove provisioning succeeded. An operation reporting success is not enough to conclude the application is still healthy right now. A sound architecture combines the right kind of evidence at the right moment.

### End-to-End Example

The **payments** team wants to use a standard template to create the **billing-api** service in the **staging** environment with a small PostgreSQL configuration. The IDP must answer sequentially:

1. **Catalog:** does a service named `billing-api` already exist; which system and team does it belong to; which repository is linked?
2. **Identity:** who is requesting; does that person belong to the `payments` team; which worker will execute?
3. **Policy:** is this team allowed to provision PostgreSQL on staging; is quota sufficient; is approval required?
4. **State:** which operation was accepted; which steps ran; which database ID was created; are Kubernetes and the database ready?

These are independently verifiable questions. This article focuses on designing these four foundational capabilities for the **service catalog, templates, self-service API, guardrails, operations, and developer experience**, without depending on a specific commercial toolset.

## 2. Logical Architecture and Responsibility Flow

~~~mermaid
flowchart TD
    Dev["Developer / CLI / Portal"] --> API["Self-service API"]
    API --> ID["Identity verification + team context"]
    API --> CAT["Service catalog"]
    API --> PDP["Policy decision point"]
    ID --> PDP
    CAT --> PDP
    API --> OPS["Operation store + desired state"]
    PDP -->|"Permit / Deny / Require approval"| API
    OPS --> WF["Workflow / orchestration"]
    WF --> PDP
    WF --> AD["Provider adapters"]
    AD --> TARGET["Git / CI-CD / Kubernetes / cloud / database"]
    TARGET --> OBS["Observed state + external references"]
    OBS --> OPS
    OPS --> API
    API --> Dev
    WF --> AUD["Audit events"]
    PDP --> AUD
    API --> AUD
    CAT -. "Update metadata from authoritative source" .-> TARGET
~~~

The diagram depicts **logical dependencies**, without requiring a separate microservice per box. In a small deployment, the catalog, API, and policy can live in one application while still maintaining separate data contracts and responsibilities. When scaling to multiple teams or cloud accounts, these boundaries help isolate access scopes and operability without forcing interface changes.

| Capability | Core Question | Typical Data | Primary Consumers | Common Pitfalls |
| --- | --- | --- | --- | --- |
| Catalog | What service/resource is this, who owns it, what does it relate to? | Entity ID, kind, owner, system, tags, links, dependencies | Portal, API, operations teams, policy | Treating metadata as absolute real-time runtime state |
| Identity | Who is calling and how can the system verify that person/workload? | Subject, team/group claims, service identity, credential metadata | API, workers, providers, policy | Trusting client-supplied role/owner fields |
| Policy | May this action execute in the current context? | Rules, inputs, decisions, policy versions, approvals, quotas | API, workflows, provider boundaries | Checking only in the frontend or on the initial call |
| State | What are the intent, progress, and resource status? | Operations, steps, desired revisions, resource bindings, observed conditions | Workflows, portal, reconcilers, support | Mixing service records with task progress logs |

A critical aspect is **data ownership**. Every field must have an authoritative updater and clear synchronization rules. The `owner` field in the catalog might be managed from Git; team membership might live in the identity provider; pod Ready state belongs to Kubernetes; provisioning decisions live in policy/audit; and a request's outcome lives in the operation store.

## 3. Service Catalog: Map of Services and Ownership

### 3.1. What Problem Does the Catalog Solve?

When an organization has many services, repositories, environments, pipelines, and owning teams, developers need a single place to:

- Find **services** by name, domain, system, owner, tag, or lifecycle.
- Know **which team is responsible** during incidents, who approves changes, and how to contact them.
- Navigate from a service to **source code, CI/CD pipelines, runbooks, dashboards, API specifications, and documentation**.
- See what databases, messaging systems, other services, and resources a service **depends on**.
- Discover appropriate **templates and golden paths** to create or extend services.
- Inventory services without owners, stale documentation, or unused environments.

The catalog is a **product data model** serving discoverability and governance. It is not just a directory page; ownership and dependency relationships can also serve as inputs when the API validates whether a request targets the right object.

### 3.2. Minimal Entity Model

There is no single standard across all IDPs. A useful conceptual model:

| Entity Type | Example | Key Fields and Relationships |
| --- | --- | --- |
| Team / Group | `payments` | Group ID, description, membership sync source, contact |
| User | developer in `payments` | Subject ID, team mapping from identity source |
| System / Domain | `payment-platform` | Business system, owner team, related services |
| Component / Service | `billing-api` | Service ID, type, lifecycle, repo, owner, system, docs |
| API | `billing-public-api` | Interface/specification, producer service, consumers |
| Resource | `billing-db-staging` | Logical resource ID, kind, owner, environment, provider link |
| Environment | `staging` | Deployment unit, region, scope, and applicable policies |
| Template | `java-web-api` | Template ID, version, schema, action, usage rules |

Example **illustrative** service record using a custom YAML format:

~~~yaml
apiVersion: idp.example.internal/v1
kind: Service
metadata:
  id: payments/billing-api
  name: billing-api
  tags:
    - java
    - api
spec:
  ownerTeam: payments
  system: payment-platform
  lifecycle: experimental
  repository: https://git.example.internal/payments/billing-api
  docs: https://docs.example.internal/payments/billing-api
  environments:
    - staging
  dependsOn:
    - service: payments/customer-api
    - resource: payments/billing-db-staging
~~~

This is a **simulated schema for architectural study**, not a mandatory schema for Backstage, Kubernetes, or any real product. The catalog can be implemented using Backstage, a custom database, or synchronizable metadata sources, provided identifiers and relationships are managed consistently.

### 3.3. What Is the Catalog the Source of Truth For?

A frequent architectural mistake is saying "the catalog is the source of truth for everything." In practice, responsibilities must be separated:

- **Service metadata** such as name, owner, repository, and system can have an authoritative governance source in versioned config files in Git, a controlled catalog UI, or another organizational system. Choose **one authoritative source** per attribute.
- **Team membership and user permissions** come from the identity provider or designated organizational directory; the catalog can store a copy for search, but that copy does not automatically carry authorization authority.
- **Workload state** such as pod Ready, replica count, and database availability comes from actual management systems or observers.
- **Self-service request state** such as pending/failed/succeeded comes from the operation store.
- **Operation and approval history** belongs in audit/approval records, not solely inside the current entity.

Therefore, the catalog should store **links** to state sources, update necessary projections, and display synchronization timestamps. When a user clicks "View service", the portal can combine catalog metadata with live health from observability; it must clearly indicate which data is a potentially lagging copy.

### 3.4. Ownership and Lifecycle Relationships

Every service should have a **stable ID** and a verifiable **owner**. Display names may change over time, while IDs should remain stable or have alias/migration mechanisms. Useful constraints include:

- Creating a new service must specify an existing team permitted to own it.
- Changing ownership requires authorization and an update workflow; do not allow arbitrary self-assignment of services.
- Resources created from a golden path should be tagged with owner, service ID, environment, and cost center if applicable.
- Decommissioning a service must handle dependencies, data, retention windows, and resource bindings.
- "Orphaned" services caused by metadata sync failures should be flagged rather than silently deleting resources.

The catalog drives **discoverability and ownership accountability**, yet identity and policy systems are still needed to verify whether a requester is actually allowed to act on that object.

## 4. Identity: Humans, Groups, Workloads, and Target Systems

### 4.1. Authentication Differs from Authorization

**Authentication (AuthN)** answers "who are you?" and typically relies on an identity provider (**IdP**, meaning *Identity Provider*; do not confuse with **IDP = Internal Developer Platform**). For example, a company uses OIDC so the portal/CLI receives a verified token for the logged-in user.

**Authorization (AuthZ)** answers "with that identity, what actions are you allowed to perform on which objects?" Decisions also require owner team, environment, resource type, action, policy conditions, and request context.

A user successfully logging into the portal does not imply they are allowed to provision a production database. Conversely, a worker permitted to create Kubernetes namespaces does not mean the calling user holds that permission.

### 4.2. Identity Types That Must Be Distinguished

| Principal Type | Example | Reasonable Permissions | Pitfalls |
| --- | --- | --- | --- |
| Human identity | User in `payments` team | Request resources in team scope, view status | Passing user token directly to cloud providers |
| Group / team identity | `payments` | Ownership scope, permission lists, and approvals | Trusting client-submitted team names without verification |
| IDP API identity | Self-service API service account | Write operations, read catalog/policy context | Using a service account with infrastructure admin rights |
| Workflow identity | Worker running database creation action | Call providers using scoped permissions | Sharing broad permissions across all environments |
| Provider adapter identity | Workload identity for staging cloud account | Create/modify allowed resource types in scope | Mixing staging and production permissions |
| Application runtime identity | `billing-api` on Kubernetes | Read valid secrets, access needed databases | Inheriting worker infrastructure provisioning rights |
| Automation identity | PR bot, deploy pipeline, scheduled cleanup | Specific actions with history and scope | Failing to distinguish bot requests from human approvals |

**Principle:** *requester* permissions and *execution system* permissions must be checked and stored separately. Workers execute on behalf of an authorized operation using an appropriate technical identity, without receiving full user permissions or using unlimited tokens.

### 4.3. Identity Flow in a Self-Service Action

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant Portal
    participant Iden as Identity Provider
    participant API as Self-service API
    participant PDP as Policy Engine
    participant WF as Workflow
    participant Cloud as Cloud / Kubernetes

    Dev->>Portal: Log in / select action
    Portal->>Iden: OIDC authorization flow
    Iden-->>Portal: Client token
    Portal->>API: Send action + access token
    API->>API: Validate issuer, audience, signature, expiration
    API->>PDP: subject + team + action + resource
    PDP-->>API: Decision + constraints
    API-->>Dev: Operation ID or denial reason
    API->>WF: Persisted operation
    WF->>PDP: Recheck sensitive conditions before applying
    PDP-->>WF: Permit / Deny / Approval
    WF->>Cloud: Call with scoped workload identity
    Cloud-->>WF: Resource ID / status
~~~

For simplicity, the diagram omits detailed OIDC redirects and token checks. The **Identity provider** can return group claims, but freshness and trustworthiness of group data must be validated, especially right after sensitive permissions are revoked.

### 4.4. Fundamental Security Requirements

- **Token validation:** verify signature using trusted keys, issuer, audience, expiration, required scopes, and appropriate replay protection. Do not simply parse a JWT and trust its claims.
- **Least privilege:** separate identities across staging/production or provider tiers with different risk levels.
- **Workload identity:** prefer short-lived credentials or federation mechanisms; avoid static access keys in environment variables, pipeline logs, and config files.
- **Service-to-service authentication:** secure internal APIs and webhooks; callbacks require authentication and correlation IDs.
- **Approval identity:** record the actual approver and timestamp, not merely a string `"approved"`.
- **Offboarding:** when a user leaves a team or an account is disabled, permissions for new actions must update promptly; in-flight pending operations need explicit handling policies.

Identity answers who is accountable; **policy** turns identity and context into enforceable decisions.

## 5. Policy: Turning Guardrails into Enforceable Decisions

### 5.1. What Are Guardrails?

**Guardrails** are constraints allowing developers to self-serve safely within defined bounds. They should appear as clear choices and helpful explanations, rather than turning every request into a manual ticket.

Common policy categories:

| Policy Category | Example |
| --- | --- |
| Ownership | Only members of the owning team or delegated group may change configuration |
| Environment | Developers may create staging; production requires elevated rights or approval |
| Resource quota | Maximum 3 active preview environments and 2 small databases per team |
| Security baseline | Databases must enable encryption, backups, and private networking per profile |
| Cost control | Large profiles require budget confirmation or cost center attribution |
| Change / compliance | Production deployments require tested images and an approved change |
| Lifecycle | Preview resources carry a TTL; stateful resources require retention rules on deletion |
| Region / data placement | Certain data classifications may only be provisioned in approved regions |

**Policy-as-code** expresses and tests rules as code, such as through a policy engine or structured rule sets. The specific tool could be Open Policy Agent, Cedar, or a custom solution; the core requirements are versioning, transparent decisions, and testability.

### 5.2. Policy Enforcement Point and Decision Point

Two roles are typically separated logically:

- **Policy enforcement point (PEP)**: the component blocking or allowing an action, such as an API gateway, self-service API, workflow step, or provider boundary.
- **Policy decision point (PDP)**: the component computing the decision based on subject, action, resource, and context.

The API may serve as the first PEP, yet a **recheck** is still needed at sensitive execution steps because conditions may have changed between submission and workflow execution. For example, quota might be sufficient at submission time but exhausted when database creation starts. Final enforcement must also align with permissions enforced in cloud/Kubernetes.

### 5.3. Policy Evaluation Contract

Illustrative input:

~~~json
{
  "subject": {
    "id": "user-204",
    "verifiedTeams": ["payments"],
    "roles": ["developer"]
  },
  "action": "database.create",
  "resource": {
    "serviceId": "payments/billing-api",
    "ownerTeam": "payments",
    "environment": "staging",
    "profile": "postgres-small"
  },
  "context": {
    "teamActiveDatabases": 1,
    "teamDatabaseLimit": 2,
    "requestSource": "developer-portal"
  }
}
~~~

Illustrative policy result:

~~~json
{
  "decision": "PERMIT",
  "policyVersion": "database-staging-v5",
  "reasonCode": "WITHIN_TEAM_SCOPE_AND_QUOTA",
  "constraints": {
    "requireEncryptedStorage": true,
    "requirePrivateEndpoint": true,
    "maxRetentionDaysForPreview": 7
  }
}
~~~

This is an **illustrative design contract**, not a default API of a policy tool. Real decisions may branch into **PERMIT / DENY / REQUIRE_APPROVAL**, or follow another system representation. On denial, the API should return a consistent reason code, an actionable message, and relevant documentation links, without leaking IAM structures or sensitive resources.

An important detail: if quota is only **read and checked** without reservation or atomic verification, two concurrent operations can both see one remaining slot and exceed the limit. For hard quotas, design **reservation / locking / atomic compare-and-update** or enforce final limits at the provider. Policy defines the rules, while **the state store and concurrency controls** determine whether those rules hold when multiple requests arrive concurrently.

### 5.4. Do Not Confuse Experience Policy with Enforced Policy

The portal may hide production options from unauthorized users, suggest approved configurations, or show remaining quota. That is **experience assistance**. Real authorization must be enforced inside the API/workflow/provider. CLIs, webhooks, or direct API callers bypass the portal UI.

Controls should be distributed intentionally:

1. **In the portal:** guidance, valid options, cost estimates, early feedback.
2. **In the API:** authentication, payload validation, ownership, policy preflight, rate limiting.
3. **In workflows:** re-evaluating policy/approvals when changes are actually applied.
4. **In providers:** IAM/RBAC, quotas, network boundaries, resource tags, and actual state.
5. **Post-provisioning:** drift scanning, policy compliance, and alerts when configuration deviates from standards.

Policies should have **owners, versions, change procedures, and test cases**. A new policy change might apply to new requests, pending workflows, or existing resources; this is a business/operational decision that must be stated explicitly rather than applying one rule implicitly to every case.

## 6. State Data: Three Questions That Must Not Be Merged

To track self-service actions and operate infrastructure, an IDP needs at least three state perspectives:

1. **Desired state:** what the system *is requested to become*, e.g., `billing-api` staging needs 2 replicas, a small database profile, and a specific image version.
2. **Operation state:** *which step a change request* is on, who initiated it, how many attempts ran, what it is waiting for, and whether it succeeded or failed.
3. **Observed state:** what target systems *are actually reporting*, e.g., Deployment `Available=False`, database provisioning, endpoint assigned an address.

These records have **different lifecycles and sources of truth**:

| State Type | Typical Fields | Source/Update Mechanism | Question Answered |
| --- | --- | --- | --- |
| Desired | resource spec, revision, template version, owner | Authorized API, Git config, authoritative admin tools | What state do we want? |
| Operation | operation ID, actor, action, status, step, checkpoint, retries | Workflow engine and operation store | How far has this request progressed? |
| Observed | external ID, ready conditions, actual version, last observed time | Kubernetes/cloud provider, observer/controller | What is the resource doing right now? |
| Catalog projection | environment link, owner, resource reference, lifecycle | Synced from metadata sources and provisioning outputs | What should be displayed and discovered? |
| Audit trail | decision, actor, policy version, action outcome, timestamp | API, policy, workflow, provider events | Who decided and what did the system do? |

**Example:** a database creation operation **SUCCEEDED** at 10:00 and the catalog attached the database link, yet at 11:30 the database suffers an outage. The historical operation remains succeeded because creation finished; observed state at 11:30 must report degraded. If everything shared a single **status=success** flag, the UI and support teams could not tell these two stories apart.

### 6.1. Recommended Operation Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING
    RUNNING --> WAITING_APPROVAL
    WAITING_APPROVAL --> RUNNING: Approved
    WAITING_APPROVAL --> FAILED: Rejected / expired
    RUNNING --> WAITING_EXTERNAL
    WAITING_EXTERNAL --> RUNNING: Provider event / retry
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    RUNNING --> NEEDS_ATTENTION
    PENDING --> CANCELLED
    RUNNING --> CANCELLED: Cancel safe to apply
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
    NEEDS_ATTENTION --> [*]
~~~

The diagram is only an **example model**: actual state names and transitions must be defined per platform. Not every action supports cancellation once started; operations awaiting manual handling may resume after remediation. Terminal states, permitted retry actions, and history retention rules must be defined.

Key principles:

- **Durable operations:** the API persists the action in durable storage before returning an operation ID. It remains queryable across backend restarts.
- **Step-level checkpoints:** each step saves input references, attempt count, outputs, error class, and external resource IDs sufficient to resume.
- **Idempotency:** duplicate requests with the same idempotency key and payload are treated as the same intent within the defined scope; repeated provider commands must also be safe.
- **Reconciliation:** compare desired and observed state, with retry/backoff or authorized drift remediation.
- **Partial failures:** record which resources were provisioned and which were not; do not delete data-bearing resources without policy evaluation.
- **Concurrency:** use versioned updates/compare-and-swap or locks so two workers do not mutate the same operation or resource simultaneously.
- **Immutable audit:** never alter or lose decision history after an operation ends; enforce regulatory retention.

### 6.2. An Illustrative Operation Record

~~~json
{
  "operationId": "op-4812",
  "requester": "user-204",
  "action": "service.create",
  "target": "payments/billing-api",
  "environment": "staging",
  "template": {
    "id": "java-web-api",
    "version": "3.1.0"
  },
  "desiredRevision": "rev-19",
  "status": "WAITING_EXTERNAL",
  "currentStep": "wait-database-ready",
  "steps": [
    {
      "name": "create-repository",
      "status": "SUCCEEDED",
      "externalId": "repo-711"
    },
    {
      "name": "ensure-database",
      "status": "SUCCEEDED",
      "externalId": "db-921"
    },
    {
      "name": "wait-database-ready",
      "status": "RUNNING",
      "attempt": 2
    }
  ],
  "correlationId": "corr-billing-4812"
}
~~~

This representation is for design analysis; real systems may split operations, steps, and resource bindings into multiple tables or events. **Never store access tokens, database passwords, or raw secrets in the record.** Outputs should contain only IDs or references sufficient to access the secret manager with proper permissions.

## 7. Designing Ownership and Storage for the Four Data Types

### 7.1. A Reference Storage Boundary

Choosing a specific database upfront is not required to understand the architecture. Decompose by **who owns updates** and **query patterns**:

| Record / Store | Primary Entities | Written By | Read By | Notes |
| --- | --- | --- | --- | --- |
| Catalog store | Service, Team, System, ResourceIndex | Catalog importer / authorized admin API | Portal, policy context, search | May be a projection from Git/organizational sources |
| Identity directory / IdP | User, Group, Membership | Identity management system | API, policy, audit enrichment | Never let the catalog act as an IdP |
| Policy registry | Rule, Version, Evaluation config | Platform/security owner via review workflow | PDP, PEP, workflow | Test and version policies |
| Operation store | Operation, Step, Checkpoint, IdempotencyRecord | API, orchestrator | Portal, support, workers | Needs durability, consistency, and atomic updates |
| Desired state store | ResourceSpec, Revision, Owner binding | Authorized API or GitOps | Reconcilers, workflows | Enforce field-level write permissions |
| Observed state projection | Actual resource conditions, lastObservedAt | Observers/provider events | Portal, reconcilers, alerting | Can be stale; always carry observation timestamp |
| Audit store | Actor, Decision, Change, Result | PEPs and workflows | Security, operations | Append-only or tamper-protected |
| Secret manager | Credentials, tokens, keys | Authorized secret management mechanisms | Authorized workloads | Never merge with catalog or operations |

These stores may share a single database system in early stages, but **they must not be assumed to share the same semantics, writers, or consistency requirements**. For instance, the organization's identity directory is authoritative, whereas a group table in the catalog is merely a potentially lagging copy.

### 7.2. Stable Keys and Identifiers

An IDP must design at least these identifiers:

- **Service ID:** such as `payments/billing-api`, stable across deployments and usable as the catalog key.
- **Operation ID:** unique per change request; one service can have many operations.
- **Resource logical ID:** e.g., `payments/billing-api/staging/postgres`; identifies the logical target independently of cloud provider.
- **External resource ID:** actual ID from Kubernetes/cloud/Git provider, used for observing, retrying, cleanup, and auditing.
- **Subject ID:** verified human/workload identifier; avoid using display names as authorization keys.
- **Policy/template version:** identifies exactly which configuration was evaluated and applied.
- **Correlation/trace ID:** links logs across API, queue, workflow, and providers.

Editable display names must not be used as identity keys. When owners change or repositories move, link migration and ownership transfer workflows are required so existing resources are not mistaken for new ones.

### 7.3. Minimal Relational Model

Conceptual DDL example:

~~~sql
CREATE TABLE operations (
    id                  TEXT PRIMARY KEY,
    requester_subject   TEXT NOT NULL,
    target_service_id   TEXT NOT NULL,
    action              TEXT NOT NULL,
    environment         TEXT NOT NULL,
    status              TEXT NOT NULL,
    template_version    TEXT NOT NULL,
    desired_revision    TEXT,
    idempotency_scope   TEXT NOT NULL,
    idempotency_key     TEXT NOT NULL,
    request_hash        TEXT NOT NULL,
    row_version         BIGINT NOT NULL DEFAULT 0,
    created_at          TIMESTAMP NOT NULL,
    updated_at          TIMESTAMP NOT NULL,
    UNIQUE (idempotency_scope, idempotency_key)
);

CREATE TABLE resource_bindings (
    logical_resource_id TEXT PRIMARY KEY,
    service_id          TEXT NOT NULL,
    environment         TEXT NOT NULL,
    provider            TEXT NOT NULL,
    external_resource_id TEXT,
    desired_revision    TEXT,
    observed_phase      TEXT,
    last_observed_at    TIMESTAMP
);
~~~

Syntax is simplified for learning purposes. Production systems also need foreign keys, partitioning/indexes, step history, audits, lifecycle fields, concurrency strategies, data protection, and retention policies. **UNIQUE** on idempotency keys must have an appropriate scope and expiration strategy; the same key with a different payload hash must be rejected to avoid turning an old request into a new action.

## 8. Combining the Four Capabilities in a Complete Self-Service Flow

Follow the flow for **creating `billing-api` with staging PostgreSQL**:

| Step | Primary Component | Data Used or Created | Expected Outcome |
| --- | --- | --- | --- |
| 1. Select golden path | Portal + template registry | Template ID/version, schema, developer choices | Clear payload, supported profile |
| 2. Verify caller | API + identity provider | Subject ID, validated token, team membership | Trusted caller context |
| 3. Verify target | API + catalog | Service ID, owner, related system, name collision check | Meaningful target within valid scope |
| 4. Check guardrails | Policy engine + quota state | Subject, action, resource, environment, quota | Permit, Deny, or Approval with reason |
| 5. Persist intent | API + operation store | Operation ID, desired revision, template version, idempotency | Return `202` and tracking URL |
| 6. Orchestrate | Workflow + policy recheck | Step status, checkpoint, approval, worker credentials | Steps executed conditionally |
| 7. Provision resources | Provider adapters | Logical ID, external ID, actual result | Repo/namespace/database created or clear error |
| 8. Observe readiness | Reconciler / observer | Observed conditions, revision, timestamp | Published completion level verified |
| 9. Publish and record | Catalog + operation + audit | Links, owner, outputs, decision trail | Developer sees result and operations can trace it |

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as Self-service API
    participant Identity as Identity provider
    participant Catalog as Service catalog
    participant Policy as Policy engine
    participant State as Operation / desired state
    participant WF as Workflow
    participant Target as Cloud / Kubernetes

    Dev->>API: Create billing-api staging
    API->>Identity: Verify subject and team
    Identity-->>API: Verified caller context
    API->>Catalog: Lookup service / owner / name
    Catalog-->>API: Metadata or name available
    API->>Policy: Evaluate caller + action + resource + quota
    Policy-->>API: Permit with constraints
    API->>State: Persist operation + desired spec
    State-->>API: operationId
    API-->>Dev: 202 Accepted + operationId
    State-->>WF: Durable work notification
    WF->>Policy: Re-evaluate before sensitive step
    Policy-->>WF: Permit / approval decision
    WF->>Target: Create resources using workload identity
    Target-->>WF: External IDs + conditions
    WF->>State: Update steps and resource bindings
    WF->>Catalog: Publish service metadata links
    Dev->>API: Get operation status
    API->>State: Read progress
    State-->>API: Status and actionable outcome
    API-->>Dev: Progress / links / errors
~~~

**Update paths for identity, policy, and state are not necessarily instantaneously synchronized.** Therefore, define at which steps data must be fresh, where stale copies are acceptable, and where the system must fail safely if a decision source is disrupted.

### Illustrative Scenarios

**Scenario A – Caller does not belong to owner team:** catalog shows the service belongs to `payments`, while identity shows the caller only belongs to `marketing`. Policy denies the configuration change; the portal can display how to request permissions. Never trust a user-modified `ownerTeam` value in the request.

**Scenario B – Two requests race for the last quota slot:** both pass initial validation while trying to create the final allowed database. Atomic quota reservation/update or locked final checks are required to prevent race conditions.

**Scenario C – Cloud times out after accepting command:** operation is `RUNNING`/`WAITING_EXTERNAL`; resource binding holds the logical ID. The workflow queries the provider to check if the resource was already created before retrying `ensure`. Never assume failure and blindly create a second database.

**Scenario D – Resource is Ready but catalog sync lags:** operation and observed state record success; the UI can show "syncing catalog" alongside resource links. Never rerun the entire workflow just because the entity has not appeared in search results yet.

**Scenario E – User permissions change while awaiting approval:** clear rules are needed on whether the action proceeds based on submission-time rights, requires permission recheck at approval time, or denies when rights are revoked. Never store long-lived user tokens in queues as a substitute for fresh policy decisions.

## 9. Consistency, Events, and Failure Recovery

### 9.1. Do Not Assume One Transaction Covers Every System

The self-service API, operation database, message broker, Git provider, cloud, and Kubernetes are independent systems. A multi-step operation cannot inherently have an ACID transaction spanning them all. The architecture must embrace **eventual consistency** and define **compensation** behavior when partial failures occur.

A concrete problem: the API commits an operation to the database and crashes before pushing the job to the queue. The user receives an operation ID, but no worker processes it. This can be solved with a **transactional outbox** or equivalent durable persistence and recoverable work-handoff mechanism:

1. In the same transaction as the operation, write an outbox event.
2. A dispatcher reads the outbox and publishes the message to the queue.
3. Only after publishing succeeds, mark the event as processed.
4. Consumers use operation/step IDs to prevent duplicate effects.

Messages can typically arrive **at least once**; consumers must be idempotent. Never equate "event published" with "resource successfully created."

### 9.2. Lag Between Metadata and Observed State

Suppose a database reaches `available` while the catalog still shows `pending`. Without designing update timing and per-field ownership, a user might click to recreate the resource.

Mitigations:

- Store **`lastObservedAt`**, **`observedRevision`**, and freshness indicators for sync status.
- Query authoritative sources directly when sensitive decisions are required.
- Separate **operation status** and **resource health** in the UI.
- Accept lagging projections on search pages, but never use stale data for hard quota decisions without re-checking.
- Have periodic or event-driven resync mechanisms to heal missed messages.

### 9.3. Approvals and Policy Versions in Long-Running Workflows

An operation may wait for approval for hours or days. By execution time, templates, quotas, or organizational conditions may have changed. The IDP should:

- Save a snapshot of **template version, request payload hash, policy decision, and evaluation timestamp** to explain historical context.
- Clearly define which policies are **re-evaluated at execution time**.
- When approval is required, record **approver, verified role, scope, and expiration**.
- Recheck rapidly changing conditions such as quota, ownership, and environment/permissions before sensitive steps.
- Never implicitly assume an old policy grants "eternal permission" when rights or limits have been revoked.

If a policy/identity source is temporarily unreachable, choosing **fail open vs. fail closed** must weigh risk and action type. Production provisioning or data deletion should handle outages conservatively and observably; reading internal public metadata may have different availability requirements.

## 10. Security, Privacy, and Data Governance

These four capabilities carry varying sensitivity levels. Data classification and read/write access limits are architectural requirements, not afterthoughts.

| Data | Typical Sensitivity Level | Design Rules |
| --- | --- | --- |
| Service metadata | Internal; some links or topologies may be sensitive | Organizational RBAC, avoid exposing unauthorized endpoints |
| User/team membership | Identity and organizational relationship data | Query only needed fields, clear sync TTLs |
| Tokens / credentials | Access secrets | Never store in catalog/operations/audits; use secret manager and rotation |
| Policy decisions | May contain denial reasons and guardrail details | Log appropriate reason codes, redact sensitive internal details |
| Operation payloads | Contains resource names, infrastructure specs, and owners | Validation, encryption, retention, redaction |
| External resource IDs | Can reveal cloud/account structures | Control access and keep out of public spaces |
| Audit events | Action history usable for investigation | Tamper protection, restricted access, retention limits |

Never embed database connection strings, kubeconfigs, private keys, or raw secrets in entity YAML, event messages, or portal responses. If a client needs to use a secret, provide a **secret reference** and appropriate authorization flow; applications access them via workload identity at runtime.

A catalog linking to multiple tools does not automatically grant users access to those tools. Each tool must still enforce its own authorization; the UI can hide sensitive actions or links based on permissions.

### Auditing a Self-Service Request

Audits should be sufficient to answer:

- **Who** initiated the action, and which team did they belong to at evaluation time?
- **What** was requested: action type, target, environment, template version?
- **What decision** did policy/approval make, under which version and reason?
- **When** was the operation/step executed, and by which workflow/workload identity?
- **What changes** were sent to target systems, and which external resource IDs were affected?
- **What was the outcome** of the operation and any incomplete work?

Store **reference IDs and controlled data** rather than copying full tokens, secrets, or customer data into audit logs.

## 11. Observability and Measuring Developer Experience

Catalog, identity, policy, and state are not just for making the backend work; they also determine whether developers understand what is happening and what percentage of work they can resolve themselves.

| Metric | Source of Evidence | Problem Detected |
| --- | --- | --- |
| Catalog coverage | Services/resources with owner, docs, repo, and lifecycle | Unowned or hard-to-find objects |
| Catalog freshness | Last sync time, error or stale entity rate | Metadata not reflecting actual changes |
| Self-service completion rate | Operation terminal states by action/template | Whether golden paths actually complete |
| Provisioning lead time | `createdAt`, `startedAt`, `readyAt` | Where service creation tasks are slow |
| Approval wait time | `WAITING_APPROVAL` and approval audits | Organizational bottlenecks delaying developers |
| Policy deny reason distribution | Decision reason codes | Where UX or documentation is confusing |
| Identity/auth failure rate | API auth errors, token verification failures | SSO, group sync, or permission issues |
| Stuck operations / retry volume | Operation steps, queue age, attempts | Unrecoverable workflows or unstable providers |
| Drift / reconciliation lag | Desired vs. observed revision | Unapplied configs or out-of-band changes |
| Support tickets per action | Operations linked to tickets and feedback | Areas still requiring manual intervention |

Distinguish **valid policy denials** from **system errors** when measuring reliability. For instance, a production request denied because the user lacks permissions should not automatically count as a workflow failure; however, a vague message or users opening tickets just to understand permissions signals a need to improve UX.

The portal should enable developers to self-answer: "Which step am I waiting on?", "Where were my resources provisioned?", "Who can approve?", "How can I fix parameters and resubmit?", and "If the operation failed, am I still incurring cost or leftover resources?" These answers are only possible when identity, policy decisions, and state are designed with sufficient detail and traceability.

## 12. Design Decisions and Common Traps

### 12.1. Pre-Implementation Checklist

1. **Who owns each field?** Which source provides service owner, group membership, desired revision, quota, and observed phase?
2. **What are the stable IDs?** How do service, principal, operation, logical resource, and external resource map to one another?
3. **Where are permissions checked?** Do API, workflows, approvals, and providers enforce corresponding policies?
4. **Are policies versioned and tested?** Can you explain why an action was permitted yesterday but denied today?
5. **Is quota race-condition safe?** Can two concurrent requests exceed allowed limits?
6. **Are operations durable?** If the API crashes, the queue redelivers messages, or a worker restarts, is work lost or duplicated?
7. **How much metadata lag is tolerable?** How does the UI distinguish stale projections from target system state?
8. **How is traceability achieved?** Are operations, resource bindings, policy versions, audits, and provider logs linked?
9. **Which data is secret?** Is there any place writing raw secrets/tokens into payloads, logs, or the catalog?
10. **How is real experience measured?** Do golden paths reduce self-service lead time and support demand?

### 12.2. Architectural Pitfalls to Avoid

- **Using the catalog as the state store for everything:** declared status may not reflect live resources and operation history.
- **Using client-submitted `ownerTeam` for authorization:** unverified input can open privilege escalation paths.
- **Checking policy only when opening a form:** direct API calls and mid-workflow condition changes bypass checks.
- **Storing a single `success` flag:** impossible to know whether it refers to the request, workflow, or running resource.
- **Treating user tokens as long-lived worker credentials:** unstable, hard to rotate, and breaks permission boundaries.
- **Synchronizing everything under a fictional single transaction:** cloud/Git/Kubernetes do not participate in your internal database transaction.
- **Retrying without a logical resource ID:** creates duplicate databases, namespaces, or repositories after timeouts.
- **Omitting denied decisions from audits:** loses the ability to explain policy behavior and improve UX.
- **Trusting stale group/catalog copies for sensitive actions:** revoked permissions may still be misused.
- **Letting policy versions change silently:** prevents reproducing historical operation decisions.

## 13. Design Exercise: Self-Service Preview Environments with Quotas

**Context:** The IDP needs a "Create preview environment from pull request" golden path. Each team is limited to three active previews; each environment contains a Kubernetes namespace, application, trial database, and dedicated URL, and must auto-clean after 72 hours. Teams have rights to request staging; production is governed by separate approvals.

Design the model across the four capabilities:

1. **Catalog:** what minimal entities and relationships represent services, teams, PRs, preview environments, and resources? Who updates owners and runtime links?
2. **Identity:** which principals authenticate developers, PR bots, cleanup workers, and runtime applications? How do their permissions differ?
3. **Policy:** express the 3-environment quota, 72-hour TTL limit, team permissions, and network/database policies; how do you prevent two concurrent requests from exceeding quota?
4. **State:** design desired state, operation lifecycle, observed state, resource bindings, and cleanup schedule; if a worker dies after creating the namespace but before creating the database, how does it recover?
5. **Consistency:** if the cloud provisioned the database but the API timed out, what does the workflow check before retrying? If the catalog hasn't synced yet, what does the UI display?
6. **Observability:** choose metrics verifying previews actually make developers faster while preventing orphaned resources from accruing cost.

### An Architectural Reference Solution

- The catalog holds **Service** linked to **PreviewEnvironment** via logical ID, owner, PR number, and access link; resource bindings point to external IDs.
- The API authenticates the subject and PR origin; policy checks team permissions, quota, and TTL, then **atomically reserves a quota slot** before execution.
- An operation steps through reserving quota, creating namespace/database, configuring GitOps, waiting for URL Ready, updating the catalog, and finalizing.
- Resources carry tags for owner, expiry time, and operation ID. A cleanup worker runs on a schedule independent of anyone opening the portal; before deleting, it still checks policy/lifecycle rules.
- Each `ensure` step has a stable logical resource ID and checkpoint; cloud timeouts are resolved by observing existing resources.
- Quota slots are released once cleanup confirms completion per platform rules; errors and partial cleanups route to a support queue.
- Measure time from PR to preview Ready, provisioning success rate, on-time cleanup rate, and manual intervention ticket count.

## 14. Summary

Within the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** architecture, the **catalog** explains what a service is and who owns it; **identity** verifies who is requesting or executing; **policy** turns permissions and context into enforceable control decisions; and **state** records intent, progress, outcomes, and actual conditions. A reliable golden path requires all four components cooperating along clear data boundaries.

When designing an IDP as an internal product, prioritize **authoritative data sources, right-timed authorization, stable identifiers, recoverable operations, and explainable status for developers**. That forms the foundation for a safe self-service API, reduced manual toil, supportable operations, and meaningful measurement of developer experience.
