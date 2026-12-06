# Allowing Application Teams to Customize Within Supported Boundaries

## 1. Self-Service Does Not Mean Editing Every Infrastructure Setting

In an **Internal Developer Platform (IDP)**, the platform team provides golden paths so developers can scaffold services, provision resources, and deploy without operating all underlying systems themselves. However, each application team has real variations: an API needs longer connection lifetimes, a worker needs more consumers to clear backlog, a batch job needs more memory, or a service needs to call another internal API.

If the platform **locks down every value**, developers must file tickets for every tweak, fork templates, or manually adjust resources in the console. Golden paths are then bypassed and operational reality drifts out of sync with the service catalog. Conversely, if the platform accepts arbitrary Kubernetes YAML, cloud IAM policies, Terraform code, or shell scripts under the banner of "customization," users can inadvertently break guardrails around quotas, networking, data, security, and supportability.

The solution is **contract-bound customization** (*supported customization*): developers control parameters tied to business logic and application performance within boundaries tested by the platform and allowed by policy. Parameters that break security boundaries or shift operational responsibilities must go through an approval path, a specialized profile, or a new platform capability.

For example, the same IDP hosts three workloads:

- `orders-api` needs to raise its memory limit from a small profile to a larger one and adjust shutdown time so in-flight requests finish.
- `payment-events-worker` needs to adjust concurrency and queue bindings, without being allowed to read another team's queue.
- `daily-reconciliation` needs to adjust its schedule and deadline, while proving it does not overlap periods or access unauthorized data.

All three need **autonomy**, yet **not administrative control over the entire runtime**.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish application-owned config, supported extension points, platform-retained config, and approval-required exceptions.
2. Design schemas/versions, precedence, validation, and policies for explainable overrides.
3. Bound customization of resources, autoscaling, networking, health, shutdown, queues, and schedules by workload type.
4. Connect runtime customization to project templates, self-service APIs, the service catalog, GitOps/CI, and execution providers.
5. Design preview/diff, auditing, rollouts, rollbacks, and drift detection mechanisms.
6. Measure developer experience and spot restrictions that incentivize workarounds outside the platform.

## 2. Customization Boundaries Are Part of the Runtime Contract

A **runtime contract** describes what an application declares, what the platform guarantees, and what behaviors count as valid. Customization scope must be written into that contract rather than relying on tribal knowledge like "you can edit the YAML if you know what you're doing."

| Config group | Examples | Application team authority | Protection mechanism |
| --- | --- | --- | --- |
| **Application-owned** | App port, business routes, in-code timeouts, retry/idempotency logic | Freely editable in repository | App tests, code review, contract tests |
| **Supported overrides** | Resource profile, replica bounds, health paths, grace period in range | Self-service after validation | Typed schemas, bounds, quotas, and policies |
| **Platform-managed** | CNI, DNS, admission, node patching, shared telemetry collectors | No direct editing | Platform owners, reconcilers, and provider permissions |
| **Approval-required** | Public ingress, special egress, large GPUs, high quotas, sensitive prod changes | Submit request with evidence | Scoped decision/approval, expiry, audit |
| **Forbidden** | Cluster-admin, privileged host mounts, bypassing security scans, raw secrets in Git | Prohibited | Denied at API and provider/admission |

**Customizable** does not mean **infinitely supported**. For example, permitting `terminationGraceSeconds` within a range does not mean the runtime guarantees every connection stays served until the end of that window. The application still must drain properly, and the platform must verify propagation and provider limits.

### Three questions before exposing a configuration field

- **Who needs to decide?** Is this choice owned by the application, the platform, or security governance?
- **What is the consequence of choosing wrong?** Does it affect only one service, or can it overload shared resources and leak data?
- **Can the platform test and support every value in the range?** If not, do not expose a field just because the provider accepts it.

A published range is a **support commitment under stated conditions**, not an implicit agreement letting developers absorb arbitrary risk.

## 3. Classifying Autonomy Levels Instead of Binary "Allowed / Disallowed"

A multi-tier model helps evaluate each configuration option:

| Level | Mechanism | Examples | Expected experience |
| --- | --- | --- | --- |
| **L0 – Automatic default** | Platform selects from profile | Log collectors, DNS, standard probes | No developer input needed |
| **L1 – Preset choice** | Pick among approved options | `small`/`medium`, `internal` exposure | Quick selection with cost descriptions |
| **L2 – Bounded tuning** | Schema-validated numeric/enum overrides | Worker concurrency 1–16 in illustrative profile | Preview, validation, and automated deploy |
| **L3 – Time-bound exception** | Approval tied to resource/env and expiry | Burst quotas, external egress | Concrete plan, approver, and audit |
| **L4 – New platform capability** | Design/review capability before general release | Custom schedulers or new protocols | Product intake, testing, versioning, and runbooks |

The numbers and L0–L4 names are merely an **illustrative internal taxonomy**, not an industry standard. A requirement that does not fit existing presets is not necessarily wrong; it may signal that the platform lacks a golden path worth productizing.

### Avoid two extremes

**Too little autonomy:** every bump from 512 MiB to 1 GiB memory requires cluster-admin approval even when quotas and profiles permit it. Developers route around the platform and the platform team becomes a bottleneck.

**Too much autonomy:** every service passes an arbitrary PodSpec or Terraform plan straight into the self-service API. The system loses the ability to guarantee identity, isolation, supportability, and platform upgrades.

**The goal** is to push recurring, low-risk requests into L1/L2, reserve L3 for risky cases needing review, and graduate common, proven exceptions into L4 as supported profiles.

## 4. Ownership and Support Responsibility Matrix

Exposing a field on the portal is not enough. It must be clear who owns the choice and who responds during incidents.

| Item | Platform Team | Service Owner | Security/Policy | SRE/Ops (if present) |
| --- | --- | --- | --- | --- |
| Designing schemas/profiles and supported ranges | Primary responsibility | Contributes needs, tests | Reviews guardrails | Reviews operability |
| Selecting resource presets | Provides bounds and capacity | Decides based on app load | Checks quotas/policies | Consulted for high-risk cases |
| Tuning health paths and shutdown behavior | Defines contract/runtime semantics | Implements handlers and tests | Checks exposure | Investigates rollout incidents |
| Requesting ingress/egress | Provides networking capabilities | Declares callers and dependencies | Decides trust zones and exceptions | Operates gateways/DNS |
| Queue bindings/concurrency | Provisions scoped capabilities/bindings | Ensures idempotency and downstream safety | Reviews data and permissions | Monitors lag and failures |
| Job schedules/concurrency | Provides scheduler and quotas | Owns business outcomes | Reviews data/retention | Monitors deadlines |
| Out-of-bounds override approvals | Provides workflows and evidence | States rationale and impact | Approves policy aspects | Approves operational changes as needed |
| Tracking drift and upgrading profiles | Reconciles, publishes migrations | Reviews and rolls out apps | Audits compliance | Monitors canary/rollback |

Depending on the organization, one person may wear multiple hats. Still, **who has approval authority** and **who owns failures from an override** must resolve via real owners/identities, never inferred from a client-supplied `ownerRef` field.

