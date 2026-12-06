# Decoupling New Change Capabilities from Existing Runtime Serving

An IDP operations team is rolling out an upgrade to the portal and workflow engine. During the upgrade, the service catalog API errors out, the Git provider hits rate limits, and the Kubernetes API becomes temporarily unreachable. Developers cannot create new services, provision databases, or deploy new versions. However, running applications continue accepting requests, processing transactions, and returning normal responses. This is an acceptable degraded state for a period: **the ability to introduce new changes is disrupted, while current serving capacity remains protected**.

A different design can create a much more dangerous situation. Every request to `billing-api` calls back to the IDP to fetch configuration, verify permissions, or look up service metadata. When the portal/API or policy service suffers an outage, active runtime requests fail too. A failure in the management path has propagated to the end-user serving path. This expands the blast radius and turns a self-service platform into a mandatory runtime dependency.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, an Internal Developer Platform is an internal product that helps developers self-serve service creation, resource provisioning, and deployment via golden paths. To keep the platform reliable, we must separate **the ability to manage and change desired state** from **the ability to keep deployed workloads running**. This lesson explains the control plane and runtime/data plane, isolating failure domains, designing last-known-good configurations, cache/lease/credential lifecycles, graceful degradation, change freezes, rollbacks, separate SLIs/SLOs, and testing when the control plane loses connectivity.

The diagrams, thresholds, APIs, and configurations below are educational architecture examples. Actual independence depends on your Kubernetes/cloud provider, networking, identity, secrets, service mesh, storage, and how workloads are deployed. Separating the two planes is an architectural goal to verify, not a guarantee that every application will automatically survive every outage.

## 1. Two Distinct Capabilities: Changing and Serving

An IDP supports at least two groups of tasks with different goals.

**Change/provisioning capability** enables developers to:
- Initialize services and repositories from templates.
- Register metadata, owners, policies, and dependencies in the service catalog.
- Provision databases, queues, storage, namespaces, identities, and secrets.
- Build, deploy, promote, roll back, or reconfigure workloads.
- Update routing, certificates, policies, and runtime configurations.
- Observe change status and handle failed workflows.

**Runtime serving capability** enables deployed workloads to:
- Continue receiving and processing traffic.
- Connect to required databases, caches, queues, and dependencies.
- Authenticate requests and enforce authorization.
- Use valid configurations, certificates, and credentials.
- Maintain health/readiness and recover via runtime mechanisms.
- Emit telemetry over appropriately fault-tolerant channels.

| Capability | Question | Example outcome |
|---|---|---|
| **Change availability** | Can developers create or update system state? | New deployment completes and version is verified |
| **Provisioning availability** | Can the platform provision new resources? | Database Ready and connectable |
| **Serving availability** | Do existing applications serve callers? | Valid requests complete within SLI |
| **Recovery availability** | During an incident, can we roll back/mitigate? | Safe version is restored |
| **Observability availability** | Is there enough data to assess and diagnose? | Logs/metrics/traces are accessible and fresh |

These capabilities are related but not identical. The portal can be down while applications remain healthy. The portal can be healthy while applications fail. A new deployment can fail while the old version continues serving. Conversely, the change pipeline can be highly available while a runtime dependency suffers an outage.

### 1.1. Do Not Use One Uptime Metric to Represent Everything

If a dashboard only shows "IDP availability 99.9%", operators do not know whether that number refers to:
- Can the portal load?
- Does the API accept requests?
- Do provisioning workflows complete?
- Do running workloads continue serving?
- Is rollback available when needed?
- Can secrets/certificates be renewed before expiry?

Define separate SLIs by outcome and dependency boundary. A service-level summary can be published, but keep internal components visible so one severe failure mode is not masked.

## 2. Control Plane and Runtime/Data Plane

In many systems, the control plane manages desired state and orchestrates changes, while the data plane handles traffic or runtime work. Terminology may vary by technology, but the functional boundary remains useful.

**The IDP control plane** typically includes:
- Portal, API gateway, and workflow orchestrator.
- Identity/policy decisions for administrative operations.
- Service catalog, template registry, and configuration registry.
- Git provider integration, CI/CD control, and release metadata.
- Cloud/Kubernetes provider APIs used to create/update resources.
- Secret/certificate issuance and rotation workflows.
- Admission/policy configuration, deployment controllers, and rollout management.
- Dashboards for workflows, approvals, ownership, and audits.

**The runtime/data plane** typically includes:
- Application processes, pods, virtual machines, and worker processes.
- Load balancers, ingress/gateway proxies, and service mesh data plane.
- Runtime DNS/networking, CNI, storage mounts, and database connections.
- Local configurations, cached policies, or credentials within safe boundaries.
- Message consumers, scheduled jobs, and background processing.
- Runtime health checks, request processing, and telemetry emission.

~~~mermaid
flowchart TB
    subgraph CONTROL["Control plane - creating and managing changes"]
      P["IDP Portal / Self-service API"]
      I["Identity / Policy / Approval"]
      C["Service Catalog / Templates"]
      W["Workflow Orchestrator / Queue"]
      G["Git / CI / Release Control"]
      K["Cloud and Kubernetes APIs"]
      S["Secret and Certificate Management"]
      P --> I
      P --> C
      P --> W
      W --> G
      W --> K
      W --> S
    end
    subgraph RUNTIME["Runtime / serving plane"]
      L["Load balancer / Ingress / Mesh proxy"]
      A["Existing application workloads"]
      D["Database / Cache / Queue"]
      R["Runtime config and valid credentials"]
      L --> A
      A --> D
      A --> R
    end
    G -. "deploy/change" .-> A
    K -. "schedule/reconcile" .-> A
    S -. "issue/rotate with safe overlap" .-> R
    A --> T["Telemetry pipeline"]
~~~

The diagram illustrates change paths and serving paths. A workload may need the control plane to receive updates, but it should not need the portal or catalog API for every normal request.

