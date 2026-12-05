# Design, Security, and Operational Checklist

In the **Architecture Decisions** chapter of the Spring Cloud Kubernetes (`SPRING_CLOUD_KUBERNETES`) module, this lesson provides a checklist before putting a Kubernetes-integrated Spring application into production or modifying a running design.

The scope covers DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, Configuration Watcher, RBAC permissions, and Pod health. The goal is to prove each feature is necessary, granted the right permissions, and exhibits known behavior during updates or incidents.

A manifest accepted by the API server does not prove the application operates properly. A Ready Pod also does not prove it uses the right configuration, calls the right backend, or can roll back.

After this lesson, you should be able to:

- Turn an architectural requirement into verifiable criteria.
- Evaluate required permissions and permissions that must be denied per component.
- Distinguish resource updates, configuration ingestion, and business behavior changes.
- Verify recoverability, observability, and rollback for both the application and controllers.
- Record unverified items instead of marking completion by gut feel.

## 1. How to Use the Checklist

Apply this checklist when creating a new application, changing starters/BOM, expanding namespaces, adding controllers, changing configuration update mechanisms, or modifying access permissions.

For each item, record at least:

| Field | Content |
| --- | --- |
| Item ID | For example `TK01`, `RB03`, `VH02` |
| Scope | Application, controller, namespace, and version under review |
| Owner | Person or team responsible for resolution |
| Result | `PASS`, `FAIL`, `NOT_RUN`, or `N/A` |
| Evidence | Effective manifests, dependency graph, tests, logs, or redacted metrics |
| Remaining work | Changes needed and re-verification criteria |

Evaluation rules:

- `PASS`: evidence exists matching the exact scope and version under review.
- `FAIL`: behavior violates requirements or permissions exceed scope.
- `NOT_RUN`: check has not been executed or evidence is insufficient.
- `N/A`: feature is not selected; record why and confirm it is not accidentally enabled.

Never use `N/A` for an active feature when you simply do not know how to test it. Tables in this lesson are templates for learners to apply, not verification output for a specific system.

Separate three recurring questions:

```text
Has the Kubernetes resource changed?
→ Has the application process observed the change?
→ Has business behavior adopted the new state?
```

Each question requires its own evidence, especially for dynamic configuration and instance lists.

## 2. Checking Design and Genuinely Needed Features

- [ ] **TK01 — Every feature has a requirement.** Document why DiscoveryClient, LoadBalancer, Config PropertySource, Watcher, or leader election is needed. A call path needing only Service DNS does not create a need to read the Kubernetes API.
- [ ] **TK02 — Data-path and control-path diagrams exist.** Show callers, target Services/Pods, API-reading processes, config sources, and where refreshes originate. Do not draw only business HTTP flows and omit controllers.
- [ ] **TK03 — Namespace and tenant scope are explicit.** List readable namespaces, Service naming rules, filter labels, and handling of duplicate Service IDs. Do not default to `all-namespaces`.
- [ ] **TK04 — Shared components have owners.** If using Discovery Server, Configuration Watcher, or a broker for Spring Cloud Bus, record their operating team, upgrade path, and error budget.
- [ ] **TK05 — Choices and consequences are recorded.** An ADR explains selection criteria, revisit criteria, and unverified assumptions.

Feature inventory tables should be concrete enough to derive permissions:

| Feature | Executing process | Data or endpoints requiring access |
| --- | --- | --- |
| Direct discovery | Consumer application | Services and endpoint resources used by implementation |
| HTTP discovery | Discovery Server reads API; consumer calls HTTP | Server catalog and backend addresses |
| ConfigMap via file mount | Kubelet mounts; app reads files | File paths and container permissions |
| ConfigMap via API | Client inside application | ConfigMaps in exact source and namespace |
| Watcher HTTP refresh | Controller and target application | Watched resources, discovery, and refresh endpoint |
| Leader election | Candidates joining coordination | Lock resource and resources required by implementation |

This table does not replace inspecting the implementation. It helps catch permissions added without a corresponding feature.

## 3. Checking Versions and Dependencies