### A support contract does not waive application responsibility

The platform can guarantee that a valid `memoryLimit=1Gi` request is applied to the workload per provider semantics. The platform **cannot guarantee** the app will never OOM at 1 GiB if the app leaks memory or encounters out-of-test data spikes. Conversely, if the resolver reports 1 GiB applied while the live deployment stays at 512 MiB, that is a platform bug to investigate.

## 5. Define Extension Points by *Intent*, Without Exposing All Infrastructure APIs

An extension point lets users tune defined, supported behaviors. Name them around **user intent** rather than forcing developers to know every underlying field.

| Developer intent | Good extension point | Risky escape hatch |
| --- | --- | --- |
| Needs more memory | `resources.profile` or bounded `memoryLimit` | Arbitrary `resources` injection on all containers |
| API needs longer drain time | `lifecycle.graceSeconds` + shutdown contract | Arbitrary shell `preStop` hooks |
| Worker needs higher throughput | Quota-bounded `worker.maxConcurrency` | Permission to scale nodes or edit broker admin |
| Call a new internal API | `network.egressBindings` with approved service identity | Raw `0.0.0.0/0` CIDR or public wildcards |
| Expose HTTP to partners | Approved `exposureProfile` + gateway policy | Developers creating Internet LoadBalancers |
| Change batch schedule | `schedule.cron`, `timeZone`, `deadline` | Privileged jobs or arbitrary scheduler rules |
| Adjust telemetry method | `telemetry.profile`, bounded sampling | Disabling system audit/security logs |

A good extension point has a **schema, documented effects, bounds, defaults, tests, version, permissions, and observable outcomes**. If you cannot define its impact or validate its semantics, keep it out of regular self-service APIs.

## 6. Designing Typed Schemas to Prevent "Arbitrary" Configuration

Self-service APIs should expose strongly typed inputs: bounded integers, parsed resource quantities, enums, references to approved entities, controlled lists, and optional fields with clear semantics.

### Attributes to specify per field

| Attribute | Example | Meaning |
| --- | --- | --- |
| `path` / `type` | `scaling.maxReplicas: integer` | Name, type, and units |
| `default` | Per profile version | Value when caller omits it |
| `min/max` | Bounds per kind/environment | Tested limits |
| `allowedValues` | `internal`, `none` | Rejects arbitrary enums |
| `requires` | Queue binding when kind is worker | Cross-field validation |
| `conflictsWith` | Public ingress + confidential data | Catches dangerous combinations |
| `capabilityRef` | `worker-autoscale@v2` | Does the provider support it? |
| `policyRule` | `resource-quota/v4` | Where permissions are evaluated |
| `mutable` / `rolloutEffect` | Restart, recreate, no-restart | Previews change impact |
| `deprecatedSince` | Newer schema version | Compatibility and migration path |

Type validation alone is insufficient. For example, `maxReplicas=20` may be a valid integer yet exceed namespace quota; `timeZone` may be syntactically valid yet unsupported by the chosen provider; `egressBindingRef` may exist yet lack caller authorization for that target service.

### Block unknown fields and backdoors

If a request includes `spec.rawPodSpec` or `cloudIamRole` outside the schema, the backend must **reject it with a clear reason**. Silently ignoring fields fools users into thinking settings took effect; pass-through breaks schema and policy enforcement. When a new extension is genuinely needed, add a versioned capability with dedicated authorization checks.

## 7. Example: WorkloadIntent Contract with Supported Overrides

The YAML below is an **illustrative internal model**, not a built-in Kubernetes CRD or Backstage API.

~~~yaml
apiVersion: idp.example/v1
kind: WorkloadIntent
metadata:
  name: orders-api
  ownerRef: group:default/team-checkout
spec:
  workload:
    kind: onlineService
    artifactRef: registry.example.internal/checkout/orders-api@sha256:REPLACE_DIGEST
  environment: dev
  runtime:
    profileRef: http-standard@3.2.0
  application:
    port: 8080
    readinessPath: /readyz
  overrides:
    resources:
      memoryLimit: 1Gi
    scaling:
      minReplicas: 2
      maxReplicas: 6
    lifecycle:
      terminationGraceSeconds: 60
    network:
      exposure: internal
      egressBindings:
        - component:default/orders-db-dev
    observability:
      samplingProfile: standard
~~~

**Key observation:** the caller never passes cloud IAM roles, container privileged mode, raw NetworkPolicies, or arbitrary commands. The resolver checks the profile, owner permissions, provider capabilities, artifact provenance, and quotas before producing the final configuration.

`artifactRef` must point to a real digest approved by CI/registry. `egressBindings` must resolve to real resources and permissions, never granting network access from an unverified name string.

### Distinguish valid input from granted authority

Even if the YAML passes schema validation, a developer outside `team-checkout` must not be able to supply `ownerRef` to create workloads on that team's behalf. Authorization must rely on real caller identity, membership/delegation, and per-environment policies.

## 8. RuntimeProfile Describes *Supported Ranges*, Not Only Default Values

~~~yaml
# illustrative schema; numbers are for design practice, not production defaults
apiVersion: idp.example/v1
kind: RuntimeProfile
metadata:
  id: http-standard
  version: 3.2.0
  ownerRef: group:default/platform-team
spec:
  supportedKinds: [onlineService]
  supportedEnvironments: [dev, staging, production]
  defaults:
    resources:
      cpuRequest: 250m
      memoryRequest: 256Mi
      memoryLimit: 768Mi
    scaling:
      minReplicas: 2
      maxReplicas: 4
    lifecycle:
      terminationGraceSeconds: 45
    network:
      exposure: internal
  supportedOverrides:
    resources:
      cpuRequest:
        min: 100m
        max: 2000m
      memoryLimit:
        min: 256Mi
        max: 4Gi
    scaling:
      minReplicas: {min: 1, max: 4}
      maxReplicas: {min: 1, max: 10}
    lifecycle:
      terminationGraceSeconds: {min: 15, max: 180}
    network:
      exposure: [none, internal]
    observability:
      samplingProfile: [low, standard, detailed]
  policyRefs:
    - runtime-security/v5
    - team-quota/v4
~~~

A real profile must enforce **cross-field constraints**—for example, `minReplicas <= maxReplicas`, `memoryRequest <= memoryLimit` when both are set, and sufficient remaining quota. Checking individual min/max bounds independently is not enough. Version names and profiles here are illustrative; the platform team must validate value sets against providers and representative workloads.

### When a provider lacks support

If a managed runtime does not allow configuring `terminationGraceSeconds=180`, the adapter **must not silently ignore it** and return success. It must reject the profile/override, suggest a supported value, or route to an assessment workflow. The contract steers developers toward capabilities rather than falsely promising uniform features across different providers.

## 9. Precedence Rules and Value Provenance

A self-service API can receive inputs from multiple places: project templates, runtime profiles, application requests, environment overlays, policies, and provider capabilities. Without defined precedence, identical manifests can resolve differently across pipelines.

### An explainable resolution model