### 2.1. Distinguishing the IDP Control Plane from the Kubernetes Control Plane

These are two boundaries that often get lumped together:

- **IDP control plane:** portal, self-service API, catalog, templates, workflows, and integration services.
- **Kubernetes control plane:** API server, scheduler, controller manager, etcd, and cluster control components.
- **Kubernetes node/runtime:** kubelet, container runtime, CNI, running pods, and network/storage dependencies.

If the IDP portal suffers an outage, Kubernetes workloads may not be directly affected. If the Kubernetes API server suffers an outage, existing pods usually keep running on nodes within active runtime boundaries, while scheduling, controller reconciliation, scale-out, rollouts, secret/config updates, and new pod creation can be impacted. Exact behavior depends on cluster distribution, node health, kubelet, admission, storage, and networking.

**Do not assume "control plane down means all workloads keep running" as an absolute guarantee.** Identify exactly which control plane is down, which dependencies are lost, what operations workloads need, and how long existing credentials/configs remain valid.

## 3. Dependency Boundaries: What Does Runtime Need to Keep Serving?

A workload can only continue operating if the dependencies genuinely required on the request path remain available or have suitable local/degraded fallbacks.

| Dependency | Usually needed on request path? | Risk on outage | How to reduce coupling |
|---|---|---|---|
| IDP portal | No | Developers cannot operate portal | Decouple portal from runtime |
| Service catalog API | Not per request | Administrative metadata lookups fail | Embed necessary stable identity/config |
| Template registry | No after deploy | Cannot create new services | Pin template/version at build time |
| Git provider | No for serving | Cannot create commits/builds | Runtime never fetches source from Git |
| CI/CD control | No for normal serving | Cannot build/deploy | Run deployed artifacts independently |
| Kubernetes API | No for request processing in running pods | Cannot schedule/reconcile new pods | Runtime/node continuation; capacity reserve |
| Identity provider | Architecture-dependent | Login/token refresh may fail | Validate tokens locally per policy/expiry |
| Policy engine | Architecture-dependent | Request authorization may be blocked | Cache policy decisions with TTL/epoch and fail-safe |
| Secret manager | Should not be called per request unless required | Secret refresh/rotation fails | Controlled runtime delivery, caching, and overlap |
| DNS | Possibly on new connections | Dependency resolution fails | Reasonable DNS caching, maintain connection pools |
| Database/queue | Usually yes | Business operations fail | HA, retries, circuit breakers, degraded functions |
| Certificate authority | Not per request | Cert renewal/issuance fails | Renew early, overlap, alert, and fallback |
| Observability backend | Should not be on critical request path | Telemetry lost/delayed | Async buffering, bounded queues, clear drop policy |

### 3.1. Mapping the Dependency Graph Along the Request Path

Trace an actual request:
1. Load balancer receives traffic.
2. Ingress/service mesh routes to the application.
3. Application verifies token or session.
4. Application reads cache/database or calls a dependency.
5. Response is returned.
6. Telemetry is emitted asynchronously.

If step 3 synchronously calls the IDP portal or service catalog just to read the team owner, that is likely unnecessary coupling. If authorization needs fresh policy immediately due to security risk, caches must have clear TTL/revocation semantics rather than defaulting to stale data indefinitely.

### 3.2. Distinguishing Control-Plane Lookups from Runtime Decisions

Some data can be materialized into runtime beforehand:
- Service identity and environment.
- Approved config version.
- Signed and time-bounded policy bundles.
- Secrets/certificates issued to the workload.
- Routing/service discovery state within permitted scopes.

The runtime can read verified local copies to serve requests, while the control plane handles issuance, versioning, revocation, and updates. This reduces synchronous dependency but requires strict freshness and revocation controls.

## 4. Architectural Goal: Losing Change Capability Must Not Lose Serving Capability

A useful design principle:

> When the control plane is temporarily unavailable, existing workloads continue processing requests within the limits of valid configurations, credentials, certificates, capacity, and runtime dependencies. New changes may be paused, queued, or moved to controlled restricted mode.

This principle must be concretized into invariants:

1. Normal requests never call the IDP portal or workflow API.
2. Runtime does not require Git/CI/template registries to serve current traffic.
3. Running configs have validated, versioned last-known-good copies.
4. Secrets/certificates have TTLs and rotation windows covering expected outages.
5. Policy caches have clear freshness limits, revocation, and fail-safe rules.
6. Telemetry export never blocks the request path.
7. Losing the control plane does not automatically delete or restart healthy workloads.
8. Change workflows have idempotency, durable state, and reconciliation.
9. Recovery/rollback has a tested path not solely reliant on a single portal action.
10. Functions requiring the control plane report degraded/blocked rather than pretending success.

### 4.1. "Continue Serving" Has Limits

Serving cannot continue indefinitely if:
- Credentials or certificates expire.
- A policy needs emergency revocation that runtime cannot receive.
- A node/zone fails and there is no capacity to reschedule.
- A runtime database or queue suffers an outage.
- DNS/cache/connection state expires.
- Workloads need to scale out while the cluster control plane is down.
- A vulnerability requires immediately blocking traffic or rotating keys.

Designs must choose **graceful degradation** per function, rather than turning "availability" into an excuse to bypass security or correctness.

## 5. Config Design: Last-Known-Good and Atomic Updates

Runtimes often need configuration to process requests. If a config service sits on the request path and its outage fails every request, the system has created tight coupling.

### 5.1. Config Release Pipeline

1. Control plane creates config candidate with version/owner.
2. Schema and policy validation run before release.
3. Config is signed or source-verified per trust model.
4. Runtime agent receives the new version via push/pull.
5. Agent checks signature, schema, version, and compatibility.
6. Candidate is loaded/prepared separately.
7. Runtime switches to the new version via an atomic/safe swap.
8. Health checks verify behavior.
9. On failure, keep or fall back to last-known-good per policy.
10. Control plane records rollout status and update ratio.

