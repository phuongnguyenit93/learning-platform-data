# Verification and Reconciliation of Job Outcomes Against Actual Resource State

In an **Internal Developer Platform (IDP)**, a developer clicks **Create service**, **Provision database**, **Deploy**, or **Create preview environment** on the portal. The intake API routes the request across queues, workers, workflow engines, the service catalog, Kubernetes, Git providers, and cloud APIs. When a worker receives HTTP `200` or `202` from a provider, it is tempting to write `job.status = SUCCEEDED`. Yet that response may prove only that **the request was accepted**, not that **the resource was created properly, reached ready state, or remains owned by the job**.

For instance, a worker calls `CreateDatabase` and the provider returns an async operation ID. The job gets marked succeeded, while the database sits in `CREATING` and then flips to `FAILED` due to quota. Or a worker patches a Kubernetes Deployment successfully, while Pods fail to become `Ready` because the image does not exist. Or a repository is created, yet the service catalog points to an older repository so the developer sees a "created" service without knowing where to manage it.

For trustworthy self-service, **job outcomes must be reconciled against actual resource state at the source of truth**. The platform must verify every condition promised by its product contract: exact resource identity, owner, configuration/version, required dependencies, and appropriate readiness level.

This lesson belongs to the **Asynchronous Execution** chapter of the `DEVOPS_INTERNAL_DEVELOPER_PLATFORM` module. The goal is designing the **Internal Developer Platform as an internal product** enabling developers to create services, provision resources, and deploy along golden paths—where the service catalog, templates, self-service APIs, guardrails, operations, and developer-experience metrics always rest on **verifiable state evidence**.

## 1. Layers of truth: intent, execution outcome, and resource state

An operation spans multiple distinct layers of fact; collapsing them into a single `success` boolean destroys debuggability.

| Layer | Question | Example: deploy `orders-api` |
| --- | --- | --- |
| **Desired state / intent** | What did the developer request and get approved? | `orders-api/dev` should run digest `sha256:...`, 3 replicas |
| **Execution outcome** | What command did the worker/engine send and what did it receive? | Kubernetes API accepted the Deployment update |
| **Observed resource state** | What actually exists now and are business criteria met? | Deployment observed the new generation; Pods of that revision are Ready |
| **Inventory/catalog projection** | What resource, owner, and links does the IDP record? | Catalog points to the right cluster/namespace/Deployment and URL |
| **Developer-visible result** | Can the user actually use the service as promised? | Endpoint responds per the golden path's readiness criteria |

`kubectl apply` or an SDK call returning success usually signals only that **the target accepted the mutation**. It does not mean controllers converged or the application is healthy. Conversely, a worker timing out does not know whether the provider created the resource; `UNKNOWN_OUTCOME` requires verification rather than assuming failure.

**Invariant:** transition an operation/step to `SUCCEEDED` only once **declared completion criteria** are satisfied. If the contract only promises "request submitted to provider," `SUBMITTED` suffices; if the contract promises "database ready for connections," verify actual readiness.

### Three completion tiers never to conflate

- **Accepted:** the IDP or provider recorded the request.
- **Applied/Provisioned:** the config or resource exists with the intended identity and attributes.
- **Ready/Usable:** the resource passes the usability criteria published by the golden path.

A preview environment can be `Applied` yet not `Ready` while DNS or certificates are still issuing. APIs and UIs must state which tier has been reached instead of using one generic "Done" label everywhere.

## 2. End-to-end scenario: creating a service across multiple sources of truth

Suppose a developer creates `billing-api` from a standard template:

| Step | System | Insufficient condition | Required evidence |
| --- | --- | --- | --- |
| `CreateRepository` | Git provider | HTTP create returns 201 with wrong repo owner | Repo ID, owner/team, template commit, and actual URL |
| `ConfigurePipeline` | CI provider | API succeeds yet pipeline is disabled | Pipeline ID, config revision, trigger/enabled status |
| `RegisterService` | Service catalog | Row inserted pointing to stale repo | Catalog entity ID, owner, accurate repository link |
| `EnsureNamespace` | Kubernetes | Request sent while namespace is `Terminating` | Namespace UID, status, owner labels, quota, and mapping |
| `ProvisionDatabase` | Cloud provider | Provider accepts request while DB is `CREATING` | Resource ID, account/region/tier, `AVAILABLE` status, owner |
| `DeployApplication` | GitOps/Kubernetes | Patch succeeds while rollout is incomplete | Desired revision/image, observed generation, rollout readiness |
| `PublishEndpoint` | DNS/Ingress | DNS updated while route is still failing | Route target, TLS/health checks per contract |
| `CompleteOnboarding` | IDP API/portal | Callbacks report done while inventory disagrees | All mandatory criteria met plus evidence snapshot |

~~~mermaid
flowchart TD
    A["Developer submits Create service"] --> B[("Desired intent / job store")]
    B --> C["Git repository + CI"]
    B --> D["Service catalog"]
    B --> E["Namespace + quota"]
    C --> F["Cloud database + deploy"]
    D --> F
    E --> F
    F --> G["Endpoint and readiness"]
    C --> OBS["Observe resource facts"]
    D --> OBS
    E --> OBS
    F --> OBS
    G --> OBS
    OBS --> V{"Completion criteria met?"}
    V -->|Yes| S["SUCCEEDED + evidence"]
    V -->|Not yet| W["WAITING / VERIFYING / DEGRADED"]
    W --> R["Reconcile against source of truth"]
    R --> OBS
~~~

An operation might finish creating the repository, pipeline, and database while the Deployment is still not Ready. Persist **per-step outcomes** so recovery avoids recreating existing resources and the portal shows "Service waiting for rollout" instead of "Nothing was created."

## 3. Identifying the source of truth for every field

Not every system is equally authoritative for every question. The service catalog is authoritative for **service identity and ownership**, not live Pod status. A cloud provider knows a database's state, yet does not inherently know whether it belongs to an authorized IDP workflow without platform ownership mappings.

| Question | Authoritative verification source | What to avoid |
| --- | --- | --- |
| Who owns the service? | Identity system and governed service catalog | Trusting self-declared owners in callbacks |
| Current deploy intent? | Versioned desired state / Git / CRD / IDP store | Pulling image tags from old job outputs |
| Which revision did Deployment apply? | Kubernetes API status and revision/UID | Checking only `"kubectl apply succeeded"` logs |
| Are Pods Ready? | Kubernetes Pods/ReplicaSets and conditions | Relying solely on HTTP 200 from patch |
| Does DB exist in the right account/region? | Cloud provider resource API + IDP inventory | Trusting raw `databaseId` in a queue message |
| Was repo created from right template/owner? | Git provider API and trusted metadata | Trusting unauthenticated callbacks |
| Is approval still valid? | Live policy/approval system | Treating old approvals as permanent |
| Is endpoint usable? | DNS/Ingress/TLS/health probes per contract | Checking only Deployment Available |
| Can resource be cleaned up? | Ownership, policy, retention, and provider state | Relying purely on TTL or name prefixes |