1. **Load the immutable versioned profile** and workload kind.
2. **Apply defaults** for resources, networking, lifecycle, and telemetry.
3. **Apply declared overrides** if fields belong to the supported set and pass schema validation.
4. **Evaluate environment policies and quotas**; deny or require approval on violation rather than silently altering developer intent.
5. **Check provider capabilities**; eliminate runtime options that cannot execute the semantics faithfully.
6. **Generate the resolved plan** including final values, origins, policy decisions, and predicted rollout effects.
7. **Apply provider-specific mappings**, then read back desired/observed state.

~~~mermaid
flowchart LR
    A[Workload intent] --> R[Typed resolver]
    P[RuntimeProfile@version] --> R
    I[Identity + owner] --> R
    E[Environment + quota policy] --> R
    C[Provider capability] --> R
    R --> V{Supported and authorized?}
    V -->|No| D[DENY / approval / different profile]
    V -->|Yes| X[Resolved plan + origins + diff]
    X --> G[Apply via GitOps/API]
    G --> O[Observed runtime + audit]
~~~

**Policy is not a "last-wins configuration override."** For example, if a request asks for unauthorized public ingress, the proper outcome is returning an error or requiring approval—not silently rewriting it to internal and claiming the request deployed as requested.

### Auditing value origins

A helpful preview clearly indicates that `memoryLimit=1Gi` came from `validated-override`, while `network.exposure=internal` is a `profile-default` confirmed by policy. This speeds up troubleshooting and spares support from guessing how a manifest got a specific value.

## 10. Resource Tuning: Balancing Autonomy with Quotas and Cost Visibility

Resource tuning is the most frequent customization request. The platform can allow selecting presets or tuning CPU/memory within bounds, while considering scheduling, autoscaling, cost, and shared environment impact.

### Constraints to evaluate together

| Parameter | Minimum checks | Risk if left unbounded |
| --- | --- | --- |
| CPU request | Valid units, profile bounds, team quota | Pending pods or overcommit |
| CPU limit (if policy uses it) | Valid range, throttling behavior | High latency or CPU hogging |
| Memory request | Not exceeding limit, quota/capacity | Scheduling failures, evictions |
| Memory limit | Bounds, peak measurements, OOM risk | OOM kills, wasted capacity |
| Replicas | Min/max, availability, singleton constraints | Waste or missed SLOs |
| Autoscale target | Valid metric with data, policy bounds | Bad scaling, downstream overload |
| Ephemeral storage | Quotas, cleanup lifecycle | Disk pressure or data loss |
| GPU/accelerators | Node pool/profile, reservations/approvals | Scarce hardware monopolization / high cost |

For example, `maxReplicas=20` with `cpuRequest=500m` can consume up to 10 CPU in requests alone, excluding sidecars. The backend must evaluate constraints **at the team/environment level** and against runtime provisioning capacity, not just confirm each individual field falls below its own cap.

### Do not present "estimated cost" as a billing guarantee

Previews can show **estimates** from profiles, quotas, replica counts, storage, networking, and approved unit rates. They must state idle/typical/peak assumptions, pricing data version, and non-compute charges. Never derive an exact cloud bill from CPU requests alone.

### Practical lessons when changing profiles

- If an app repeatedly OOMs, verify memory usage/heap/sidecars before merely bumping the limit.
- If CPU throttling climbs and p99 latency degrades, check CPU limits, requests, traffic, and dependency bottlenecks.
- If worker autoscaling overloads the database, cap concurrency/connection pools in addition to max replicas.
- For rarely invoked workloads, burst/scale-to-zero profiles work **only when** latency and startup contracts permit.

## 11. Scaling: Bounded Tuning and Downstream Protection

Autoscaling clearly illustrates the line between autonomy and shared responsibility. Developers understand traffic and business peaks; the platform understands quotas, capacity, and cluster/provider limits.

### For HTTP services

Allow selecting a `scalingProfile` such as `cpu-balanced` or `traffic-driven` where the platform has measurement/scaling mechanisms; permit tuning min/max replicas and target metrics within bounds. When HPA uses CPU utilization, CPU requests affect scaling behavior; the profile resolver must validate the combination rather than letting developers change the two fields independently.

### For background workers

Workers scale replicas or concurrency with backlog, yet must enforce **max in-flight tasks** and downstream limits. Large queue lag can stem from lock contention, poison messages, database contention, or broker outages; scaling infinitely fixes none of those causes.

### For scheduled jobs

More important than replica counts are `parallelism`, `activeDeadlineSeconds`, retry limits, and concurrency policies. Increasing parallel runs can duplicate side effects or hammer databases; bound them around business periods and data stores.

### Defining boundaries

| Boundary | Owner | Examples |
| --- | --- | --- |
| Workload max | Runtime profile | Max tested API replicas |
| Team quota | Platform capacity policy | Total CPU/memory per namespace/account |
| Downstream capacity | Dependency owner and service owner | Database connection caps, API rate limits |
| Environment | Security/operations | Production requires approval above threshold |
| Provider | Cloud/cluster capabilities | Service quotas, supported regions, max concurrency |

When a change exceeds bounds, do not return a generic "403." Return **the rule ID, applicable ceiling, remaining quota, profile options, and exception path** without leaking other teams' sensitive data.

## 12. Network Customization: Reliable *Bindings* Over Raw Network Rules

A common request is: "`orders-api` needs to call `inventory-api`." The answer is not letting developers paste arbitrary NetworkPolicies allowing any address. Provide **network bindings** targeting catalog-verified services/resources with known identities and classifications.

### Workflow for requesting an egress binding

1. Developer selects the dependency from the service catalog or approved registry.
2. API authenticates the caller and workload owner.
3. Policy checks whether the connection is allowed given environment, data classification, and dependency permissions.
4. Platform resolves endpoints, network routes, TLS trust, and identities per provider.
5. Preview displays access zones, ports/protocols, authorizing entities, and impact.
6. Network policies/gateways are configured at authoritative enforcement points.
7. Sandbox tests and telemetry verify traffic succeeds to the intended dependency while other destinations stay blocked.

### Exposure tiers

| Exposure | Use case | Conditions |
| --- | --- | --- |
| `none` | Workers, batch jobs needing no inbound | No public endpoint created |
| `internal` | APIs for internal teams | Private routes, caller auth, and policy |
| `partner-approved` | Partner APIs behind protected gateways | Identity vetting, TLS, rate limits, and audit |
| `public-approved` | Public APIs with explicit purpose | Security approval, gateway controls, abuse protection |

A sensitive production environment may disallow exposure options permitted in dev. Supported exposure options are **context-dependent policy outputs**, not a global org-wide enum.

### Why raw CIDR/FQDN rules also require care

IP-based allowlists break as backends scale; domain names may not map directly onto CNI NetworkPolicy primitives. If the organization requires third-party FQDN connectivity, provide a **supported egress gateway/connector** with authentication, monitoring, and scoped exceptions. Never open `0.0.0.0/0` by default to "quickly fix a network error."

## 13. Health and Graceful Shutdown: Tunable When the App Upholds Behavior

A Service Owner may need to customize `readinessPath`, startup budget, or termination grace. However, schema acceptance alone does not prove the app honors the contract.