Never partially overwrite an active config file if a process could read a half-old, half-new state. Use immutable versioned artifacts, atomic rename/swap, or atomic reload mechanisms.

### 5.2. Last-Known-Good Does Not Mean "Use Old Config Forever"

An old config may:
- Contain decommissioned endpoints.
- Use revoked policies.
- Retain unsafe feature flags.
- Hold expiring certificate/secret references.
- Have schema incompatibilities with newer versions.

Therefore, implement:
- TTL/valid-until on sensitive configurations.
- Policies distinguishing configs safe to keep using vs. configs that must fail closed.
- Alerts when runtime config age exceeds thresholds.
- Reconciliation when the control plane recovers.
- Emergency revoke/deny mechanisms for security incidents.

### 5.3. Illustrative Config Snapshot

~~~yaml
runtimeConfig:
  serviceId: svc_billing_01
  environment: production
  version: 42
  issuedAt: "2026-12-01T09:00:00Z"
  validUntil: "2026-12-01T13:00:00Z"
  schemaVersion: 3
  policyEpoch: 17
  endpoints:
    paymentGateway: https://payments.internal
  featureFlags:
    newSettlementFlow: false
  integrity:
    signatureRef: kms://runtime-config/signature/42
    digest: sha256:example-digest
~~~

This is pseudoconfiguration. In practice, avoid storing secrets directly inside config artifacts when a secret manager exists; signatures, digests, and key references must be managed via trusted mechanisms.

## 6. Secrets, Credentials, and Certificates During a Control Plane Outage

One of the most dangerous hidden couplings occurs when a workload calls a secret manager or identity provider on every request. That propagates an issuance outage directly into serving.

### 6.1. Distinguishing Issuance, Delivery, Use, and Rotation

- **Issuance:** creating the credential/certificate.
- **Delivery:** transporting the credential to the workload over a protected channel.
- **Use:** workload using the credential on the request path.
- **Rotation:** replacing the credential before expiration.
- **Revocation:** invalidating the credential when compromised or no longer valid.

These stages can be decoupled so workloads use their current credential without calling the secret manager per request. However, credentials must have TTLs, narrow permissions, and rotation schedules.

### 6.2. Rotation with Controlled Overlap

A common workflow:
1. Issue the new credential.
2. Distribute it to the workload.
3. Workload verifies and switches to the new credential.
4. Confirm new traffic/connections succeed.
5. Revoke the old credential after the overlap window.
6. Audit results and clean up.

If a control plane outage happens between steps 1 and 5, the system must know which credential is active and until when. Do not revoke the old credential before the workload receives the new one if doing so disrupts serving; yet do not extend the overlap indefinitely.

### 6.3. Runtime Identity and Token Refresh

If workloads use short-lived tokens, calculate:
- How long do tokens survive during an identity provider outage?
- Is there a refresh token or local workload identity endpoint?
- Can runtime verify issued tokens using cached public keys/JWKS?
- Must revocation take effect immediately or within a bounded propagation delay?
- When cache expires, fail closed or allow limited operations?

This is a security-specific decision. You cannot broadly recommend "cache tokens longer"; you must balance outage tolerance against revocation speed.

### 6.4. Certificates

Certificates must be renewed ahead of expiration with enough buffer for outages, retries, and rollouts. Monitor:
- Not-before/not-after.
- Last renewal attempt timestamp.
- Remaining lifetime.
- Rotation propagation across replicas.
- Trust bundle compatibility.
- Revocation status per security requirements.

If the control plane goes down when a certificate is near expiration, workloads may continue briefly, but new TLS handshakes will eventually fail. This is a time-bounded failure mode requiring alerts before turning into an outage.

## 7. Policy and Authorization: Bounded Caching, Never Bypassing Decisions

Runtimes may require per-request permission checks. If all authorization calls a centralized policy service, a policy plane outage can take down serving workloads.

Options include:
- Embedding a policy engine/bundle inside the workload or sidecar.
- Distributing versioned, signed policy snapshots.
- Caching decisions by principal/resource/action with a TTL.
- Using a local PDP for low-latency decisions.
- Calling a remote PDP for sensitive operations or policies requiring real-time state.

### 7.1. Choosing Fail Behavior by Action

| Action | Behavior when PDP unavailable (example) | Rationale |
|---|---|---|
| Read public product metadata | May allow via cached policy | Low impact, non-sensitive data |
| Read tenant data | Use TTL/tenant-bound decision cache or fail closed | Must maintain isolation |
| Transfer funds/write ledger | Fail closed or use pre-approved auth path | Correctness and fraud risk |
| Revoke credential | Needs priority path and audit | Security emergency |
| Create new resource | Block/queue change | No need to affect serving |
| Read internal service catalog | May use read-only snapshot | Catalog metadata changes less often |
| Break-glass operation | Independent controlled process | Never open permissions by default |

There is no single default allow/deny for every action. Policies must classify data and operations, bound cache TTLs, track versions/epochs, define revocation semantics, and audit decisions.

### 7.2. Cache Keys Must Be Scoped

An authorization decision cache key must include the attributes affecting the decision, such as:
- Principal/workload identity.
- Tenant.
- Resource identity.
- Action.
- Policy version/epoch.
- Necessary context such as environment or assurance level.

A cache key missing tenant or resource binding can turn one workload's decision into another workload's access grant.

## 8. Kubernetes and Cluster API Outages: What Continues, What Stops?

In Kubernetes, the API server/control plane manages objects and reconciliation; node agents/container runtimes maintain workloads on nodes. When the API server is unavailable, typical behavior is:
- Existing containers continue running if nodes and runtimes are healthy.
- Current traffic can continue over functioning networking/ingress.
- New pods cannot easily be scheduled or created.
- Deployments/ReplicaSets/Operators do not reconcile desired state.
- HPA/autoscaling needing API/metrics/control components stops updating.
- Secret/config updates are not distributed as normal.
- Node replacement, rollouts, evictions, and recovery are restricted.
- Certain service discovery, admission, or networking operations may be affected depending on implementation.

