# Designing Integration Boundaries with Internal Services and External Providers

## 1. Why Integration Boundaries Determine Internal Developer Platform Quality

An **Internal Developer Platform (IDP)** does not exist in isolation. Developers interact with a portal or CLI to create services, provision resources, and deploy along **golden paths**, yet the real work happens across many systems: identity directories, Git, CI/CD, secret managers, internal cost services, Kubernetes, cloud providers, managed databases, DNS systems, and observability platforms.

If an IDP calls all these APIs directly from a single handler or lets each template hold credentials and interpret provider errors on its own, the platform quickly runs into severe problems:

- One provider changes its API format and breaks multiple golden paths simultaneously.
- The same "create database" action carries different semantics across two providers.
- Developers see "success" when the external system has merely **accepted the request**, not provisioned the resource.
- A request resent after a timeout creates two resources and incurs extra cost.
- An overly broad service account modifies resources belonging to another team or environment.
- An outage in one internal service blocks the entire self-service API.
- Identity data, secrets, or resource IDs leak beyond required boundaries.
- When a workflow fails, the platform team cannot tell whether the fault lies in the IDP, an internal API, or a provider system.

Proper design requires an **integration boundary** with clear responsibilities, data, identity, and error contracts.

**Learning goals:** after this lesson, learners can map dependencies, design ports/adapters, standardize contracts, establish trust boundaries, choose synchronous APIs/events/webhooks, handle retries/idempotency, and verify integration reliability in **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**.

> **Distinguish two acronyms:** here IDP means *Internal Developer Platform*. When referring to user authentication systems, this article writes **identity provider** or **IdP** to avoid confusion.

## 2. What Is—and Is Not—an Integration Boundary?

An **integration boundary** is the contract and set of controls sitting between a platform capability and a system owned by another party. The boundary defines:

1. **Business purpose:** what capability does the IDP need—verifying teams, creating repositories, provisioning databases, or reading deployment status?
2. **Authoritative party:** who owns the data, decision rights, and final state?
3. **Call contract:** endpoints, events, versions, schemas, authentication, latency, and retry semantics.
4. **Data translation:** how IDP logical intent maps to system-specific APIs/schemas and how responses are normalized.
5. **Trust controls:** what data crosses, which credentials are used, and what scopes are permitted?
6. **Operations:** are there mechanisms to observe, recover, handle drift, upgrade versions, and disable failing integrations?

Separating boundaries **does not mean** creating a dedicated microservice or proxy for every API. In a small product, an adapter module with clear interfaces, tests, and scoped permissions may suffice. Only when isolating load, secrets, providers, or administrative privileges does an adapter merit becoming a separate service/worker.

Nor does a boundary **automatically transfer error accountability** externally: the IDP remains responsible for explaining to developers whether a self-service action has completed, even when executed by a provider.

## 3. Mapping the Integration Ecosystem and Sources of Truth

Before choosing protocols or SDKs, list the systems the IDP collaborates with and who owns each data type.

| Integrated System | IDP Capability Used | Source of Truth | Characteristic Risks |
| --- | --- | --- | --- |
| Internal directory/SSO | Verify identity, groups, account status | Identity provider/directory | Membership lag, revoked permissions |
| Internal service catalog/CMDB | Look up services, owners, dependencies, links | Designated catalog or metadata source | Stale entities, unstable IDs |
| Git server | Create repositories, open PRs, read commits | Git repository and provider API | Name collisions, duplicate webhooks, repo permissions |
| Internal CI/CD | Trigger pipelines, read run/test/release results | Pipeline engine, artifact registry | Queue backlogs, wrong-revision artifacts |
| Internal secret manager | Create secret references and grant runtime access | Secret manager and matching IAM | Secret leakage, rotation, expired tokens |
| Internal quota/cost service | Approve spend, check or reserve quotas | Controlled quota ledger | Race conditions, concurrent requests exceeding quota |
| Kubernetes/GitOps | Create/update workloads or read observed state | Kubernetes API, Git desired state, controllers | Drift, admin rights, sync lag |
| External cloud provider | Provision databases, networks, compute, DNS | Cloud resource management APIs | Rate limits, eventual consistency, wrong account/region |
| External SaaS | Tickets/approvals, monitoring, alerts, or DNS | Relevant SaaS APIs and data | SLAs, API changes, data leaving organization |
| Notification service | Send operation updates or approval requests | Sender event/delivery status | Duplicate sends, slow external endpoints, lost callbacks |

**"Internal" does not automatically mean "fully trusted."** An API running on the same network may still return unverified data, hold overly broad permissions, or deploy independently. **"External" does not mean "unusable,"** though it typically carries different trust domains, legal terms, pricing, quotas, support models, and change cadences.

### 3.1. Four Types of Ownership Must Be Recorded Separately

- **Product owner:** team responsible for the IDP's experience and self-service API.
- **Data owner:** which system is authoritative for owners, membership, desired state, or resource state.
- **Execution owner:** which system actually creates, modifies, or deletes resources.
- **Incident owner:** which team is on call when an integration fails or a provider misses commitments.

Example action provisioning PostgreSQL from cloud:

- IDP owns the contract "create staging database for team `logistics`."
- Directory owns team membership.
- Policy/quota ledger owns limit decisions.
- Cloud provider owns instance creation API and actual resource ID.
- IDP operation store owns request history.
- Platform team owns developer support, coordinating with cloud provider support when needed.

Never write "owner = IDP" in every column: that makes it impossible to know which system to trust when states conflict.

## 4. Ports-and-Adapters Architecture: Keeping IDP Language Provider-Independent

One clean pattern places a **domain API/port** at the IDP boundary and implements **adapters** for each target system. This resembles *hexagonal architecture* or an *anti-corruption layer (ACL)*: provider specifics and terminology do not leak into business workflows or developer interfaces.

