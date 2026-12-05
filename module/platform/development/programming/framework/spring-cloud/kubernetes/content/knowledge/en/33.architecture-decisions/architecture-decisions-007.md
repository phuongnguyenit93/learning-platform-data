# Dividing Responsibilities Between Application Code and Operations

In the **Architecture Decisions** chapter of **SPRING_CLOUD_KUBERNETES**, this lesson answers: what belongs inside the Spring application design, what belongs to the Kubernetes environment, and what must both sides agree on for the system to work reliably?

A practical division is:

> The application defines configuration semantics, business behavior, and how to react when conditions change. Operations provides the environment, identities, connectivity paths, and deployment mechanisms. At each boundary, both sides agree on inputs, limits, success signals, and recovery procedures.

"Application code" is where behavior runs, not a human owner. In this lesson, the **application team** owns the code and service outcomes; the **operations/platform team** owns committed environment capabilities. An organization may assign both roles to the same team.

After this lesson, you will be able to:

- Divide responsibilities for DiscoveryClient, ConfigMap, Secret, LoadBalancer, Configuration Watcher, and Pod health.
- Write verifiable configuration and update contracts.
- Identify owners for Kubernetes permissions, failure behavior, rollouts, and observability.
- Avoid having both sides control the same state without coordination rules.
- Select only the Spring Cloud Kubernetes features truly needed for deployment.

The responsibility tables in this lesson are reference models. Adapt them to your team's organization and tooling while keeping clear ultimate ownership for each outcome.

## 1. Divide by Decisions and Behavior

A variable placed in a ConfigMap can still carry business meaning. A value placed in `application.yaml` can still be an environment parameter supplied by the platform. File storage location alone does not determine who owns its contents.

For example, `catalog.search.max-results=200`:

- The application team defines what "200" means, its valid range, and its impact on search results.
- Application code validates the input and enforces that limit.
- Operations delivers the configuration revision to the right environment through the agreed update workflow.
- Both sides verify which revision the service is using and what impact it has on response times/resources.

Merely moving storage from a file inside the image to a ConfigMap does not transfer business ownership to operations.

### 1.1. Three layers that need an owner

```mermaid
flowchart TD
    A["Application: semantics, validation, lifecycle, and failure response"] --> C["Integration contract"]
    B["Operations: environment, identity, networking, and deployment"] --> C
    C --> D["Verification: requests, revision, health, and recoverability"]
```

| Layer | Key question | Required deliverables |
| --- | --- | --- |
| Application capabilities | How does the service interpret config and handle changes? | Code, schema, validation, failure behavior, and observability signals |
| Platform capabilities | What is the service supplied with and how is it run? | Workloads, permissions, networking, config sources, and deployment workflows |
| Integration contract | By what rules do the two capabilities meet? | Names/formats, scope, application timing, checks, and recovery |

"Shared responsibility" must be expressed as concrete deliverables. Otherwise, it easily becomes an ownership gap during incidents.

## 2. Responsibility Matrix by Feature

| Scope | Application team and code | Operations/platform | What must be agreed |
| --- | --- | --- | --- |
| DiscoveryClient | Choose discovery needs, metadata usage, and lookup failure response | Services, endpoints, namespaces, identities, and read permissions | Service IDs, ports, lookup scope, and criteria for usable instances |
| ConfigMap | Key names, types, validation, required values, and application mechanism | Source provisioning, per-environment values, and update workflow | Precedence winner, revisions, refresh vs. rollout |
| Secret | Loading/usage, client lifecycle, and handling invalid credentials | Provisioning, protection, delivery, and rotation via chosen mechanism | Overlap window, usage verification, and revocation |
| Spring Cloud LoadBalancer | Select mode, needed algorithm, timeouts/retries, and idempotency | Backend sets, network capacity, and workload scheduling | Call paths, error budgets, and response to endpoint changes |
| Configuration Watcher | Bean refreshability, endpoint/Bus, and application results | Running controller, permissions, watch scope, and notification path | Which sources affect which apps, convergence time, and recovery |
| Pod health | Meaning of startup/readiness/liveness and resource cleanup | Probes, grace periods, replicas, resources, and rollouts | Conditions to accept traffic, stop traffic, and startup budget |
| Observability | Business signals, contextual errors, and active revision | Collection, retention, dashboards, and alerting routes | What evidence suffices to declare success |
| Recovery | Image/config/data compatibility and in-code recovery mechanisms | Deploying known-good state bundles | Stop triggers, rollback scope, and post-recovery verification |