Do not assume every cluster behaves identically. Managed Kubernetes offerings, distributions, and CNI/CSI implementations vary. Test with controlled fault injection in staging or fault-injection environments.

### 8.1. Reserve Capacity and Disruption Planning

If the cluster control plane goes down, existing workloads survive, yet a node failure will lose replicas without rescheduling. Therefore:
- Maintain capacity headroom for critical workloads.
- Avoid placing all replicas on the same node or zone.
- Set PodDisruptionBudgets appropriate for maintenance, while understanding their limits.
- Minimize voluntary disruptions when the control plane is degraded.
- Maintain separate alerts for node loss and unschedulable pods.
- Define traffic/capacity levels tolerable during an outage window.

PDBs do not protect against node failures or control plane outages; they primarily govern voluntary disruptions under Kubernetes mechanisms.

### 8.2. Runtime Config and Secret Delivery

If configs/secrets are mounted or synced via the Kubernetes API, updates may halt when the API server is unavailable. Running pods may still read mounted data; however, verify volume behavior, kubelet caches, projected tokens, and secret provider CSI drivers in your specific cluster.

## 9. Separating Deployment Control from Request Serving

CI/CD and deployment controllers sit on the change path. Existing workloads should run from built, deployed artifacts without needing to call Git providers or CI runners to serve requests.

### 9.1. Artifact Immutability

A release artifact should:
- Be built once with a clear digest/version.
- Be scanned/verified prior to promotion.
- Be stored in a registry with appropriate availability and replication.
- Not be overwritten with mutable tags without controls.
- Carry provenance/signatures if policy requires.
- Be pulled by runtime during rollout, after which the process runs independently.

If the registry suffers an outage after pods already cached the image on nodes, existing containers can keep running; however, rescheduling a pod onto another node may require pulling the image. Thus, local image caches do not replace long-term registry availability.

### 9.2. Deployment Failure Does Not Equal Serving Failure

A rollout may:
- Fail to start because CI/cluster API is unavailable.
- Be blocked at approval.
- Fail image pull.
- Have new pods fail readiness.
- Fail health checks and pause rollout.
- Have the deployment controller fail to reconcile.

With safe rollout strategies, the previous version continues serving. Keep traffic stable until the new version is verified.

### 9.3. Rollout and Rollback Guardrails

- Rolling updates with appropriate readiness gates.
- Max unavailable/max surge sized to capacity.
- Canary/blue-green for high-risk changes.
- Automated rollback when SLIs or health guardrails trip.
- Retain previous artifacts and config versions.
- Do not drop old database schemas/secrets before the rollback window ends.
- Verify user-facing SLIs after rollback.

Rollback is also a change journey that may depend on the control plane. Systems need tested recovery paths, yet should never expose an unauthenticated bypass just to operate when the portal is down.

## 10. Config Changes and Provisioning Require Durable Workflows

When the control plane is down, new requests may be rejected, queued, or paused. The danger is accepting a request and losing track of it or creating partial resources.

### 10.1. Workflow State Machine

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> REJECTED: Policy/validation denied
    VALIDATING --> QUEUED: Valid request, execution unavailable
    VALIDATING --> RUNNING: Executor available
    QUEUED --> RUNNING: Dependency recovered
    RUNNING --> VERIFYING
    VERIFYING --> SUCCEEDED: Outcome and catalog reconciled
    RUNNING --> RETRY_WAIT: Retryable failure
    RETRY_WAIT --> RUNNING: Retry budget remains
    RUNNING --> FAILED: Terminal failure
    VERIFYING --> NEEDS_ATTENTION: Partial result
    QUEUED --> EXPIRED: Request deadline passed
~~~

State names are examples. Each transition needs persisted state, actor, timestamps, idempotency key, retry budget, and reason code.

### 10.2. Durable Queues and Backpressure

When Git/provider APIs fail:
- Hold requests in a durable queue if the contract allows.
- Return QUEUED status with estimated wait or a degraded notice.
- Cap queue size and request age.
- Never retry infinitely or simultaneously upon recovery.
- Use exponential backoff with jitter.
- Prioritize workflows by tier/urgency if policy permits.
- On deadline expiration, transition to a clear terminal state with guidance.
- Reconcile partially created resources before retrying.

Queues do not magically manufacture availability if a dependency cannot recover. Disclose when requests are waiting, when they expire, and whether users can safely cancel.

### 10.3. Idempotency and Partial Success

A workflow might create a repository successfully while database provisioning fails. Retries must resume from verified state or perform appropriate compensation—never create duplicate repositories or databases.

Use:
- Stable request/journey IDs.
- Idempotency keys per logical operation.
- Step attempt IDs.
- Persisted provider resource IDs.
- Reconciliation against provider state.
- Audited compensation/cleanup.
- Terminal state NEEDS_ATTENTION when safe automatic recovery is impossible.

## 11. Graceful Degradation: Reducing Features While Preserving Core Outcomes

Not every IDP capability needs to function fully during an outage. Classify capabilities by necessity.

| Capability | When control plane degraded | Suggested behavior |
|---|---|---|
| View cached service info | Can continue read-only | Display snapshot timestamp and freshness |
| Create new service | Pause or queue | Avoid creating half-baked states |
| Provision new resource | Clear queue/reject | Maintain idempotency and deadlines |
| Deploy new version | Pause if policy/control path unsafe | Keep existing workloads running |
| Serve existing traffic | Continue if runtime dependencies healthy | Do not depend on portal |
| Read dashboards | Use available backend/cache | Attach freshness and data limits |
| Logs/traces export | Buffer/drop per policy | Never block request path |
| Scale out | Depends on cluster control plane | Rely on headroom and capacity alerts |
| Rotate secrets/certificates | Use scheduled/overlap mechanisms | Do not expire silently |
| Emergency rollback | Use authenticated recovery path | Audit, scope, and guardrails |
| Retire/cleanup | Can be queued | Do not accidentally delete serving resources |