### A health path is a behavioral promise

If a developer sets `readinessPath=/readyz`, the app must expose an endpoint returning accurate semantics. Readiness should shed new requests when unready; liveness should generally avoid direct dependency on flaky databases that can trigger restart storms. Overrides pointing liveness at deep business endpoints must be tested and may be blocked by profiles.

### Grace periods must pair with deadlines

For example, an API with 40-second max requests may need enough termination grace to drain during rollouts. Yet a 120-second grace does not flush anything by itself: the app must handle signals, stop accepting, complete or safely abort requests, and close connections.

### Customization matrix

| Field | Self-service eligibility | When review is required |
| --- | --- | --- |
| `readinessPath` | Valid HTTP endpoint, contract tests pass | Readiness relies on complex multi-upstream chains |
| `startupBudgetSeconds` | Within profile range, startup metric present | Very long startup impacts rollouts/SLOs |
| `terminationGraceSeconds` | Within range, signal/drain behavior verified | Long-lived streams or very long grace |
| `livenessPath` | Endpoint reflects proper process liveness | Endpoint mutates state/dependencies |
| `httpMaxRequestSeconds` | Supported by gateway/ingress | Request exceeds provider/consumer contract |

**Never use health customization as a shortcut to "disable probes so deploy turns green."** If probes fail, fix the real startup/config/app fault rather than deleting the guardrail to silence the signal.

## 14. Workers: Tuning Concurrency, Bindings, and Retries Around Message Contracts

A worker is a background workload with **asynchronous side effects**. Parameters like concurrency, visibility timeouts, and retries directly impact correctness, not merely performance.

### Commonly useful extension points

| Extension point | Permitted when | Guardrails |
| --- | --- | --- |
| `queue.bindingRef` | Queue belongs to authorized set and matching environment | IAM, data classification, ownership |
| `maxConcurrency` | App is idempotent and downstreams tolerate load | Per-team quotas, in-flight limits |
| `processingTimeoutSeconds` | Broker/worker have matching lease/timeout mechanics | Within capability, bounded retries |
| `retryPolicy` | Backoff and max attempts are supported | No infinite retries; separate permanent errors |
| `deadLetterBindingRef` | DLQ has owner, retention, and replay policy | No sensitive data exposure |
| `scalingProfile` | Lag/backlog metrics are accurate and quota suffices | Max replicas, downstream caps |

Never let workers toggle **delivery semantics** via a flag the backend cannot enforce. Messages can still redeliver if a worker crashes after commit and before ack; applications need **idempotency keys** or transactional outbox/reconciliation aligned with real side effects. Raising concurrency must not violate ordering guarantees where business logic requires sequential per-key processing.

### Worker intent example

~~~yaml
apiVersion: idp.example/v1
kind: WorkloadIntent
metadata:
  name: payment-events-worker
  ownerRef: group:default/team-checkout
spec:
  workload:
    kind: backgroundWorker
    artifactRef: registry.example.internal/checkout/payment-worker@sha256:REPLACE_DIGEST
  environment: dev
  runtime:
    profileRef: queue-worker@2.1.0
  bindings:
    inputQueueRef: queue:default/checkout-payment-events-dev
    deadLetterRef: queue:default/checkout-payment-events-dlq-dev
  overrides:
    worker:
      maxConcurrency: 8
      processingTimeoutSeconds: 120
      retryProfile: bounded-exponential
    scaling:
      maxReplicas: 6
~~~

All fields represent an **illustrative structure**. A real IDP must verify broker permissions, provider semantics, idempotency, and downstream bounds before provisioning the workload.

## 15. Scheduled Jobs: Allow Schedule Changes While Enforcing Business Periods

Shifting a schedule from 02:00 to 03:00 looks minor, yet it can alter the **business period**, overlap a window, or miss a deadline. Schedule customization therefore requires explicit specification of:

- Cron expressions and time zones supported by the scheduler.
- DST rules if using a time zone with daylight saving shifts.
- Concurrency policy: `Allow`, `Forbid`, or `Replace` where supported by the provider.
- Start deadline for missed runs, plus job execution deadline.
- Retry/backfill policies with a logical run key to prevent duplicate side effects.
- Manual trigger permissions and who may re-run completed periods.
- Concurrent job quotas and output data/retention rules.

### Schedule override example

~~~yaml
runtime:
  profileRef: scheduled-batch@1.4.0
overrides:
  schedule:
    cron: "0 3 * * *"
    timeZone: "Etc/UTC"
    concurrencyPolicy: Forbid
    startingDeadlineSeconds: 600
  execution:
    activeDeadlineSeconds: 1800
    retryLimit: 2
~~~

This is an **illustrative intent schema**, not YAML to paste straight into a CronJob. Provider adapters must map real semantics and error out when unsupported. Application teams must tie outputs to logical periods; the platform cannot guarantee exactly-once business processing from scheduler settings alone.

## 16. Config, Feature Flags, and Secrets: Which Ones Can Developers Edit?

Not every "configuration" belongs in the runtime API. Separate them into:

| Category | Examples | Management approach |
| --- | --- | --- |
| **Application config** | App log levels, business feature flags | Service-owner-managed repo/config service with schema |
| **Runtime tunables** | Memory limit, replicas, probe paths | Validated, policy-checked profile overrides |
| **Secret references** | `paymentsApiCredentialRef` | References only; never put secret values in Git/API responses |
| **Workload identity** | Permissions to access queues/buckets | Determined via provisioning/authorization by owner/scope |
| **Platform config** | CNI, DNS, cluster auditing, admission | Managed by platform owners; not freely editable |
| **Security policy** | Encryption, retention, allowed images | Enforced at authoritative layers |

Secret values should never be "optional overrides" in manifests. Developers **pick references to authorized secrets**, while the secret manager and workload identity govern access. If an app needs another team's secret, authorization must validate the requester, the workload, and the data-providing owner.

### Feature flags are not a way to bypass policy

A business feature flag can gradually enable functionality, but must never disable auditing, skip scans, open public exposure, or elevate roles arbitrarily. Those changes must be governed as **security/policy changes**, not self-service runtime config.

## 17. Stateful Resources and Storage: Allow Customization Without Losing Data

Modifying storage is among the riskiest changes. Expanding a volume may be supported by a provider; shrinking capacity, changing storage classes, or swapping encryption keys carries very different consequences.

### Principles for stateful data

1. Distinguish **ephemeral scratch** from **persistent data**.
2. Identify owner, data classification, retention, and backup/restore contracts.
3. Check whether an operation updates in-place or triggers replacement, downtime, or migration.
4. For destructive changes, require approval and a dedicated data plan rather than calling it routine "tuning."
5. Never delete a PVC/database because a profile-change override or update operation failed.
6. Read back observed resource IDs, sizes, status, and backups before reporting completion.

### Reference support matrix

