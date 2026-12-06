# Designing Adapters Between the Platform Contract and Underlying System APIs

An **Internal Developer Platform (IDP)** enables developers to create services, provision resources, and deploy through standard golden paths. On the portal or CLI, developers expect to see business-meaningful actions such as **Create service**, **Ensure repository**, **Provision database**, **Deploy application**, and **View operation status**. Underneath, the same action may need to call APIs of a Git provider, CI service, Kubernetes, cloud database, secret manager, or service catalog.

The problem is that each system speaks its own language: a Git API uses organizations and repositories; Kubernetes uses namespaces, resource kinds, object metadata, and reconciliation; a cloud provider provisions databases via a long-running operation; a CI service has different pipelines/projects and triggers. If these details leak directly into the IDP contract, then templates, workflows, policies, and the UI become tightly coupled to individual vendors. Every time a provider changes or an SDK is upgraded, many internal components have to change along with it.

An **adapter** creates the boundary between the **platform contract** and the **underlying system's API/SDK**. The adapter translates normalized intents and outcomes into operations specific to a given system, while never silently altering business semantics, bypassing guardrails, or promising capabilities that the provider does not actually have.

This lesson belongs to the **System Integration** chapter of the `DEVOPS_INTERNAL_DEVELOPER_PLATFORM` module. The goal is to build the IDP **as an internal product**: featuring a service catalog, templates, a self-service API, protective policies, least-privilege execution paths, reliable job states, and developer experience metrics. A well-designed adapter contract allows a standard golden path to operate consistently across different infrastructures while preserving observability, auditability, and technological replaceability.

## 1. Start from the Product Promise, Not from the SDK

Suppose the `http-service` template allows a developer to request:

> “Create service `billing-api` owned by team `payments`, using a managed repository, deployed to the `dev` environment, and provisioning a small-tier PostgreSQL database according to policy.”

The developer does not need to specify the Git API endpoint, the Kubernetes Deployment patch format, or cloud SDK method names. The IDP API can accept an intent such as:

~~~json
{
  "serviceId": "billing-api",
  "ownerTeam": "payments",
  "templateId": "http-service",
  "templateVersion": "3.1",
  "environment": "dev",
  "resources": {
    "repository": {"managed": true},
    "database": {"engine": "postgres", "tier": "small"}
  }
}
~~~

This is an **illustrative payload** for the IDP contract. Not everything in the payload is decided by the client: the IDP must verify the owner via the identity/service catalog, map the region/account/cluster according to policy, and normalize the configuration before execution.

A business contract should answer the following questions:

| Question | IDP Contract | Infrastructure API Typically Contains |
| --- | --- | --- |
| What resource is created? | `EnsureManagedRepository`, `ProvisionDatabase` | `POST /repos`, `CreateInstance`, vendor-specific API kind |
| Who does it belong to? | Authenticated tenant/team/service | Organization, cloud account, namespace, project |
| Is it permitted? | Policy decision and approval scope | Provider credentials/RBAC |
| When does it succeed? | `SUBMITTED`, `PROVISIONED`, or `READY` per completion contract | HTTP status code, provider status, Kubernetes conditions |
| Can it be retried? | Stable operation key and idempotency semantics | Provider idempotency token, unique name, or resource version |
| Which error states are meaningful? | `INVALID_INPUT`, `POLICY_DENIED`, `TRANSIENT`, `UNKNOWN_OUTCOME` | HTTP status, SDK exception, vendor error code |
| What is the user experience? | Operation ID, progress, next action | Request ID, raw logs, polling endpoint |

**Principle:** The IDP publishes a contract tied to **the outcome the user needs**, while the adapter is responsible for mapping it to **the provider's real capabilities**. Do not expose SDK paths or exception classes as the public API.

## 2. The Adapter's Place in IDP Architecture

The **ports and adapters (hexagonal architecture)** pattern is useful for placing this boundary:

~~~mermaid
flowchart LR
    DEV["Developer / Portal / CLI"] --> API["Self-service API"]
    API --> WF["Workflow / Orchestrator"]
    WF --> POLICY["Policy + approval"]
    WF --> PORT["Platform ports / contracts"]
    PORT --> GIT["Git adapter"]
    PORT --> CI["CI adapter"]
    PORT --> K8S["Kubernetes adapter"]
    PORT --> DB["Cloud database adapter"]
    PORT --> SEC["Secret manager adapter"]
    GIT --> GA["Git provider API"]
    CI --> CA["CI API"]
    K8S --> KA["Kubernetes API"]
    DB --> DA["Cloud API"]
    SEC --> SA["Secret service"]
    CAT[("Service catalog")] --> API
    CAT --> POLICY
    CAT --> WF
~~~

Here:

- **Domain/platform contract** describes the *intent, outcome, identity, state, errors, and guarantees* of each platform capability.
- **Port** is the interface required by the workflow, such as `RepositoryProvisioningPort` or `DatabaseProvisioningPort`.
- **Adapter** implements a port using a provider's API/SDK, translating data and semantics in both directions.
- **Workflow/orchestrator** decides step ordering, dependencies, timeouts, retries, approvals, and compensation.
- **Policy engine** decides who is allowed to do what, and within what scope. The adapter must enforce preconditions, but must not become a place that secretly widens privileges.
- **Service catalog** provides service/owner/resource mappings and lifecycle; it is not necessarily the source of truth for runtime state.
- **Resource inventory/reconciliation** reconciles API results against actual resources.

The adapter is an **anti-corruption layer**: it prevents the provider's model from distorting the internal model. However, "isolation" does not mean hiding all differences. If a provider does not support a required feature, the adapter must declare `UNSUPPORTED_CAPABILITY` or an agreed fulfillment mode, rather than falsely simulating the feature.

### Responsibility Boundaries

| Task | Who Usually Owns It? | Why |
| --- | --- | --- |
| Designing templates and choosing golden paths | IDP product/template team | Determines experience and guardrails |
| Business approval and quota decisions | Policy/admission layer | Must be consistent across providers |
| Step ordering and partial success handling | Workflow engine/coordinator | Spans beyond a single API call |
| Translating requests to API/SDK | Adapter | Depends on the specific provider |
| Normalizing errors and observed outcomes | Adapter + contract library | Prevents leaking vendor semantics |
| Issuing appropriately scoped credentials | Workload identity/secret infrastructure | Avoids passing tokens in job payloads |
| Persisting state, outbox, and operation audit | Execution store/coordinator | Recovers across restarts |
| Verifying desired/observed state | Verifier/reconciler via adapter | Provider 2xx does not mean resource Ready |
| Calculating multi-resource cost/quota | Quota/budget service | Not solely the behavior of one adapter |

**Do not put the entire workflow inside an adapter.** If `GitAdapter.createRepo()` also creates a pipeline, patches Kubernetes, and sends emails, it becomes hard to test, hard to compensate, hard to observe per step, and hard to maintain least privilege.

## 3. Designing a Vendor-Independent Domain Model and Platform Contract

A good contract carries enough information to execute safely without pulling in SDK details. Common concepts can be used:

| Concept | Role |
| --- | --- |
| `ResourceIntent` | Desired resource and permitted attributes |
| `ResourceScope` | Tenant, service, environment, and governance identifiers |
| `ResourceRef` | Identity of the created/observed resource |
| `OperationKey` | Stable key for a side effect that may be retried |
| `ExpectedVersion` | Precondition preventing overwriting newer state |
| `Capability` | Actual capability committed by the adapter |
| `ExecutionReceipt` | Submission result: accepted/rejected/uncertain |
| `ResourceObservation` | Evidence read from the target system |
| `VerificationDecision` | Result of comparing the contract with actual state |
| `PlatformError` | Stable error code, retryability, and action |
| `AuditContext` | Correlation ID, requester, and policy decision reference |

An **illustrative** TypeScript data contract example, independent of any specific SDK:

~~~typescript
type ResourceScope = {
  tenantId: string;
  serviceId: string;
  environment: "dev" | "staging" | "production";
};

type OperationContext = {
  operationId: string;
  stepKey: string;
  attemptId: string;
  operationKey: string;        // Stable across retries for the same intent.
  scope: ResourceScope;
  policyDecisionRef: string;
  correlationId: string;
  deadlineAt: string;          // UTC ISO timestamp.
};

type ResourceRef = {
  kind: "Repository" | "Database" | "Deployment" | "Pipeline";
  logicalKey: string;          // IDP identifier.
  provider: string;            // Authoritative source.
  providerResourceId: string;  // Provider identifier.
  ownerTenantId: string;
};

type Submission =
  | { kind: "APPLIED"; resource: ResourceRef; providerRequestId?: string }
  | { kind: "ACCEPTED"; providerRequestId: string; resource?: ResourceRef }
  | { kind: "UNKNOWN_OUTCOME"; providerRequestId?: string }
  | { kind: "REJECTED"; error: PlatformError };

type PlatformError = {
  code: string;
  category:
    | "INVALID_INPUT"
    | "POLICY_DENIED"
    | "CAPACITY_OR_QUOTA"
    | "RESOURCE_CONFLICT"
    | "TRANSIENT"
    | "PLATFORM_DEFECT"
    | "UNKNOWN_OUTCOME"
    | "UNSUPPORTED_CAPABILITY";
  retryable: boolean;
  retryAfterSeconds?: number;
  safeMessage: string;
  source: string;
};
~~~

In actual designs, `Submission` can be separated from resource read results, and domain-specific types can be created. For example, `RepositoryRef` has owner/project path; `DatabaseRef` has account/region; `DeploymentRef` has cluster/namespace/name/UID. Common fields help orchestration manage lifecycles; specialized fields help downstream steps process accurately.

**Do not use a single `Map<String, Any>` for every request/response.** Completely untyped data structures lose validation, make versioning difficult, and easily leak credentials or inappropriate vendor fields into job history. Only use extensions with explicit schemas and namespaces when truly needed.

## 4. Designing Ports by Business Capability, Not HTTP Verbs

Ports should represent operations that are **verifiable** and **safely retriable**, rather than simply wrapping REST `GET/POST/PUT/DELETE` methods.

For example:

~~~typescript
interface RepositoryProvisioningPort {
  capabilities(scope: ResourceScope): Promise<RepositoryCapabilities>;

  ensureRepository(
    intent: RepositoryIntent,
    ctx: OperationContext
  ): Promise<Submission>;

  observeRepository(
    refOrIntent: RepositoryLookup,
    ctx: ReadContext
  ): Promise<RepositoryObservation>;

  archiveRepository(
    ref: RepositoryRef,
    preconditions: ArchivePreconditions,
    ctx: OperationContext
  ): Promise<Submission>;
}

interface DatabaseProvisioningPort {
  capabilities(scope: ResourceScope): Promise<DatabaseCapabilities>;

  ensureDatabase(
    intent: DatabaseIntent,
    ctx: OperationContext
  ): Promise<Submission>;

  observeDatabase(
    refOrRequest: DatabaseLookup,
    ctx: ReadContext
  ): Promise<DatabaseObservation>;

  requestDeprovision(
    ref: DatabaseRef,
    preconditions: DeprovisionPreconditions,
    ctx: OperationContext
  ): Promise<Submission>;
}
~~~

The name `ensure` conveys the intent to "bring the resource to an approved configuration," but **does not automatically guarantee idempotency**. The adapter must concretely implement unique naming, provider tokens, compare-and-set, or reconciliation. Some providers cannot guarantee exactly-once writes; the contract needs to allow `UNKNOWN_OUTCOME` and a verification path.

### Avoiding Overly Generic or Overly Granular Ports

| Choice | Problem |
| --- | --- |
| `HttpClient.post("/provider/path", body)` | Workflow must know URLs, SDKs, auth, and vendor errors |
| `CloudAdapter.execute(action: string, payload: any)` | No schema/invariants per action; hard to audit and test |
| `CreateEverythingForService()` | Hides multiple side effects; hard to recover, compensate, and enforce per-step policy |
| **`EnsureRepository/ObserveRepository`** | Narrow enough scope, describes meaningful and verifiable outcomes |
| **`EnsureDatabase/ObserveDatabase`** | Separates command submission from Ready conditions and provider-specific mapping |

**Choose the abstraction level based on product capabilities**, not on the REST structure of a current provider. Two providers can share a `ManagedPostgres` port, but should not be forced to share an `ArbitraryCloudResource` port covering all attributes.

## 5. Capability Contract: Being Honest About Provider Differences

Not every provider supports the same set of capabilities. One adapter might create a repository without supporting branch protection; one database type might forbid changing regions after provisioning; another provider might lack idempotency tokens for create operations.

Instead of silently ignoring gaps, use **capability discovery and validation**:

~~~json
{
  "adapter": "database-provider-a",
  "resourceType": "ManagedPostgres",
  "contractVersion": "2",
  "capabilities": {
    "create": true,
    "readAfterWrite": "EVENTUALLY_CONSISTENT",
    "providerIdempotencyToken": true,
    "resize": "SUPPORTED_WITH_DOWNTIME",
    "regionMigration": false,
    "snapshotBeforeDelete": true,
    "readinessObservable": true,
    "deleteByResourceUid": true
  }
}
~~~

This is a **hypothetical** capability manifest. It does not describe any real product; field names and values must be standardized to fit IDP needs.

### Capability Matrix Before Choosing a Provider

| Capability | Git Adapter A | Kubernetes Adapter | Cloud DB Adapter B |
| --- | --- | --- | --- |
| Create resource with stable identity | By repository/project ID | By kind/namespace/name/UID | By resource ID and request ID |
| Read actual state | Repo metadata/permissions | Spec/status/conditions | Operation status/resource state |
| Check version before update | API revision/ETag if available | `resourceVersion`, SSA ownership | ETag/condition if supported by API |
| Creation idempotency | Unique name + lookup, API-dependent | Resource identity + ensure/observe | With or without provider token |
| Observe Ready | Repo exists with required conditions | `observedGeneration`, readiness | `AVAILABLE` + binding |
| Cancel/compensation | Conditional archive/delete | Desired-state delete/reconcile | Delete with retention/backup |
| Special guardrails | Owner/team/branch protection | RBAC, namespace, admission | Region, tier, data retention |

The columns represent **typical conceptual characteristics**, not a guarantee that every Git/Kubernetes/cloud API behaves this way. A concrete adapter must verify against the contract/version of the provider in use.

When a template requires a capability a provider lacks, the platform can:

1. Reject early with `UNSUPPORTED_CAPABILITY` and suggest available options.
2. Select another golden path/provider according to policy.
3. Execute an **explicitly declared** alternative with a different guarantee level accepted by the product owner.

Never pretend an operation succeeded—for example, reporting "branch protection enabled" when the provider actually ignored the field.

## 6. Adapters Must Translate Both Requests and Responses

An adapter performs **bidirectional translation**:

- **Inbound (platform → provider):** normalize intent, resolve scope, map provider account/namespace, validate capabilities, build SDK payload, apply timeouts/headers, and record correlation.
- **Outbound (provider → platform):** normalize resource ID/UID, state, errors, version, observations, and required metadata without letting raw exceptions/vendor payloads bubble up to the portal.

~~~mermaid
flowchart LR
    I["Platform intent"] --> VAL["Validate contract + capability"]
    VAL --> MAP["Map owner, scope, names, tags"]
    MAP --> CLIENT["Provider SDK/HTTP client"]
    CLIENT --> EXT["Provider API"]
    EXT --> RESP["Raw response / error"]
    RESP --> NORMAL["Normalize state, ID, error"]
    NORMAL --> EVID["Submission / observation + evidence"]
    EVID --> WF["Workflow / resource inventory"]