### 11.1. Read-Only Mode

A portal can switch to read-only when write APIs or control dependencies fail. Users can still view:
- Service catalog snapshots.
- Deployment versions and last known status.
- Pending workflows.
- Incident/maintenance notices.
- Runbooks and recovery instructions.
- Timestamps and freshness per data item.

Do not display stale snapshots as current state; label them "last synchronized at" and mark UNKNOWN/STALE past TTL.

### 11.2. Degraded Mode Must Not Break Isolation

When policy/catalog services are unavailable, read-only snapshots must remain scoped to verified permissions. Do not turn on "everyone sees everything" mode just to keep the portal useful. If current permissions cannot be verified, hide or restrict sensitive data.

## 12. Change Freezes and Protecting Serving State

When the control plane shows signs of failure, certain changes can widen the blast radius. A policy-driven change freeze can be triggered:
- Halt automated rollouts or new promotions.
- Pause risky schema migrations.
- Prevent bulk scale-downs or restarts.
- Hold last-known-good configs steady.
- Restrict changes requiring unavailable policy/secret providers.
- Allow authorized, audited recovery operations.

A change freeze does not mean "freeze all actions." If a bad release is impacting users, a safe rollback can be more important than holding state static. Distinguish **routine changes**, **emergency mitigations**, and **break-glass**.

### 12.1. Freeze Trigger Conditions

- Control plane SLO burn exceeds threshold.
- Widespread provider API errors/rate limiting.
- Inconsistent catalog/policy state.
- Deployment controller failing to reconcile.
- Telemetry too unreliable to verify rollouts.
- Risk that config/secret rotation could break multiple workloads at once.

### 12.2. Freeze Release Conditions

- Dependencies recover and stay stable through a verification window.
- Queue backlogs drain under control.
- Partial workflows are reconciled.
- Deployment/runtime SLIs are stable.
- Secrets/certificates remain valid.
- Owners and incident commanders confirm changes can resume.

## 13. Emergency Changes and Break-Glass

A control plane outage can occur right when a rollback or credential revocation is needed. Emergency paths must be prepared beforehand, not invented mid-incident.

An emergency path needs:
- Strong authentication and actor identity.
- Explicit scope by service/environment/resource.
- Operation allowlist, never broad admin access by default.
- Approval or dual control commensurate with risk.
- Short-lived authorization and expiration.
- Immutable audit trail.
- Idempotency and precondition checks.
- Post-action verification and review.

Example actions:
- Roll back a deployment to a known digest.
- Disable a pre-authorized safe feature flag.
- Revoke a compromised credential.
- Scale a workload within capacity reserves.
- Temporarily shift traffic away from a failing region.

Do not permit arbitrary edits to production configs or cluster-wide admin shells simply because the portal is unavailable. Emergency access must be drilled and have accountable owners.

## 14. Separate SLIs/SLOs for Change Plane and Serving Plane

Separating SLIs helps the organization know which capability is degraded and who must act.

| SLI/SLO | Measurement target | Example |
|---|---|---|
| IDP portal availability | Portal/API reads and basic ops | Valid requests receive responses |
| Provisioning completion | Resource requests reach READY within deadline | 99% within 15 minutes |
| Deployment completion | Rollouts reach desired version within deadline | 99.5% within 10 minutes |
| Change API latency | Request acceptance latency | p95 under 500 ms |
| Workflow queue age | Wait time before execution | p95 under 2 minutes |
| Runtime serving availability | Successful user-facing requests | 99.95% per service SLO |
| Runtime latency | Request duration | p95/p99 per endpoint |
| Control-plane isolation | Serving SLIs during control-plane outage tests | No runtime objective violations in test window |
| Credential continuity | Valid workload credentials/certificates | Share of workloads holding valid credentials before expiry |
| Recovery readiness | Rollback/emergency actions complete | Outcome verified within deadline |

Numbers are illustrative. Change-plane SLOs must not be merged with serving SLOs. An outage blocking developer deployments must be recorded even if current apps serve fine; a serving outage must be recorded even if the portal and deployment API are healthy.

### 14.1. Serving SLI During Control-Plane Outages

You can define a dedicated resilience objective:
- During a fault-injection window with control-plane dependencies severed.
- Test workloads are healthy prior to the test.
- Runtime dependencies are maintained under published conditions.
- Measure request success, latency, auth behavior, and error rate.
- Record affected runtime operations such as restarts, scale-outs, or cert rotations.

This is resilience testing and should not be extrapolated as a guarantee for every production outage.

### 14.2. Change Workflow Availability

For async workflows, measure valid requests completed within deadline, including queue/provider/reconciliation. If workflows are accepted yet hang forever, the API acceptance SLI looks clean while the developer journey fails. Track terminal outcomes and oldest pending age.

## 15. Failure Scenarios: Control Plane Down While Workloads Keep Running

| Incident | Change capability | Existing serving | Subsequent risk |
|---|---|---|---|
| IDP portal outage | Cannot create/update via UI | Usually unaffected | Developers cannot administer |
| Service catalog outage | Cannot register/lookup new metadata | Can continue | Alert routing/config changes delayed |
| Git provider outage | Cannot create repo/commit/build | Deployed artifacts keep running | Cannot ship new releases |
| CI runner outage | Builds/deploys blocked | Current version continues | Pipeline-based fixes/rollbacks delayed |
| Kubernetes API outage | Cannot schedule/reconcile normally | Existing pods may continue | Node loss/scale-out unrecoverable |
| Cloud provider API outage | Provisioning/resource changes fail | Existing resources usually continue | Failover/scaling/resource replacement |
| Secret manager outage | Issuing/rotating secrets blocked | Distributed credentials stay valid | Expiry/revocation window |
| Identity provider outage | Login/admin actions fail | Current tokens verifiable locally | Token refresh and new sessions |
| Policy engine outage | Change authorization may block | Runtime depends on cache/local PDP | Revocation freshness |
| Observability backend outage | Dashboards/queries degraded | Serving should not block | Blind spots, alert confidence |
| DNS control/update outage | Record changes difficult | Cached/active connections may persist | TTL expires, new connections fail |
| Certificate authority outage | Issuance/renewal fails | Current certs remain valid | TLS fails when certs expire |