~~~mermaid
flowchart TD
    Dev["Developer / Portal / CLI"] --> API["IDP self-service API"]
    subgraph Core["IDP product / domain"]
        API --> Policy["Identity, ownership & policy"]
        API --> Workflow["Operation + workflow"]
        Workflow --> Port["ResourceProvisioningPort"]
        Workflow --> Status["Canonical operation state"]
    end
    subgraph Adapters["Integration adapters / anti-corruption layer"]
        Port --> Internal["Internal service adapter"]
        Port --> CloudA["Cloud provider A adapter"]
        Port --> CloudB["Cloud provider B adapter"]
        Workflow --> Git["Git / CI adapter"]
        Workflow --> Secret["Secret manager adapter"]
    end
    Internal --> InternalSvc["Internal platform service"]
    CloudA --> ProviderA["External API A"]
    CloudB --> ProviderB["External API B"]
    Git --> GitSvc["Git / CI system"]
    Secret --> SecretSvc["Secret manager"]
    InternalSvc -. "Normalized result" .-> Status
    ProviderA -. "Normalized result" .-> Status
    ProviderB -. "Normalized result" .-> Status
~~~

### 4.1. Why Is a Canonical Model Needed?

One provider may return HTTP `201` with an ID and status `CREATING`, another returns `202` with an operation URL, and an internal service emits an event minutes later. From the developer's perspective, all three express **"ensure PostgreSQL matching the approved staging profile."**

The IDP should standardize genuinely shared concepts:

- **Logical resource ID:** stable target, e.g., `payments/billing-api/staging/postgres`.
- **Resource type/profile:** `ManagedPostgres` with `small` or `medium` profile.
- **Desired attributes:** owner, environment, region class, backup policy, and network tier.
- **Provisioning handle:** provider, external resource ID, or remote operation reference.
- **Lifecycle phase:** `ACCEPTED`, `PROVISIONING`, `READY`, `DEGRADED`, `FAILED`, `UNKNOWN` with defined semantics.
- **Observed conditions:** evidenced data, revision, and observation timestamp.
- **Error classification:** `INVALID_INPUT`, `FORBIDDEN`, `QUOTA_EXCEEDED`, `CONFLICT`, `RATE_LIMITED`, `TRANSIENT`, `UNKNOWN_OUTCOME`.

**Do not try to hide every difference.** If provider B lacks a backup profile required by a golden path, the adapter must reject or advertise missing capabilities. Pretending two providers are identical creates illusory "portability."

### 4.2. An Illustrative Port

~~~ts
// Architectural illustrative interface, not a product SDK.
type ProvisionIntent = {
  logicalId: string;
  ownerTeam: string;
  environment: "development" | "staging" | "production";
  profile: "postgres-small" | "postgres-medium";
  regionClass: string;
  desiredRevision: string;
};

type ProvisionHandle = {
  providerId: string;
  logicalId: string;
  externalId?: string;
  remoteOperationId?: string;
  phase: "ACCEPTED" | "PROVISIONING" | "READY" | "FAILED" | "UNKNOWN";
};

type ObservedResource = {
  logicalId: string;
  phase: "PROVISIONING" | "READY" | "DEGRADED" | "FAILED" | "UNKNOWN";
  externalId?: string;
  observedRevision?: string;
  observedAt: string;
  conditions: Array<{ type: string; status: string; reason?: string }>;
};

interface ManagedDatabasePort {
  ensure(intent: ProvisionIntent, operationId: string): Promise<ProvisionHandle>;
  observe(handle: ProvisionHandle): Promise<ObservedResource>;
  capabilities(environment: string): Promise<string[]>;
}
~~~

Additional **update/delete** methods should be designed where actions and lifecycles require them, with retention and data-impact controls. The interface above describes only **ensure/observe** and must be implemented by adapters enforcing concurrency, idempotency, and authorization.

### 4.3. Choosing the Right Level of Abstraction

Do not collapse cloud databases, Git repositories, and DNS records into a featureless `createResource` function lacking semantics. They have different lifecycles, permissions, and Ready criteria. Organize ports around **specific capabilities** such as `RepositoryProvisioning`, `ManagedDatabase`, `DNSRecordManagement`, `ApprovalRequest`, or `DeploymentStatus`, and compose them via workflows into golden paths.

## 5. Designing Contracts: Inputs, Outputs, Versions, and Errors

An integration contract must specify far more than an HTTP method.

### 5.1. Minimum Contract

| Attribute Group | Questions to Answer |
| --- | --- |
| Business action | What resource is created/updated/deleted and why? |
| Subject and scope | Which team, environment, account/project, and owner? |
| Validation | Required fields, data types, profile ranges, size limits? |
| Authentication | Who calls, which credential/identity, which audience? |
| Authorization | Which rules does the IDP check and what else does the target system check? |
| Idempotency | Which key/token protects duplicate requests, in what scope, with what TTL? |
| Response semantics | Accepted, created, ready, or pending? |
| Error contract | 4xx/5xx, retryability, rate limits, reason codes, unknown outcomes? |
| Timeouts | Total deadline, connect/read timeouts, and stop conditions? |
| State lookup | How to query a remote job/resource after a timeout? |
| Versioning | Schema/API/adapter version, deprecation timelines? |
| Audit | Which operation ID, actor, target, policy decision, external request ID? |

The contract must let the IDP **separate request acceptance from actual resource readiness**.

### 5.2. Example Internal Capability Request

~~~http
POST /v1/database-requests HTTP/1.1
Authorization: Bearer <service-access-token>
Idempotency-Key: op-827:db-staging
X-Correlation-ID: corr-827
Content-Type: application/json