- [ ] **PB01 — Full version set is locked.** Record Spring Boot, Spring Cloud BOM, Spring Cloud Kubernetes, JDK, build tools, and the actually resolved Kubernetes client.
- [ ] **PB02 — Do not mix the two starter families.** Verify only the Fabric8 or Kubernetes Java Client family is used as designed. Do not add `-all` starters to patch an unexplained missing-bean error.
- [ ] **PB03 — No overlooked version overrides.** Inspect the effective build and dependency graph with the same profiles/flags as CI; check for other dependencies or BOMs overriding versions.
- [ ] **PB04 — APIs and support lifecycles are reviewed.** Cross-check Boot/Cloud, matching branch documentation, client/cluster versions, and APIs used in discovery, config, or leader election. `Stable` does not mean maintained indefinitely.

Fabric8 and Kubernetes Java Client starters must not be mixed per Spring Cloud Kubernetes guidance. [Starters](https://docs.spring.io/spring-cloud-kubernetes/reference/5.0/getting-started.html)

Check project generations at [Spring Generations](https://spring.io/projects/generations/) and verify the exact BOM; do not infer compatibility merely because version numbers look close.

For controllers deployed with separate images, record the real image version. Updating the Cloud BOM in an application does not automatically update Discovery Server or Watcher images.

## 4. Checking Discovery and Target Selection

- [ ] **DV01 — Know exactly who resolves and selects backends.** Distinguish a standard HTTP client over DNS, DiscoveryClient returning lists, and a LoadBalancer-integrated HTTP client. Check qualifiers/beans so the wrong client is not used.
- [ ] **DV02 — Instance lists match scope.** Cross-check namespace, Service labels, Service ID, endpoint readiness, host, port, and secure attributes against Kubernetes data.
- [ ] **DV03 — Multiple slices and multiple ports are tested.** Do not take only the first slice or arbitrarily pair Pod IPs with Service ports; check deduplication, address families, and primary port.
- [ ] **DV04 — Know where caches sit.** Record discovery sync mechanisms, additional caches, and LoadBalancer caching; measure add/remove instance latency during workload changes.
- [ ] **DV05 — Timeout and retry budgets exist.** Test zero instances, unreachable backends, and timeouts. Map retries across caller, LoadBalancer, mesh, or gateway to avoid multiplying attempts.
- [ ] **DV06 — Business network path is tested.** When using Discovery Server or external callers, reaching the catalog is not enough; callers must connect to returned instance addresses.

EndpointSlices can split a Service's backends across multiple objects and carry duplicate endpoints during transitions; consumers must aggregate the endpoint set properly. [EndpointSlices — Kubernetes](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)

With Spring Cloud Kubernetes's own LoadBalancer starter, check `POD` vs. `SERVICE` mode. With generic LoadBalancer using DiscoveryClient, inspect the real supplier; do not set a property from another starter and assume the path changed. [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html)

**Good evidence:** input URI, selected instance, responding Pod, and log-correlating request ID. One HTTP 200 does not prove namespace filtering, ports, or readiness work properly.

## 5. Checking Configuration Sources and Lifecycle

- [ ] **CH01 — Every critical property has a clear source.** Record packaged files, profiles, env vars, mounted files, API PropertySources, or startup arguments. Verify which overrides which.
- [ ] **CH02 — Required configuration is validated at startup.** Test missing sources, missing keys, wrong types, and out-of-range values. When reading via API, have explicit fail-fast and bounded retry decisions.
- [ ] **CH03 — Data delivery matches update expectations.** Distinguish `env/envFrom`, file volumes, `subPath`, and API reads; verify the chosen method's behavior.
- [ ] **CH04 — Each property group has an application strategy.** Identify which properties refresh, which need bean/resource recreation, and which require process rollout.
- [ ] **CH05 — Non-sensitive configuration version identifiers exist.** Effective revisions per Pod can be verified without exposing Secrets or the entire Environment.
- [ ] **CH06 — Rollback pairs configuration and artifacts properly.** Record image version, ConfigMap name/version, and matching Secret reference; do not rely solely on Deployment revisions.

Kubernetes does not update environment variables of running processes when a ConfigMap changes. Volumes sync via kubelet's mechanism; `subPath` mounts do not receive updates like standard volumes. [ConfigMaps — Kubernetes](https://kubernetes.io/docs/concepts/configuration/configmap/)

A changed file does not prove Spring updated beans. Similarly, a successful HTTP refresh does not prove HTTP connectors, connection pools, or immutable beans recreated cleanly.

Decision tables should bind to each property group:

| Property group | What to verify |
| --- | --- |
| Display text or feature flags | New requests observe new values via chosen update mechanism |
| HTTP client timeouts | Client is actually reconfigured, not just Environment updated |
| Database credentials | New connections use new credentials; old pools handled as planned |
| Ports, bind addresses, or startup platform config | Does the process need to restart? |
| Config import sources and read permissions | Established before needing to read that source |

If using `spring.cloud.kubernetes.config.fail-fast`, verify its meaning and retry conditions for your version. It does not replace validation for business properties or file sources. [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html)

## 6. Checking Secrets and Sensitive Data

- [ ] **BM01 — Secrets are classified properly.** Never put credentials, private keys, or tokens in ConfigMaps, annotations, URLs, or sample manifests containing real values. Base64 is not security encryption.
- [ ] **BM02 — API Secret reading has explicit justification.** In a mounted-file-only design, do not grant `list/watch secrets` to the app merely because that Secret is attached to the Pod.
- [ ] **BM03 — Read paths and file permissions are tested.** Confirm keys, import paths, container user read permissions, and behavior when required Secrets are missing; never print Secret contents as evidence.
- [ ] **BM04 — Rotation tests exist.** Test new credentials, existing connections/pools, old-credential overlap windows, and recovery if transition fails.
- [ ] **BM05 — Observability leaks are checked.** Audit startup/error logs, stack traces, debug configs, Actuator, discovery metadata, and support bundles; verify masking in practice.

Kubernetes Secrets must be protected in both access controls and storage layers; apps cannot rely on resource type names alone to assume data is fully protected. [Good Practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/)

Permission to list Secrets can expose data across many Secrets in a namespace. Choose API or volume based on concrete needs and permission scope, rather than granting broad permissions to silence a config error. [Secrets — Kubernetes](https://kubernetes.io/docs/concepts/configuration/secret/)

**Appropriate evidence:** source names, shareable version metadata, validation status, and business authentication outcomes. Never dump Secrets, tokens, or custom password hashes as public version identifiers.

## 7. Checking Identity and RBAC

- [ ] **RB01 — Identify the Pod's real ServiceAccount.** Inspect running Pods; do not infer app permissions from an admin account running `kubectl`.
- [ ] **RB02 — Every permission maps to an operation.** List API group, resource, verb, namespace, and which process needs it. Include controller read permissions and lock write permissions if using leader election.
- [ ] **RB03 — Both allowed and denied checks exist.** Do not only test that discovery works; confirm reading Secrets, writing workloads, or accessing other namespaces is denied when unnecessary.
- [ ] **RB04 — Separate application and controller identities.** RoleBindings for Watcher or Discovery Server must not automatically grant permissions to the application and vice versa.
- [ ] **RB05 — Understand `resourceNames` and filter limits.** Check whether clients use named `get` or `list/watch`; label filters do not narrow granted RBAC permissions.
- [ ] **RB06 — Tokens are provisioned only as needed.** Inventory default tokens, projected tokens, or workload identities in use; disable default mounting only after confirming remaining features do not need it.

RBAC uses exact API groups and namespaces. EndpointSlices belong to `discovery.k8s.io`; ConfigMaps/Secrets belong to the core API. `get` does not implicitly grant `list/watch`. [RBAC Authorization — Kubernetes](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)

Ability to read a mounted Secret does not mean the application's ServiceAccount should have API permissions to read Secrets. Conversely, lacking a default API token does not prove HTTP discovery or refresh connections are secured. [Service Accounts — Kubernetes](https://kubernetes.io/docs/concepts/security/service-accounts/)

A permission matrix helps spot over-provisioning:

| Identity | May need | Does not automatically follow from that need |
| --- | --- | --- |
| App calling only Service DNS | Connectivity to the service | List all Services/Secrets |
| Direct discovery consumer | Scoped read/watch of discovery resources | Update/delete Deployments |
| App reading only mounted Secrets | File read permissions inside container | List Secrets via API |
| Watcher monitoring ConfigMaps | Read sources and notify targets | Watch every Secret in the cluster |
| Leader election candidate | Permissions of chosen lock implementation | Cluster-wide admin permissions |

If an exception is needed, document exact permissions, rationale, owner, and review date.

## 8. Checking Networking, TLS, Management Endpoints, and Containers

- [ ] **AT01 — TLS and identities are verified.** Verify CAs, hostnames, certificate expirations, and authentication for API server, HTTP discovery, brokers, and management endpoints; never disable TLS verification as a permanent fix.
- [ ] **AT02 — Connectivity matrix exists.** Cover DNS, API or Discovery Server, business backends, Watcher to Actuator, and brokers if used.
- [ ] **AT03 — Actuator is exposed and secured per need.** Check exposure, authentication, authorization, port/path, and POST handling; never expose `*` or disable all security just to clear a 403 on refresh.
- [ ] **AT04 — Network policies are effectively enforced.** Verify the CNI enforces policies and test both allowed and blocked paths. An accepted NetworkPolicy file does not prove enforcement.
- [ ] **AT05 — Image runs under chosen container policies.** Test non-root users, privilege escalation restrictions, capabilities, seccomp, filesystems, and writable temp volumes required by the environment.

NetworkPolicy does not provide per-URL or per-Service-ID HTTP authorization. Controlling who calls `/actuator/refresh` or views the discovery catalog still requires appropriate mechanisms. [Network Policies — Kubernetes](https://kubernetes.io/docs/concepts/services-networking/network-policies/)

With read-only filesystems or non-root users, run the real image to prove the JVM has needed write paths and can read Secrets. Do not merely check that hardening fields exist in manifests. [Security Checklist — Kubernetes](https://kubernetes.io/docs/concepts/security/security-checklist/)

For management APIs, also check data masking, that error responses do not leak configs, and that only authorized callers can mutate state. Exposure and access control are separate configuration layers.

## 9. Checking Configuration Watcher if Selected

- [ ] **WT01 — Watched sources are intentional.** Verify namespaces, source labels, names or app mappings, and controller permissions for the exact version.
- [ ] **WT02 — One clear notification mechanism is chosen.** If HTTP, check discovery, Actuator port/path, and endpoint protection; if Bus, check broker, identities, and subscriber scope.
- [ ] **WT03 — Effective state is verified per instance.** After changing a non-sensitive value, verify effective revision and business requests on every replica supposed to receive it.
- [ ] **WT04 — Mounted data delay is accounted for.** Confirm files hold new values before evaluating refresh; do not treat one fixed delay as a universal cluster guarantee.
- [ ] **WT05 — Duplicate or missed event behavior is known.** Test controller restarts, rapid consecutive edits, and refresh call failures. Do not assume every intermediate edit applies exactly once.
- [ ] **WT06 — HA scope and side effects are reviewed.** With multiple controller replicas, confirm HA coordination is actually supported and enabled; do not equate replica count with automatic coordination.

Configuration Watcher supports HTTP notifications or Spring Cloud Bus. Source-selection labels, Secret watching, and Actuator paths have specific conditions; check version-matched reference docs. [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/5.0/spring-cloud-kubernetes-configuration-watcher.html)

With HTTP, calling a Service may hit only one replica. Proof of cluster-wide updates requires checking target instances; calling the Service once and seeing the new value does not prove all replicas updated.

With Bus, Kubernetes namespace boundaries may not match broker subscriber sets. Inventory event receivers and broker connection permissions.

If a deployment uses only versioned configuration and rollouts, you may mark the Watcher section `N/A` after confirming no controller, refresh endpoint, or unintended dynamic-update auto-configuration is present.

## 10. Checking Probes, Resources, and Pod Lifecycles

- [ ] **SK01 — Liveness reflects process vitality.** Do not bundle every database, cache, or Kubernetes API into liveness merely because aggregate health is convenient.
- [ ] **SK02 — Readiness has explicit serving semantics.** Know why an instance leaves traffic rotation; evaluate impact when all replicas share one external dependency.
- [ ] **SK03 — Startup has a measurement-backed budget.** Include config loading, retries, cache warmup, and startup tasks; raising probe budgets will not cure a 403 or invalid config type.
- [ ] **SK04 — Probe port, path, and security match.** Test the kubelet-to-Pod path; health on a separate management port may not reflect the business port.
- [ ] **SK05 — Requests/limits match JVM and load.** Account for heap plus off-heap memory, threads, direct buffers, CPU throttling, and startup under real resource constraints.
- [ ] **SK06 — Process termination is bounded.** Test graceful shutdown, in-flight requests, connection pools, endpoint removal, and client lag in dropping old Pods.
- [ ] **SK07 — Singleton tasks have a separate mechanism if needed.** If using leader election, define implementation, locks, roles, revocation, and side-effect protection; healthy followers must not appear failed just for not being leader.

Minimal health-group config example for a Boot app supporting Kubernetes probes:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      show-details: never
      probes:
        enabled: true
        add-additional-paths: true
      group:
        liveness:
          include: livenessState
        readiness:
          include: readinessState
```

This example does not automatically verify business conditions for every application. It clarifies splitting the two groups and exposing `/livez` and `/readyz` on the application port; verify alongside the real security chain and Pod spec. [Kubernetes Probes — Spring Boot](https://docs.spring.io/spring-boot/4.0/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes)

Readiness failures do not directly restart containers. When restarts climb, inspect liveness/startup Events, prior logs, exit codes, and termination reasons. `OOMKilled` points to a different investigation than a wrong probe path.

## 11. Checking Observability and Incident Handling

- [ ] **VH01 — Operational targets and budgets exist.** Lock down business call latency, acceptable error rates, instance/config update latency, and recovery time aligned with requirements.
- [ ] **VH02 — Processes are traceable.** Logs include Pod/UID or equivalent correlation, non-sensitive image/config revisions, and correlation IDs where needed.
- [ ] **VH03 — Signals exist for failures at each layer.** Observe API errors, startup list/watch or cache failures, empty instance lists, refresh failures, revision skew across replicas, restarts, and backend call latency.
- [ ] **VH04 — Executable runbooks exist.** From an alert, on-call responders know how to check context, Pod/container, Events, current and previous logs, identities, and dependency states.
- [ ] **VH05 — Alerts have owners and actions.** Distinguish lookup failures, missing backends, and backend errors; avoid defaulting to restarting everything.

Metrics require measurement samples and context. "No error logs" does not prove a controller is watching or an application is using new data.

Keep request IDs in logs/tracing where appropriate; avoid turning unbounded request IDs, Pod UIDs, or constantly changing revisions into high-cardinality metric labels.

Runbooks should separate investigation chains:

```text
Business call fails
→ Does DNS/discovery have the right data?
→ Which host/port did the client select?
→ Are the network path and backend serving?

Configuration has not changed behavior
→ Did the resource change?
→ Did the file/API source update?
→ Did notification/refresh/rollout happen?
→ Which revision is each instance using?
```

Never treat an `UP` health response from Discovery Server or Watcher as sole proof of data freshness and completeness.

## 12. Checking Deployment and Rollback

- [ ] **TKH01 — Artifacts are uniquely identifiable.** Record image digests or immutable artifact IDs, dependency graphs, and effective deployment configs.
- [ ] **TKH02 — Partial-upgrade compatibility is planned.** Test new apps against older controllers/clients within supported bounds; manage server and Watcher images separately.
- [ ] **TKH03 — Rollout capacity exists.** Verify replica counts, update strategy, surge resources, startup time, and availability limits during Pod replacement.
- [ ] **TKH04 — Disruption scope is understood.** PDBs can help limit voluntary disruptions via appropriate evictions; do not treat them as protection against all outages or a replacement for rollout settings.
- [ ] **TKH05 — Rollback restores the full required state set.** Include images, referenced ConfigMaps/Secrets, data schema compatibility, and related controllers.
- [ ] **TKH06 — Canary stop criteria exist.** Base gates on errors, latency, discovery/config data, and permissions; never rely solely on rollout completion status.

Deployment revisions primarily track the Pod template. `rollout undo` does not automatically revert contents of mutable ConfigMaps/Secrets referenced outside the template. [Deployments — Kubernetes](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)

PDBs do not prevent all involuntary disruptions and are not Deployment update controls. Evaluate rollouts, evictions, and node loss separately. [Disruptions — Kubernetes](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)

For revoked credentials, a rollback plan cannot simply restore an old Secret name and assume those credentials remain valid.

## 13. Gathering a Minimal Evidence Bundle

The following commands illustrate inspecting an application in a test environment. Replace context, namespace, and Pod names with real values; results are not assumed to pass.

```powershell
$reviewContext = 'my-test-context'
$reviewNamespace = 'commerce'

kubectl --context $reviewContext -n $reviewNamespace get pods -l app=orders -o wide
kubectl --context $reviewContext -n $reviewNamespace get service orders
kubectl --context $reviewContext -n $reviewNamespace get endpointslices -l kubernetes.io/service-name=orders

# Replace with the Pod name just observed.
$reviewPodName = 'orders-7c8d9f6b5d-abcde'
$reviewPod = kubectl --context $reviewContext -n $reviewNamespace get pod $reviewPodName -o json | ConvertFrom-Json
$reviewPod.metadata.uid
$reviewPod.spec.serviceAccountName
$reviewPod.status.containerStatuses |
    Select-Object name, restartCount, state, lastState
```

Check permissions using the real ServiceAccount:

```powershell
$reviewIdentity = "system:serviceaccount:" + $reviewNamespace + ":" + $reviewPod.spec.serviceAccountName

# Example required permissions if the app reads EndpointSlices directly.
kubectl --context $reviewContext auth can-i list services -n $reviewNamespace --as=$reviewIdentity
kubectl --context $reviewContext auth can-i list endpointslices.discovery.k8s.io -n $reviewNamespace --as=$reviewIdentity
kubectl --context $reviewContext auth can-i watch endpointslices.discovery.k8s.io -n $reviewNamespace --as=$reviewIdentity

# Example permissions that must NOT exist in a design with only discovery and mounted file reads.
kubectl --context $reviewContext auth can-i list secrets -n $reviewNamespace --as=$reviewIdentity
kubectl --context $reviewContext auth can-i delete pods -n $reviewNamespace --as=$reviewIdentity
kubectl --context $reviewContext auth can-i list services -n other-tenant --as=$reviewIdentity
```

The final three checks are expected to be denied within the design scope above. For other systems, document why expected results differ. Never widen permissions just to make every command return `yes`.

`--as` requires impersonation permissions for the caller. If impersonation is denied, the test has not verified the application's permissions.

When investigating startup/restarts:

```powershell
kubectl --context $reviewContext -n $reviewNamespace describe pod $reviewPodName
kubectl --context $reviewContext -n $reviewNamespace logs $reviewPodName -c app --timestamps --tail=200
kubectl --context $reviewContext -n $reviewNamespace logs $reviewPodName -c app --previous --timestamps --tail=200
kubectl --context $reviewContext -n $reviewNamespace rollout status deployment/orders --timeout=240s
```

Adjust container name `app` if different. Previous logs exist only when a prior container run occurred; once a Pod is replaced, use centralized logs keyed by old UID/timestamp.

Redact sensitive data before attaching evidence to tickets or reports. You never need to dump entire Secrets, Environments, or manifests with literal credentials to prove a check passed.

## 14. Test Matrix by Real-World Risk

Select rows matching enabled features and record outcomes:

| Scenario | What must be proved |
| --- | --- |
| Missing required configuration | Instance missing prerequisites stays out of rotation; errors identify relevant source/property |
| Wrong config type or value | Validation blocks invalid state before side effects |
| Wrong API permissions | Distinguishes 403 from missing resources; retries do not mask permanent errors |
| API temporarily unreachable | Startup, cache, and stale policy behave as agreed |
| Backend Pod unready or replaced | Client stops selecting target within measured budget |
| Backend has zero instances | Semantically clear errors and fallback; never silently switches to another tenant/Service |
| ConfigMap update | Resource, read source, and every replica are reconciled |
| Secret rotation | New credentials are actually used; old connections and rollback are clear |
| Partial refresh failure | Revision skew across replicas is detected and recovered cleanly |
| Controller restart or duplicate events | No update loops or unintended side effects |
| Rollout and rollback | Image, config, credentials, and data remain compatible |
| Leader loses leadership, if applicable | Stops accepting new work, handles in-flight work, and prevents duplicate side effects |

Do not inject every destructive test into production just to tick boxes. Use an appropriate test environment; in production, choose scoped observations or exercises governed by proper procedures.

Evaluate both cold start and warm-cached states. Discovery shadow tests only need to compare target-selection data; never replay side-effecting business transactions just to "compare two paths".

## 15. Example Review of a Concrete Design

Suppose `orders` has three replicas in `commerce`:

- Needs instance metadata from `inventory`, so it uses direct DiscoveryClient and Pod-mode LoadBalancer.
- ConfigMap `orders-runtime-r12` and Secret `orders-db-r4` are mounted as files.
- Config updates apply via versioned rollouts.
- Does not use Discovery Server, Watcher, or leader election.

Initial inventory conclusions:

| Group | Decision that must be reflected in deployment |
| --- | --- |
| Discovery | One client family; reads exact namespace and endpoint resources |
| Configuration | Valid import paths; clear validation and effective revision |
| Secret | App reads files; no API Secret list permissions added |
| Permissions | Only operations genuinely needed; negative tests for out-of-scope permissions |
| Watcher | `N/A` with rationale; no unintended refresh endpoint or controller |
| Rollback | Old image references matching valid config and credential set |

During a hypothetical review, the team discovers:

| Finding | Affected items | Remediation direction |
| --- | --- | --- |
| Liveness uses aggregate health including database | `SK01` | Split health groups and test database disruption |
| ServiceAccount bound to cluster-admin permissions | `RB02`, `RB03` | Narrow permissions; retest allowed and denied actions |
| Runbook records only "rollout undo" | `CH06`, `TKH05` | Record image/config/credential bundle and verify rollback |
| Only calls Service once to confirm revision | `CH05`, `VH03` | Reconcile per Pod using non-sensitive info |
| `/actuator/refresh` exposed despite no Watcher | `AT03`, `WT01` | Restrict endpoints to actual need and check access controls |

This illustrates linking findings to criteria, not a report from a live workload. After fixes, affected items remain `NOT_RUN` until re-verification evidence is gathered.

## 16. Finalizing Review Results

A short summary record should include:

```text
Scope:
  Applications, controllers, namespaces, artifacts, and configurations under review.

Selected features:
  List required features and reasons for N/A items.

Evidence:
  Dependency graph, permissions, discovery data, effective revisions,
  probes, and test results within scope.

Open items:
  Remaining FAIL and NOT_RUN items, owners, and resolution criteria.

Deployment conditions:
  Which items must pass before expanding rollout; which exceptions are accepted by owners.

Post-deployment monitoring:
  Metrics, observation window, on-call owner, and rollback triggers.
```

Never let percentage of checked boxes dictate the decision alone. A single item regarding Secret read permissions, target namespace selection, or rollback capability can outweigh many completed presentation items.

The checklist delivers value when every design decision leads to **accurate permissions, effective configuration, observable signals, and verified recovery**. When versions, scope, or deployment mechanisms change, re-review affected items rather than assuming old results still hold.