~~~

**Translation layers should be pure and easy to test** wherever possible. For instance, `toProviderCreateRequest(intent, resolvedScope)` and `toPlatformObservation(providerResponse)` are pure functions; HTTP connections, retries, caching, and credentials live in a separate client adapter layer.

### Mapping Rules

1. Do not trust self-declared `tenant/account/cluster` fields if this mapping must come from the service catalog or platform config.
2. Normalize resource names deterministically and detect collisions; do not append random suffixes when retrying the same intent.
3. Only send fields allowed by the contract/guardrails; never pass raw vendor patches from the client.
4. Preserve the resource ID and provider request ID for post-crash reconciliation.
5. Attach owner tags/labels where provider capabilities allow, while still verifying against the authoritative source; client-editable tags do not confer ownership.
6. Check versions and field ownership before mutations that could overwrite state.
7. Translate vendor errors into actionable codes while retaining raw codes in secure logs for investigation.

## 7. Example 1: Adapter Creating a Repository from a Standard Template

The platform contract only needs the intent:

~~~typescript
type RepositoryIntent = {
  scope: ResourceScope;
  repositoryKey: string;
  templateRef: { templateId: string; revision: string };
  visibility: "private" | "internal";
  defaultBranch: string;
  requiredControls: {
    branchProtection: boolean;
    ciIntegration: boolean;
  };
};
~~~

A Git provider typically requires different fields: organization ID, repository slug, template repository path/commit, privacy enum, project permissions, and an API token. The adapter must look up mappings from platform config/catalog; never let developers pick an organization with permissions exceeding their scope.

~~~mermaid
sequenceDiagram
    participant WF as IDP workflow
    participant A as Repository adapter
    participant G as Git provider
    participant INV as Resource inventory

    WF->>A: ensureRepository(intent, operationKey)
    A->>G: GET repo by stable owner/slug
    G-->>A: Not Found
    A->>G: Create repo from approved template revision
    G-->>A: Created(repoId) or request ID
    A->>G: Read repo + owner + template/config
    G-->>A: Observed metadata
    A-->>WF: APPLIED or ACCEPTED, ResourceRef
    WF->>INV: Save resource mapping + evidence
~~~

If the repository already exists:

- **Matching owner, repo key, and compatible template/required controls:** can return `APPLIED` or `ALREADY_MATCHED` per contract.
- **Same name but different owner:** return `RESOURCE_CONFLICT`; do not adopt another tenant's repo.
- **Already has user commits:** do not reset content just to "re-sync template" when the workflow is retried.
- **Template revision is no longer valid:** report `INVALID_INPUT` or `POLICY_DENIED`, depending on the restriction source.
- **Timeout after create:** look up using the stable key and provider request ID; do not rename and create a second repo.
- **Mandatory branch protection unsupported by provider:** report `UNSUPPORTED_CAPABILITY` before any side effect if possible; avoid creating a repo only to discover missing guardrails afterward.

### Boundary with the Template Engine

The template engine prepares the repository skeleton and standard manifests, while the Git adapter handles API calls to create/update the repository **per contract**. Do not let the adapter decide the "latest template" on each retry; the workflow must persist `templateVersion/commit` to resume deterministically.

## 8. Example 2: Kubernetes Adapter for a Deployment

The platform intent might look like:

~~~json
{
  "serviceId": "orders-api",
  "environment": "dev",
  "imageDigest": "sha256:<digest>",
  "replicas": 3,
  "resourcePolicy": "golden-path-web-v2",
  "desiredRevision": 14
}
~~~

The Kubernetes adapter maps `serviceId/environment` to the cluster, namespace, Deployment name, and container name managed by the catalog/config. In many IDPs, **GitOps/controllers are the primary writer**: in that case, the adapter writes the desired state to Git/CRDs and observes reconciliation, rather than patching the Deployment directly at the same time.

### Two Integration Paths to Distinguish

| Integration Path | Adapter Responsibility | Strengths | Watch Outs |
| --- | --- | --- | --- |
| **Direct Kubernetes API** | Apply/patch managed resources with identity and version | Fast execution, direct observation | Can conflict with GitOps/HPA/other controllers |
| **GitOps/CRD desired state** | Write desired config or custom resource, watch controller | Single source of truth and convergence model | Eventual consistency; must distinguish merged/applied/ready |

If the platform uses GitOps, an API returning `ACCEPTED` after persisting the desired config does not mean the Deployment is Ready. The observer adapter needs to capture the **requested revision/generation** and runtime conditions.

Illustrative comparison example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: team-orders-dev
  generation: 14
spec:
  replicas: 3
  template:
    spec:
      containers:
        - name: app
          image: registry.example.internal/orders@sha256:<digest>
status:
  observedGeneration: 14
  updatedReplicas: 3
  readyReplicas: 3
  availableReplicas: 3
~~~

This is an abbreviated snippet, not a manifest ready to apply directly to a cluster. For a Deployment, the adapter needs to verify actual controller/rollout conditions, the image digest, and required endpoint checks; `observedGeneration` equaling 14 or `readyReplicas=3` alone is **not sufficient** to prove all application conditions are met.

### Managing Optimistic Concurrency

An old worker must not patch image A after a new desired revision B has been accepted. `resourceVersion`/compare-and-set, Server-Side Apply, and field ownership can be used according to actual API support; however, the **IDP's desired revision** must still be verified. A `409` conflict is not a network error to blindly retry: the adapter should translate it into `RESOURCE_CONFLICT` with safe precondition details; the workflow decides whether to re-read, supersede, or require user review.

## 9. Example 3: Cloud Database Adapter and Long-Running Operations

Database provisioning APIs are typically **asynchronous**. A call might only return `202 Accepted` and a `providerRequestId` while the resource is being created.

~~~mermaid
sequenceDiagram
    participant WF as Workflow
    participant A as Database adapter
    participant P as Cloud provider
    participant V as Verifier

    WF->>A: ensureDatabase(intent, operationKey)
    A->>P: Create or Ensure with provider token if available
    P-->>A: 202 + requestId
    A-->>WF: ACCEPTED(providerRequestId)
    WF->>V: Schedule durable observation
    V->>A: observeDatabase(requestId/resourceKey)
    A->>P: Describe operation + resource
    P-->>A: CREATING
    A-->>V: PROVISIONING + observedAt
    V->>A: Re-observe on schedule
    P-->>A: AVAILABLE
    A-->>V: READY + account/region/tier/owner
    V-->>WF: Verification MATCHED
~~~

A normalized database contract should record:

| Field | Purpose |
| --- | --- |
| Engine/major version | Application compatibility and policy |
| Tier/resource profile | Cost/quota limits |
| Provider account, region | Residency and environment isolation |
| Network/access profile | Prevents uncontrolled open access |
| Backup/retention policy | Data and environment protection |
| Secret reference | Links credentials without returning raw passwords |
| Stable resource/business key | Prevents duplicate creation on retry |
| Readiness/completion policy | Defines whether provider `AVAILABLE` suffices or connectivity is required |

Avoid forcing all providers into a single database tier enum if tiers have differing capabilities. The platform can publish **profiles** such as `small/medium` with minimum requirements (vCPU/memory/storage/availability), and the adapter selects a valid configuration and records the **effective configuration** actually provisioned.

If a provider lacks mandatory HA or backup for production, the adapter must block or report unsupported. Never silently lower product standards just to "get a database created."

## 10. Normalizing States: Accepted, Applied, Ready, and Degraded

A common design mistake is mapping every 2xx response to `SUCCEEDED`. Submission outcomes must be distinguished from resource states:

| Platform State | Meaning | Source Examples |
| --- | --- | --- |
| `NOT_SUBMITTED` | Side effect not yet sent | Step not yet claimed or adapter not yet called |
| `ACCEPTED` | Target system accepted request and may be processing | HTTP 202, provider operation ID |
| `APPLIED` | Configuration/resource written at target source | Valid Repo ID, Kubernetes spec updated |
| `PROVISIONING` | Resource is converging | DB creating, rollout in progress |
| `READY` | Contract usability conditions verified | DB available + binding, deployment rollout on target revision |
| `DEGRADED` | Resource exists but fails desired health | Pod failing, DB degraded |
| `DELETING` | Delete request accepted, completion unverified | Kubernetes finalizer/provider delete operation |
| `REMOVED` | Deletion conditions verified per contract | Resource UID gone or appropriate terminal state |
| `UNKNOWN` | Unable to observe or write outcome unclear | Network timeout, provider outage |
| `CONFLICTED` | State/owner/version mismatch | Same name but different UID, stale revision |

Not every adapter needs to support **all** states. Specialized ports can use stricter enums, but overall mapping must distinguish "request received" from "resource usable."

### Point-in-Time State vs. Historical Outcome

A job might reach `SUCCEEDED` at 09:00 because the database became `READY`; by 10:00 the DB becomes `DEGRADED`. These are two separate facts: **the provisioning operation succeeded at the time of verification**, while **current resource health has an issue**. The observer adapter provides `observedAt`, and the IDP should not rewrite job history to claim it "never succeeded."

## 11. Normalizing Errors: Do Not Map HTTP Statuses Mechanically

Two providers can return the same HTTP status for different reasons. An HTTP `403` might be a valid policy denial, or a worker credential missing permissions expected by the design. A `404` might mean a nonexistent resource, or eventual consistency right after creation.

A suggested classification table:

| Provider Signal | Context | Platform Error | Action |
| --- | --- | --- | --- |
| `400/422` due to invalid region/tier value | Specific payload error | `INVALID_INPUT` | Developer fixes input |
| `403` because production environment is forbidden | Business guardrail | `POLICY_DENIED` | Change environment or request approval |
| `403` because worker identity lacks expected RBAC | Execution plane config | `PLATFORM_DEFECT` | Platform fixes permissions per least privilege |
| `409` resource name already used by another team | Owner conflict | `RESOURCE_CONFLICT` | Do not overwrite; investigate mapping |
| `409` due to object version change | Optimistic concurrency | `RESOURCE_CONFLICT` | Workflow re-reads/evaluates desired version |
| `429` | Rate limit | `TRANSIENT` or `CAPACITY_OR_QUOTA` per semantics | Honor `Retry-After`, throttle requests |
| Temporary `502/503` | Provider disruption | `TRANSIENT` | Bounded retry/backoff if safe |
| Timeout on read-only command | No write side effect | `TRANSIENT` | Retry read within deadline |
| Timeout after create DB command | Side effect may have occurred | `UNKNOWN_OUTCOME` | Observe before retrying write |
| `404` immediately after create | Provider eventual consistency | `NOT_FOUND_PENDING` in observer | Wait/look up operation ID |
| `404` after provider confirms delete | Delete completed per contract | `REMOVED` | Verify UID/owner/retention if needed |
| API lacks support for required condition | Capability mismatch | `UNSUPPORTED_CAPABILITY` | Select appropriate path/provider |

A mapper should not simply do `if status >= 500 then retry`. It also needs:

- Operation type: read or write?
- Provider request ID: can the outcome be queried?
- Idempotency guarantee: does the provider support tokens or unique resource keys?
- Resource owner/UID/version: is it safe to apply updates?
- Are deadline and retry budget still available?
- Is the error part of business policy or a system failure?
- Is there a published `Retry-After` or quota/rate limit?

### Do Not Leak Raw Exceptions Through the Contract

Never return SDK stack traces, URLs containing tokens, or raw cloud responses to the portal. The adapter can provide a `safeMessage` and a stable `code`; internal logs store `providerRequestId`, operation name, provider error code, and correlation under controlled access.

## 12. Retries, Idempotency, and Unknown Outcomes Must Be Designed Together with the Contract

An adapter cannot assume "calling the same method again" is safe. After a timeout on a write command:

1. The provider might **not have received** the command.
2. The provider might **have received and be processing** it.
3. The provider might **have completed the side effect, but the response was lost**.

If the adapter generates a new operation key on retry, it might create two databases or two pipelines. A solid contract must have a **stable operation key** for the same intent and an **observe/lookup** method by request/resource key.

~~~mermaid
flowchart TD
    A["Send write command with stable operationKey"] --> B{"Is outcome known?"}
    B -->|Definitely applied| C["APPLIED + ResourceRef"]
    B -->|Accepted for long processing| L["ACCEPTED + providerRequestId"]
    B -->|Timeout/lost response| U["UNKNOWN_OUTCOME"]
    U --> O["Observe by requestId/resourceKey/owner"]
    O --> D{"Outcome verified?"}
    D -->|Matches resource/intent| C
    D -->|Definitely not applied and retry safe| R["Retry with same operationKey"]
    D -->|Unclear/owner conflict| H["VERIFYING / NEEDS_PLATFORM_ACTION"]
    R --> A
    L --> O
~~~

### Two Layers of Idempotency

- **IDP request idempotency:** Repeated `POST /services` with the same `Idempotency-Key` and payload returns the already accepted operation; does not create a new job.
- **Adapter side-effect idempotency:** Calling the provider multiple times with the same `operationId:stepKey` must not create unintended duplicate resources; otherwise it must return `UNKNOWN_OUTCOME` for reconciliation.

Provider tokens are only useful if the API genuinely supports them, the token scope and TTL cover the retry window, payloads match, and there are no out-of-contract side effects. For providers without tokens, stable resource names, unique constraints, lookup + owner checks, serialized writers, or controllers can be used; **check-then-create alone cannot fully prevent races** without server-side constraints.

### Do Not Let Adapters Retry Indefinitely on Their Own

The workflow or execution policy should hold the **step-level retry budget and deadline**; the adapter can perform very brief retries on network read errors if counted toward the shared budget. Default SDK retries must be inspected. If a worker retries 3 times and the SDK retries 3 times per attempt, the provider may receive up to 9 calls for a single step before the workflow knows.

## 13. Async APIs: Separating Submit, Observe, and the Completion Contract

Some underlying APIs are synchronous with resource creation; others return a long-running operation. If a platform port only has a single `create(): ResourceRef` function, an adapter for an async provider is forced to either:

- Block for minutes inside an HTTP request; or
- Return "resource created" prematurely; or
- Fabricate a resource ID before the provider has one.

A better contract has two phases:

~~~typescript
interface LongRunningResourcePort<TIntent, TObservation> {
  submit(
    intent: TIntent,
    ctx: OperationContext
  ): Promise<Submission>;

  observe(
    lookup: ResourceLookup,
    ctx: ReadContext
  ): Promise<TObservation>;
}

type ReadContext = {
  operationId: string;
  correlationId: string;
  scope: ResourceScope;
  deadlineAt: string;
};

type ResourceLookup = {
  operationKey: string;
  providerRequestId?: string;
  providerResourceId?: string;
  logicalResourceKey: string;
};
~~~

The workflow saves the `Submission` along with state/job ledger, then schedules **verification** and completes once the observer confirms the required conditions. Do not hold a worker slot just to `sleep` for hours waiting on a cloud operation. Durable timers/queues/callbacks enable resumption after restarts.

### Corresponding IDP API Response

~~~http
POST /v1/databases HTTP/1.1
Authorization: Bearer <user-access-token>
Idempotency-Key: payments-dev-db-14
Content-Type: application/json

{"serviceId":"billing-api","environment":"dev","profile":"postgres-small"}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-141
Content-Type: application/json

{"operationId":"op-141","status":"ACCEPTED"}
~~~

`202 Accepted` from the IDP API should only be returned once the **job is durably persisted**. It does not mean the provider has been called or the database is `READY`. While the operation is `VERIFYING`, the portal should show the next check/deadline and safe actions, without encouraging users to click create again.