The table shows outages do not always break serving immediately. They can create **deferred failures**: the system keeps running, yet the ability to replace pods, scale, rotate credentials, or update routes is lost. Reliability reviews must assess both outage onset and remaining endurance window.

## 16. Runtime Continuity and Deferred Failure

A workload can continue serving for a time thanks to caches and current state. However, those limits must be known.

### 16.1. Deferred Failure Timeline

Example control plane outage at 10:00:
- 10:00: IDP/API unreachable; running workloads still serve.
- 10:10: New rollouts and scale-outs blocked.
- 11:00: Workload tokens begin requiring refresh.
- 12:00: Certificates for a group of workloads near expiration.
- 13:00: A node fails; pods cannot reschedule to another node.
- 14:00: Capacity drops, latency rises, and serving SLOs suffer.

This is a hypothetical timeline. It illustrates that **continuity has a time budget**, not an infinite state.

### 16.2. Runtime Dependency Budget

Each dependency can have:
- Cache TTL.
- Credential expiry.
- Certificate expiry.
- Retry/backoff budget.
- Local queue capacity.
- Connection pool lifetime.
- DNS cache TTL.
- Maximum tolerated control-plane unavailability.

Record these values in the service reliability profile and alert before any dependency approaches its limit.

### 16.3. Do Not Cache Everything Indefinitely

Longer caches can help availability, yet also retain stale policies, revoked secrets, or unsafe routes. Choose behavior by data class:
- Low-sensitivity config: can use last-known-good with TTL.
- Safety-critical feature flags: define explicit fallbacks.
- Authorization: cache per policy and revocation contract.
- Secrets: appropriate short TTLs, rotation/overlap.
- Certificates: renew early and monitor expiry.
- Tenant isolation: fail closed when scope cannot be verified per policy.

## 17. Queues, Retries, and Circuit Breakers Between Control Plane and Runtime

A control plane can push config/deployment commands to many workloads. When runtimes or providers slow down, unbounded retries can amplify outages.

### 17.1. Queueing and Backpressure

- Durable queues for change workflows.
- Per-tenant/service concurrency limits.
- Bounded retries and exponential backoff with jitter.
- Dead-letter queues for terminal errors.
- Expiry/deadlines on stale requests.
- Idempotency for every action with side effects.
- Prioritize emergency recovery per policy.
- Admission control when dependencies are degraded.

### 17.2. Circuit Breakers

Circuit breakers stop repeatedly calling failing dependencies:
- Closed: requests pass through.
- Open: calls temporarily short-circuit to avoid worsening the outage.
- Half-open: test a few requests to verify recovery.

Do not apply breakers blindly to every request. For provisioning, return QUEUED; for a runtime payment database, return transient errors or business-safe fallbacks; for revocations, maintain an appropriate priority path.

### 17.3. Per-Boundary Timeouts

Set timeouts for:
- Portal → API.
- API → policy/catalog.
- Workflow → provider.
- Runtime → database/queue.
- Runtime → identity/secret dependencies if present.

Timeouts must be shorter than journey deadlines and aligned with retry budgets. Do not retry side-effecting requests without idempotency or knowing whether the provider already executed them.

## 18. Readiness, Liveness, and Startup Behavior

Health probes can inadvertently couple runtime to the control plane.

- **Liveness:** process is alive and making progress; should not fail simply because the IDP portal is unresponsive.
- **Readiness:** instance can safely take traffic; may check truly essential runtime dependencies.
- **Startup:** application finished essential initialization; do not wait on optional control-plane services unnecessary for serving.
- **Dependency health:** track database, queue, identity, secrets, and policy separately.
- **Degraded readiness:** if an optional feature fails, retain readiness for safe traffic or route by capability.

If a readiness probe calls the catalog API every few seconds, a catalog outage can pull every pod out of service. Probes must reflect actual serving capability, not administrative capability.

### 18.1. Startup During a Control-Plane Outage

A new pod may require initial config/secrets. Without valid config or credentials, the pod should not serve traffic. This differs from an already-running pod holding valid state. Architecture must distinguish:
- Existing instance continues.
- New instance starts with valid cached/leased bootstrap material.
- New instance cannot safely initialize.
- Old instance approaches expiry and needs refresh.

## 19. Observability During a Control-Plane Outage

If all logs/metrics/traces go solely to the failing backend, operators can lose evidence precisely when they need it most.

### 19.1. Telemetry Must Not Block the Request Path

- Export asynchronously.
- Use bounded queues.
- Bounded retries and backoff.
- Published drop/sampling policies.
- Local buffering with capacity and TTL limits.
- Prevent full disk buffers from exhausting nodes.
- Send exporter failure/queue age metrics over an independent path if available.
- Explicitly report telemetry loss windows and data freshness.

Telemetry cannot be buffered infinitely when backends are unavailable; balance memory/disk, data loss, and runtime health.

### 19.2. Independent Monitoring Channels

Options include:
- External synthetic probes.
- Dedicated platform control-plane health channels.
- Node/cluster metrics via an independent system.
- Separate audit/log buffers for emergency actions.
- Verified provider status feeds.
- Runtime SLIs from client edges or business reconciliation.

These channels need proper failure domains. If all checks rely on the same DNS, network, or cloud account, one outage can wipe out all evidence.

## 20. Change-Plane Observability and Serving-Plane Observability

Dashboards should separate the two areas while linking them by service, release, and incident.