**Rule:** each class of fact has an **authoritative source** or defined reconciliation rule. The IDP may cache projections/inventory for fast queries, provided projections carry **observation timestamp, version, and provenance**. When the source is unreachable, never present stale cache data as fresh verification evidence.

### Never confuse "desired" with "observed"

In GitOps, Git manifests are the source of truth for **what should exist**, not **what is currently running**. The Kubernetes API reflects stored resources and controller status; promising a reachable endpoint also requires ingress/health verification.

~~~mermaid
flowchart LR
    USER["Developer / API"] --> DS[("Desired state + version")]
    DS --> CTRL["Controller/GitOps"]
    CTRL --> INF["Kubernetes/Cloud/Git"]
    INF --> OBS[("Observed facts + timestamps")]
    OBS --> REC["Reconciler"]
    DS --> REC
    REC --> DEC{"Converged?"}
    DEC -->|Yes| DONE["Verified result"]
    DEC -->|No| ACTION["Wait / repair / escalate"]
    ACTION --> CTRL
~~~

Reconciliation means **comparing desired state against observed state and deciding the next action**, not mindlessly re-sending the old command on every poll.

## 4. Resource identities and ownership checks before trusting outcomes

Names collide or get reused. Finding namespace `billing-dev` does not prove operation `op-71` created it; a database with the same name may belong to another team. Carry strong identifiers throughout verification:

| Field | Role |
| --- | --- |
| `operationId` and `stepKey` | Links the action to its job and step |
| `tenantId` / `serviceId` / `environment` | Bounds ownership scope |
| `resourceKey` | Stable logical identifier within the IDP |
| `providerRequestId` | Tracks the provider's async operation |
| `resourceUid` / resource ARN/ID | Identifies the exact resource instance against name reuse |
| `desiredGeneration` / `expectedVersion` | Prevents comparing an older version's outcome against new intent |
| `operationKey` | Idempotency key reused across attempts of the same side effect |
| `createdByOperation` / managed owner marker | Reference metadata for retention/cleanup policies |
| `lastObservedAt` and `sourceVersion` | Evaluates freshness and recheck eligibility |
| `policyDecisionRef` | Explains why the action was authorized at a given time |

Illustrative resource record:

~~~json
{
  "resourceKey": "tenant-a/billing-api/dev/database",
  "provider": "cloud-provider",
  "providerAccount": "dev-account-a",
  "region": "region-1",
  "resourceId": "db-13",
  "operationId": "op-71",
  "stepKey": "provision_database",
  "providerRequestId": "req-8a",
  "ownerTenant": "tenant-a",
  "desired": {
    "engine": "postgres",
    "tier": "small",
    "generation": 4
  },
  "observed": {
    "state": "CREATING",
    "generation": 4,
    "observedAt": "2026-12-01T09:10:00Z"
  },
  "verification": {
    "state": "PENDING",
    "reasonCode": "RESOURCE_NOT_READY"
  }
}
~~~

This schema is educational. Not every cloud provider exposes a `generation` field; when lacking provider versions, track desired generations in the IDP's source of truth and correlate via strong attributes and provider request IDs.

**Never rely on resource name alone as proof**, especially before deletion or adopting ownership. Finding a matching name with a different UID or owner must trigger conflict/investigation, never success.

## 5. Defining a per-step "verification contract"

A step can be verified only when **success criteria** are defined upfront. Never let individual workers guess from HTTP statuses or log strings.

| Step type | Minimum criteria | Additional business criteria |
| --- | --- | --- |
| `EnsureRepository` | Repo matches ID/owner and template | Branch, branch protection, team permissions |
| `RegisterCatalogEntity` | Entity exists at expected revision/owner | Valid repo link, component type, lifecycle |
| `EnsureNamespace` | Namespace matches UID/owner, not terminating | Policy-compliant quotas and RoleBindings |
| `ProvisionDatabase` | Provider resource ID in right account/region/tier, available state | Connectivity/secret binding if golden path promises usability |
| `ApplyDeployment` | Desired image/manifest committed | Controller observed requested generation |
| `AwaitDeploymentReady` | Observed generation matches; replicas/conditions met | Readiness of exact revision, plus endpoint if contracted |
| `PublishEndpoint` | DNS/Ingress/certificates configured properly | Probe from published route, TLS and health |
| `ArchiveResource` | Resource archived/disabled per policy | Zero active consumers or required approvals |
| `DeleteResource` | Exact resource ID/UID absent per contract | Backups/retention/billing cleanup handled |

Contracts can be versioned alongside workflow/template versions:

~~~yaml
# Illustrative config, not a fixed format for any specific framework.
step:
  key: provision_database
  sideEffect: ENSURE_DATABASE
  provider: cloud-db
  completionPolicy: READY_FOR_CONNECTION
  requiredEvidence:
    - providerResourceId
    - expectedAccountAndRegion
    - expectedOwner
    - expectedTier
    - providerStateAvailable
    - credentialBindingReady
  verification:
    interval: 10s
    backoff: capped_exponential_with_jitter
    deadline: 12m
    maxTransientReadFailures: 8
  onMismatch: NEEDS_PLATFORM_ACTION
  onUnknownOutcome: VERIFY_BEFORE_RETRY
~~~

**Criteria match the golden path:** one step requiring only `AVAILABLE` at the provider can complete there; another promising "app connects to DB cleanly" must test securely with appropriate privileges. Never add over-privileged health probes or inspect user data just to verify more.

## 6. State machine: separating submission, verification, and completion

Jobs should not jump directly `RUNNING → SUCCEEDED` just because an external API returned 2xx. Model explicit observation states:

~~~mermaid
stateDiagram-v2
    [*] --> READY
    READY --> RUNNING: Valid worker claim
    RUNNING --> SUBMITTED: Provider accepted request
    RUNNING --> VERIFYING: Timeout, outcome uncertain
    SUBMITTED --> VERIFYING: Condition observation required
    VERIFYING --> WAITING_CONVERGENCE: Resource seen, not Ready yet
    WAITING_CONVERGENCE --> VERIFYING: Poll/event scheduled
    VERIFYING --> SUCCEEDED: Evidence valid and sufficient
    WAITING_CONVERGENCE --> SUCCEEDED: Target criteria met
    VERIFYING --> RETRY_WAIT: Confirmed not applied, safe retry
    RETRY_WAIT --> READY: Retry time reached
    VERIFYING --> NEEDS_PLATFORM_ACTION: Owner/UID/config mismatch
    WAITING_CONVERGENCE --> FAILED: Deadline expired or terminal error
    RUNNING --> BLOCKED_POLICY: Guardrail forbids execution
    SUCCEEDED --> [*]
    FAILED --> [*]
    NEEDS_PLATFORM_ACTION --> [*]
    BLOCKED_POLICY --> [*]