Role-based separation does not require splitting into two repositories or forcing every change through manual handoffs. Application teams can self-deploy through self-service platforms within agreed guardrails.

## 3. Discovery and LoadBalancer: Who Knows What?

### 3.1. Discovery needs must originate from the application

The application must answer:

- Does it only need to call a stable Service, or does it need a list of individual instances?
- Does it genuinely use metadata to select backends?
- When no instances exist, how do requests fail?
- How long can it serve using previously known state, if designed to do so?
- Can retrying a request create duplicate side effects?

Operations answers environment questions:

- Which Services and ports are provided?
- Which namespaces/resources may the caller see?
- By what mechanism are Ready endpoints updated?
- Which network paths are permitted and how are they monitored?

DiscoveryClient offers options for namespaces, filters, and instance data; check the exact client/version in use. See [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Do not enable all-namespace lookups merely to avoid agreeing on scope. A wider scope increases permissions and the blast radius of a Service-selection error.

### 3.2. Distinguish three call paths

| Call path | What the application must understand | What the platform must provide |
| --- | --- | --- |
| Direct HTTP to Service DNS | Target name, timeouts, errors, and API contract | DNS, Service, endpoints, and networking |
| Spring Cloud Kubernetes LoadBalancer `POD` mode | DiscoveryClient, Pod sets, selection logic, and stale state | Discovery permissions and direct Pod call path |
| Spring Cloud Kubernetes LoadBalancer `SERVICE` mode | Library's Service lookup logic and related port/namespace rules | Service, required permissions, and network path |

The library's `SERVICE` mode still runs Service-lookup logic; do not equate it with a standard HTTP client using only DNS. See [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html).

If Service DNS already meets requirements, you can avoid direct Kubernetes API integration in the application. If metadata or custom instance selection is needed, the application team must state the benefit and verifiable behavior.

### 3.3. Retry policies and capacity must be coordinated

Application code knows which operations are read-safe, which need an idempotency key, and which must never be auto-retried. Operations knows connection limits, quotas, capacity, and downstream health.

For example, increasing retries from once to multiple times can amplify load when a downstream is degraded. Thus the contract needs total timeouts/deadlines, retry limits, and observability signals; do not let each layer increase retries independently without looking at the whole.

Adding more replicas can increase capacity yet will not fix broken retry logic. Conversely, clean error handling in code cannot replace a working network path or available backends.

## 4. ConfigMap: Separate Schema from Environment Values

### 4.1. Who owns each piece?

| Configuration element | Primary content owner | Example responsibility |
| --- | --- | --- |
| Key meaning and units | Application team | Which operation `read-timeout` applies to; duration vs. milliseconds |
| Types and valid ranges | Application team | `max-results` is an integer within the supported range |
| Environment value | Role designated per key category | Pick a value within the allowed range and record rationale |
| Source name/namespace | Per integration contract | Avoid app looking for one name while environment provides another |
| Loading mechanism | Agreed by both sides; app implements reading path | API, env, or mounted files |
| Distribution/update mechanism | Operations via release workflow | Config revision, rollout scope, and rollback ability |
| Application outcome | App emits signals; operations verifies | Which revision each Pod is running |

A ConfigMap supplies data; it does not define validation, Spring property precedence, or how beans consume that data.

Injecting a ConfigMap via env, volume, or API produces different update behaviors. Kubernetes documents that env vars do not update inside existing containers, volume syncing follows kubelet's mechanism, and `subPath` has limitations at [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

### 4.2. Sample configuration contract

The following table illustrates a `catalog-api` service; numbers are hypothetical choices for discussion, not Spring defaults:

| Key | Meaning and valid range | Chosen application mechanism | Value owner |
| --- | --- | --- | --- |
| `catalog.search.max-results` | Maximum results, 1–1,000 | Implemented dynamic snapshot update | Application/product team within agreed load limits |
| `catalog.inventory.read-timeout` | Client read timeout, 100 ms–2 s | Rollout in the current version | Application team coordinating with operations |
| `catalog.config-revision` | Config revision ID for observability | Travels alongside applied data | Config release workflow |
| `spring.cloud.kubernetes.discovery.namespaces` | Environment discovery scope | Startup configuration by design | Operations confirming scope with application team |
| Secret reference | Where credentials come from, not secret values in the table | Dedicated rotation workflow | Credential issuer/platform |

Moving a value outside the image does not mean it is safe to change at any time. If the current version builds its HTTP client once, changing a timeout in the source does not prove the client uses the new timeout.

### 4.3. Effective precedence is also part of the contract

Agree on which keys belong in the image, ConfigMaps, environment variables, or startup arguments. When a key appears in multiple places, editing a lower-precedence source may leave the effective value unchanged.

With Config Data, Kubernetes imports follow Spring Boot's property source order; sources like env vars, system properties, or CLI args carry their own precedence. Do not let two teams maintain two sources for the same key without knowing which wins. See [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html).

Observability should show the effective source/revision for non-sensitive keys. Permission to inspect config must stay separate from permission to view secrets; never expose all of `/actuator/env` as an operational handoff tool.

## 5. Dynamic Updates: The Platform Notifies, What Does the App Guarantee?

Separate four milestones:

1. Data has been published.
2. Refresh notification has reached the application.
3. The application has read and accepted the data.
4. Business requests have used the new state.

A controller succeeding at milestone 2 does not prove milestone 4.

### 5.1. Responsibilities of the application team

The application must declare:

- Which keys support dynamic changes and which apply only at startup.
- Which beans/resources are recreated and how old resources are closed.
- Whether invalid values cause the app to reject the new version, stop serving, or fail within a specific scope.
- Whether a single request sees a consistent configuration snapshot.
- Where applied state is observed.
- How to recover when some replicas updated while others did not.

`@RefreshScope` and config rebinding mechanisms have concrete scopes and limitations. Do not attach an annotation and assume recreating pools, schedulers, or clients serving active requests is automatically safe. See [Spring Cloud Context](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#refresh-scope).

### 5.2. Example of retaining the latest valid configuration

The Java code below illustrates **an application-designed mechanism**, not default behavior of ConfigMaps or refresh endpoints:

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class SearchPolicyStore {
    public record Snapshot(String revision, int maxResults) {
    }

    private final AtomicReference<Snapshot> active;

    public SearchPolicyStore(Snapshot initial) {
        this.active = new AtomicReference<>(validate(initial));
    }

    public void apply(Snapshot candidate) {
        Snapshot accepted = validate(candidate);
        active.set(accepted);
    }

    public Snapshot snapshot() {
        return active.get();
    }

    private static Snapshot validate(Snapshot value) {
        Objects.requireNonNull(value, "policy");
        if (value.revision() == null || value.revision().isBlank()) {
            throw new IllegalArgumentException("revision is required");
        }
        if (value.maxResults() < 1 || value.maxResults() > 1000) {
            throw new IllegalArgumentException(
                    "maxResults must be between 1 and 1000");
        }
        return value;
    }
}
```

In this example, validation runs before replacing the snapshot. If the candidate is invalid, the active snapshot is left untouched by that `apply` call. A business operation fetching the snapshot once can use the same revision throughout the operation.

The application team still must implement parsing, calling `apply`, recording acceptance/rejection outcomes, and proper concurrency handling. This snippet does not hook itself into Spring refresh, does not guarantee revisions arrive in order, and does not create transactions across multiple beans or Pods.

Operations needs visibility into applied revisions and rejection errors, and then executes recovery per procedure. Do not assume the framework atomically rolls back `Environment` and all resources to a prior version.

### 5.3. Responsibilities with Configuration Watcher

| Operations/platform team | Application team |
| --- | --- |
| Deploy/pin controller version | Lock down service ability to receive and apply refreshes |
| Namespace scope, sources, and filters | Declare which sources the application actually uses |
| Identity, permissions, and network paths | Implement endpoint/Bus and access control in the app |
| Map sources to the right applications | Verify beans/behavior after notifications |
| Monitor controller and recover notification paths | Report applied, rejected, or stale revisions |

Both sides confirm source-to-app mappings, management port/path, and convergence budgets. The controller operator does not decide all data for every application the controller might affect.

When using volumes, correlate data arrival time with refresh timing. Increasing a static delay does not guarantee synchronization across every cluster. HTTP/Bus options and controller settings must be checked against your version at [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

## 6. Secret and RBAC: Separate Granting Permissions from Proper Usage

### 6.1. One identity with an explicit permission contract

The application should declare needs by **resource, verb, and namespace**, rather than requesting broad permissions just to avoid errors.

For example, an app reading a ConfigMap via API at startup has different needs from a controller watching many sources. An app reading only kubelet-mounted files also differs from an app calling the API directly.

Operations provisions the ServiceAccount and appropriate bindings, scopes access per environment policy, and preserves the ability to audit permissions of that exact identity. See [Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) and [RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

Business code should not escalate its own permissions, create broad RoleBindings, or modify deployment resources just to bypass source-read errors. If a component truly acts as an administrative controller, its permissions and control scope must be designed separately.

### 6.2. Secret rotation has two non-interchangeable halves

| Stage | Environment capability | Application capability |
| --- | --- | --- |
| Preparation | Provision credentials and distribution channel | Support authentication format/mechanism |
| Introduce new version | Publish right source and permissions | Read new value via chosen path |
| Cutover usage | Maintain agreed transition window | Recreate/update required clients or connections |
| Verification | Observe infrastructure and credential issuer | Prove business requests succeed |
| Revoke old version | Revoke at agreed milestone | No remaining dependency on old connections/credentials |

A changed Kubernetes Secret does not prove connection pools switched. A client still running with old credentials does not prove rollout/refresh finished cutting over.

Limit secret reading to actual need, and keep values out of logs and diagnostic bundles. These practices are described at [Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).

If old credentials already expired, restoring an old Secret reference will not restore the service. Rollback criteria must include usability at the target system.

## 7. Pod Health: Application Defines Semantics, Kubernetes Executes Reactions

### 7.1. Signals and actions are two different parts

| Signal | Application team defines | Operations configures |
| --- | --- | --- |
| Startup | When required initialization has finished | Startup budget and check cadence |
| Readiness | When an instance may receive traffic per contract | Probes, Services, and replica scheduling |
| Liveness | When a process enters a state requiring restart | Check thresholds and restart behavior |
| Graceful shutdown | Stop new work, drain active work, close resources | Termination signals and workload grace period |

Readiness need not cover every downstream or every request type. If a new banner failed to apply while core APIs still serve properly, pulling the entire Pod out of the Service may be overly broad.

Conversely, if mandatory configuration required for correct business processing is missing, merely reporting Running is not enough to admit traffic. The application team must declare which states must block serving.

Spring Boot describes health groups and notes liveness should not depend on shared external checks at [Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

### 7.2. Example of timing coordination

Suppose a service takes up to 45 seconds to initialize under measured conditions:

- The application team explains required initialization steps and provides startup measurements.
- Operations picks startup/probe budgets with margins suited to environment conditions.
- Both sides verify that genuine startup failures are detected within an acceptable time.
- On shutdown, verify in-flight requests/tasks and resources close within the grace budget.

Increasing probe timeouts indefinitely slows failure detection; setting them too low can trigger restart loops. These numbers require measurements and criteria, not a one-size-fits-all YAML template.

### 7.3. Replicas and resources do not replace lifecycle design

Operations manages replicas, rollouts, quotas, and resources per the platform model. The application team provides load behavior, memory/CPU profiles, scaling metrics, and request/task draining logic.

For consumers or schedulers, scaling Pod counts up or down also affects work ownership, partitioning, and duplicate-execution risk. A Deployment reaching its desired replica count does not prove business tasks are processed exactly once.

## 8. Failure Behavior: Lock Down Before Incidents Happen

### 8.1. Build a response table per dependency

| Scenario | Application behavior to define | Operations action needed |
| --- | --- | --- |
| Missing required config at startup | Fail fast or refuse traffic per contract | Check sources, references, and permissions |
| Invalid dynamic config version | Reject/apply per implemented policy, with signals | Halt expansion, restore valid data |
| No instances found | Meaningful error, deadline, and bounded retries | Check Services, endpoints, permissions, and networking |
| Kubernetes API temporarily unreachable | Verified lookup/cache/startup behavior | Restore API path and observe convergence |
| Watcher stops sending notifications | Continue with current state within agreed limits | Detect missed notifications, execute catch-up updates |
| New credentials unusable | Clear failure without logging secrets or silently downgrading auth | Coordinate with credential issuer to recover |
| Pod terminated | Stop accepting work, drain in-flight work, restart cleanly | Schedule replicas and verify endpoint recovery |

Ability to use previously known state when losing API access depends on the real client and cache. Operations should not promise the app keeps running normally unless the application team has measured it; the application team should not ask operations to treat a stale cache as always accurate.

### 8.2. Final decisions must bind to scope

A reference role assignment:

| Decision | Primary responsible role in this model | Collaborating party |
| --- | --- | --- |
| Key semantics and business value ranges | Application team | Operations when affecting load/resources |
| Granting permissions and environment network scope | Operations/platform | Application team declaring needs and verifying |
| Enabling a Spring Cloud Kubernetes feature in a service | Application team | Platform confirming capabilities/permissions to supply |
| Releasing a shared controller | Controller operating unit | Affected application teams |
| Releasing the service image | Designated service owner | Operations or deployment tooling |
| Coordinating multi-component incidents | Designated incident commander | Component owners based on evidence |

This assigns accountability for outcomes, without forcing a manual approval ticket for every config edit. CI validation, policies, and self-service platforms can enforce agreed limits.

In emergencies, know who can halt promotions, who can change data or sever a notification path, and who confirms service recovery. Never let two people edit two sources for the same key simultaneously without tracking.

## 9. A Verifiable Operational Contract

### 9.1. Minimum contents

A service should provide a release-tied description covering:

- Which Kubernetes features the application genuinely uses.
- Config sources, schemas, revisions, and application rules per key group.
- Required identities/permissions and namespace scope.
- Call paths, timeouts, retries, and behavior when dependencies fail.
- Measured probes, startup, shutdown, and resource needs.
- Diagnostic signals that never leak Secrets.
- Rollout stop conditions, recovery, and post-recovery verification.
- Service owner, platform owner, and shared-component contacts.

That documentation should travel alongside the verified image/config rather than living only in an outdated chat thread when architecture evolves.

### 9.2. Example contract for catalog-api

The following YAML is a **contract document template**, not a Kubernetes resource or Spring property set to apply directly:

```yaml
contractVersion: "2"
service: catalog-api

owners:
  application: catalog-team
  platform: runtime-team
  configurationWatcher: runtime-team

communication:
  inventory:
    path: service-dns
    serviceName: inventory
    namespace: catalog-prod
    requestSemantics: read-only
    retryPolicyReference: inventory-read-policy-v2

configuration:
  delivery: mounted-files
  source: catalog-runtime
  schema: catalog-config-v2
  observation: applied-revision-per-pod
  fields:
    catalog.search.max-results:
      owner: catalog-team
      range: "1..1000"
      apply: application-defined-dynamic-policy
      invalidCandidate: reject-and-report
    catalog.inventory.read-timeout:
      owner: catalog-team
      apply: rolling-restart

secrets:
  credentialReference: inventory-client
  apply: rolling-restart
  rotationPlanReference: inventory-rotation-v2

health:
  readinessMeaning: core-requests-can-be-served
  livenessMeaning: process-can-recover-by-restart

changes:
  applicationReleaseOwner: catalog-team
  platformControllerReleaseOwner: runtime-team
  rollbackPlanReference: catalog-rollback-v2
```

Referenced document names illustrate what teams must create/finalize, not pre-existing resources.

The contract chooses mounts and Service DNS for this example. If the app has no other Kubernetes API needs, you can avoid granting API tokens/permissions to the application Pod itself. Watcher has its own identity and permissions for its work.

The application team still must implement the bridge between update signals and policy application, including parsing, validation, and revision reporting. A contract template does not make `SearchPolicyStore` in section 5 subscribe to Spring events automatically.

### 9.3. Lock down application output signals

Example non-sensitive signal:

```json
{
  "service": "catalog-api",
  "releaseId": "release-candidate-17",
  "podUid": "pod-uid",
  "configSchema": "catalog-config-v2",
  "appliedRevision": "r42",
  "lastAttemptedRevision": "r43",
  "lastApplyResult": "REJECTED",
  "reasonCode": "MAX_RESULTS_OUT_OF_RANGE"
}
```

This is an application-designed observability interface. A case like the above indicates `r43` was attempted while `r42` remains the version accepted by the app per the example policy.

Never put credential values or full configurations into outputs. Protected logs/endpoints can carry revisions; when exporting metrics, control label cardinality.

Operations collects and displays signals. The application team is responsible for ensuring signals reflect actual state, rather than returning a revision copied from a desired Deployment annotation.

## 10. Change Workflow from Request to Confirmation

### 10.1. Before the change

Lock down five questions:

1. Is data changing within supported bounds, or changing schema/behavior?
2. Does it impact one service or a shared component?
3. Is the change applied via refresh, resource replacement, or rollout?
4. Which request/revision confirms success and within how long?
5. Can the previous state still be restored?

If a change exceeds bounds supported by the application, an application/contract update is required. Having permission to edit a ConfigMap is not proof that any value can be safely injected.

### 10.2. During execution

| Stage | Application team supplies | Operations executes/observes |
| --- | --- | --- |
| Preparation | Image/schema and compatibility | Environment, permissions, sources, and resources ready |
| Canary subset | Business checks and failure criteria | Isolated traffic/source/controller scope |
| Application | Logic handling new version and status signals | Chosen config release, refresh, or rollout |
| Confirmation | Correct processing outcomes, not just management endpoint 200 | Target Pods, health, errors, and latency within limits |
| Recovery | Usable prior image/config combination | Restore required resources and routing |

If a shared source affects multiple apps, the receiver list must be included in change scope. A "ConfigMap-only edit" can have wider blast radius than a single-service image release.

### 10.3. During rollback

Rollback must account for independent components: image, ConfigMap/Secret references, source data, RBAC, Service/routing, and controllers.

Deployment rollback only restores the revision's Pod template; it does not automatically restore ConfigMap/Secret contents or target system state. See [Rolling Back a Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#rolling-back-a-deployment).

Therefore:

- The application team confirms the old version can still read required data/config.
- Operations preserves and can redeploy the known-good reference set.
- Both sides confirm business requests recover, not merely that rollout completed.
- For Secrets, verify corresponding credentials remain accepted by target systems.

## 11. Three Concrete Coordination Scenarios

### 11.1. New ConfigMap exceeds business limits

Suppose operations releases r43 with `max-results=10000`, while the contract only supports up to 1000.

Appropriate handling sequence:

1. The app rejects the candidate per its implemented mechanism and emits a clear reason code.
2. The dashboard shows each Pod still applying r42 while having attempted r43.
3. The change executor restores data within the valid range.
4. The application team inspects results, confirming no processing path used invalid data.
5. Both sides add release-pipeline validation to catch similar errors early.

If the business genuinely needs 10000, evaluate pagination, load limits, and downstream impact. Operations can supply metrics/resources; changing semantics and limits still requires application design.

### 11.2. Watcher sends notifications yet some Pods stay stale

Do not assign work based solely on "controller succeeded" and stop there.

Operations checks sources, namespaces, app mappings, discovery, management ports/paths, and delivery results to each instance. The application team checks source re-reads, validation, bean lifecycles, and revision signals.

Classify Pods:

| State | Primary investigation direction |
| --- | --- |
| Notification not received | Investigate Watcher/discovery/network path |
| Received yet failed reading source | Jointly check permissions, loading path, and app errors |
| Read yet rejected data | Investigate schema/values against contract |
| New Environment yet stale resources | Investigate lifecycle and application logic inside the app |
| Applied yet requests still wrong | Check business paths, caches, or whether wrong Pod is being observed |

Conclude once serving Pods reach the desired state or have been isolated/recovered per procedure. Never use one call through a Service as proof all replicas updated.

### 11.3. After upgrade, the app calls the API and gets 403

Logs show a read request for a resource the current Role does not grant.

The application team provides version/client, enabled features, and required resource/verb/namespace. Operations reconciles identity and bindings, confirming whether that permission fits environment scope.

If a new dependency enabled an unneeded feature, the fix may be disabling/removing the feature rather than widening permissions. If the feature is needed, update permissions alongside the contract and re-verify.

Never treat 403 as a reason to grant cluster-wide permissions; nor treat an unchanged manifest as proof an application's API needs stayed identical after an upgrade.

## 12. Short Sample Architecture Decision

### Hypothetical context

`catalog-api` calls `inventory`, needing only a stable Service target. One search policy group needs fast updates; client timeouts and credentials change with deployments. The platform already provides file-based config delivery and operates Watcher.

### Decision

- Call inventory via Service DNS since there is no metadata-based Pod selection requirement.
- Do not add DiscoveryClient and POD LoadBalancer to the application for current needs.
- Deliver config via files with schemas/revisions, separating dynamic keys from startup keys.
- Use Watcher only for the policy source explicitly mapped to `catalog-api`.
- The application team implements and verifies the policy application path; the controller does not replace validation.
- Secrets are delivered via the platform channel; credentials/clients change via agreed rollout and rotation procedures.
- Separate Watcher's identity/permissions from the application Pod.

### Responsibilities and consequences

The application team owns schemas, limits, the policy-application adapter, revision signals, probe semantics, and rollback compatibility. Operations owns environment sources, controller identity, networking, deployments, and signal collection.

Both sides agree on convergence deadlines, catch-up update mechanisms if notifications are missed, retained fallback data scope, and change stop criteria. When restartless credential updates or metadata-based routing become necessary, revisit the decision rather than silently flipping features in a configuration layer.

This decision reflects the hypothetical context, not a mandatory template for every Spring application on Kubernetes.

## 13. Verifying Responsibilities with Tests

| Test | What the app must prove | What the platform must prove |
| --- | --- | --- |
| Valid configuration | Correct business behavior and revision | Data reaches the right scope |
| Wrong type/out-of-range config | Clear error, contract-compliant reaction | Detected, expansion halted, and recoverable |
| Missing source permissions | Error naming relevant resource/namespace | Grants/verifies exact identity and scoped permissions |
| One Pod misses an update | Stale state is observable | Detection and catch-up/isolation path exists |
| API unreachable | Declared startup/runtime behavior | API path recovers and convergence is observed |
| One backend unready/stopped | Appropriate timeouts/errors and in-flight handling | Endpoints and replicas scheduled per design |
| Secret rotation | Real requests succeed with new credentials | Provisioned, distributed, and revoked on milestone |
| Roll back to prior release | Old combination remains usable | Artifacts/sources/permissions remain deployable |

Platform tests and application code tests can be automated at different layers. Before certifying a shared capability, integration tests on the real path—including failure and recovery—are still required.

If a team cannot describe the evidence for a task it owns, that responsibility is either too vague or lacks an observability interface.

## 14. Signs of Unclear Responsibility Division

| Symptom | What to fix in the design |
| --- | --- |
| Ops edits values without knowing limits | Add schemas, units, valid ranges, and value owners |
| Dev says "refresh is enabled" without knowing which beans update | Publish lifecycle, scope, and verification checks |
| Both pipeline and app edit the same source | Lock down control owner and coordination mechanism |
| Every error is handled by restarting | Add observability and root-cause classification |
| Retries increased at multiple layers | Lock down total budget and idempotency |
| Shared Watcher has no receiver inventory | Manage source-to-app mappings and change scope |
| Infra dashboard exists without knowing if business logic works | Add request and application-state signals |
| App logs exist without knowing which Pod/image | Add release/Pod metadata and collection paths |
| Rollback reports done yet service still fails | Manage combined image, sources, permissions, and credentials |

Avoid turning responsibility division into finger-pointing. A single symptom often crosses multiple layers, yet each layer can still supply concrete evidence and actions.

## 15. Criteria for an Adequate Responsibility Decision

A sufficiently clear design must answer:

- Which Spring Cloud Kubernetes features does the application genuinely need?
- Who defines schemas, who sets values, and who distributes them?
- Which identities do Pods/controllers use and where do they need permissions?
- Which configs arrive via refresh and which arrive via rollout?
- What does the app do when data is invalid, sources vanish, or instances change?
- Who defines probe semantics and who configures Kubernetes reactions?
- Which signals prove new data took effect on each Pod?
- Who coordinates when a change impacts multiple services?
- Which resources are involved in recovery and how is it verified?
- When adding features or upgrading versions, which contracts must be reviewed?

Responsibility division works when each side delivers a capability with explicit inputs, limits, and verifiable outputs. At the boundary between application code and Kubernetes, tested contracts allow the system to change and recover intentionally.