| Change plane | Serving plane |
|---|---|
| Portal/API availability | User-facing request availability |
| Request acceptance latency | Request latency p50/p95/p99 |
| Provision/deploy completion | Business operation success |
| Workflow queue age | Runtime queue/consumer health |
| Provider API errors | Runtime dependency errors |
| Rollout progress and failures | Current version serving and readiness |
| Policy/approval latency | Runtime authorization outcomes |
| Config rollout and drift | Active config version and freshness |
| Secret/cert issuance and rotation | Runtime credential/cert validity |
| Catalog reconciliation | Service discovery and runtime routing |

A dashboard might show:
- Control plane: DEGRADED.
- Existing serving: HEALTHY.
- New deployments: PAUSED.
- Runtime credential expiry: 18 hours remaining.
- Scale-out capability: AT RISK.
- Rollback path: AVAILABLE/DEGRADED.

This is far more actionable than a single overall "IDP red" badge.

## 21. Alerting and Incident Routing

Route alerts according to the broken capability:
- IDP portal/API → Developer Platform on-call.
- Workflow queue/orchestrator → workflow owner.
- Git/CI integration → integration owner.
- Kubernetes/cloud provider integration → provider/platform operations.
- Runtime serving SLI → service owner.
- Credential/certificate expiry → identity/security/runtime owner.
- Control-plane outage approaching cache/lease budget → platform + affected service owners.

### 21.1. Alerting Before Deferred Failure

When the control plane goes down, alerts should not just say "API unavailable." Report:
- How many workloads are running on last-known-good configs.
- Which credentials/certificates are nearing expiration.
- Remaining node capacity and headroom.
- How many workflows are queued and the nearest deadline.
- Which rollback/emergency capabilities remain operational.
- Which regions/tenants/services are impacted.

### 21.2. Control-Plane Outage Runbook

1. Identify which control plane failed and its failure domain.
2. Pause routine changes risking wider blast radius.
3. Confirm independent serving SLIs and critical workloads remain operational.
4. Check credential/cert/config expiry budgets.
5. Check node/cluster capacity and recovery headroom.
6. Check workflow queues, idempotency, and partial resources.
7. Activate emergency paths if needed, with scope and audit.
8. Restore dependencies and drain queues under control.
9. Reconcile desired state with actual state.
10. Verify serving and change SLOs before lifting degraded mode.

## 22. Disaster Recovery and Recovery Ordering

Not every control-plane component must recover simultaneously. Order recovery based on workload restoration and change safety.

An illustrative order:
1. Identity/security primitives and emergency permissions.
2. Essential networking/DNS and storage.
3. Kubernetes/cloud control planes or provider connectivity.
4. Secret/certificate services and key management.
5. Runtime configuration distribution.
6. Catalog/policy/workflow services.
7. Git/CI/deployment integrations.
8. Portal, dashboards, and developer-facing conveniences.
9. Queue reconciliation and routine changes.

Actual order depends on architecture. For example, a platform using an external secrets operator needs the secret service before scheduling new pods; another platform can boot workloads from local sealed secrets. Maintain a dependency map and rehearsed recovery runbooks.

### 22.1. Reconciling After an Outage

When the control plane recovers:
- Do not replay all queued changes at once.
- Check request deadlines and cancellations.
- Reconcile provider state before retrying.
- Inspect partially created resources.
- Detect config drift and version skew.
- Prioritize recovery/correctness workflows.
- Limit concurrency and provider rates.
- Monitor serving SLIs while draining backlogs.

A large queue backlog can cause a **recovery storm**: thousands of workflows simultaneously hitting cloud/Git/Kubernetes APIs, knocking the newly recovered dependency back offline.

## 23. Testing Plane Decoupling

Do not just turn off the portal and look at an error page. Verify that workloads genuinely keep serving and verify deferred-failure limits.

### 23.1. Failure-Injection Matrix

| Fault injection | Change plane expectation | Serving plane expectation |
|---|---|---|
| IDP portal/API unavailable | Cannot create/update via portal | Existing workloads continue |
| Catalog API unavailable | Metadata reads/writes degraded | Request path never calls catalog directly |
| Git provider unavailable | Repo creation/builds blocked or queued | Deployed artifacts continue running |
| CI runner unavailable | Builds/deploys do not complete | Existing version keeps serving |
| Kubernetes API unavailable | Rollouts/scaling/scheduling impacted | Existing pods continue within node/runtime limits |
| Cloud provisioning API unavailable | New resources clearly pending/failed | Existing resources continue |
| Secret manager unavailable | Rotation/issuance degraded | Current credentials used within policy limits |
| Identity provider unavailable | Logins/admin actions degraded | Local token validation per policy |
| Policy service unavailable | Change authorization fails safe | Runtime uses TTL local bundle/cache or fails closed |
| Observability backend unavailable | Dashboards/log search degraded | Request path unblocked by exporter |
| DNS update/control unavailable | DNS changes blocked | Existing cached/active connections may continue |
| Certificate authority unavailable | Renewal/issuance affected | Existing certs stay valid until expiry |
| Workflow worker stopped | Queue age increases | Serving does not depend on workers |
| Status projection/cache stale | Portal shows stale status or UNKNOWN | Workloads not restarted because of UI status |
| Node failure while cluster API down | Cannot schedule replacements | Remaining replicas serve; capacity degrades |

### 23.2. Mandatory Measurements

In every test:
- Request success/error/latency from clients or synthetics.
- Business outcomes/reconciliation.
- Replica counts and readiness.
- Node/zone distribution and capacity headroom.
- Runtime config version/freshness.
- Credential/certificate remaining lifetime.
- Queue age and partial workflow counts.
- Change-plane API/workflow SLIs.
- Alert routing and operator actions.
- Recovery time and post-recovery consistency.

### 23.3. Safe Fault Injection

- Start in staging with sample workloads.
- Scope to a namespace/tenant/region.
- Define clear abort/rollback conditions.
- Preserve emergency access and audit logging.
- Keep duration shorter than credential/cert expiry budgets.
- Assign an owner and notify relevant teams.
- Never simulate production outages without authorization and a blast-radius plan.