| Change | Conditional self-service | Why |
| --- | --- | --- |
| Increase ephemeral scratch within quota | Possible | Affects cost/scheduling, not durable data |
| Expand persistent volume | Depends on storage provider, quota, and policy | May require expansion/restart |
| Shrink persistent volume | Usually needs migration/manual plan | Risk of data loss; unsupported by many providers |
| Change storage class | Needs careful assessment | May require volume replacement/data copy |
| Delete database after deployment | Not a runtime override | Decommission/data lifecycle action |
| Change encryption/region | Separate approved workflow | Data residency, migration, key management |

**For stateful resources, never assume "revert YAML equals rollback."** Altered infrastructure and data may not revert automatically.

## 18. Customization Rules by Environment and Supporting Infrastructure

The same field might be allowed in dev yet disallowed in production, or implemented on Kubernetes while lacking an equivalent in a managed runtime.

| Need | Development | Production | Checks needed |
| --- | --- | --- | --- |
| Increase memory within quota | Usually self-service | Self-service if range and capacity fit | Cost, rollouts, performance |
| Public ingress | Possible in isolated test env | Approval and gateway controls | Data classification, auth, TLS |
| Partner egress | Sandbox via standard connector | Scoped policy, observability, and review | Residency, outbound identity |
| Change liveness behavior | Sandbox testing | Canary before rollout | Restart storms and health contract |
| Increase worker concurrency | Test with mock/real sandbox broker | Downstream controls and idempotency | Load, DLQ, transactions |
| Backfill scheduled jobs | Test with sanitized data | Approval per data/business period | Double processing |
| Select dedicated nodes/VMs | Approved capability | Capacity/cost and security review | Licensing, hardware/regions |
| Disable security restrictions | Denied by default | Denied by default | Deny-by-default principle |

If a provider lacks support for a feature in an environment/region, return `UNSUPPORTED_CAPABILITY` alongside alternatives. Never display "override accepted" while silently ignoring the setting at deploy time.

### Do not copy production permissions into sandboxes

Even though sandboxes support experimentation, they still require isolation and cost controls; never use production credentials to run experimental workloads. Conversely, staging may need to mirror production limits to test rollouts realistically while keeping data and identities separate.

## 19. Policy-as-Code and Execution Authority: Where Real Guardrails Live

When opening customization, every field needs checks across multiple stages:

- **Portal:** displays eligible options, yet UI must never be treated as a security boundary.
- **Self-service API:** verifies caller, owner, team, environment, schema, quota, and permissions.
- **CI/preview:** validates syntax, generated plans, and policies early for fast feedback.
- **Provisioner/GitOps:** checks desired resources and change permissions, avoiding running arbitrary actions with elevated tokens.
- **Provider/admission/IAM:** blocks forbidden objects where resources are actually created.
- **Observer/reconciler:** detects drift and verifies policies took effect.

A policy like "containers must be non-privileged" must be enforced at provider/admission where architecture supports it; rendering compliant YAML initially does not block manual edits afterward.

### Example rule logic (pseudocode)

~~~text
function authorizeOverride(caller, workload, requested, profile, context):
  require authenticated(caller)
  require callerCanManage(caller, workload.owner, context.environment)
  require profile.isApprovedAndSupported(workload.kind, context.provider)
  require schemaValid(requested)
  require allFieldsInSupportedOverrideSet(requested, profile)
  require crossFieldConstraintsPass(requested, profile)
  require quotaAndCapacitySufficient(requested, workload.owner)
  require environmentPolicyAllows(requested, context)
  require dependencyBindingsAuthorized(requested, workload.identity)
  return ALLOW with policyVersion and resolvedValues

on any failure:
  return DENY or ASSESSMENT_REQUIRED with ruleId and remediation
~~~

This snippet **is not runnable code**. A real system needs transaction/race handling, ownership invariants, permission scopes, and provider enforcement. Notably, a policy decision made during preview may become stale by apply time: re-evaluate at the point of execution.

### "Permitted overrides" must be the intersection of all conditions

Available values are the **intersection** of schema, profile, caller/owner permissions, environment policy, quotas, and provider capabilities. A profile allowing `maxReplicas=10` does not mean the team still has quota to run 10 replicas.

## 20. Approvals Do Not Replace Validation and Are Never Permanent Tokens

Some overrides need approval: adding public ingress, large quotas, partner egress, scarce GPU pools, or potentially disruptive production changes. Approvals should bind to a **specific proposal and evidence**, not "this user may bypass policy forever."

### What an approval record should contain

| Field | Meaning |
| --- | --- |
| `requestId` / `workloadId` | Unique target |
| `requestedDiff` | Exact field/value changes requested |
| `environment` and `resourceScope` | Scope boundary for the grant |
| `reason` and `riskAssessment` | Need, impact, affected data |
| `requester` / `approver` | Real identities of both parties |
| `policyVersion` / `profileVersion` | Conditions at decision time |
| `expiresAt` / `reviewAt` | Expiration and review date |
| `evidenceRefs` | Tests, capacity, security sign-off, or runbook |
| `revocationCondition` | When the grant must be revoked |
| `deploymentResult` | Was it applied and verified properly? |

An approval issued for **one version/diff/scope** must not be reused when a request changes to grant public ingress for another service. If policies or workload owners change before apply, provisioning must re-evaluate.

### Flow when a value exceeds bounds

1. Portal explains default limits and alternative profiles available.
2. If justified, the developer creates an exception request with the diff and impact.
3. The authoritative team approves: capacity, security, data, or operations depending on the change.
4. Apply only within the approved scope and validity window, keeping non-bypassable guardrails intact.
5. Track adoption, incidents, expirations, and revocation triggers.

The goal of approvals is not turning every dev change into a ticket. Frequent, safe customizations should be **productized into self-service extension points**.

## 21. Preview/Diff: Developers Must See Exactly What Will Change

Before applying an override, the API should offer a **dry-run or plan** returning enough detail for review:

| Preview field | Example | Why it matters |
| --- | --- | --- |
| Identity/owner | `team-checkout`, `orders-api` | Prevents applying to the wrong service |
| Profile | `http-standard@3.2.0` | Reproducibility and support |
| Requested vs. resolved | Memory 1Gi, grace 60s | Shows default/override/policy provenance |
| Changed resources | Deployment, HPA, NetworkPolicy | Shows blast radius |
| Change type | In-place, rolling restart, recreate | Predicts disruption |
| Quota/cost delta | CPU/memory requests, estimates | Informs capacity decisions |
| Security effect | Exposure/binding/permission changes | Audits attack surface |
| Validation | PASS/DENY/approval required | Explains decision |
| Policy/capability revision | IDs and versions | Supports later verification |
| Artifact/revision | Desired image digest, config revision | Prevents deploying the wrong build |

### Illustrative response

~~~json
{
  "planId": "plan-942",
  "workloadRef": "component:default/orders-api",
  "environment": "dev",
  "profile": "http-standard@3.2.0",
  "changes": [
    {
      "field": "resources.memoryLimit",
      "before": "768Mi",
      "requested": "1Gi",
      "resolved": "1Gi",
      "origin": "validated-override",
      "effect": "rolling-restart"
    },
    {
      "field": "lifecycle.terminationGraceSeconds",
      "before": 45,
      "requested": 60,
      "resolved": 60,
      "origin": "validated-override",
      "effect": "pod-template-update"
    }
  ],
  "decision": "ALLOW",
  "policyVersion": "runtime-policy-v5",
  "profileVersion": "3.2.0",
  "status": "PREVIEW_ONLY"
}
~~~