## 14. Security Boundaries: Avoiding Turning the Adapter into a Confused Deputy

An adapter with strong credentials can be abused if a client simply sends a resource name and causes the worker to act on its behalf. This is the **confused deputy** risk: a privileged actor executes commands based on an unvalidated or improperly scoped request.

Basic controls:

| Layer | Rule |
| --- | --- |
| Authentication | Identify user/service identity before API admission |
| Authorization | Verify user permission to act on the service/team/environment |
| Catalog mapping | Map tenant/service to account/project/namespace from a trusted source |
| Policy | Validate template, tier, region, network, quota, and approval |
| Workload identity | Each adapter/worker has least-privilege permissions per provider/scope |
| Secret management | Credentials fetched by reference; never store raw tokens in job history |
| Transport | TLS, hostname verification, and allowlisted endpoint configuration |
| Input validation | Do not accept arbitrary paths/URLs to invoke providers with privileged tokens |
| Output handling | Redact secrets, never return provider exceptions containing sensitive data |
| Audit | Record requester, policy/version, adapter/action, resource ID, outcome |

For example, a `KubernetesAdapter` used by a `dev` deploy template should not have `cluster-admin` across the entire cluster. If cluster-level namespace creation is needed, use a **dedicated provisioning worker** with tightly constrained privileges and stricter admission; normal deploy workers use namespace-scoped RBAC.

### Rechecking Policy at Side-Effect Time

A job might sit in a queue for 30 minutes. Meanwhile, the service owner might change, production approval might expire, or permissions might be revoked. Adapters/workflows must not treat stale admission checks as permanent authorization. Before privileged side effects, the execution layer should verify that **policy is still valid for the current operation/version/scope**. If the policy engine is unavailable, missing responses must not default to `ALLOW`.

### Do Not Pass Long-Lived User Tokens in Queues

Instead of distributing user access tokens in messages, store `requesterSubject` and the policy decision reference, and use a least-privilege workload identity constrained by verified tenant/resource bindings. If a provider requires delegated user auth, design time-bound delegation with proper refresh/revocation and auditing; never copy indefinite credentials into workflow state.

## 15. Schema Validation and Mapping Must Have Clear Invariants

An adapter often contains logic to translate names, scopes, defaults, and profile configurations. This logic must be **deterministic** and tested.

For example:

| Platform Field | Mapping/Provider Field | Condition |
| --- | --- | --- |
| `serviceId` | Repository slug / Kubernetes name | Character normalization; collision-free, stable across retries |
| `environment=dev` | Cloud account + cluster + namespace | Mapped from catalog/config, not self-declared by client |
| `databaseProfile=small` | Specific tier/CPU/storage | Meets minimum requirements and budget |
| `templateRevision` | Git template commit | Pinned revision, does not drift to latest on retry |
| `networkProfile=internal` | Private networking/security groups | Never falls back to public |
| `resourceOwner` | Team access/labels/provider tags | Combined with real owner verification to prevent misadoption |
| `desiredRevision` | Git SHA/CRD generation/provider version | Prevents stale workers from overwriting newer intent |

Example profile mapping:

~~~yaml
# Illustrative model, not a standard cloud vendor configuration.
profiles:
  postgres-small:
    engine: postgres
    requiredAvailability: single-zone
    minStorageGiB: 20
    networkAccess: private
    backupRequired: true

bindings:
  dev:
    provider: database-provider-a
    accountRef: cloud-dev-account
    regionPolicy: approved-dev-regions
    credentialRef: workload-identity-db-dev
~~~

If a provider cannot satisfy `backupRequired=true`, the adapter must report unsupported/invalid. Never silently drop requirements just to finish a request. **Provider defaults are not automatically IDP-approved defaults.**

### Validate Before and After Mapping

- **Before:** are contract schema and request permissions valid?
- **During mapping:** does the provider require information not yet expressed by the contract? Are capabilities missing?
- **After:** does the effective request stay within policy/quotas and exclude forbidden fields?
- **On read-back:** does the actual resource match the effective request and approved owner?

Do not compare only against the initial client input; store **normalized intent and effective configuration** as evidence to avoid mismatches caused by provider defaults.

## 16. Provider-Specific Extensions: Controlled Extensibility

Overly generic abstractions typically fall into one of two extremes:

- **Lowest common denominator:** stripping important features so all providers look alike.
- **Leaky abstraction:** stuffing the entire JSON/SDK model into the contract, coupling the platform to a provider.

One solution is layering:

1. **Core contract:** mandatory requirements for every provider of a capability (identity, owner, stable status, error semantics).
2. **Profiles/capabilities:** meaningful product feature sets (backup, HA, private network, branch protection).
3. **Controlled provider-specific extensions:** explicit namespace, schema/version, policy validation, and restricted to authorized users.
4. **Unsupported:** return explicit errors; never "ignore unknown fields" for security-impacting fields.

~~~json
{
  "resourceType": "ManagedPostgres",
  "profile": "production-ha",
  "extensions": {
    "database-provider-a/v1": {
      "maintenanceWindow": "sun-02-00"
    }
  }
}
~~~

Structure for illustration only. An extension must never allow a caller to arbitrarily set `publicAccess=true` to bypass core network policies. Precedence rules must be defined: **mandatory platform guardrails always override** user provider customizations.

## 17. Concurrency and Rate Limits: Protecting Providers Without Hiding Errors

The adapter is the right place to instrument **provider-specific rate limits**, though overall capacity policy still belongs in the execution scheduler/quota layer.

For instance, a DB creation step may need:

- One global side-effect permit.
- One tenant permit.
- One `cloud-account-A/create-db` permit.
- A token from the requests-per-second rate bucket.
- A resource key lock so two DBs with the same identifier are not created simultaneously.
- A step-level retry budget and deadline.

~~~mermaid
flowchart TD
    I["Step dependencies met"] --> P{"Policy and quota still valid?"}
    P -->|No| D["BLOCKED_POLICY / QUOTA_EXCEEDED"]
    P -->|Yes| C{"Concurrency/rate permit available?"}
    C -->|No| W["WAITING_CAPACITY; durable reschedule"]
    C -->|Yes| A["Adapter submit with operationKey"]
    A --> O["Observe outcome"]
    O --> R{"Ready, retry, verify, or conflict?"}
    R -->|Ready| S["Persist verified result"]
    R -->|Transient error| B["Bounded backoff + jitter"]
    R -->|Unclear| V["VERIFYING, no blind create"]
    R -->|Conflict| E["Report owner/version mismatch"]
    B --> C
~~~

Adapters should not swallow `429` and wait indefinitely inside an HTTP call. They can normalize `Retry-After` and rate-limit headers, then return the status to the scheduler for bounded rescheduling. If an SDK retries automatically, actual attempt counts must be known so load is not multiplied beyond budget.

### Multi-Layered Timeouts

- **API admission timeout:** time to accept/commit the job, not time to provision the resource.
- **Provider call timeout:** limit for a single submit/observe call.
- **Step deadline:** total activity/retry duration.
- **Operation deadline:** entire golden path duration.
- **Readiness deadline:** time allowed for resource convergence.
- **Lease/visibility timeout:** worker/queue claim ownership; does not mean the provider cancels the side effect.

The adapter receives the **remaining deadline budget** rather than a fixed timeout longer than the job's remaining time. On write timeouts, never assume the operation did not execute.

## 18. Adapters and Reconciliation: Read Reality Before Mutating

An adapter exposing only write methods easily turns into a loop of "re-running Create/Update whenever not yet Ready." Design **observers** and a **comparison contract** to distinguish:

| Observation | Meaning | Decision |
| --- | --- | --- |
| `MATCHED_READY` | Resource has right ID/owner/spec and is Ready | Do not mutate; complete step |
| `MATCHED_NOT_READY` | Resource matches but is provisioning/rolling out | Wait within deadline or await events |
| `NOT_FOUND_PENDING` | May not be visible yet due to eventual consistency | Keep reading, do not conclude uncreated |
| `CONFIRMED_NOT_APPLIED` | Evidence confirms request was not applied | Retry write if safe |
| `CONFIG_MISMATCH` | Resource differs from desired state | Check drift, version, and ownership |
| `OWNERSHIP_MISMATCH` | Same-named resource has different owner/UID | Do not adopt/delete; investigate |
| `STALE_GENERATION` | Outcome belongs to an older intent | Do not overwrite newer state |
| `OBSERVATION_UNAVAILABLE` | Provider unreadable | Bounded read retry, keep `VERIFYING` |
| `DELETING` | Delete sent, resource still exists | Observe finalizer/provider operation |
| `REMOVED` | Deletion verified per policy | Close cleanup action |

### Read-After-Write Is Not Always Immediately Consistent

A create accepted at 09:00 might not show up via list/describe endpoints at 09:00:02. A `404` right after create does not always prove no side effect occurred. Adapters need to know whether a provider has **eventual consistency**, request-status endpoints, observation lag, and how to look up resources by stable keys.

### Only Modify Fields You Own

A GitOps controller may own manifests, an autoscaler may own replicas, and the IDP may own image release intent. Adapters must not `replace` an entire Deployment if doing so erases changes made by other field owners. Where providers support versions/field ownership, use appropriate preconditions; otherwise serialize writers and define guarantee boundaries.

Reconciliation **does not mean automatically deleting every resource missing from inventory**. Orphaned or unowned resources require triage, retention checks, and data checks prior to cleanup.

## 19. Persisting Durable State and Evidence Outside the Adapter

An adapter is often invoked inside a worker that may be killed at any moment. To allow workflows to resume, persist sufficient information:

| Stored in Job/Effect Store | Reason |
| --- | --- |
| `operationId`, `stepKey`, `attemptId` | Correlate commands and outcomes |
| `contractVersion`, `adapterVersion` | Know which semantics apply |
| `normalizedIntent`, `effectiveConfigHash` | Replay/verify without altering intent |
| `resourceKey`, `ownerTenant` | Locate resource and enforce authorization scope |
| `operationKey`, `providerRequestId` | Query outcome after timeout/restart |
| `providerResourceId`, `resourceUid` | Prevent misidentifying reused names |
| `effectStatus` and `verificationStatus` | Distinguish SUBMITTED/UNKNOWN/READY |
| `desiredVersion`, `observedVersion` | Block stale callbacks/workers |
| `nextVerifyAt`, `deadlineAt` | Durable timer |
| `safeErrorCode`, `retryBudget` | Bounded error handling |
| `evidenceRef`, `observedAt` | Audit and investigation |
| `policyDecisionRef` | Explain authorization decision at that time |

Data should be stored in the coordinator/job ledger within appropriate transaction boundaries; **never store it solely in adapter RAM**. Do not force adapters to write directly into dozens of application tables inconsistently. Let the adapter return immutable `Submission`/`Observation` results to the workflow, and let the workflow commit the ledger/outbox.

If a worker dies after the provider performs a side effect but before the DB commit, the next adapter invocation must be able to **observe by operation key/resource ID**. Reconcile before calling the write operation again.

## 20. A Clearly Layered Sample Adapter Implementation

TypeScript pseudocode example for a repository creation provider. This code illustrates logic only; `providerClient` and `policyContext` methods are not real SDKs.

~~~typescript
class ManagedRepositoryAdapter implements RepositoryProvisioningPort {
  constructor(
    private readonly directory: ProviderDirectory,
    private readonly providerClient: GitProviderClient,
    private readonly mapper: RepositoryMapper,
  ) {}

  async ensureRepository(
    intent: RepositoryIntent,
    ctx: OperationContext,
  ): Promise<Submission> {
    // Context must be created and authorized by the execution layer.
    const binding = await this.directory.resolveGitBinding(ctx.scope);

    this.mapper.assertAllowed(intent, binding, ctx);
    const address = this.mapper.stableRepositoryAddress(intent, binding);

    // Lookup first; do not treat matching name as owned resource.
    const existing = await this.providerClient.findByAddress(address);
    if (existing) {
      this.mapper.assertOwner(existing, ctx.scope);
      this.mapper.assertCompatible(existing, intent);
      return {
        kind: "APPLIED",
        resource: this.mapper.toResourceRef(existing, ctx.scope),
      };
    }

    try {
      const request = this.mapper.toCreateRequest(
        intent, binding, ctx.operationKey,
      );
      const receipt = await this.providerClient.create(request);

      if (receipt.kind === "ASYNC_ACCEPTED") {
        return {
          kind: "ACCEPTED",
          providerRequestId: receipt.requestId,
        };
      }

      return {
        kind: "APPLIED",
        resource: this.mapper.toResourceRef(
          receipt.repository, ctx.scope,
        ),
      };

    } catch (error) {
      // Ambiguous errors must be returned for workflow reconciliation.
      return this.mapper.normalizeProviderError(error, ctx);
    }
  }

  async observeRepository(
    lookup: RepositoryLookup,
    ctx: ReadContext,
  ): Promise<RepositoryObservation> {
    const binding = await this.directory.resolveGitBinding(ctx.scope);
    const raw = await this.providerClient.findByOperationOrAddress(
      binding, lookup,
    );
    return this.mapper.toObservation(raw, lookup, ctx.scope);
  }
}
~~~

The pattern above still requires production safeguards:

- **Check-then-create race:** two workers may simultaneously observe the repo does not exist. Server-side unique identity, IDP resource serialization, or handling `AlreadyExists` via lookup/owner validation is required.
- **Cancellation:** once a job is canceled, the adapter stops initiating new side effects; commands already sent must still be reconciled.
- **Timeout:** each call respects the remaining deadline and local wait cancellation, without promising the provider stopped.
- **Credentials:** the provider client uses appropriately scoped workload identities/secret references, never raw tokens from requests.
- **Audit:** record provider request ID, non-sensitive error/decision codes, and correlation.
- **Provider errors:** only the normalizer knows SDK exceptions; the workflow receives standard error codes.
- **Policy:** adapters must never switch dev to production or widen privileges to succeed.
- **State semantics:** `APPLIED` is not `READY` if the contract also requires verified branch protections/CI integration.

For write operations involving multiple sub-operations such as creating a repo then configuring branch protection, consider **splitting into two explicit workflow steps** if each step has distinct side effects, permissions, retries, or compensation. Do not hide partial success inside a long, hard-to-recover adapter.

## 21. Contract Tests: Testing Adapters Against Platform Invariants

Unit testing mappers alone is necessary but insufficient. An adapter can pass unit tests and still fail against real providers due to auth, rate limits, eventual consistency, or version semantics.

Testing should span multiple layers:

| Layer | What Is Tested? | When |
| --- | --- | --- |
| **Schema/contract tests** | Request/response types, required fields, enums/versions | Every contract change |
| **Pure mapping tests** | Scope, name, owner, profile, error/status mapping | Every mapper commit |
| **Port conformance tests** | `ensure/observe` invariants, idempotency, errors | Every adapter implementation |
| **Provider sandbox tests** | Real API/SDK, permissions, capabilities, rate, consistency | CI in isolated environment |
| **Workflow integration tests** | Job state, outbox, retries, unknown outcomes, compensation | Every golden path |
| **Security tests** | Cross-tenant isolation, credential/privilege boundaries | Before rollout, on policy changes |
| **Fault injection** | Timeout after side effect, 429/503, duplicate callbacks, crashes | Periodically and before major upgrades |
| **Compatibility tests** | v1/v2 contracts, old/new adapters, old workflow histories | During migrations |

### Reusable Contract Test Suite Across Adapters