~~~

This state machine is illustrative; define clearly which states belong to **steps** vs. **operations**, which are terminal, and which allow revision-based continuation. One `SUCCEEDED` step in service onboarding does not automatically make the whole operation `SUCCEEDED`.

### Track separate dimensions

- **Execution attempt:** start time, lease/fence, command sent.
- **Effect status:** `NOT_SUBMITTED`, `SUBMITTED`, `UNKNOWN`, `CONFIRMED`.
- **Verification status:** `NOT_STARTED`, `PENDING`, `MATCHED`, `MISMATCHED`, `TIMED_OUT`.
- **Resource lifecycle:** `CREATING`, `READY`, `DEGRADED`, `DELETING`, `REMOVED`.
- **Operation status:** overall request state across steps and dependencies.

Never overload one generic `FAILED` enum for bad input, policy denials, unready resources, and lost responses. Each has a **different owner and next action**.

## 7. Read-after-write and eventual consistency

Right after resource creation is accepted, immediate reads may return `404` or stale state. Providers may use **eventual consistency**, caches, async reconcilers, or separate control planes; not seeing the resource right away does not prove the create failed.

Example:

~~~text
09:00:00 Worker sends CreateDatabase(opKey=op71:db)
09:00:01 Provider returns requestId=req-8a, status accepted
09:00:02 GET /databases/db-13 -> 404 (not in read view yet)
09:00:10 GET /operations/req-8a -> RUNNING
09:00:30 GET /databases/db-13 -> CREATING
09:01:20 GET /databases/db-13 -> AVAILABLE
09:01:25 IDP verifies owner/account/tier/secret binding -> MATCHED
~~~

If the IDP treats `404` at 09:00:02 as "not created" and fires another `CreateDatabase` with a new name, it creates **two DBs**. Rely on the provider contract: request-status endpoints, visibility lag bounds, idempotency key TTLs, and terminal statuses.

A verification policy should include:

1. **Bounded read retries:** re-read with interval/backoff/jitter rather than tight polling loops.
2. **Verification deadline:** steps must never wait indefinitely.
3. **Source hierarchy:** request-status API, resource API, events/callbacks, audit/inventory.
4. **Reliable negative proof:** absence of evidence is not always proof of non-existence; confirm non-application only when provider contracts allow.
5. **Distinguish read errors:** `503` on a read is a transient dependency error, not a resource failure.
6. **Respect rates and permissions:** verification must not exhaust provider quotas or escalate privileges just to read.
7. **Persist last observation:** timestamp, source, version, state, and reason so restarts resume cleanly.

### Do not turn monitoring into a mutation loop

A reconciler should **observe first**, then decide whether desired state needs re-applying. Observing `NOT_READY` is no reason to hammer `Create` or `Patch`. While a Deployment rolls out the right generation, **keep waiting** or surface diagnostic conditions rather than re-submitting manifests every poll.

## 8. Designing a crash-recoverable reconciliation loop

Schedule verification steps durably instead of running `sleep` in worker RAM:

~~~mermaid
sequenceDiagram
    participant W as Execution worker
    participant DB as Durable job/effect store
    participant P as Provider / Kubernetes
    participant S as Verification scheduler
    participant V as Verifier

    W->>DB: Commit intent + operationKey
    W->>P: Ensure resource
    P-->>W: Accepted/requestId
    W->>DB: SUBMITTED/VERIFYING + nextVerifyAt
    Note over W: Worker may restart
    S->>DB: Scan due steps
    S->>V: Claim verification attempt
    V->>P: Describe resource + request status
    P-->>V: CREATING
    V->>DB: Evidence + WAITING_CONVERGENCE + nextVerifyAt
    S->>V: Claim next verification
    V->>P: Describe resource
    P-->>V: AVAILABLE
    V->>DB: Commit MATCHED + SUCCEEDED + outbox
~~~

On scheduler restart, it reads `nextVerifyAt` and state from the database. Outbox relays may emit duplicates, so workers claim via lease/fence and version. **Verification itself is an asynchronous activity** with its own deadlines, retry policies, and quotas.

### Illustrative SQL table for a verification ledger

~~~sql
CREATE TABLE resource_verifications (
    operation_id       UUID NOT NULL,
    step_key           TEXT NOT NULL,
    resource_key       TEXT NOT NULL,
    provider           TEXT NOT NULL,
    provider_resource_id TEXT,
    provider_request_id TEXT,
    expected_generation BIGINT,
    expected_owner     TEXT NOT NULL,
    desired_hash       TEXT NOT NULL,
    status             TEXT NOT NULL,
    attempt_no         INTEGER NOT NULL DEFAULT 0,
    next_verify_at     TIMESTAMPTZ,
    deadline_at        TIMESTAMPTZ,
    observed_at        TIMESTAMPTZ,
    observed_version   TEXT,
    evidence_ref       TEXT,
    reason_code        TEXT,
    fence              BIGINT NOT NULL DEFAULT 0,
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (operation_id, step_key)
);

CREATE INDEX resource_verifications_due
ON resource_verifications(status, next_verify_at);
~~~

This condensed schema needs tenant isolation, auditing, unique resource-ownership constraints, historical observations, secret-safe JSON controls, and transaction guards in production. Never trust client-supplied `observed_at` timestamps. For multi-revision resources, `expected_generation` must be an authoritative sequence/ID issued by the orchestrator, never derived from wall clocks.

### Verification worker pseudocode

~~~python
async def verify_step(message):
    claim = await store.claim_verification_if_due(message)
    if claim is None:
        return  # Duplicate, not due yet, or state already changed.

    intent = claim.intent
    try:
        # Query only permitted resources within the stored tenant/account.
        observation = await adapter.observe(
            provider_request_id=intent.provider_request_id,
            resource_id=intent.provider_resource_id,
            resource_key=intent.resource_key,
            timeout=claim.read_timeout,
        )

        decision = evaluate_contract(
            desired=intent.desired,
            observed=observation,
            required_evidence=intent.completion_policy,
        )

        if decision.kind == "MATCHED":
            await store.complete_if_current(
                claim, evidence=decision.evidence
            )
        elif decision.kind == "NOT_YET_READY":
            await store.schedule_next_verification_if_current(
                claim, observation, bounded_backoff(claim)
            )
        elif decision.kind == "UNKNOWN_OUTCOME":
            await store.keep_verifying_if_current(
                claim, reason=decision.reason
            )
        else:
            await store.raise_reconciliation_issue_if_current(
                claim, decision.safe_code
            )

    except TemporaryReadFailure as error:
        await store.schedule_bounded_read_retry_if_current(
            claim, safe_code=error.code
        )
~~~

This pseudocode is **not a concrete library API**. Production requires deadline, cancellation, policy/authz, lease/fence, retry, and atomic evidence + transition/outbox commits. Keep provider calls **outside DB transactions**, then commit observations using compare-and-set against active attempt/version.