This is an **illustrative schema**; `effect` values are descriptive, not a universal standard. `PREVIEW_ONLY` does not prove resources changed. At apply time, the backend must verify the plan still matches current resource revisions and active policies rather than letting stale plans bypass checks.

### Drift and impact warnings

If Git's desired state already differs from provider resources, or an HPA manages the replicas field, the preview must highlight the conflict. Never apply a direct patch that GitOps immediately overwrites on the next sync.

## 22. Self-Service API: Separate Validate, Plan, Apply, and Audit

An API design can expose operations such as:

~~~text
POST /v1/workload-configurations/validate
POST /v1/workload-configurations/plan
POST /v1/workload-configurations/apply
GET  /v1/workload-operations/{operationId}
GET  /v1/workloads/{workloadId}/effective-configuration
~~~

These paths and API names are **custom-defined examples**. There is no requirement for every IDP to implement these exact endpoints. What matters is **separation of concerns**:

- `validate` checks requests and returns structural/semantic errors.
- `plan` computes resolved configuration, diffs, and impacts without mutating resources.
- `apply` re-authorizes, handles locking/concurrency, records the operation, and executes changes.
- `operation status` reports whether changes are accepted, applying, observed, or failed.
- `effective configuration` compares intent, desired state, and observed state.

### Concurrency control and idempotency

If two developers simultaneously bump memory and change a network binding, the API needs optimistic concurrency via `resourceVersion` or equivalent. When a plan targets a stale revision, return a conflict and require re-planning rather than overwriting newer changes.

Retries with the same **idempotency key + payload** must return the existing operation or outcome; reusing the same key with a different payload must be rejected. If apply times out after the provider updated desired state, the backend must **reconcile** instead of unconditionally issuing a duplicate provisioning request.

### Never promise completion upon initial receipt

`202 Accepted` means the request was queued for processing, not that runtime effectiveness has been verified. An operation may progress through `VALIDATED`, `APPROVED`, `APPLYING`, `CONFIGURED`, `RUNTIME_VERIFIED`, and then `READY`, or reach `PARTIAL_FAILURE`/`BLOCKED` with reasons.

## 23. Deploying via GitOps or Direct API: Keep the Source of Truth Clear

Two common update patterns exist:

**GitOps/repository-owned:** application teams open PRs editing `WorkloadIntent` or Helm values within approved extension points. CI validates; after merge, the control plane reconciles resources. Pros include Git review/audit and source rollback, though drift and field ownership must be managed.

**API-first/control-plane-owned:** developers submit overrides via the portal; the API stores versioned desired state and provisioners apply directly. Pros include fast, automated UX, provided auditing, revisions, recovery, and freedom from competing GitOps overwrites exist.

**Hybrid:** the portal opens a templated PR with diff/approval links, and GitOps performs the final apply. This works well when Git is the source of truth and production permissions require PR reviews.

### Avoid two sources writing the same field

If Git manages `spec.replicas` while an autoscaler also manages replicas, controllers conflict. Likewise, if the portal patches a memory limit directly while a Git-backed Helm chart later redeploys, the override disappears. Define **field ownership** and **reconciliation precedence** so users never see "saved" only for the runtime to revert silently.

### Classifying drift

| Drift type | Examples | Handling |
| --- | --- | --- |
| **Desired vs. observed** | Git memory 1Gi, runtime still 768Mi | Inspect reconciliation, rollouts, permissions |
| **Supported override vs. profile** | Team selects 60s grace within range | Valid; do not "reset" to 45s default |
| **Unauthorized mutation** | Console user enables public ingress bypassing policy | Alert, deny/reconcile per procedure |
| **Approved exception** | Over-default quota with active approval | Do not flag as violation while scope matches |
| **Provider constraint** | Requested field accepted yet ignored by backend | Do not report READY; fix adapter or trigger assessment |

Never run a "converge all files to the latest template" tool that wipes out legitimate customizations. Runtime configuration must retain value provenance and each override's support contract.

## 24. Multi-Environment Customization Needs a Rollout Plan

An override accepted in dev does not automatically apply in production. The platform should support per-environment config, profile revisions, and safety checks during promotion.

### Recommended change workflow

1. **Test in dev/sandbox:** run the app with the new config, checking behavior, resources, and policies.
2. **Plan in staging:** use production-like artifacts and runtime semantics; note quota/traffic/data differences.
3. **Review impact:** check whether the patch triggers rolling restarts, route shifts, worker rebalancing, or schedule changes.
4. **Approve where needed:** especially for public ingress, persistent storage, permissions, high concurrency, or production SLOs.
5. **Canary/rolling update:** per workload kind, with SLI-based halt criteria.
6. **Observe:** read back provider revisions, readiness, errors/latency, queue lag, and job outcomes.
7. **Complete/rollback:** record outcomes, deciding to revert or roll forward based on runtime/data state.

### Rollback is not just reverting YAML

- Resource limits change via rolling updates/recreates; rollback must verify which digest/config the workload runs.
- Queue worker concurrency changes may still have in-flight messages; reverting does not undo prior side effects.
- Scheduled job schedule changes may already have run a logical period; reverting cron does not undo exported data.
- Revoked network access can break app connectivity; restoring it requires security review if the old path posed risk.
- Persistent volume or database changes may not recover via Git revert.

For stateful data, maintain dedicated **migration, backup, and rollback/roll-forward plans**.

## 25. Versioning Schemas/Profiles and Override Compatibility

The platform may upgrade `http-standard@3.2.0` to `3.3.0` with updated defaults. Do not assume running workloads immediately inherit those changes.

### Versions to keep separate

| Version | What it describes |
| --- | --- |
| Project template version | Initial repository scaffolding |
| Runtime intent schema version | How requests and overrides are expressed |
| Runtime profile version | Defaults, ranges, policy refs, and support contract |
| Provider adapter version | How intent maps to Kubernetes/VM/managed runtime |
| Workload desired revision | Accepted application configuration |
| Observed deployment revision | Live running configuration/artifact |

A project scaffolded from an older template can still upgrade its runtime profile via PR; a newer template does not automatically patch older workloads without an explicit migration/update mechanism.

### When a change is breaking

- An L2 field previously allowing up to 10 replicas is lowered to 6.
- `livenessPath` becomes platform-managed due to discovered misuse.
- A public ingress mode is no longer supported in a given environment.
- An adapter drops support for legacy timezone/schedule semantics.
- A resource profile changes units/defaults in ways affecting rollouts or costs.

Publish compatibility matrices, consumer inventories, support windows, deprecation notices, tests, and migration paths. **Never silently alter ranges under the same version**, which breaks audit reproducibility for why a previously valid request passed.

### Resolving overrides that become invalid