{
  "logicalId": "payments/billing-api/staging/postgres",
  "ownerTeam": "payments",
  "environment": "staging",
  "profile": "postgres-small",
  "regionClass": "approved-region",
  "desiredRevision": "rev-12"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/database-requests/req-71
Retry-After: 5
Content-Type: application/json

{
  "requestId": "req-71",
  "phase": "PROVISIONING",
  "externalResourceId": null
}
~~~

Endpoints and IDs are **illustrative**. Adapters must recognize that `202` only proves the target service accepted the request, and the IDP must fetch subsequent states via polling/events—never transition the IDP operation to `SUCCEEDED`.

### 5.3. Error Mapping Must Preserve Root Cause

| Error from Integrated System | Standardized IDP Code | Retry? | Developer Experience |
| --- | --- | --- | --- |
| 400 due to unsupported profile | `INVALID_INPUT` | No, unless input changes | Display valid profiles |
| 401 due to expired worker credential | `INTEGRATION_AUTH_FAILURE` | After fixing authentication | Report platform incident, do not blame developer |
| 403 due to forbidden resource scope | `FORBIDDEN` / `POLICY_DENIED` | Usually no | Guide permissions/approval if appropriate |
| 404 reading remote job right after create | `NOT_YET_VISIBLE` or `NOT_FOUND` per semantics | Conditionally | Wait within bounds if provider is eventually consistent |
| 409 resource name owned by another team | `RESOURCE_CONFLICT` | Do not overwrite | Ask user to pick another name/resolve ownership |
| 429 rate limited | `RATE_LIMITED` | Bounded, honoring `Retry-After` | Show waiting on provider system |
| 5xx and network transients | `TRANSIENT_UPSTREAM` | Bounded | Retry/backoff allowed |
| Timeout after create | `UNKNOWN_OUTCOME` | Never blindly re-create | Query remote status by ID first |
| Remote job `FAILED` | `PROVIDER_OPERATION_FAILED` | Depends on reason | Surface failed step and partial resources |

Not every `404` or `409` means the same thing: context on provider and operation type is required. Mapping should record **raw provider codes** in protected logs while returning **stable reason codes** to API/portal. Avoid surfacing raw errors that leak account IDs, tokens, or sensitive infrastructure details.

## 6. Choosing Integration Patterns by Workload

Three common patterns are **request/response**, **asynchronous jobs**, and **events/webhooks**. Additionally, **Git pull/reconciliation** is a strong option for desired state.

| Pattern | Suitable For | Strengths | Limitations to Handle |
| --- | --- | --- | --- |
| Synchronous API | Looking up owners, templates, permissions, small metadata | Fast response, easy to reason about | Timeouts, dependency availability, stale caches |
| Async API + remote job ID | Creating databases/cloud resources, exports/imports | Does not block requests, tracks progress | Polling, remote job expiry, unknown outcomes |
| Event bus | Metadata changes, operation progress, inventory | Decouples producer/consumer timing | At-least-once, ordering, schema versions, lost events |
| Webhook callback | Pipeline completion, provider resource events | Fast signal on state changes | Source auth, replay, late arrival ordering |
| Git PR + controller pull | Reviewed GitOps/IaC | Audits, clear desired state, fewer direct push rights | Merge conflicts, sync lag, approvals |
| Batch/periodic sync | Catalog inventory, drift scans, data reconciliation | Recovers missed events | Freshness and query cost |
| Message queue + workflow | Multi-step, multi-system flows | Checkpoints and long-running orchestration | State machines, retries, partial failures |

### 6.1. Avoiding Multi-Tier Synchronous Call Chains

An anti-pattern is portal calling IDP API, IDP waiting on directory, directory waiting on group service, IDP waiting on cost service, then waiting on cloud provider and Git within one request. A single slow dependency times out the entire handler.

Instead:

- Keep **synchronous preflight** for low-latency, bounded checks.
- Persist a **durable operation** to accept long provisioning requests.
- Use **workers/queues** to call external systems, observe results, and checkpoint.
- Use **reconciliation** to keep resources aligned with desired state after workflows conclude.
- Distinguish data **needing immediate accuracy** (permissions/quotas for sensitive actions) from data **tolerating lagged copies** (catalog search/projections).

A system can combine styles: synchronous API validates permissions and returns `202`, workers call providers asynchronously, webhooks push events, and reconcilers perform final verification.

## 7. Establishing Trust Boundaries

A **trust boundary** is where a request or data crosses from one privilege/responsibility domain to another. An IDP typically has at least four boundaries:

1. **Human → IDP:** developer logs in; client input is untrusted even when the UI displays only valid choices.
2. **IDP → internal services:** services may reside in the same organization yet have distinct deployments, permissions, and data owners; authentication and authorization still apply.
3. **IDP → external providers:** requests cross outside internal networks/administrative domains under different credentials and SLAs.
4. **Provider → IDP callbacks:** webhooks/events are inputs potentially carrying untrusted data; source verification and replay protection are mandatory.

~~~mermaid
flowchart LR
    Human["Developer"] -->|"OIDC + untrusted input"| Edge["IDP public/internal API"]
    subgraph IDPZone["IDP controlled boundary"]
        Edge --> Auth["AuthN/AuthZ + policy"]
        Auth --> Work["Operation store + workflow"]
        Work --> Gateway["Integration adapters"]
    end
    Gateway -->|"mTLS / service identity"| Internal["Internal service"]
    Gateway -->|"egress allowlist + scoped token"| External["External cloud/SaaS API"]
    External -->|"signed webhook"| Hook["Isolated callback endpoint"]
    Hook --> Verify["Verify signature + replay + correlate"]
    Verify -->|"durable event / status re-check"| Work
    Runtime["Application runtime"] -->|"runtime identity"| Data["Application data plane"]
~~~

Data crossing boundaries must be authenticated, minimized, and auditable. **Never share a single company-wide admin API key** across all adapters when permissions can be segmented by account, project, environment, or workload.

## 8. Service Identities and Layered Permissions

### 8.1. Separating Human Identities from Execution Identities

| Principal | What Should It Be Permitted to Do? | What Must It Not Be Permitted to Do? |
| --- | --- | --- |
| Developer | Create resources in valid teams/environments | Receive cloud admin credentials from the portal |
| IDP API | Authenticate users, apply policy, write operations | Hold admin permissions across all cloud accounts |
| Workflow worker | Call adapters for accepted operations | Assume full user permissions via long-lived stored tokens |
| Internal adapter | Call internal services per capability/scope | Expand into unrelated administrative privileges |
| External provider adapter | Call cloud APIs within account/region/resource scope | Create production resources from staging requests |
| Webhook receiver | Receive/validate events, write inbox | Trust a callback as the sole reason to grant rights/delete resources |
| Application runtime | Access needed data and secrets | Inherit IDP provisioning permissions |

**Requester permissions** determine whether an action is valid. **Worker/adapter permissions** execute approved actions. Both layers must be controlled independently; otherwise, the IDP becomes a *confused deputy*: a high-privilege system exploited to mutate resources the caller is unauthorized to touch.

### 8.2. Internal Integrations

Use **service-to-service OAuth2/OIDC**, workload identity, mTLS, or appropriate service mesh mechanisms. Verify issuer/audience, service identity, scopes, expiration, and resource authorization. Requests arriving from internal IPs or VPNs are **insufficient** to trust implicitly.

If the IDP looks up group membership from a directory, use an authoritative source with freshness rules. A stale catalog cache must not be the sole basis for granting production resources right after membership was revoked.

### 8.3. External Provider Integrations

Prefer **short-lived federated credentials** or workload identities where providers support them. When API keys are unavoidable, store them in a secret manager, restrict scopes, rotate, and audit. Separate credentials per environment/account; never store keys in templates/repositories/logs or return them to browsers.

In flows requiring user consent/authorization delegation, distinguish **acting on behalf of a user** from **platform service account actions**. Never reuse a user's token to run multi-hour background workflows without proper lifecycle and delegation controls.

### 8.4. Target-Side Resource Authorization

IDP policy may say "team `payments` may create small PostgreSQL in staging," yet adapters/providers must also restrict accounts, projects, profiles, and create/update/delete rights. Do not rely on the UI hiding the production button. API paths, automated jobs, and target systems require **defense in depth**.

## 9. Secure Webhook and Event Contracts

Events from providers help avoid constant polling, yet an HTTP POST arriving from the internet must never be trusted by default.

### 9.1. Webhook Ingestion Flow

1. Use a dedicated callback endpoint with payload size caps and rate limits.
2. Verify source identity via provider-published mechanisms: HMAC signatures, asymmetric signatures, mTLS, or appropriate OAuth.
3. For signed requests, verify **over the raw body** as specified by the provider, check timestamps within an allowed window, and prevent replay using event IDs/nonces.
4. Validate event type, schema version, operation ID, and resource/account scope.
5. Persist to a **durable inbox**, deduplicate, and return acknowledgment per contract.
6. Process asynchronously, check current operation state, and **never let an older event overwrite a newer revision**.
7. If an event claims a critical task finished, re-observe from the provider's authoritative API when risk or contract warrants.
8. Log correlation and safe error codes; never log secrets or full signatures.

~~~mermaid
sequenceDiagram
    participant Provider as External provider
    participant Hook as Webhook receiver
    participant Security as Signature + replay validator
    participant Inbox as Durable inbox
    participant WF as IDP workflow
    participant API as Provider status API
    participant Store as Operation state

    Provider->>Hook: Signed event resource.ready
    Hook->>Security: Validate signature, timestamp, audience
    Security-->>Hook: Verified source + event ID
    Hook->>Inbox: Persist and deduplicate event
    Hook-->>Provider: 2xx acknowledgment
    Inbox->>WF: Event delivery (may repeat)
    WF->>Store: Check operation, target and revision
    WF->>API: Read authoritative resource state
    API-->>WF: Ready / Pending / Failed
    WF->>Store: Conditional state update + audit
~~~

### 9.2. Watching Out for Event Ordering

Suppose a provider emits `CREATING` followed by `READY`, but due to network routing `READY` arrives before `CREATING`. If the workflow blindly overwrites phase with the last received event, state regresses to `CREATING`. Use **authoritative resource versions/timestamps**, enforce valid state transitions, and query current state when uncertain.

Events can also arrive after an operation was cancelled or a resource replaced. Never let stale webhooks resurrect cancelled operations or falsely mark new resources Ready.

## 10. Reliability: Timeouts, Rate Limits, Bulkheads, and Circuit Breakers

Both internal services and external providers can slow down, fail, or throttle requests. The IDP must keep its experience API stable and prevent one failing integration from stalling the whole platform.

### 10.1. Tiered Timeouts and Deadlines

- **Connect timeout:** avoid waiting too long to establish connections.
- **Per-attempt timeout:** bound a single provider call.
- **Step deadline:** cap total time spent on a step.
- **Operation deadline:** bound the full workflow or mark when human intervention is needed.
- **Backoff/jitter:** space out retries on transient errors so workers do not retry in lockstep.

A timeout does not prove the provider **did not** execute the change. For create/delete, mark **`UNKNOWN_OUTCOME`** if unverifiable and use observe-before-retry rather than blindly resending commands.

### 10.2. Fault-Isolation Mechanisms

| Mechanism | Effect | Risk if Misapplied |
| --- | --- | --- |
| Rate limit | Protects providers/APIs and prevents abuse | Blocks every team because of one noisy tenant |
| Per-provider queue/concurrency | Separates processing capacity by dependency | Unbounded queues create infinite backlogs |
| Bulkhead | Caps workers/connections an integration can consume | Too small causes starvation; too large lets failures spread |
| Circuit breaker | Stops calling a continuously failing provider | Uncontrolled reopening triggers traffic storms |
| Retry with jitter | Recovers from transient failures | Multi-layer retries amplify load |
| Timeout budget | Prevents hanging indefinitely | Overly aggressive timeouts create excessive unknown outcomes |
| Cached metadata | Keeps portal searchable when read sources slow down | Stale data unsuitable for sensitive authorization |
| Fallback provider | Increases completion odds when equivalent options exist | May violate data residency/cost/capability constraints |
| Dead-letter/needs-attention | Holds unrecoverable failures for manual action | Without owners/runbooks, jobs sit abandoned |

**A circuit breaker does not mean "disable all controls."** When a quota or policy service is unreachable, automatically **failing open** for production actions is unacceptable. Fail-open/fail-closed behavior must be assessed per risk and action.

### 10.3. Never Automatically Switch Providers Mid-Flight on an Unknown Create

Suppose adapter A times out after sending a database create command. If the IDP immediately falls back to provider B to create a new database without verifying A's outcome, **two databases** may end up running, causing cost and data risks. Fallbacks should occur only per defined policies, capabilities, and idempotency semantics; for unknown outcomes, observe and clarify state first.

## 11. Idempotency and Cross-Boundary Consistency

Provisioning across the IDP database, queues, Git, clouds, and callbacks cannot rely on a single ACID transaction. Embrace **eventual consistency** and design for repeated execution.

### 11.1. Three Layers of Deduplication

1. **Self-service API:** idempotency key scoped by caller/tenant/action; same key + same payload returns the same logical operation; different payload yields conflict.
2. **Workflow step:** step IDs, checkpoints, and leases/optimistic locks prevent two workers from illicitly running the same step.
3. **Provider adapter:** logical IDs, provider-supported request tokens, external ID/ownership tags, and observe-before-create.

Pseudo-code example:

~~~ts
// Pseudo-code; production implementations need locks/reservations and authz.
async function ensureDatabase(intent, operationId) {
  const binding = await bindingStore.find(intent.logicalId);

  if (binding?.externalId) {
    return adapter.observe(binding.externalId);
  }

  const existing = await adapter.findOwnedResource(
    intent.logicalId,
    intent.ownerTeam,
    intent.environment
  );

  if (existing) {
    await bindingStore.record(intent.logicalId, existing.id, operationId);
    return adapter.observe(existing.id);
  }

  const requestToken = operationId + ":" + intent.logicalId;
  const handle = await adapter.ensure(intent, requestToken);
  await bindingStore.recordHandle(intent.logicalId, handle, operationId);
  return handle;
}
~~~

**Race condition warning:** find-then-create is non-atomic when two workers run concurrently. Locks/reservations on logical IDs or provider idempotency primitives are required, plus recovery if a worker crashes after provider creation but before persisting the binding.

### 11.2. Outbox and Inbox

- **Transactional outbox:** write the operation and outgoing event in the same transaction so a crash between database and broker does not lose work.
- **Durable inbox:** store incoming webhooks/events, record event IDs for replay defense, and process under control.
- **Periodic reconciliation:** compare desired and observed states to repair lost callbacks, stale status projections, or delayed provider outcomes.

Never claim "exactly-once effect" merely for using an outbox/inbox. Messages can still be delivered multiple times; correctness depends on end-to-end idempotency and conditional state updates.

### 11.3. One Source of Truth per State Type

| State | Authoritative Source | Copy the IDP May Store |
| --- | --- | --- |
| Who belongs to which team | Directory/identity provider | Verified caller context and verification timestamp |
| Current policies | Owned policy registry | Version and decision used for the operation |
| Service creation requests | IDP operation store | Authoritative operation/history |
| Git repository existence | Git provider | Repo ID, owner, and link |
| Applied IaC resources | IaC run/state + provider | IaC run ID, external ref, phase |
| Database Ready | Provider observed status and required checks | Conditions, `lastObservedAt` |
| Kubernetes workload Ready | Cluster/observability | Observed revision and conditions |
| Service metadata | Designated catalog metadata source | Display entity/projection |

Projections can lag. Never infer "resource does not exist" merely because the catalog hasn't updated. Conversely, a catalog showing a database active does not prove the provider currently reports it available.

## 12. Protecting Data Crossing Third-Party Boundaries

Integration boundaries are also **data boundaries**. Creating cloud resources rarely requires sending full user metadata or business data externally.

### 12.1. Data Minimization Principle

Before sending payloads to external APIs, classify fields:

| Data Category | Examples | Principle |
| --- | --- | --- |
| Minimal metadata | Logical ID, resource class, approved region | Send only fields the provider needs |
| Internal business metadata | Team name, cost center, system name | Check for info leakage via tags/labels |
| Personal data | User subject, email, approver name | Send only with valid purpose and data processing rights |
| Secrets | Passwords, API keys, private keys | Never put in URLs, logs, templates; use secret managers/short-lived tokens |
| Customer data | PII and transactional data | Never send to provisioning APIs unless strictly required |
| Provider references | Cloud projects, account IDs, resource ARNs/IDs | Control read access; avoid returning unnecessarily |

Evaluate **data residency, retention, subprocessors, and contractual/SLA terms** with SaaS/cloud vendors whenever data leaves the internal network. An external ticketing tool should not receive full logs, sensitive resource topologies, or detailed policy evaluations.

### 12.2. Egress, DNS, and User-Supplied URLs

If the IDP lets developers specify arbitrary callback URLs, Git servers, webhooks, or provider endpoints, adapters can become vectors for **Server-Side Request Forgery (SSRF)** against internal systems or metadata endpoints. Therefore:

- Do not allow clients to pick arbitrary management API URLs/hosts unnecessarily.
- Use approved endpoint registries/allowlists per provider and environment.
- Control DNS resolution, private IP ranges, redirect policies, and HTTP methods.
- Restrict outbound egress by workload identity.
- Never forward API keys/secrets across redirects to different hosts.
- Monitor requests to new endpoints or anomalous egress behavior.

**Provider names in requests should be controlled selections**, not arbitrary URLs supplied by users for the IDP to send credentials to.

### 12.3. Secret Rotation and Expired Tokens

Credentials should not outlive operations. Workers should obtain fresh tokens at step execution time via workload identity or secret managers instead of caching developer tokens in queues. During secret rotation, adapters must distinguish transient auth errors from propagation lag versus real permission/policy errors, backed by alerts and runbooks.

## 13. Normalizing State and Proving Completion Levels

Consider a request to provision a managed database:

1. IDP API accepts request and creates operation.
2. Provider API accepts command and returns remote job ID.
3. Provider reports resource object exists and is provisioning.
4. Provider reports `available`.
5. Adapter or verifier checks networking/identity and tests connectivity with an appropriate account.
6. IDP closes the operation when all conditions promised by the golden path pass.

| Signal | Meaning | Cannot Conclude Alone |
| --- | --- | --- |
| HTTP 202 at IDP | Operation persisted | Provider processed anything |
| HTTP 202/201 at provider | Provider received command or created object | Database is connectable |
| Resource ID in inventory | Object exists | Ready state or proper access rights |
| Provider status = `available` | Provider reports ready per its definition | Application runtime connects successfully |
| Connectivity check succeeds | One test connection path worked | All business logic or future SLOs pass |
| Catalog updated | Metadata published | Resource will never degrade |

A good **verification contract** states conditions and evidence (provider state, timestamp, revision, smoke test), defines timeouts, and specifies failure criteria. Avoid collapsing all states into a vague `success` flag.

### 13.1. Explainable Status Model

~~~json
{
  "operationId": "op-827",
  "target": "payments/billing-api/staging/postgres",
  "status": "WAITING_EXTERNAL",
  "provider": {
    "name": "cloud-db-adapter",
    "remoteOperationId": "remote-71",
    "externalResourceId": "db-104",
    "phase": "PROVISIONING"
  },
  "conditions": [
    {
      "type": "ProviderResourceCreated",
      "status": "True"
    },
    {
      "type": "DatabaseAvailable",
      "status": "False",
      "reason": "StillProvisioning"
    },
    {
      "type": "ConnectivityVerified",
      "status": "Unknown",
      "reason": "WaitingForAvailability"
    }
  ],
  "observedAt": "2026-12-01T10:00:00Z"
}
~~~

IDs and timestamps above are examples only. **An IDP operation must not become `SUCCEEDED`** merely because an adapter received a remote operation ID. Conversely, a past successful DB creation operation does not flip to `FAILED` when the database suffers an incident hours later; that is **current resource health** tracked separately.

## 14. A Realistic Flow: Creating a Service Across Internal Services and External Cloud

### 14.1. Context

A developer on team **`payments`** wants to create **`billing-api` staging**. The golden path requires:

- Verifying membership via the **internal identity directory**.
- Checking name/owner via the **internal service catalog**.
- Reserving quota via the **internal quota ledger**.
- Creating a repository via the **internal Git service**.
- Provisioning managed PostgreSQL via an **external cloud provider**.
- Creating workload identity and secret references via the **internal secret manager**.
- Updating GitOps desired config and waiting for Kubernetes Ready.
- Publishing repository, database, staging URL, and runbook links.

### 14.2. Sequence of Activities

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as IDP API
    participant Dir as Internal identity directory
    participant Quota as Internal quota service
    participant Store as Operation store
    participant WF as Workflow
    participant Git as Internal Git
    participant DB as External cloud DB API
    participant Sec as Internal secret manager
    participant GitOps as GitOps / Kubernetes

    Dev->>API: Create billing-api staging
    API->>Dir: Verify subject + team membership
    Dir-->>API: Verified team context
    API->>Quota: Check and reserve quota atomically
    Quota-->>API: Reservation ID
    API->>Store: Operation + desired spec + outbox
    API-->>Dev: 202 Accepted + operationId
    Store-->>WF: Durable trigger
    WF->>Git: Ensure repository by logical ID
    Git-->>WF: Repo ID + commit
    WF->>DB: Ensure PostgreSQL with scoped credential
    DB-->>WF: Remote operation ID / pending
    WF->>Store: Save checkpoint and remote handle
    loop Event or bounded polling
        WF->>DB: Observe current DB state
        DB-->>WF: Pending / Available / Failed
    end
    WF->>Sec: Create workload secret reference
    Sec-->>WF: Authorized secret reference
    WF->>GitOps: Submit desired config revision
    GitOps-->>WF: Sync + Ready conditions
    WF->>Store: Completion conditions + outputs
    Dev->>API: GET operation
    API->>Store: Read authorized result
    Store-->>API: SUCCEEDED / FAILED + links
    API-->>Dev: Actionable status
~~~

This diagram omits error branches and does not imply workers send all user metadata to the cloud. The IDP evaluates policies first, and adapters forward minimal fields. **Quota reservation** must guarantee concurrency safety and release/reconcile if the operation fails.

### 14.3. Detailed Matrix for One Operation

| Step | Boundary | Evidence to Retain | Error Handling |
| --- | --- | --- | --- |
| Verify owner | IDP → directory/catalog | Subject, team ID, lookup version/time | Reject or halt safely if permission source unavailable |
| Reserve quota | IDP → quota ledger | Reservation ID, scope, TTL | Prevent two operations from taking the same slot |
| Create repository | Worker → internal Git API | Repo ID, owner, commit | Query name/owner before retrying after timeout |
| Provision database | Worker → external cloud API | Remote job ID, external ID, region/account | Observe-before-create, no blind fallbacks |
| Configure runtime secret | Worker → secret manager | Secret reference, binding ID | Never store secret values in operations |
| Deploy | Workflow → GitOps/Kubernetes | Desired revision, observed revision, Ready conditions | Wait with deadline, report errors by revision |
| Publish catalog | Workflow → catalog importer | Service/entity ID, links | Retry projection separately, do not recreate resources |
| Close operation | Workflow → operation store | Completion conditions, timestamps, audit | Terminal status per golden path contract |

### 14.4. When One Dependency Fails

Suppose the directory works and the Git repository was created, yet the cloud times out creating the DB:

- The operation must not be declared succeeded.
- The workflow stores **`UNKNOWN_OUTCOME`** and existing resource references.
- The adapter queries cloud by remote job ID/request token, account, owner, and logical ID; do not create a second DB immediately.
- If the provider cannot determine status within the deadline, transition to **`NEEDS_ATTENTION`** or the designed status, with reason and runbook.
- The created repo may be kept so the developer can resume, or conditionally cleaned up; never delete all resources automatically by default.
- The IDP must not expose over-privileged provider details to the portal and must not conflate cloud outages with developer identity failures.

## 15. Observability, SLOs, and Incident Ownership

An IDP can have a healthy API while cloud integrations hit rate limits, or healthy providers while the internal quota service blocks every operation. Telemetry should therefore separate **IDP signals**, **per-dependency signals**, and **actual developer outcomes**.

| Measurement Angle | Metrics | Meaning |
| --- | --- | --- |
| IDP self-service | Request acceptance latency, 5xx, operation creation failures | Can the API accept requests? |
| Integration latency | p50/p95/p99 by adapter and action | Which system is the bottleneck? |
| Provider resilience | Timeouts, 429s, transient errors, circuit-open, retry attempts | How is a dependency degrading? |
| Async work | Queue age, job duration, stuck operations | Are jobs stalling? |
| Provisioning | Submit-to-ready, completion rate by golden path/provider | Are developers getting usable resources? |
| Reconciliation | Drift/convergence lag, `lastObservedAt` | Does displayed state reflect reality? |
| Security | Auth failures, denied actions, abnormal egress, rejected webhooks | Are there permission issues or attack signals? |
| Data protection | Secret leakage incidents, unexpected payload fields | Is unnecessary data crossing boundaries? |
| DevEx | Support tickets per action, time-to-first-deploy, user feedback | Are integrations reducing manual toil? |
| Resource lifecycle | Orphan resources, cleanup backlog, quota reservation age | Are unexpected costs accumulating? |

### 15.1. Correlation Must Not Break Authorization

Attach **operation ID, step ID, logical resource ID, provider ID, external request/run ID, and correlation/trace ID** where appropriate. Place operation IDs in **logs/traces** rather than high-cardinality metric labels. Never attach secrets, personal emails, or full payloads to traces/metrics.

From a single operation ID, the platform team should find:

1. Who submitted it and which policy approved it.
2. Which adapter was called and under which service identity.
3. Which request ID, status, and timestamp the provider returned.
4. Whether retries, timeouts, or duplicate callbacks occurred.
5. Which resources already exist and who owns them.
6. Why the operation ended or is still waiting.
7. The runbook and team responsible for next steps.

### 15.2. SLOs Must Measure What Users Actually Need

Three SLO groups can be defined:

- **API availability/latency:** IDP accepts valid requests quickly and reliably.
- **Provisioning completion:** rate and time for operations to satisfy promised **completion conditions**.
- **Integration recoverability:** time to detect dependency failures, transition to an actionable state, and rate of operations recovering without duplicates.

For instance, "95% of valid staging PostgreSQL requests reach Ready within 15 minutes when dependencies operate within defined conditions" is only an **illustrative threshold**. Real SLOs must derive from observed data, resource tiers, quotas, providers, and developer expectations.

## 16. Testing Adapter Contracts and Fault Tolerance

An integration should not only have a test checking "sandbox API returns 200." **Error semantics** and **repeatability** must also be tested.

### 16.1. Testing Layers

- **Canonical mapping unit tests:** IDP input → provider request, provider response → normalized status/error.
- **Schema/contract tests:** required fields, types, versions, and backward compatibility.
- **Consumer-driven contracts:** IDP and internal services agree on what consumers genuinely require.
- **Adapter integration tests:** run against sandbox/test accounts with scoped permissions and cleanup.
- **End-to-end golden path tests:** developer creates resource, reaches Ready, sees links, and can use it.
- **Fault injection:** 429s, timeouts, 503s, duplicate/late callbacks, read-after-write 404s, worker crashes.
- **Security tests:** wrong access scopes, forged webhooks, replays, unauthorized tenants, SSRF-like URLs, secret exposure.
- **Recovery/cleanup tests:** partial resources existing, operation resume, TTL and retention-compliant deletion.
- **Migration tests:** provider API v1 → v2, template/adapter versions, and rollouts with rollback.

### 16.2. Acceptance Scenario Matrix

| Test Scenario | Expected Outcome |
| --- | --- |
| Client sends `ownerTeam` caller does not belong to | API rejects; provider never called |
| Two requests race for last quota slot | Only valid count secures reservation |
| Same idempotency key and payload resent | No duplicate operations/resources |
| Same key with different payload | Conflict with reason |
| Provider returns `202` then job stays pending | IDP does not mark `SUCCEEDED` |
| Provider times out after create | Checks external status before retrying |
| Remote API returns `429` | Backoff honoring budget/`Retry-After`, no request storm |
| Forged webhook or bad signature | Rejected, safely logged, operation unchanged |
| `READY` webhook arrives twice | Deduplicated/conditional update, no extra side effects |
| `READY` arrives before `CREATING` | State does not regress |
| Provider API version changes a field | Contract test catches it; adapter handles or fails clearly |
| Catalog stale while resource exists | Does not recreate resource just because projection is missing |
| Tenant A queries Tenant B's operation | Denied/data hidden |
| Worker restarts after provider create | Resumes from checkpoint/lookup, no duplicate creation |
| Cloud region disallowed by policy | Rejected before side effects, no fallback to forbidden region |
| Cleanup encounters data-bearing DB | Does not auto-delete in violation of retention policy |

### 16.3. Test Seams for Adapters

Never let unit tests call external clouds directly. Domain workflows depend on **ports** and controllable stateful mocks/fakes; separate integration tests use sandboxes with explicit quotas/cleanup. Fake providers should simulate pending, duplicate, rate-limit, and out-of-order events—not just always return `READY`.

For real providers, run a canary golden path with a small profile and automated cleanup. Cap budgets and accounts so tests never incur high costs or production risks.

## 17. Managing Integration Lifecycles and Provider Changes

External APIs, libraries, SLAs, and pricing change over time, while IDP golden paths need a stable experience. An integration registry can track:

| Integration Metadata | Example |
| --- | --- |
| Capability | `ManagedPostgresProvisioning` |
| Provider/adapter ID | `cloud-db-v2` |
| API/adapter version | `v2.1` / `adapter 4.0` |
| Environment/account/region | `staging-project` / `approved-region` |
| Authentication method | Federated workload identity |
| Supported profiles | `postgres-small`, `postgres-medium` |
| Rate/timeout budget | Limits per provider contract |
| Data classification | Internal metadata only |
| Owner/on-call | Platform integrations team |
| Health/SLO | Error ratio, p95, last successful probe |
| Deprecation/migration | End-of-support date and migration path |

### 17.1. Never Swap Providers While Losing Resource Identity

An existing resource on provider A has an **external ID, state, and data**. When switching to provider B, you cannot merely swap the adapter name and claim the same logical ID migrated. A migration model is needed:

1. Assess compatibility: profiles, backups, networking, regions, cost, and security.
2. Plan **data migration**, downtime, and rollback paths (if stateful).
3. Draft a plan and require risk-appropriate approvals.
4. Retain resource bindings for both source and target with clear states.
5. Verify data, connectivity, and applications against the target.
6. Cut over ownership/traffic under control; do not delete source prior to safe retention windows.
7. Update catalog, audits, runbooks, and cost attribution.

**Adapter swappability** lets you change how you talk to systems; it **does not automatically grant portability of stateful resources**.

### 17.2. API Deprecation and Version Pinning

Long-running operations should record the selected adapter/template/profile version. When a provider releases API v3, roll out the new adapter as a canary, run contract tests, monitor errors, and gradually shift new operations. In-flight operations need compatibility/resume rules; never silently change schemas in ways that break reading older checkpoints.

## 18. Design Exercise: Three Integrations, One Golden Path

**Context:** A company wants to launch **"Create service with staging database and DNS."** Team membership comes from an internal directory; an internal quota service caps maximum databases; PostgreSQL is provisioned via an external cloud provider; DNS uses another SaaS; Git and pipelines live on the internal network. Requirement: **never send developer emails or personal data** to cloud/DNS unless strictly required.

### 18.1. Tasks

1. Draw **trust boundaries** across browser, IDP, directory/quota/Git, cloud, and DNS SaaS.
2. Define **logical request contracts** for `ManagedPostgres` and `DNSRecord`, including owner, scope, version, and idempotency key.
3. Decide which adapters should be synchronous calls, async jobs, callbacks, or reconciled; justify via latency and semantics.
4. Design identities for **developer, API, worker, cloud adapter, DNS adapter, and runtime workload** with least privilege.
5. Handle a **quota race** when two developers request the last slot simultaneously.
6. Handle the case where cloud created the DB yet the response timed out, and the DNS provider sent the `READY` webhook twice.
7. Define completion conditions: `DatabaseAvailable`, `DatabaseConnectivityVerified`, `DNSResolved`, `RuntimeReady`, `SmokeTestPassed`; what is the evidence source for each?
8. Propose how to isolate DNS SaaS outages so catalog browsing and other pipelines keep working.
9. Design a trace table linking operation, cloud remote job, DB external ID, DNS record, and Git revision.
10. Choose four operational metrics and two DevEx metrics; state which alerts page platform on-call.

### 18.2. Solution Hints

- **IDP API** verifies caller/team, checks policy, reserves quota atomically, and persists operation/outbox.
- **Internal adapters** call directory, quota, and Git using service identities; team/subject data is never client-asserted.
- **Cloud DB adapter** receives only logical ID, resource profile, approved region, and minimal owner reference; uses dedicated workload identity and remote request token.
- **DNS adapter** receives only zone, record name, target, and verified ownership; never arbitrary client URLs.
- **Async workflow** runs long steps; every step has checkpoints and external IDs. Callbacks are authenticated, deduplicated, and checked against current status.
- **Observer** verifies database, DNS, Kubernetes, and smoke tests before `SUCCEEDED`. On provider timeouts with unclear outcomes, do not immediately retry create.
- **Bulkheads/rate limits** isolate cloud and DNS; an outage in one adapter does not block catalog reads.
- **Audit/telemetry** links operation IDs with provider IDs, scopes, policy versions, and statuses; never log secrets or personal data.
- **Cleanup** checks owners, TTL/retention, and actual state; releases quota only upon defined decommissioning evidence.

## 19. Production-Readiness Review Checklist for Integrations

1. **Capability:** what specific product requirement does the adapter serve and why is integration needed?
2. **Ownership:** authoritative sources for metadata, permissions, desired/observed state, and operation history?
3. **Canonical model:** are field names, states, and error semantics normalized just enough without hiding vital differences?
4. **Contracts:** schemas, API versions, idempotency, timeouts, statuses, and compatibility documented?
5. **Authentication:** trusted service-to-service identities, short-lived credentials, or secret manager?
6. **Authorization:** caller/team and provider resource scopes enforced at the right boundaries?
7. **Data protection:** are payloads free of unnecessary personal data/secrets, with residency reviewed?
8. **Network egress:** endpoint allowlists, redirects, and SSRF controls in place?
9. **Async handling:** queues/outbox/inbox, retry/backoff, timeouts, and unknown outcomes defined?
10. **Callback security:** signature/identity verification, replay defense, schema validation, and event ordering?
11. **Concurrency:** reservations, leases, or provider idempotency preventing duplicate creation?
12. **Isolation:** rate limits, bulkheads, circuit breakers, and dependency degradation preventing cascading errors?
13. **Verification:** accepted, created, ready, and business smoke tests distinguished?
14. **Operations:** logs, tracing, SLOs, alerts, and runbooks with on-call owners?
15. **Testing:** contract tests, sandbox tests, fault injection, permission tests, and cleanup tests?
16. **Lifecycle:** safe strategies for deprecation, version pinning, API migrations, and provider fallbacks?

## 20. Summary

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, integration boundaries are where a developer's self-service request translates into controlled actions in external or internal systems. The **IDP** should own the experience, requester identity, policies, operations, and completion criteria; **internal services** and **external providers** own data and execution within their scopes. Adapters translate contracts, technical permissions, errors, and state using stable semantics.

A reliable design follows: **functionally clear ports/adapters → minimal permissions and data → contracted APIs/events → idempotency and durable state → actual state observation → verification before publishing results**. This allows the service catalog, golden paths, self-service API, and operations platform to evolve without turning every provider change into a developer crisis.