## 9. Standardized verification outcomes and next decisions

Each observation yields a structured outcome:

| Verification outcome | Meaning | Action |
| --- | --- | --- |
| `MATCHED_READY` | Resource matches owner/spec and usability criteria | Complete step, persist evidence |
| `MATCHED_NOT_READY` | Resource matches, still `CREATING`/rolling out | Wait within deadline via events or polling |
| `NOT_FOUND_PENDING` | Not visible yet, provider may have sync lag | Continue verifying within deadline |
| `CONFIRMED_NOT_APPLIED` | Provider confirms request did not apply and retry is safe | Allow activity retry within budget/policy |
| `OWNERSHIP_MISMATCH` | Matching name with different owner/UID | Block adoption; investigate, never overwrite |
| `CONFIG_MISMATCH` | Exists yet spec/image/tier differs from intent | Inspect drift/version, policy, and reconciliation |
| `STALE_GENERATION` | Evidence belongs to an older desired revision | Do not complete newer revision; track active revision |
| `PROVIDER_FAILED` | Provider reports terminal failure | Record cause; route to forward recovery or compensation |
| `OBSERVATION_UNAVAILABLE` | Transient read error; true resource state unknown | Retry reads only; never create new resource |
| `VERIFICATION_DEADLINE_EXCEEDED` | Could not verify within allowed window | Stop waiting automatically; preserve inventory for owner |
| `POLICY_BLOCKED` | Lacks permission to observe/modify within current scope | Notify appropriate owner; never bypass policy |

**Never equate `NOT_FOUND_PENDING` with `CONFIRMED_NOT_APPLIED`.** Missing evidence right now is not proof the provider did not create the resource. That distinction is essential to prevent duplicates after timeouts.

### Read retries differ from write retries

- **Re-reading state** is generally safe to retry on `429/503` within rate limits, deadlines, and permissions.
- **Re-sending create/modify/delete** requires idempotency, expected version/owner, and prior side-effect checks.
- **Modifying desired state** is a new business decision requiring approvals and a new generation—never "auto-fix" every observed diff blindly.

## 10. Reconciling Kubernetes: generations, revisions, and readiness

Kubernetes clearly illustrates the gap between an accepted command and runtime reality.

Suppose the IDP wants to deploy `sha256:abc...` to Deployment `orders-api`. After updating, verify:

1. Deployment exists in the exact cluster and namespace mapped by catalog/policy.
2. UID/owner labels or ownership markers match—do not adopt a newly recreated resource with the same name.
3. `spec.template` holds the approved image digest and configuration.
4. Controller observed the new spec: `status.observedGeneration >= metadata.generation` of the desired version, provided no newer intent superseded it.
5. Rollout metrics like `updatedReplicas`, `readyReplicas`, `availableReplicas`, and conditions satisfy usability criteria for the Deployment strategy.
6. If Service/Ingress exists, verify selectors/endpoints/TLS or health probes when the contract promises a live URL.
7. With GitOps, also reconcile **Git revision/desired version** against controller sync status and runtime state.

~~~yaml
# Illustrative common fields, not complete Kubernetes output.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: team-orders-dev
  generation: 12
spec:
  replicas: 3
  template:
    spec:
      containers:
        - name: app
          image: registry.example.internal/orders@sha256:<digest>
status:
  observedGeneration: 12
  updatedReplicas: 3
  readyReplicas: 3
  availableReplicas: 3
~~~

These numbers are only sufficient in context: older replicas might still serve, Service selectors might mismatch, Pods might lack updated secrets, or the app might fail real requests. **`readyReplicas=3` alone does not prove a public endpoint works.** Completion criteria must match the golden path's promise without adding probes that leak data or waste load.

### Verifying the exact request revision

When `op-A` requests image A and `op-B` updates desired image to B, a late `Ready` callback for A must never complete B. Map `operationId → desiredGeneration/revision` and compare against **current desired state**. If A was superseded, the portal reports it as superseded rather than claiming "deploy A is currently running."

### Pseudocode example

~~~python
def evaluate_deployment(deployment, expected):
    if deployment is None:
        return "NOT_FOUND_PENDING"

    if deployment.metadata.uid != expected.resource_uid:
        return "OWNERSHIP_MISMATCH"

    if not expected_owner_matches(deployment, expected):
        return "OWNERSHIP_MISMATCH"

    if observed_image(deployment.spec, expected.container) != expected.image:
        return "CONFIG_MISMATCH"

    if deployment.metadata.generation != expected.generation:
        return "STALE_OR_SUPERSEDED_INTENT"

    if deployment.status.observed_generation < expected.generation:
        return "MATCHED_NOT_READY"

    if not rollout_conditions_satisfied(deployment, expected):
        return "MATCHED_NOT_READY"

    return "MATCHED_READY"
~~~

This is **pseudocode**; real Kubernetes clients differ in field access and condition checks. Across rapid back-to-back updates, inspect ReplicaSets or revision annotations so conditions from another revision are never mixed up. Any post-observation spec fix must check expected generation, permissions, and field ownership.

## 11. Reconciling cloud databases: provider state vs. usability

Many cloud database APIs run asynchronously:

~~~text
CreateDatabase -> HTTP 202 + providerRequestId
Provider request -> PENDING -> RUNNING -> COMPLETED
Database resource -> CREATING -> AVAILABLE
Network/secret binding -> PENDING -> READY
Application attempts connection -> may fail due to routing/ACL
~~~

Under a `PROVISION_DATABASE_READY` contract, the provider request completing **is not enough** if the database lacks the required state or endpoint. Decide explicitly what the golden path owns:

| Criterion | Authoritative read source | Notes |
| --- | --- | --- |
| Provider request completed | Operation/status API | May yield resource ID |
| DB matches account, region, and tier | Resource describe API | Check intent and scope |
| DB in available state | Provider resource status | Does not automatically mean apps can connect |
| Credential secret created/bound properly | Secret manager / reference metadata | Never log or return raw secrets |
| Network access permitted by policy | Network/security config | Never open wide firewalls just to "make tests pass" |
| Connectivity from approved workload | Minimal probe/health endpoint | Only if contracted; respect security bounds |
| Backup/retention configured | Provider config | Often mandatory for production |

### Timeouts and ambiguity handling

If `CreateDatabase` times out, mark `UNKNOWN_OUTCOME` and query by request ID or stable resource key. Never spin up a second database "just in case." If the provider returns `AlreadyExists`, do not assume success blindly: check account, owner, tier, and intent. On conflict, transition to `NEEDS_PLATFORM_ACTION` or follow conflict remediation—never adopt another tenant's resource.

## 12. Reconciling Git, CI, and the service catalog

Successful service onboarding delivers more than infrastructure. Developers need properly linked repositories, pipelines, and catalog entities.

### Repositories and templates