A workload using an override valid under v2 that fails a new policy may require **time-bound grandfathering**, cohort migration, or mandatory action depending on risk. Never abruptly delete production resources just because a newer profile resolver rejects an old request. Conversely, critical vulnerabilities may require immediate enforcement under authoritative security/incident decisions.

## 26. Testing Extension Points: Valid Allowances and Valid Denials

Customization test suites must cover **positive, negative, boundary, concurrency, and provider semantics**.

### Test matrix

| Case | Expected outcome |
| --- | --- |
| Memory override in range, sufficient quota | Passes schema/policy, clear plan |
| Memory below min or above max | Denied with rule/limit |
| `minReplicas > maxReplicas` | Denied by cross-field validation |
| Memory request exceeds limit | Denied or manifest correction required |
| App picks profile for wrong workload kind | Denied, suggesting eligible profile |
| Profile supported yet provider lacks capability | `UNSUPPORTED_CAPABILITY`, not ignored |
| Team does not own service | Authorization denied at backend |
| Egress binding to unauthorized team's service | Denied, no network rule created |
| Public exposure on confidential data | Denied or routed to policy approval |
| Input contains raw PodSpec/unknown field | Schema denied, no pass-through |
| Health path lacks working handler under test | Build/integration fails or rollout stays non-READY |
| Worker concurrency too high | Denied by quota/downstream policy or flagged for review |
| Batch schedule causes out-of-policy overlap | Denied or constrained via verified contract |
| Plan built on stale revision | Conflict and re-plan |
| Reused idempotency key with different payload | Conflict, no mutation |
| Expired or out-of-scope approval | Apply denied |
| GitOps/controller overwrites differently owned field | Drift alert and ownership-aligned reconciliation |
| Provider apply times out after mutating resource | Reconcile/readback without duplicating side effects |
| Rollback after job already wrote data | Does not auto-delete data; dedicated workflow |

### BDD: valid memory customization

~~~text
Given: orders-api belongs to team-checkout and uses http-standard@3.2.0
And:   1Gi memory limit is within bounds and quota suffices
When:  the Service Owner submits override memoryLimit=1Gi
Then:  the API generates a plan showing before/after and value origin
And:   policy returns ALLOW for the right owner/environment
And:   rollout proceeds with the new revision
And:   observed runtime shows the updated memory limit
And:   the operation reaches READY only after verification
~~~

### BDD: blocking network privilege escalation

~~~text
Given: orders-api only holds internal exposure rights
And:   the developer lacks public ingress approval
When:  a request asks for exposure=public-approved
Then:  the backend returns DENY or ASSESSMENT_REQUIRED per policy
And:   the provider creates no public gateway or LoadBalancer
And:   audit logs the policy rule, requester, and resource scope
And:   UI points to the formal approval workflow
~~~

### BDD: revision race

~~~text
Given: plan P1 is computed against workload revision R10
And:   another developer already applied R11
When:  the client tries to apply P1 with expectedRevision=R10
Then:  the server returns a conflict and does not overwrite R11
And:   the developer receives the fresh diff to review and resubmit
~~~

Real tests must confirm **no side effects occur** when policy rejects a request, rather than checking HTTP status codes alone. Run fault injection and policy tests inside scoped tenants/sandboxes without disrupting production.

## 27. Security: Especially Dangerous Escape Hatches

Certain technical capabilities can turn an extension point into a control bypass:

| Escape hatch | Risk | Alternative |
| --- | --- | --- |
| Raw shell commands in runtime manifests | Command injection, exfiltration, elevated privileges | Narrow action semantics, reviewed images/entrypoints |
| HostPath/Docker socket mounts | Host access and privilege escalation | Supported sandboxed runtimes/services |
| Privileged containers/host root access | Breaks tenant isolation | Specialized security-reviewed profiles |
| Raw IAM roles/policies | Allows data privilege escalation | Bindings to approved capabilities/roles |
| Raw wildcard NetworkPolicies | Unintended network exposure | Named egress/exposure profiles |
| Plaintext secrets | Exposed in repos/plans/logs | Secret references + workload identity |
| Disabling security scans/logs/audits | Destroys evidence and guardrails | Non-overridable; separate policy process |
| Injecting arbitrary sidecars | Sidecars introduce new network/secret/CPU access | Reviewed/versioned sidecar catalog |
| Opaque custom scheduler events | Duplicate runs, bad deadlines and retention | Typed schedule contract and provider adapters |

If teams genuinely need a custom image, driver, proxy, or sidecar, that points to **a new platform capability**, not an `extraYaml` field. When too many situations demand escape hatches, the platform team should reassess the product rather than endlessly loosening controls.

### Plugin/extension contract

Any executable extension should have an owner, version, source/provenance, input/output schema, declared capabilities, sandbox, quotas, logs, and revocation capability. Having a plugin installed on the platform does not mean every developer gets to invoke it with administrative credentials.

## 28. Catalog and Telemetry Must Distinguish Valid Customization from Violations

For every workload, the service catalog should display: **profile/version**, active overrides, environment, owner, desired revision, observed revision, support level, active approvals/exceptions, and links to runbooks/metrics.

### A useful status taxonomy

| Status | Meaning | Action |
| --- | --- | --- |
| `DEFAULT_PROFILE` | No overrides; standard values used | None required |
| `SUPPORTED_OVERRIDE` | In-bounds override applied | Continue tracking metrics |
| `APPROVAL_PENDING` | Out-of-bounds change awaiting review | Review plan/evidence |
| `APPROVED_EXCEPTION` | Scoped, active exception | Track expiry/review |
| `POLICY_DENIED` | Disallowed request | Read rule; choose valid profile/path |
| `RUNTIME_DRIFT` | Desired and observed diverge | Inspect provider/reconciler |
| `UNSUPPORTED_LEGACY` | Old override no longer supported | Migrate or request transition window |
| `UNKNOWN` | Inventory missing or stale | Reconcile; do not assume compliant |

**Do not flag every customization as drift.** A platform-supported `memoryLimit=1Gi` is valid even though it differs from the 768Mi default. Conversely, a manual console edit bypassing policy is dangerous drift.

### What data must stay out of the catalog?

Do not expose secret values, tokens, out-of-scope sensitive private endpoints, raw logs with personal data, or full unredacted audit payloads. The catalog should link to properly access-controlled sources and record `observedAt` so freshness is visible.

## 29. Metrics: Are Support Boundaries Helping Developers?

The platform team can manage extension points as a product using these metrics:

| Metric | Meaning | Action signal |
| --- | --- | --- |
| Profile adoption | How many workloads use each profile | Which profiles to maintain? |
| Supported override rate | % of workloads using valid L1/L2 overrides | Are defaults realistic? |
| Override field frequency | How often memory, concurrency, health, networking change | Should defaults improve? |
| Policy denial rate by rule | Config mistakes vs. risk boundaries | Do forms/help text/guardrails need adjustment? |
| Approval lead time | Time to resolve valid exceptions | Are tickets causing bottlenecks? |
| Exception age/renewals | Long-lived open exceptions | Productize capability or revoke |
| Time from plan to verified runtime | Self-service deployment speed | Are approvals/apply stalling? |
| Drift rate | Desired/observed mismatches | Field ownership/reconciliation issues? |
| Post-override incidents | Failures/rollbacks after tuning | Are supported ranges too wide or tests missing? |
| Provider capability rejections | Schema-valid requests unsupported by providers | Update capability registry |
| Developer satisfaction | Clarity of previews, errors, and support | Is DX better than tickets/manual consoles? |