~~~typescript
// Pseudocode styled like a test suite; not tied to a real framework.
function repositoryPortContract(factory: AdapterTestFactory) {
  test("same operation key does not create duplicate repo", async () => {
    const port = await factory.newPort();
    const intent = factory.validIntent();
    const ctx = factory.validContext("op-1:repo");

    await port.ensureRepository(intent, ctx);
    await port.ensureRepository(intent, ctx);

    const resources = await factory.listResourcesFor(intent);
    expect(resources).toHaveLength(1);
  });

  test("existing repo with foreign owner is never adopted", async () => {
    const port = await factory.newPort();
    const intent = factory.validIntent();
    await factory.seedForeignOwnedRepo(intent);

    const result = await port.ensureRepository(
      intent, factory.validContext("op-2:repo"),
    );
    expect(result.kind).toBe("REJECTED");
    expect(result.error.category).toBe("RESOURCE_CONFLICT");
  });

  test("timeout after accepted write is not called not-created", async () => {
    const port = await factory.newPort();
    await factory.simulateAmbiguousWriteTimeout();

    const result = await port.ensureRepository(
      factory.validIntent(),
      factory.validContext("op-3:repo"),
    );
    expect(result.kind).toBe("UNKNOWN_OUTCOME");
  });
}
~~~

This is **conceptual test code**. Some providers can only guarantee deduplication within a given scope or time window; tests must state those conditions and evaluate those limits. If a port promises something the provider cannot uphold, update the contract/capabilities rather than faking tests to pass.

### Consumer-Driven Contracts

The portal/workflow can publish mandatory expectations: `UNKNOWN_OUTCOME` state is accepted, `POLICY_DENIED` error codes include `userAction`, `ResourceRef` carries owner/UID, and `READY` always carries evidence. When adapters upgrade, contract tests reveal whether changes break consumers.

## 22. Testing Failures and Races at Provider Boundaries

A useful test matrix:

| Fault | What Adapter and Workflow Must Do |
| --- | --- |
| Provider returns 2xx but resource not yet Ready | Return `ACCEPTED/APPLIED` accurately; do not report early workflow success |
| Create resource times out after provider created it | `UNKNOWN_OUTCOME`, observe via stable key, no duplicate creation |
| Read-after-write temporarily returns `404` | Do not immediately conclude uncreated |
| Provider returns `429` with `Retry-After` | Normalize and schedule retry within budget |
| Prolonged provider `503` | Bounded retry, circuit breaker, and clear state |
| `403` due to business policy | `POLICY_DENIED`, do not retry to bypass permissions |
| `403` due to misconfigured worker RBAC | `PLATFORM_DEFECT`, do not escalate to admin |
| Duplicate repository name but different owner | `RESOURCE_CONFLICT`, prevent misadoption |
| Same-named resource deleted and recreated with new UID | Do not treat as old result if UID/version mismatches |
| Stale worker sends update after newer desired revision | CAS/fencing/precondition blocks stale write |
| Provider lacks required branch protection | `UNSUPPORTED_CAPABILITY` before side effect if possible |
| Two workers concurrently create repo | Unique key/provider conflict + owner lookup, no duplicate |
| Git API created repo but CI setup fails | Workflow records partial success, compensator per policy |
| Kubernetes patch succeeded but Pod not Ready | Observer adapter reports completion contract not yet met |
| Duplicate Kubernetes webhook/event arrives | Inbox/conditional transition prevents completing step twice |
| Provider request ID belongs to another tenant | Correlation and authorization block applying to job |
| Adapter lacks production cloud project permissions | Never fall back to broader credentials/privileges |
| Secret manager returns old revoked credential | Do not proceed with unauthenticated mutation; recheck properly |
| Provider SDK changes error type | Contract tests catch incorrect mapping |
| Adapter v2 deployed while v1 job awaits | Version routing or migration preserves guarantees |
| Adapter restarts between write and DB commit | Effect journal and observe enable recovery |
| Delete request accepted while resource still Deleting | Do not report `REMOVED` before verification |
| Resource holds data or changed owner | Compensation does not blindly delete |
| Queue backlog and SDK retry simultaneously | Rate/concurrency budgets do not multiply out of control |

Test results must verify **real side effects** (resource count, owner, revision, quota), not just the return value of a mocked method.

## 23. Versioning Contracts and Managing Adapter Changes

An IDP outlives any single SDK lifecycle. Git providers may be swapped, cloud accounts changed, Kubernetes versions upgraded, or workflows refactored. **Version the boundaries**:

| Component | What Needs Versioning | Risk |
| --- | --- | --- |
| Platform port/DTO | Fields, enums, states, errors | Consumer misreads data |
| Adapter implementation | Mapping logic, retry/capability behavior | One provider changes semantics |
| Provider SDK/API | Endpoints/versions/error fields | Adapter incompatibility |
| Resource profile | Tier/network/backup mappings | Provisions non-standard resources |
| Template | Generators, manifests, and policy assumptions | Old jobs resume under new templates |
| Workflow | DAG and completion policy | Wrong replay or compensation |
| Observation schema | How evidence/version is stored | Cannot read older history |

### Evolution Rules

1. Prefer **backward-compatible** changes: add optional fields with explicit defaults, preserve meanings of existing enums.
2. Do not change `READY` from "provider available" to "endpoint healthy" without bumping the completion policy/version.
3. For new required fields, provide migrations or v1/v2 adapters during transition periods.
4. In-flight jobs must pin `contractVersion`, `workflowVersion`, `templateRevision`, and the committed normalized intent.
5. New provider API versions must pass conformance/contract tests in a sandbox.
6. When deprecating an adapter, identify pending old jobs/callbacks and resume/re-drive paths.
7. Audit policy/capability changes and communicate impacts to template authors/developers.

### Do Not Let Adapters Silently Change Defaults at Runtime

A job started yesterday with the `small` profile must not provision a more expensive tier this morning just because a new adapter mapping changed. The platform must pin the **effective profile/version** or provide explicit migration/approval. Current security guardrails must still be rechecked before side effects; preserving intent history does not mean bypassing newer policies.

## 24. Rolling Out New Adapters Without Increasing Blast Radius

A new adapter can move through stages:

~~~mermaid
flowchart LR
    A["Contract + mapper tests"] --> B["Provider sandbox integration"]
    B --> C["Shadow observe / compare"]
    C --> D["Canary in opt-in dev tenants"]
    D --> E["Limited rollout"]
    E --> F["Broader rollout per policy/SLO"]
    D -->|Error| R["Pause / rollback routing"]
    E -->|Error| R
~~~

**Shadow observe** is read-only mode: the new adapter observes resources and compares mappings against the old adapter without producing side effects. It helps detect differences in status, owner, version, and eventual consistency before switching writers.

During canary:

- Select a specific tenant/environment scope; production requires dedicated criteria.
- Limit operation types, regions, resource counts, and concurrency.
- Compare success/readiness and false successes, not just HTTP latency.
- Record providerRequestId/resourceRef/evidence to support routing rollback.
- Do not switch the executing writer mid-operation without version/ownership handoff.
- Maintain a kill switch to halt **new side effects** while still allowing safe observation/reconciliation.
- Have a plan for partial success if the adapter creates a resource but the workflow fails to finish.

Rolling back adapter code **does not roll back already-created resources**. Those resources must remain in inventory and be governed by workflows/compensation per policy.

## 25. Observability and Integration Operations

An adapter is where provider latency and errors are visible. However, product outcomes must be linked from the self-service API all the way to Ready resources.