Confirm the repository was created in the right org/project, with matching owner/team, template revision, default branch, permissions, and required settings. A repo with the right name from a **different template version** breaks golden paths. Once user commits land in the repo, **never** reset it back to the template during reconciliation.

### CI pipelines

A pipeline entity that exists yet never triggers due to missing permissions or webhooks is not usable as promised. If the contract promises a **configured** pipeline, verify settings and triggers; if it promises "first build succeeds," track the exact build/job and artifact digest.

### Service catalog

Catalog projections should link repository ID/URL, CI pipeline, namespaces/resources, owners, lifecycle, and operation ID. If a late provider callback writes an older URL, projections can regress. Use versions/revisions or re-read sources of truth before updating. When real infrastructure exists while the catalog lags behind, treat it as **partial success**—never delete infrastructure just because the catalog has not caught up.

Example completion criteria:

~~~yaml
onboardingCompletion:
  repository:
    ownerMatchesCatalog: true
    templateRevisionVerified: true
  pipeline:
    configured: true
    enabled: true
  catalog:
    entityExists: true
    repositoryLinked: true
    resourceInventoryLinked: true
  infrastructure:
    namespaceOwnerVerified: true
    databaseReady: true
    deploymentReady: true
  endpoint:
    requiredForThisTemplate: true
    healthCheckPassed: true
~~~

This schema is illustrative. A library or batch-job template needs no HTTP endpoint; tailor completion criteria per **product/golden-path type** instead of forcing one web-service checklist on every service.

## 13. Drift: when observed state diverges from desired state

**Drift** is divergence between IDP-managed desired state and observed resource state. Drift happens when:

- Someone edits manually via a cloud console or `kubectl edit`.
- A GitOps controller and a workflow write to the same field.
- A provider alters attributes or replaces a resource during maintenance.
- A resource is deleted outside the IDP.
- A stale callback updates the catalog projection after a newer version was accepted.
- Another valid workflow updates desired state while an older job acts on a stale snapshot.
- Secrets, network policies, quotas, or ownership change.

Not all drift is an incident. Some components **adjust dynamically by design** (like an autoscaler managing replicas) or belong to another tool. Verification must understand **field ownership** and IDP scope instead of flagging every diff as an error.

### Classifying drift and responses

| Drift type | Example | Action |
| --- | --- | --- |
| **Expected transient drift** | Controller rolling out a newer generation | Wait for convergence within deadline |
| **Safe-to-fix managed drift** | An IDP-owned annotation was removed | Reconcile per policy/version |
| **Foreign-owned change** | HPA scales replicas; another controller owns the field | Respect ownership; do not fight |
| **Conflicting intent** | Old job tries deploying A while desired is B | Block stale writer; mark superseded |
| **Security drift** | Firewall opened outside policy | Alert/remediate with authorized policy and audit |
| **Unknown/orphan resource** | DB exists with no owner in inventory | Quarantine/triage; never auto-delete |
| **Destructive/resource loss** | Resource deleted unexpectedly | Evaluate recovery vs. escalation; never blindly recreate stateful data |

### Detecting drift does not grant permission to fix it

A verifier can operate **read-only**. Upon detecting drift, it emits an event or creates a reconciliation plan. Mutating workers require separate permissions, admission checks, and preconditions. Production or destructive changes may require human approval. Never use global admin credentials in a reconciler to auto-fix everything without verifying tenant and owner.

## 14. Idempotent, backoff-bounded reconciliation loops

An ideal reconciler has this property: re-running with unchanged desired and observed state **produces zero extra side effects**. It computes the required delta rather than firing create/patch/delete on a fixed timer regardless of reality.

~~~mermaid
flowchart TD
    A["Reconcile(resourceKey)"] --> D["Read desired state + version"]
    D --> O["Observe provider resource + owner"]
    O --> C{"Compare against contract"}
    C -->|Matched & Ready| S["Persist verified evidence, no mutation"]
    C -->|Converging| W["Schedule next verify"]
    C -->|Fixable drift & policy allows| P["Prepare guarded change"]
    P --> M["Apply with expected version/idempotency"]
    M --> W
    C -->|Outcome or owner unclear| V["VERIFYING / NEEDS_PLATFORM_ACTION"]
    C -->|Policy denied| B["BLOCKED_POLICY"]
    W --> A
~~~

### Reconciliation pseudocode

~~~python
async def reconcile_service_resource(resource_key):
    desired = await desired_store.get_latest(resource_key)
    if desired is None:
        return "NO_MANAGED_INTENT"

    observed = await provider.observe(
        resource_id=desired.provider_resource_id,
        resource_key=resource_key,
    )
    diff = compare_owned_fields(desired, observed)

    if diff.owner_mismatch:
        return await report_issue("OWNERSHIP_MISMATCH", desired, observed)

    if diff.is_ready_match:
        return await record_verified_if_generation_current(
            desired, observed
        )

    if diff.is_expected_convergence:
        return await schedule_verification(desired, observed)

    if not diff.mutation_is_allowed:
        return await report_issue("MANUAL_OR_POLICY_ACTION", desired, observed)

    # Never apply a stale plan: recheck policy/version right before writing.
    if not await policy.can_apply(desired, diff):
        return await report_issue("POLICY_DENIED", desired, observed)

    return await guarded_ensure_effect(
        resource_key=resource_key,
        desired_version=desired.version,
        expected_resource_version=observed.resource_version,
        operation_key=desired.operation_key,
        change=diff.safe_mutation,
    )
~~~

This is **pseudocode**. To prevent races, final version checks and preconditions at the target system must be consistent; a pre-call check alone is insufficient if desired state changes between sending and provider execution. In Kubernetes, use `resourceVersion`/field ownership compare-and-set or a single-writer controller for desired state.

### Bounding the reconciliation loop

- Provider rate limits, backoff + jitter, and retry budgets.
- Concurrency caps per tenant, account, and resource.
- Scan only managed scope using pagination and checkpoints.
- Prolonged provider outages must never trigger retry storms.
- On deadline expiration, transition to intervention/investigation rather than looping endlessly.
- Severe drift or sensitive data may require a human gate.
- Events act as wake-up signals; periodic resyncs catch dropped events.

## 15. Event-driven + polling: combine rather than pick one extreme

Events/callbacks deliver fast updates yet can duplicate, reorder, or drop. Polling catches missed events yet blows rate limits if tuned too aggressively. Practical designs combine them:

| Mechanism | Role | Risk |
| --- | --- | --- |
| Provider webhooks | Near-real-time progress updates | Signature/replay, late or duplicate callbacks |
| Kubernetes watch | Efficient resource change stream | Watch disconnects; requires relist/resync by `resourceVersion` |
| Durable timers | Wake verification at scheduled time | Must survive scheduler restarts |
| Periodic resync | Catch drift and missed events | Provider load, eventual consistency |
| Manual resync | Operator-triggered audited verification | Must never bypass authorization |
| Full inventory reconciliation | Find orphans/costs outside job store | Requires pagination, authz, and no blind deletes |