Avoid high-cardinality metric labels like request IDs, user emails, repo URLs, or random resource IDs. Keep operation details inside access-controlled audit logs. Never treat high override counts alone as proof a default profile is wrong: specialized workloads legitimately customize; combine interviews with SLI data.

### When out-of-bounds requests cluster

For example, suppose half of teams request a 240-second grace period for streaming APIs. Do not simply raise the cap for everyone. Examine the cause: you may need an **`http-streaming` profile** with tailored draining, gateway timeouts, and tests. That creates a new supported capability rather than widening ranges for every HTTP workload.

## 30. Comprehensive Scenario: Checkout Customizes Without Breaking Guardrails

**Context:** the Checkout team scaffolded `orders-api` from the IDP golden path and runs it in production. The team notices rising p99 latency from CPU throttling and some dropped requests during deploys. Meanwhile, the payment worker needs higher throughput and the reconciliation job needs a schedule shift.

### A. Tuning `orders-api` within bounds

**Request:** raise CPU requests or switch profiles, increase memory limit, and extend termination grace to match valid request durations. A developer opens the portal, inspects `http-standard@3.2.0`, and previews changes. The API checks quotas, provider capabilities, rollout semantics, and displays resource/cost deltas.

**Verification:** the app handles `SIGTERM`, flips readiness to not-ready, and drains in-flight requests within deadlines. Load tests check throttling and latency. Once merged/applied, the observed deployment revision reflects new settings; SLIs are monitored during canary.

**Responsibility:** the Platform Team ensures overrides apply faithfully and runtime draining works; Checkout ensures the app handles signals, request deadlines, and business behavior.

### B. Worker raises concurrency with bounds

**Request:** `payment-events-worker` requests `maxConcurrency=16` and `maxReplicas=8`. Schema validation passes, yet the backend must also verify downstream DB connection pools, broker bindings, and profile/quota limits.

**Verification:** send messages with business keys and simulate crashes after commit before ack to prove idempotent redelivery. Monitor lag, retries, DLQ, and database saturation. If DB saturates in canary, roll back config and tune concurrency rather than scaling indefinitely.

### C. Scheduled job shifts run time

**Request:** `daily-reconciliation` moves from 02:00 to 03:00 UTC to avoid a maintenance window. The IDP previews schedule, time zone, concurrency, deadlines, and impact on the business period.

**Verification:** the current period does not execute twice; the scheduler prevents out-of-policy overlaps; the job tracks logical period keys and run outcomes. Reverting cron does not erase exported business data.

### D. Public ingress is denied

**Request:** a developer tries enabling `public` on `orders-api` by editing YAML. The active profile supports only `none` or `internal`, and current data classification is not approved for public exposure.

**Handling:** portal/API returns `POLICY_DENIED` or routes to a `partner/public exposure assessment`, creating no public LoadBalancer. If a public API is genuinely needed, the team submits a risk assessment, auth/TLS/rate limits, and approvals; the platform may publish an appropriate new profile.

### E. Graduating a profile after repeated demand

Multiple teams repeatedly request more memory with clean test outcomes. The platform reviews metrics/feedback and adds an `http-medium` preset or a new profile version with validated ranges. Existing workloads **are not silently altered**; consumer inventories and migration PRs/rollouts are managed separately.

### Decision summary table

| Request | Self-service | Additional checks | If not met |
| --- | --- | --- | --- |
| 1Gi memory in range | Yes | Quotas, performance, rollouts | Pick another profile or reduce scope |
| 60s grace in range | Yes | Signal/drain and runtime caps | Guide app fixes/testing |
| Worker concurrency 16 | Conditional | Broker semantics, downstream quotas | Suggest lower value or assessment |
| Job at 03:00 UTC | Conditional | Missed/overlap and business periods | Review schedule migration |
| Public ingress | No self-enable | Security/data approvals and gateway | Deny; keep network private |
| Raw privileged PodSpec | No | Tenant/isolation risks | Design dedicated capability if valid need |

## 31. Checklist for Designing Safe Customization

### Contract and schema

- [ ] Every field defines owner, type, default, range, version, and unsupported behavior.
- [ ] Distinguishes application-owned, supported override, platform-managed, approval-required, and forbidden.
- [ ] Cross-field validation covers workload kind, environment, identity/provider.
- [ ] Rejects unknown inputs, raw commands, or uncontrolled provider escape hatches.
- [ ] Profiles/adapters maintain compatibility matrices and support/deprecation policies.

### Safeguards at apply time

- [ ] API authenticates real callers and owners without trusting payload `ownerRef`.
- [ ] Quotas, placement, policies, and provider capabilities are re-evaluated at apply.
- [ ] Network bindings reference authorized, approved targets rather than arbitrary wildcards.
- [ ] Images, workload identity, secret references, and audit controls cannot be disabled via overrides.
- [ ] Approvals bind to exact diffs, resources, environments, expirations, and policy versions.
- [ ] Optimistic concurrency/idempotency and timeout/partial-failure reconciliation exist.

### Experience and operations

- [ ] Developers see before/after previews, value provenance, cost impact, and rollout type.
- [ ] GitOps/API/control plane enforce clear sources of truth and field ownership.
- [ ] Catalog shows supported overrides, observed revisions, drift, and support routes.
- [ ] Canary/fault tests cover health/drain, worker concurrency, schedules, and networking.
- [ ] Rollback/roll-forward plans match change types; stateful data is protected.
- [ ] Denials, exception lead times, drift, incident rates, and DX feedback are tracked.
- [ ] Repeated exceptions are reviewed for promotion into supported capabilities.

### Self-study questions

1. A developer wants to raise termination grace from 45 to 90 seconds. Is checking `min/max` enough? Why or why not?
2. Why might `maxReplicas=8` pass schema validation yet still be rejected by quotas or downstream capacity?
3. When a team needs to call another internal API, why is a catalog-backed network binding safer than raw CIDRs?
4. If a provider ignores an override field while the API returns success, what contract was violated?
5. When a new profile lowers max replicas, how should older workloads using the previously valid value be handled?
6. Why must a public ingress approval never be reused for another workload or environment?
7. How do you distinguish a valid override from runtime drift when GitOps and HPA manage the same workload?
8. When 70% of services need longer streaming grace periods, should you widen the max for all APIs or build a specialized profile? What evidence is needed?

**Conclusion:** allowing application teams to customize within supported boundaries is not about exposing dozens of extra YAML fields. It is **designing boundaries of autonomy**: developers tune parameters directly affecting their application within tested ranges; the platform retains shared controls and supplies extension points backed by schemas, policies, versions, previews, auditing, and rollback mechanics. Connected to project templates, self-service APIs, the service catalog, and runtime observability, this contract empowers developers while preserving runtime stability and consistency.