| Metric | Question Answered |
| --- | --- |
| `adapter_requests_total{adapter,operation,result}` | Which provider API is failing or rejecting? |
| `adapter_request_duration_seconds{adapter,operation}` | What is the p95/p99 latency of provider calls? |
| `adapter_normalized_errors_total{category}` | How many input/policy/transient/conflict errors occurred? |
| `adapter_unknown_outcomes_total{resource_type}` | How many unclear side effects followed timeouts? |
| `adapter_rate_limited_total{provider}` | Are target API quotas/rates being hit? |
| `adapter_capability_rejections_total{capability}` | Are golden paths requesting missing provider capabilities? |
| `adapter_resource_verification_seconds{kind}` | How long from submit to Verified Ready? |
| `adapter_owner_mismatch_total{kind}` | How many near-misses occurred for misadopting resources? |
| `adapter_status_mapping_conflicts_total` | Are provider callbacks/statuses conflicting? |
| `idp_time_to_service_ready_seconds{template}` | How long does a developer wait for a usable service? |
| `idp_orphan_resources_detected_total` | Are any created resources missing from inventory? |

Labels should have low cardinality; do not attach `operationId`, resource UID, repo names, or usernames to metric labels. Use appropriately access-controlled logs/traces to correlate `correlationId`, `operationId`, `stepKey`, `adapterVersion`, `providerRequestId`, `resourceRef`, and `normalizedErrorCode`. Never log tokens, kubeconfigs, raw passwords, or provider responses containing secrets.

### Runbook When an Adapter Has Mapping Errors

1. Identify the affected adapter/contract version and provider operation; pause canary routing if necessary.
2. Retrieve the operation ID, normalized intent, effective config hash, resourceRef, and providerRequestId.
3. Verify **actual provider state** evidence in the right tenant/account/cluster; do not rely solely on job status.
4. Compare error/status mappings against the contract and capability manifest.
5. Check ownership/UID/version and what actions were already sent; avoid blind write replays.
6. Fix the mapping/client policy in a sandbox environment and run conformance tests.
7. Perform a limited rollout, monitoring false successes, conflicts, cost, and provider rates.
8. Reconcile affected operations; if cleanup is required, execute with explicit policy and approval.
9. Document the incident in audit/runbooks and update platform contract tests to prevent recurrence.

## 26. Scenario Exercises

### Exercise 1 — Port Designed at Too Low a Level

A workflow calls `GitAdapter.post("/orgs/x/repos", body)`, then parses `HTTP 422` and `HTTP 409` with logic inside every template. When changing Git providers, 30 templates have to be edited. How do you change the architecture?

**Hint:** create an `EnsureRepository/ObserveRepository` port, a schema-typed repository intent, and a vendor-specific mapper; normalize the error taxonomy inside the adapter so the workflow receives unified platform errors and states. Templates depend only on capabilities.

### Exercise 2 — Provider Does Not Support a Mandatory Guardrail

The production golden path requires branch protection. Git provider B can create repos, but its API does not offer this feature. Can the adapter return success and log a warning?

**Hint:** no, when it is a mandatory condition. Capability negotiation/validation must block early or select an approved provider/path; never silently drop requirements.

### Exercise 3 — Cloud API Returns 202

The adapter calls create database, receives `202 + requestId`, and immediately returns `SUCCEEDED`. The developer later fails to connect because the DB is `CREATING`. What must be fixed?

**Hint:** separate `Submission.ACCEPTED` from `ResourceObservation.READY`, add durable verification, a completion policy, and timeouts; the IDP only reports Ready once sufficient evidence exists.

### Exercise 4 — Timeout After Creating a Resource

A worker sends `CreateDatabase` and times out. The next attempt creates again under a different name to avoid `AlreadyExists`. What is the risk?

**Hint:** duplicate DB creation and wasted cost. Use a stable operation key, provider request lookup, stable business key naming, and `UNKNOWN_OUTCOME → VERIFYING` before retrying.

### Exercise 5 — Tenant Isolation

A client passes `cloudAccountId=production-admin` in the payload; the adapter uses cloud admin credentials to provision a DB even though the user only has dev permissions. Which boundary failed?

**Hint:** the adapter trusted client-supplied mapping; the platform must resolve accounts from the catalog/policy, enforce scoped identities, and recheck authorization prior to side effects.

### Exercise 6 — SDK Error Format Changed

A new provider SDK moves rate-limit errors from a `TooManyRequests` exception into a new error body; the adapter returns `PLATFORM_DEFECT` instead of `TRANSIENT` and jobs halt. How do you prevent recurrence?

**Hint:** adapter conformance tests pinned to SDK/API versions, mapping based on reliable codes/headers and 429 cases, stable contract errors, and canary rollouts with metrics.

### Exercise 7 — GitOps and Direct Writer

A template deploys via GitOps, yet the Kubernetes adapter also patches the image directly for speed; afterward, the image flips back and forth between two versions. What should be done?

**Hint:** designate a single owner of desired state; the adapter updates Git/CRD/revision and observes the controller, without adding a second writer to the same field. Verify version/generation and readiness.

### Exercise 8 — Contract Version Changes While Job Is Waiting

A job started under workflow v1 with profile `postgres-small` and is awaiting approval. Adapter v2 changes the `small` mapping to a different tier. After approval, can the new mapping be used immediately?

**Hint:** preserve the job's normalized intent/effective profile/contract version; changes require migration or a controlled decision, alongside rechecking current policy. Never silently provision a resource differing from the approved intent.

## 27. Adapter Design Checklist for Internal Developer Platforms

1. **Start from product capabilities:** define what users want to achieve; do not copy provider API structures into the platform contract.
2. **Separate ports and adapters:** workflows speak business language; adapters handle SDK/HTTP and mapping.
3. **Define typed data models:** intent, scope, resourceRef, operationKey, submission, observation, errors, and evidence.
4. **Support real differences:** capability discovery/validation; unsupported capabilities must be explicitly reported.
5. **Specify completion semantics:** accepted, applied, ready, degraded, deleting, and removed are not synonymous.
6. **Translate errors contextually:** source operation, read/write, policy/RBAC, idempotency, and eventual consistency.
7. **Two-layer idempotency:** API requests prevent duplicate submissions; adapter side effects have stable keys and observation paths.
8. **Never blindly retry writes:** timeouts after side effects must verify before retrying.
9. **Use durable workflow state:** intent/version/effect evidence and outbox/inbox managed by the coordinator.
10. **Enforce authorization at every boundary:** user authz, catalog mapping, current policy, and least-privilege workload identity.
11. **Protect sensitive data:** credentials from secret manager, redacted logs/error responses.
12. **Prevent stale writes:** resource UID/version, desired generation, compare-and-set/field ownership, or single writer.
13. **Bound provider load:** rate/concurrency limits, retry budgets, backoff/jitter, and circuit breakers.
14. **Do not hide partial success:** multi-step side effects require workflows with transparent compensation/forward recovery.
15. **Maintain reusable contract tests:** unit mapping, provider sandbox, fault injection, security, and compatibility.
16. **Version contracts and effective profiles:** older jobs can resume across adapter/template/SDK upgrades.
17. **Roll out with limited blast radius:** shadow reads, canary, pause/kill switch, and resource inventory.
18. **Observe by value:** measure time-to-ready, normalized errors, unknown outcomes, false successes, and orphan resources.
19. **Maintain runbooks for mapping failures:** inspect provider state before fixing; do not blindly replay side effects.
20. **Keep product ownership clear:** adapters must not become a second policy engine, workflow engine, or service catalog.

## Key Takeaways

**An adapter is not merely an SDK wrapper.** It is the semantic boundary between the **intents and guarantees of the Internal Developer Platform** and the **APIs, states, errors, permissions, and latency of underlying systems**. A good adapter translates standard requests into accurate provider actions, returns verifiable outcomes, honestly reports unsupported capabilities, and protects the system from duplicate retries, stale writes, overly broad permissions, or false successes.

When ports are designed around developer needs and adapters are verified with contract tests, the platform can swap providers or upgrade versions without forcing every template, workflow, and portal to relearn vendor APIs. That is the foundation for **consistent, guardrailed, and operable self-service golden paths**.