## 24. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Every request calls IDP/catalog | Control plane outage causes serving outage | Materialize required runtime state |
| Portal uptime represents platform reliability | Workflows and serving issues hidden | Separate SLIs per plane |
| Kubernetes API down assumed to mean pods die instantly | Misdiagnosis | Separate API/scheduler/controller from node runtime |
| Running pods assumed to mean scaling still works | Deferred capacity failure | Reserve headroom, alert on unschedulable |
| Infinite config caching | Stale policies/routes remain active | TTLs, versions, revocation, and last-known-good rules |
| Secret manager called per request | Runtime coupled to secret control plane | Secure delivery and credential lifecycles |
| Authorization cache lacks revocation semantics | Revoked permissions still work | TTL/epoch, bounded propagation, fail-safe |
| Certificate renewal attempted only near expiry | CA outage causes TLS failures | Renew early, overlap, and expiry alerts |
| API returning 202 treated as workflow success | Resource not yet usable | Terminal outcomes and reconciliation |
| Unbounded retries when provider down | Recovery storm | Backoff, jitter, budgets, queue caps |
| Change freeze blocks emergency rollbacks | Amplified user impact | Routine freeze plus controlled recovery path |
| Rollback exists only in portal | Portal outage blocks recovery | Pre-tested authenticated emergency route |
| Telemetry exported synchronously with requests | Backend outage increases latency/errors | Async bounded exporters |
| Unbounded queue backlog draining | Recovered provider overloaded again | Controlled replay/concurrency |
| Stale status cache shown as healthy | Operators trust false status | State age and UNKNOWN/STALE |
| Fail-open all policies when PDP down | Security boundaries broken | Per-action fallback semantics |
| Single SLO for change and serving | Cannot tell which capability broke | Separate SLI/SLOs and dashboards |
| Testing only portal outages | Misses token/cert/scale dependencies | Test deferred failure timelines |

## 25. Change-Plane Isolation Design Checklist

Before promoting a golden path or service to production, verify:

1. **Boundary:** Are IDP control plane, cluster control plane, and runtime/data plane clearly distinguished?
2. **Request path:** Do normal requests call portal, catalog, Git, or workflow APIs?
3. **Dependencies:** Are mandatory and optional runtime dependencies cataloged?
4. **Config:** Are versioned last-known-good, validation, atomic updates, and TTLs in place?
5. **Secrets:** Do issuance/delivery/use/rotation/revocation have lifecycles and outage budgets?
6. **Certificates:** Early renewal, overlap, and expiry alerts?
7. **Authorization:** Do local decisions/caches have tenant scope, policy epochs, and fail behaviors?
8. **Kubernetes:** Are pod, kubelet, scheduler, API, scaling, and node-failure behaviors understood?
9. **Artifacts:** Are images/configs immutable with suitable registry/cache availability?
10. **Workflows:** Durable state, idempotency, retry budgets, deadlines, and reconciliation?
11. **Degradation:** Read-only, queueing, pausing, serving continuity, and user messaging?
12. **Change freezes:** Are routine changes, emergency mitigations, and break-glass separated?
13. **Observability:** Are serving SLIs independent of control-plane SLIs; do exporters never block requests?
14. **Capacity:** Is headroom sufficient for outage windows and node/zone failures?
15. **Recovery:** Are dependency restore order, queue draining, and drift reconciliation documented in runbooks?
16. **Tests:** Do fault injection tests cover serving, deferred failures, and recovery?
17. **Ownership:** Are control-plane owners, runtime owners, dependency owners, and incident commanders clear?
18. **Evidence:** Do dashboards display change state, serving state, expiry budgets, and confidence?

### Hands-On Exercise: IDP Control Plane Outage While Production Keeps Running

An IDP provides a service catalog, provisioning API, Git/CI integration, Kubernetes deployments, and a secret manager. At 10:00, the IDP API, catalog, and workflow orchestrator simultaneously lose connectivity for 90 minutes. The Kubernetes API server is also unreachable for the first 20 minutes. Current `billing-api` pods are running and serving traffic; certificates have 6 hours left, workload tokens have 45 minutes left, and node headroom is 20%. An emergency release needs rollback during the outage.

Design:

**A — Dependency map:** Classify IDP control plane, Kubernetes control plane, node/runtime, identity, policy, secrets, certificates, Git/CI, and databases by request path vs. change path.

**B — Continuity contract:** Define what existing workloads need to keep serving; config/token/cert/cache TTLs; expiration behaviors.

**C — Degraded mode:** Decide portal read-only behavior, provisioning queues, deployment pauses, scale-out warnings, and permitted actions.

**D — Emergency rollback:** Design an authenticated recovery path with scope, approval, idempotency, audit, artifact digests, and post-action verification.

**E — SLI/SLO:** Define change API/provision/deploy SLIs separately from runtime serving availability/latency; add a resilience objective for control-plane outages.

**F — Deferred failure:** Build a 0–90 minute timeline for token expiry, certificate renewal, node loss, scale-out, and dependency outages; define early warnings.

**G — Recovery:** Design restoration ordering, queue draining, provider reconciliation, partial resource handling, and lifting the change freeze.

**H — Testing:** Write at least twelve fault-injection/E2E tests covering portal, catalog, Git, CI, Kubernetes API, secrets, identity, policy, telemetry, certificate expiry, node loss, and rollback.

Deliverables should include a control/runtime plane diagram, dependency matrix, runtime continuity contract, workflow state machine, change/serving SLI-SLOs, degraded-mode policy, emergency runbook, and test matrix. Success is achieved when **losing the ability to introduce new changes does not automatically break current serving capacity**, while limits on credentials, policies, capacity, and recovery remain controlled.

**Platform reliability is not just the ability to create and deploy services; it is also the ability to keep serving workloads running when the management path fails.** When an IDP decouples its control plane from the runtime path, distributes time-bounded configs/credentials, protects last-known-good state, bounds retries, provides degraded modes, and tests emergency recovery, organizations can tolerate paused change operations without turning a management outage into an application outage.