**An event is not the source of truth just because it arrived recently.** `ResourceReady` callbacks must bind to provider requests, resource UIDs, attempts/generations, and authenticated sources; on conflict, re-read the authoritative source before writing terminal state.

### Idempotency on duplicate events

If a callback arrives twice, the verifier must neither unlock successors twice nor trigger duplicate creations. Use event IDs/inboxes, conditional step transitions, and transactional outboxes for downstream events. If a callback for an old generation arrives after a newer one, never regress projections backward.

## 16. Verification evidence: what to store for investigation and audit?

A job marked `SUCCEEDED` with zero recorded evidence becomes impossible to explain if the resource is altered or deleted later. Persist minimal **verification evidence** showing what was observed, where, and when.

~~~json
{
  "operationId": "op-71",
  "stepKey": "await_deployment_ready",
  "verificationId": "ver-29",
  "completionPolicy": "DEPLOYMENT_READY_V2",
  "resource": {
    "cluster": "dev-cluster-a",
    "namespace": "team-billing-dev",
    "name": "billing-api",
    "uid": "deployment-uid-1"
  },
  "expected": {
    "generation": 12,
    "imageDigest": "sha256:<digest>"
  },
  "observed": {
    "generation": 12,
    "updatedReplicas": 3,
    "readyReplicas": 3,
    "availableReplicas": 3
  },
  "source": "kubernetes-api",
  "observedAt": "2026-12-01T09:12:30Z",
  "verifiedAt": "2026-12-01T09:12:31Z",
  "decision": "MATCHED_READY",
  "correlationId": "corr-71"
}
~~~

What **never** to store in open evidence: raw tokens, kubeconfigs, secret values, database passwords, full secret-bearing manifests, or sensitive responses. Store investigation artifacts only in secret-safe, retention-bounded, access-controlled storage referenced by ID.

### Evidence is a point-in-time snapshot, not an eternal guarantee

A step verified at 09:12 can drift or get deleted by 09:30. **The operation succeeded at 09:12** and **the resource's live state at 09:30** are two distinct facts. Never rewrite historical job outcomes to "never succeeded"; append timestamped lifecycle/degraded/drift events. UIs should show **last verified** alongside **current observed**.

## 17. Transactional updates: never emit successors before committing evidence

When verification passes, update the step and emit downstream events in one commit boundary:

~~~sql
BEGIN;

-- Commit only if step, attempt, and version still match.
UPDATE platform_steps
SET status = 'SUCCEEDED',
    verified_at = now(),
    evidence_ref = :evidence_ref,
    version = version + 1
WHERE operation_id = :operation_id
  AND step_key = :step_key
  AND status IN ('VERIFYING', 'WAITING_CONVERGENCE')
  AND current_attempt = :attempt_id
  AND version = :expected_version
RETURNING id;

-- Only if UPDATE modified exactly one row:
-- write verification record, audit, and unlock successors
-- whose dependencies all SUCCEEDED.
-- Write StepReady to outbox in the SAME transaction.

COMMIT;
~~~

This is **illustrative SQL**, not a complete production transaction: enforce constraints, proper locking/isolation, active-generation checks, duplicate-outbox prevention, and evidence persistence error handling. On zero rows updated, distinguish duplicate event, stale attempt, canceled job, or superseded revision before ACKing.

**Recording verified evidence and emitting successors is atomic in the IDP DB**, while the provider remains outside the transaction. This survives crashes without advancing workflows lacking verified evidence.

## 18. Real state contradicting persisted job state

A `SUCCEEDED` job whose resource now reports `FAILED` at the provider can stem from several causes:

1. Properly verified at completion, then the resource degraded later.
2. Marked `SUCCEEDED` prematurely on HTTP 2xx without checking readiness.
3. Evidence came from an old generation/UID and the resource was replaced.
4. Provider callbacks arrived out of order or projections lagged.
5. Manual edits or another automation overwrote it.
6. Wrong catalog mapping/owner caused the IDP to inspect a different resource.
7. A valid delete/cancel ran after the job completed.

Separate **historical job outcome** from **current resource health**. Investigation flow:

~~~mermaid
flowchart TD
    A["Job SUCCEEDED yet resource mismatches"] --> B["Read evidence and verifiedAt"]
    B --> C["Compare UID/owner/generation"]
    C --> D{"Same resource and version?"}
    D -->|No| M["STALE_PROJECTION / SUPERSEDED / OWNERSHIP_MISMATCH"]
    D -->|Yes| E{"Was it Ready before degrading?"}
    E -->|Yes| DR["LIFECYCLE_DEGRADED + incident/reconcile"]
    E -->|No / missing evidence| Q["INVALID_COMPLETION / investigate"]
    M --> R["Fix projection or investigate mapping"]
    DR --> F["Evaluate repair policy and data safety"]
    Q --> F
    F --> V["Re-observe + commit new audited result"]
~~~

If the product contract ends at provisioning and hands resources off to the team, runtime failures afterward are operational incidents rather than "the onboarding job failed." If the IDP promises managed lifecycles, the reconciler continues tracking and fixing drift per policy. State this responsibility boundary clearly in the portal.

## 19. Detecting orphan resources and inventory reconciliation

A write may succeed at a provider right before a worker crashes uncommitted. After DB outages or workflow bugs, resources can exist outside IDP inventory, leaking money and security scope.

**Full inventory reconciliation** compares two sets:

- **Expected managed resources:** desired state, resource registry, operation/effect journals.
- **Observed provider resources:** listed by scoped account/region/cluster/tenant and verified owner markers.

Categorize results:

| Status | Meaning | Action |
| --- | --- | --- |
| `MATCHED` | Expected resource exists with right owner/spec | Update last observed |
| `MISSING_EXPECTED` | Inventory expects resource, provider lacks it | Check eventual consistency/deletion; recover or alert |
| `UNTRACKED_OBSERVED` | Provider holds resource absent from inventory | Trace operation key/owner; quarantine/triage |
| `DUPLICATE_BUSINESS_KEY` | Multiple resources for one business intent | Investigate; never auto-delete stateful resources |
| `OWNERSHIP_CONFLICT` | Matching name with different owner | Block adoption; security review |
| `DRIFTED_CONFIG` | Exists yet differs from desired fields | Classify before mutating |
| `PENDING_DELETION` | Delete requested, not yet gone | Monitor finalizers/retention/provider state |

**Untracked does not mean authorized to delete.** An unindexed database might hold critical data or belong to another workflow. Automated cleanup requires scope caps, UID/owner checks, data/retention guards, approvals, and audits before any destructive action.

### Inventory ownership rules

- Never adopt a resource into tenant A purely from a `team=A` tag that clients can edit.
- Cross-check account/project, resource UID, operation key, creator identity, and catalog owner.
- Importing or handing off resources requires an explicit **adoption/transfer ownership** workflow, not just editing a label.
- Deleted resource history may need tombstones so late callbacks never mistake a newly created same-named resource for the old one.

## 20. Limiting the blast radius of reconciliation

A mutating reconciler is far riskier than a read-only verifier. If it holds cluster-admin or cloud-admin privileges and fixes similarly named resources broadly, one bug impacts everything.

Guard layers:

1. **Privilege separation:** verifiers run read-only; mutating reconcilers use tenant/environment/provider-scoped workload identities.
2. **Resource scope:** verify cluster/account/namespace, resource UID, and owner from trusted sources.
3. **Expected version:** use CAS/ETag/`resourceVersion` when supported, or single-writer desired state.
4. **Allowed mutations:** edit only IDP-owned resource kinds and fields.
5. **Policy checks:** production, secrets, quotas, networking, and deletes need explicit policies.
6. **Max affected resources:** cap each run or batch and dry-run where needed.
7. **Rate/concurrency:** per-tenant/provider/cluster caps, retry budgets, and circuit breakers.
8. **Escalation:** stop on owner mismatches, stateful data, or unclear side effects.
9. **Audit:** record before/after evidence, policy decisions, and actor identity.
10. **Kill switch:** pause mutations independently while keeping observation and inventory running.

An unbounded **reconciliation loop** can also trigger retry storms against overloaded providers. Separate read/polling budgets from write/mutation budgets; scale workers only when dependencies and quotas allow.

## 21. API and UX: showing "submitted", "verifying", and "ready"

A self-service API can return `202 Accepted` once the operation is committed:

~~~http
POST /v1/services HTTP/1.1
Authorization: Bearer <user-access-token>
Idempotency-Key: create-billing-71
Content-Type: application/json

{"serviceName":"billing-api","template":"http-service","environment":"dev"}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-71
Content-Type: application/json

{"operationId":"op-71","status":"ACCEPTED"}
~~~

After resource creation is accepted yet not Ready:

~~~json
{
  "operationId": "op-71",
  "status": "VERIFYING",
  "currentStep": "provision_database",
  "message": "Database request was accepted by the provider; verifying usability.",
  "resource": {
    "kind": "Database",
    "displayName": "billing-api-dev-db",
    "observedState": "CREATING",
    "lastObservedAt": "2026-12-01T09:10:00Z"
  },
  "verification": {
    "result": "MATCHED_NOT_READY",
    "nextCheckAt": "2026-12-01T09:10:15Z",
    "deadlineAt": "2026-12-01T09:20:00Z"
  },
  "actionRequired": false,
  "links": {"self": "/v1/operations/op-71"}
}
~~~

This is an illustrative contract. The UI must explain why it is waiting, observation timestamps, and next actions. Never expose raw credentials, raw provider exceptions, or another tenant's resources. Do not hide a created-but-unready resource; showing it within proper permissions keeps developers from submitting duplicate create requests.

### Separating operation status and resource status

| Operation status | Resource status | User meaning |
| --- | --- | --- |
| `ACCEPTED` | None yet | Request persisted, not yet executed |
| `SUBMITTED` | `CREATING` | Provider accepted, not ready yet |
| `VERIFYING` | `CREATING/UNKNOWN` | IDP is reconciling; do not recreate |
| `WAITING_CONVERGENCE` | Exists, not Ready | Rolling out / provisioning |
| `SUCCEEDED` | `READY` at completion | Contract met at verification time |
| `SUCCEEDED` | `DEGRADED` later | Historical job succeeded; live resource degraded |
| `PARTIAL_ACTION_REQUIRED` | Some READY, some failed | Fix and continue or controlled cleanup |
| `NEEDS_PLATFORM_ACTION` | Owner mismatch / unknown outcome | Platform team investigating; no auto-mutation |

**Never equate "current live resource status" with "historical onboarding outcome."** The portal can display both side-by-side along with `lastVerifiedAt`.

## 22. SLOs, metrics, and alerts based on convergence

To measure developer experience, track time from request submission until **a genuinely usable resource exists**, not just HTTP API latency.

| Metric | What it measures | Meaning |
| --- | --- | --- |
| `idp_operation_accepted_total` | Committed requests | Self-service demand |
| `idp_resource_verification_total{result,kind}` | Verification outcomes | Mismatch / not-ready rates |
| `idp_time_to_verified_ready_seconds{template}` | Time until contract satisfied | Real value delivered to developers |
| `idp_verification_wait_seconds{kind}` | Provider convergence time | Tune polling/deadlines |
| `idp_unknown_outcome_steps` | Unconfirmed side effects | Duplicate/orphan exposure |
| `idp_resource_drift_detected_total{kind,reason}` | Post-creation mismatches | Governance/lifecycle quality |
| `idp_reconciliation_repairs_total{action}` | Authorized drift repairs | Controller effectiveness |
| `idp_reconciliation_blocked_total{reason}` | Owner/policy/data blocks | Guardrail and runbook tuning |
| `idp_inventory_orphan_resources` | Unmapped provider resources | Cost and security exposure |
| `idp_resource_observation_age_seconds` | Staleness of observations | Stale caches/projections |
| `idp_provider_observation_errors_total{provider}` | Provider read errors | Dependency health |
| `idp_verification_deadline_exceeded_total` | Timed-out verifications | SLO impact |
| `idp_catalog_link_mismatches_total` | Broken catalog/resource links | Self-service discoverability |

Use low-cardinality labels like `kind`, `environment`, and `reason`. Never put `operationId`, resource UID, or usernames in metric labels; keep detailed IDs in access-controlled logs/traces/audits. Never write raw secrets, kubeconfigs, or database passwords into evidence.

### Example SLO

A `dev` deploy golden path might set a **target** of "95% of valid deploys reach Ready for the desired revision within 5 minutes when dependencies operate within defined health bounds." This is purely an example; define scope and whether approval waits are excluded, then measure from `acceptedAt` to `verifiedReadyAt`.

SLOs must express outcomes **meaningful to developers**, not "95% of workers finished sending patch commands."

## 23. Runbook when job state and resource disagree

When the portal says DB creation succeeded yet the provider has no DB, or a Deployment shows Ready while its endpoint returns 502, investigate in risk-minimizing order:

1. **Confirm operation:** gather operation ID, request snapshot, requester/tenant, template/workflow version.
2. **Inspect evidence:** provider request ID, resource UID, desired generation, `verifiedAt`, source, and completion policy.
3. **Query the source of truth:** inspect the real resource in the target account/cluster/namespace—never trust stale caches or catalog projections.
4. **Compare versions and ownership:** was the resource replaced, transferred, deleted, or superseded by a newer desired revision?
5. **Determine timeline:** was it ever verified Ready and degraded later, or never verified at all?
6. **Classify mismatch:** eventual consistency, not-ready, config mismatch, owner conflict, provider outage, dropped event, stale callback, or external deletion.
7. **Choose remediation:** bounded wait, re-read/reconcile, forward recovery, versioned desired-state update, compensation, or manual review.
8. **Check policy and blast radius** before mutating—especially for prod, secrets, networking, and deletes.
9. **Record new audited evidence** and update the portal without erasing previously verified history.
10. **Audit completion contract gaps:** why did the IDP report success before real criteria were met?

Never run "delete and recreate everything" to clear an unclear mismatch. Protect retention, backups, ownership, and approvals on stateful resources.

## 24. Failure and real-state verification testing

Tests must exercise **real provider state or faithful asynchronous mocks**, not just unit-test worker return values.

| Scenario | Expected outcome |
| --- | --- |
| Provider returns `202` while resource remains `CREATING` | Job/step does not report Ready prematurely |
| Database created then provider reports `FAILED` | IDP captures reason, inventory, and partial state accurately |
| CreateDB times out after provider created DB | `VERIFYING`, queries operation/resource ID, no duplicate created |
| Read-after-write returns `404` from eventual consistency | Does not immediately treat as `CONFIRMED_NOT_APPLIED` |
| Provider status API returns `503` | Bounded read retries; never spawns a second DB |
| Repo name matches yet owner differs | `OWNERSHIP_MISMATCH`, adoption blocked |
| Same-named resource deleted and recreated with new UID | Never mistakes new UID for the old job's output |
| Pipeline exists yet is disabled | Does not mark pipeline Ready if contract requires enabled |
| Catalog points to stale repo revision | Detects mismatch and fixes versioned projection |
| Kubernetes patch succeeds while Pods `CrashLoopBackOff` | Deploy step stays unready with actionable reason |
| Deployment Ready for older generation | Does not complete newer generation |
| Desired image changes while worker is verifying | CAS/version blocks committing stale verification |
| GitOps controller and workflow patch same field | Detects ownership conflict, enforces single source of truth |
| Two verifiers handle the same Ready callback | Only one transition/outbox takes effect |
| Ready callback arrives late after operation canceled | Does not resurrect job; records evidence and reconciles |
| Ready event drops after provider converged | Periodic resync detects and completes |
| Scheduler/worker restarts between polls | `nextVerifyAt` and evidence recover cleanly |
| Full inventory spots DB absent from ledger | Quarantines/triages; never auto-deletes |
| Resource cleanup gets HTTP 2xx while finalizer lingers | Does not report removed prematurely |
| Policy revoked before reconciler fixes drift | Refuses unauthorized mutation |
| Resource `READY` at 09:00 then `DEGRADED` at 09:30 | Historical success preserved; live lifecycle health updates |
| Polling overloads observation API | Backoff/rate limits keep provider stable |
| Stateful resource has config mismatch | Never blindly resets/deletes; requires valid review |
| Tenant A guesses Tenant B's operation ID | Cannot read evidence/resources or trigger cross-tenant reconciliation |

### Exercise 1: Job succeeded, resource unready

A worker creates a database and gets `HTTP 202`. The portal immediately shows `SUCCEEDED`, yet the developer cannot connect. What is wrong with the design?

**Hint:** the system equated `Accepted` with `Ready`. Add a verification contract tracking resource state to `AVAILABLE` plus contracted connectivity criteria, deadlines, and evidence.

### Exercise 2: `404` right after creation

The provider accepted the request, yet GET returns `404` for the first 10 seconds. Should Create be called again?

**Hint:** insufficient proof. Query provider request ID/idempotency key, account for eventual consistency, retry **reads** within deadline, and re-issue create only when proven safe.

### Exercise 3: Callback from an older revision

`Op-A` deploys image A; `op-B` deploys image B and reaches Ready. `Op-A`'s callback arrives late. What should be recorded?

**Hint:** `op-A`'s callback is evidence for an older generation. Do not revert desired state to A or complete B; retain A's history against the managed generation.

### Exercise 4: Stateful orphan resource

Full inventory discovers a DB missing from the job store yet containing data. Should it be auto-deleted because it is "not in desired state"?

**Hint:** no. Verify account/owner, operation key, retention, backups, and active usage; quarantine/triage manually before any destructive action.

### Exercise 5: Is checking Deployment Ready enough?

Deployment reports 3 Ready replicas, yet Ingress returns 502. The IDP deploy path promised a "usable URL." Can the operation report success?

**Hint:** completion contract is not met. Verify routing/TLS/health from an appropriate observation point, separating Deployment readiness from endpoint usability.

## 25. Checklist for verified outcomes in an IDP

1. **Define per-step/template completion contracts:** accepted, applied, or ready/usable—never use HTTP 2xx universally.
2. **Define sources of truth:** separate scoped authorities for desired state, provider observed state, catalog ownership, and policy.
3. **Carry strong identities:** operation ID, provider request ID, resource UID, owner/tenant, desired version, stable operation key.
4. **Persist evidence durably:** `observedAt`, source, version, conditions, verification decision, reason—without secrets.
5. **Separate execution and verification states:** `SUBMITTED`, `VERIFYING`, `WAITING_CONVERGENCE`, `MATCHED`, `MISMATCHED`.
6. **Tolerate eventual consistency:** `NOT_FOUND_PENDING` differs from `CONFIRMED_NOT_APPLIED`; never blindly retry writes.
7. **Durable scheduler and timers:** `nextVerifyAt`, deadlines, retry budgets, crash recovery, and resyncs.
8. **Handle duplicate/late events:** inbox, attempt/version checks, and transactional outbox for successors.
9. **Check exact Kubernetes/cloud semantics:** generation, revision, readiness/availability, provider status, and ownership.
10. **Reconcile catalog and inventory:** accurate links across service/repo/pipeline/namespace/database; detect orphans.
11. **Classify drift:** transient vs. managed vs. foreign-owned; never alter fields not owned by the IDP.
12. **Bound blast radius:** read-only verifiers where possible, separate mutators with RBAC/policy, UID/version, and batch caps.
13. **Separate historical outcome from live health:** maintain `lastVerifiedAt` alongside live lifecycle state.
14. **Transparent UX:** developers see created resources, unmet criteria, next actions, and wait times.
15. **Measure `time_to_verified_ready`:** SLOs and metrics reflect usable resources, not worker function return times.
16. **Fault-injection testing:** provider 202/404/503, duplicate/late callbacks, wrong-generation rollouts, owner changes, restarts, and incomplete cleanups.

## Key takeaways

**Completing an API call does not mean completing a business task.** In an IDP, every step requires verifiable completion criteria checked against authoritative sources with fresh evidence: exact resource, exact owner, exact version, exact configuration, and promised readiness tier.

Verification and reconciliation bridge **accepted intent**, **submitted commands**, and **live reality in Git, CI, Kubernetes, cloud, or the service catalog**. Combining durable verification, deduplication, policy guardrails, resource inventory, and clear portal status lets the platform recover from timeouts/restarts, spot drift, and avoid false positives—making self-service genuinely trustworthy and sustainable to operate.
