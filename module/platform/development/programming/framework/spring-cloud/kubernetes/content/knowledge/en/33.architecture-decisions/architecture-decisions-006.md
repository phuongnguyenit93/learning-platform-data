# Trade-offs Between Integration Capabilities and Platform Coupling

## 1. The Architectural Problem to Decide

Spring Cloud Kubernetes helps Spring applications leverage Kubernetes information and services: finding instances via `DiscoveryClient`, loading ConfigMaps/Secrets, integrating Spring Cloud LoadBalancer, and receiving configuration change notifications from Configuration Watcher. Each capability can reduce integration effort while adding a contract with the deployment platform.

In the **Architecture Decisions** chapter of the **SPRING_CLOUD_KUBERNETES** module, the question to answer is: **which features provide enough benefit to accept the accompanying access permissions, failure modes, and operational responsibilities?**

Consider a retail system where the `orders` service calls `payments`, running in the `shop` namespace. The development team wants to use the same image locally and on the cluster. They also want to change certain business thresholds without re-releasing code. However, the operations team requires restricting Secret read permissions and needs to know how the system will react when the Kubernetes API is temporarily unreachable.

After this lesson, you should be able to:

- Distinguish integration over standard protocols from direct Kubernetes API integration.
- Choose discovery, load balancing, and configuration delivery mechanisms individually based on specific requirements.
- Explain the costs of dynamic refresh, RBAC, and heterogeneous state across replicas.
- Set boundaries so business logic does not depend on Kubernetes resources.
- Document the decision, revisit criteria, and alternative approaches in a short ADR.

This lesson focuses on decision-making. When implementing, select compatible Spring Boot, Spring Cloud release train, and Spring Cloud Kubernetes versions, manage dependencies via the appropriate BOM, and look up properties for the exact version in use.

## 2. Platform Coupling Lives Outside Dependencies Alone

An application that imports no Kubernetes libraries can still depend deeply on Service names, volume paths, and cluster rollout workflows. Conversely, an application using `DiscoveryClient` can still keep most of its business logic independent if integration is confined inside an adapter.

Coupling should be evaluated across multiple dimensions:

| Dimension | Example coupling | Cost when changing platforms |
| --- | --- | --- |
| Source code | Order logic directly reads labels, namespace, or Pod name | Modify and retest logic tied to Kubernetes metadata |
| Configuration | Service DNS URLs, config imported from Kubernetes | Provide equivalent sources and verify precedence |
| Access permissions | ServiceAccount needs to read ConfigMap, Service, or Secret | Design a new identity and authorization mechanism |
| Runtime | Startup must read API; discovery must refresh instance lists | Rework disconnect handling, caching, and recovery |
| Operations | Watcher, Actuator, NetworkPolicy, and refresh workflows | Replace controllers, notification channels, and failure diagnostics |
| Release | Configuration versions tied to Pod templates | Recreate config promotion and rollback mechanisms |

**Portability** is therefore not a binary yes-or-no attribute. Clarify whether you want to preserve business code, reuse the image, run across multi-provider Kubernetes clusters, or run even without Kubernetes.

For example, ConfigMap and Service are standard Kubernetes APIs, so they are usually easier to move between Kubernetes clusters than an integration tied to a vendor-specific managed service. Yet if the target is virtual machines, deployment still requires a replacement mechanism. This is architectural reasoning from chosen contracts, not a guarantee that platform migration is cost-free.

## 3. Three Integration Levels to Compare

| Level | Typical approach | Primary value | Costs to accept |
| --- | --- | --- | --- |
| A — Standard contracts | HTTP via Service DNS; env vars or config files; rollout updates | App knows little about the cluster; easy to run outside cluster | Limited topology querying; config changes usually need new Pods |
| B — Spring Cloud Kubernetes adapters | DiscoveryClient or API-based PropertySource as needed | Leverages Spring abstractions and cluster metadata | Adds dependencies, client config, RBAC, and integration tests |
| C — Operational component coordination | Configuration Watcher notifies apps to refresh | Can reduce time to apply certain changes without Pod restarts | Adds controller, management path, convergence tracking, and failed-update handling |

These levels can be combined. An application can use Service DNS for communication, mount config as files, and enable Watcher only for one refreshable property group. There is no need to push the entire system to the same integration level.

```mermaid
flowchart LR
    A[orders] -->|HTTP to Service name| B[payments Service]
    B --> C[ready payments Pods]
    D[ConfigMap and Secret] -->|volume or environment variable| A
    E[Kubernetes API] -.->|discovery or config via API if chosen| A
    E -.->|config events| F[Configuration Watcher if chosen]
    F -.->|refresh notification| A
```

The HTTP path serving transactions is the **data flow**. Discovery, loading config, and change notifications are **coordination** activities. The design must distinguish which coordination activity is a startup prerequisite and which merely updates state afterward.

## 4. Discovery: When Is DNS Enough?

### 4.1. When only a stable service address is needed

If `orders` only needs to call `payments` in namespace `shop`, an address like `http://payments.shop.svc:8080` can satisfy the requirement. With a standard `ClusterIP` Service, the client calls the Service name, and the cluster's network infrastructure routes the connection to an appropriate backend. An application making DNS/HTTP calls does not need `get` or `list` Service permissions just to do that. Distinguish this from a headless Service, where DNS can return backend addresses instead of a ClusterIP. See [Kubernetes Service](https://kubernetes.io/docs/concepts/services-networking/service/).

This choice still requires proper timeouts, error handling, and retry policies. A Service does not automatically guarantee safe retries for payment transactions. Nor should you assume every HTTP request splits evenly across Pods: network mechanisms typically decide per connection, and HTTP keep-alive or HTTP/2 can keep many requests on one connection.

### 4.2. When does DiscoveryClient add value?

DiscoveryClient is worth considering when a Spring component genuinely needs an instance list, metadata, or discovery filters. Spring Cloud Kubernetes provides implementations using a Kubernetes client or via DiscoveryServer. The abstraction lets callers use the Spring Cloud model, while the Kubernetes backend still governs actual data and behavior. Refer to [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Before choosing it, answer:

1. Which component consumes the instance list and why is a Service URL insufficient?
2. Is only the current namespace needed, or an explicit list of namespaces?
3. By what criteria are instances filtered, and if two namespaces have same-named Services, how is that handled?
4. When the API fails, how long can the app use existing data? Can fresh startups still succeed?
5. When a Pod becomes unready, how long until the client stops picking that instance?

Do not pull Pod names or infrastructure labels into business rules simply because discovery can return them. Metadata should serve only an infrastructure policy with an explicit purpose.

### 4.3. Spring Cloud LoadBalancer adds another decision point

Spring Cloud Kubernetes has `POD` and `SERVICE` load-balancing modes. With `POD`, instance selection relies on discovery; with `SERVICE`, selection targets a Kubernetes Service. This is a client library mechanism, distinct from a Kubernetes Service resource with `type: LoadBalancer`. See [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html).

A practical trade-off check:

- If you only need to call `payments`, start with Service DNS and measure connection behavior.
- If you need a client-side instance-selection policy, define the algorithm, metadata source, and stale-instance handling before adding LoadBalancer.
- If using the Service-targeting mode, verify its added value compared to calling Service DNS directly.

Adding the library does not automatically create canary routing, per-tenant routing, or business weighting. Those requirements need dedicated policies, dedicated tests, and comparison against splitting Services or using a platform routing component.

## 5. ConfigMap and Secret: Choose Data Delivery Before Refresh

Separate three questions: **how data enters the container, when Spring reads it, and whether objects actively serving requests pick up changes.**

| Config delivery method | What does a source change mean? | Architectural consequence |
| --- | --- | --- |
| Environment variables from ConfigMap/Secret | Environment of a running process does not update with the resource | Create new Pods to apply; release behavior is relatively explicit |
| Standard volume | Files projected from ConfigMap/Secret can update after a delay; `subPath` mounts do not receive such updates | File change does not mean Spring reloaded or beans were recreated |
| PropertySource via Kubernetes API | Loading behavior, precedence, and failure handling depend on integration config | App needs API permissions and connectivity; initial load does not imply dynamic refresh |

Kubernetes documents the update mechanics of [ConfigMap](https://kubernetes.io/docs/concepts/configuration/configmap/) and [Secret](https://kubernetes.io/docs/concepts/configuration/secret/). Spring Boot supports externalized config via files, env vars, and other sources; doing so does not automatically create a file-watching mechanism. See [Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).

With Spring Cloud's Kubernetes sources, control both import style and precedence. A value in an environment variable can continue overriding a value you just changed in the config source. Coexistence of legacy bootstrap and Config Data imports must also follow version support rather than stitching configs from disparate documents. Refer to [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html).

### 5.1. Classify by ability to change safely

| Property group | Examples | Application approach to evaluate |
| --- | --- | --- |
| Simple behavior, tolerates brief drift | Alert thresholds, display messages | Controlled refresh if the value-reading path already supports it |
| Values affecting open resources | Client endpoints, pool settings | Evaluate recreating clients/pools and handling in-flight requests |
| Compatibility-sensitive values | Payment processing modes, message formats | Versioned releases, compatibility testing, and rollback plans |
| Secrets needing rotation | Passwords or certificates | Coordinate issuing new credentials, switching connections, and revoking old ones |

Secrets help manage sensitive data in Kubernetes; base64 encoding of data fields is not security encryption. Secret read permissions and encryption at rest must be managed separately. Mounting a Secret avoids granting Secret API read permissions to the app itself if the app only reads provided files, though the process still accesses those file contents.

## 6. Configuration Watcher: Trading Restarts for an Update Protocol

Configuration Watcher monitors configured sources and sends notifications for apps to refresh, such as via HTTP to Actuator or via Spring Cloud Bus. In the HTTP approach, configure target discovery, watch scope, matching labels, and a reachable management path. Choosing Bus adds messaging infrastructure. With volume-mounted config, account for file-update latency. See [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Consider changing `alert.threshold` from `100` to `120` across three replicas:

```text
T0: Configuration source is updated.
T1: Watcher receives the change.
T2: Replica A reads the new config and applies it successfully.
T3: Replica B has not seen the new file yet or has not finished processing the notification.
T4: Replica C did not receive the notification due to a management path error.
T5: The system must identify which replicas still use the old version.
```

These milestones are an illustrative design scenario. They show why a successful refresh notification does not prove the whole system shifted to the same state.

If a bean supports `@RefreshScope`, refresh can invalidate cached target instances to recreate them on next use. That does not mean every singleton, connection pool, or resource can change safely. For instance, Spring Cloud documentation notes limits with `HikariDataSource`. See [Spring Cloud Context — Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html).

Before choosing Watcher, the team must agree on an update protocol:

1. **Version identity:** each change carries a non-secret version identifier; each replica reports the applied version.
2. **Value validation:** reject out-of-range configuration before serving. Startup validation does not prove the refresh path has the same guarantee.
3. **Convergence observability:** know how many replicas applied, how many are pending, and the maximum wait window.
4. **Failure handling:** have a way to resend or reconcile state; re-applying the same version must behave deterministically.
5. **Rollback:** keep old config sources and know how to return replicas to that version; verify resource recreation if needed.

If strict simultaneous synchronization of a rule across all replicas is required before accepting transactions, standard refresh does not satisfy that condition. You then need a business-level version protocol or dedicated coordination mechanism. Rolling updates also have a multi-version window; the advantage of rollouts is clearer Pod lifecycle management, not simultaneous update guarantees.

A useful estimation model for **volume-based config reads** is:

```text
Approximate application time
  = change detection latency
  + wait time for file to reflect new data
  + notification delivery latency
  + loading and application time inside the app.
```

Components may overlap, so the formula is an analytical tool, not a framework timing guarantee. Measure from source update until all target replicas report the new version. Configured refresh delay is only a parameter, not proof of convergence.

## 7. RBAC: Access Permissions Are Part of the Price

| Choice | API permissions to consider for the app process |
| --- | --- |
| HTTP via Service DNS | No Service read permissions needed just to resolve DNS and call HTTP |
| Read mounted ConfigMap/Secret files | No API permissions needed to read those resources for file reads |
| Read config directly via API | Permissions on config sources matching operations the client actually uses |
| Direct discovery | Read permissions on discovery resources per chosen implementation and mode |
| External Watcher | Watcher has its own identity/permissions; app may still need permissions if it reloads via API |

For discovery, you may interact with Services, Endpoints or EndpointSlices, and Pod metadata depending on implementation. EndpointSlice belongs to the `discovery.k8s.io` API group, distinct from core group resources. Avoid copying a broad Role and assuming every entry is required for your app.

The example below illustrates **just one access contract**: an adapter directly reading the exact ConfigMap `orders-runtime` by name in namespace `shop`.

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-read-one-config
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-runtime"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-read-one-config
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: orders-runtime
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-read-one-config
```

The ServiceAccount in the example must exist and be assigned to the Pod. This Role is **not a complete manifest for every Spring Cloud Kubernetes client**. A client using informers or `list`/`watch` needs corresponding verbs; with `resourceNames`, list/watch requests must also include matching name filters. Verify client behavior before applying. See [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

You can verify this example's contract with the following commands in a practice environment:

```bash
kubectl auth can-i get configmap/orders-runtime -n shop --as=system:serviceaccount:shop:orders-runtime
kubectl auth can-i list configmaps -n shop --as=system:serviceaccount:shop:orders-runtime
kubectl auth can-i get secrets -n shop --as=system:serviceaccount:shop:orders-runtime
```

Expected outputs are `yes`, `no`, `no` respectively if no other bindings grant extra permissions. The person running these commands needs impersonation permissions to test with `--as`. For a volume-only approach, do not apply this Role/RoleBinding merely because it appears in an example.

Label filters in application code only decide which data the app wants to process. They do not narrow granted RBAC permissions. If Watcher is granted permission to read all Secrets in a namespace, filtering by label does not turn that into permission to read only one Secret.

## 8. Baseline Design Example: Service DNS and Versioned Config

Suppose `orders` requirements are:

- Accepts applying configuration in a rollout; restartless refresh is not needed yet.
- Calls `payments` through a stable address; per-Pod selection is not required yet.
- Uses the same image locally and on the cluster.

A reasonable baseline design is Service DNS for HTTP and a versioned ConfigMap for non-sensitive config:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-runtime-r1
  namespace: shop
immutable: true
data:
  application.yaml: |
    lesson:
      config-version: "r1"
    payments:
      base-url: "http://payments.shop.svc:8080"
```

In the Deployment, the app only needs to receive files via Spring Boot's externalized config. This is a **Pod template snippet to merge into an existing Deployment**, not a standalone deployment manifest:

```yaml
spec:
  template:
    spec:
      serviceAccountName: orders-runtime
      automountServiceAccountToken: false
      containers:
        - name: orders
          # Keep the image and container properties from the real Deployment.
          env:
            - name: SPRING_CONFIG_ADDITIONAL_LOCATION
              value: "file:/etc/orders/config/"
          volumeMounts:
            - name: app-config
              mountPath: /etc/orders/config
              readOnly: true
      volumes:
        - name: app-config
          configMap:
            name: orders-runtime-r1
```

Spring Boot reads `application.yaml` inside the specified directory at startup. The URL and `lesson.config-version` are application properties that must be explicitly bound/read; the framework does not auto-create a payment client from property names. When running locally, supply `payments.base-url` pointing to a test service via an equivalent config source.

Disabling token automounting fits the example because the process does not call the Kubernetes API. If adding an API client later, revisit identity, token provisioning, and RBAC. The ServiceAccount must still exist; the deployment actor holds permissions to create/update resources separate from the running process's permissions.

To advance to `r2`:

1. Create immutable ConfigMap `orders-runtime-r2` via the chosen release workflow.
2. Change the ConfigMap reference in the Pod template to `orders-runtime-r2`.
3. Monitor the rollout and the configuration versions active across replicas.
4. When rollback is needed, restore both the config reference and a compatible image version.

Changing the reference in the Pod template creates a Deployment change that rolls out. Editing a ConfigMap while keeping the same name does not automatically trigger a Deployment rollout when its content changes. For Secrets, never expose values in logs or version markers; define secret lifecycles and access permissions separately.

This design accepts creating new Pods to change config, in exchange for a clear link between each Pod and its provisioned configuration. Trade-offs remain: ensuring capacity during rollouts, managing older resource versions, and checking cross-replica compatibility.

## 9. Keep Boundaries So Adapters Remain Replaceable

Dependency direction should stay as follows:

```text
Order business logic
    -> PaymentGateway contract
        -> HTTP adapter
            -> base URL from config OR client using discovery
```

`PaymentGateway` accepts payment information and returns business results. It does not accept `namespace`, Service names, or Kubernetes client objects. The adapter decides whether to use a direct URL or Spring Cloud LoadBalancer.

Similarly, the business layer should receive validated configuration, such as `OrderPolicy`, rather than calling an API for ConfigMaps on every order. This rule helps:

- Test business logic without a cluster.
- Swap configuration sources without altering order-processing branches.
- Centralize failure policies, version transitions, and update observability.

Abstractions do not erase operational differences. Adapters may be swappable in source code, yet switching from discovery to a static URL still requires checking timeouts, backend selection, caching, and connection behavior. Lower replacement cost only pays off once the alternate path has been verified.

## 10. Pod Health and Failure Modes Must Inform the Decision

Do not turn coordination failures into mass restarts of processes that can still serve. Spring Boot provides health groups for liveness/readiness; liveness should not depend on external systems. Readiness should reflect the application's ability to serve, rather than mechanically adding every dependency. See [Spring Boot Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

For example, if `orders` already holds valid config and calls `payments` via Service, a temporary Watcher pause does not necessarily strip `orders` of its ability to handle current orders. Stale config-update status can be raised through a separate alert. Conversely, if a mandatory config required for safe serving is missing, failing startup or remaining unready can be the right choice.

| Scenario | Architectural question | Evidence to gather |
| --- | --- | --- |
| API unreachable at startup | Which sources are mandatory? Are defaults or cache allowed? | Startup duration, config source errors, readiness state |
| API fails while app is running | Do current requests need the API? What state does the client hold? | Business error rate, discovery/config data age, and API connection errors |
| Watcher stops working | Can the service keep using the validated version? | Active version per replica and update latency |
| Only one replica fails refresh | How long is mixed state tolerable? | List of unconverged replicas and reconciliation outcomes |
| Pod becomes unready | Do Service and client discovery paths remove the Pod in time? | Failed requests, open connections, and backend list update time |
| Secret rotated but connections still use old credentials | Did the pool/client actually switch? | New connection success, auth errors, and old credential revocation timing |

If a refresh endpoint is needed, design authentication, authorization, and network paths for its caller. Kubernetes RBAC grants permissions against the Kubernetes API; it does not replace securing Actuator HTTP endpoints. Expose only necessary management endpoints and verify Watcher can call them under real network/security policies.

## 11. Comparing Options Using Measurable Criteria

Do not pick by feature count. You can use this table for the `orders` scenario:

| Criterion | DNS + file + rollout | API Discovery/PropertySource | Add Configuration Watcher |
| --- | --- | --- | --- |
| Satisfies calling service by name | Yes | Yes, adds instance model if needed | Not its primary purpose |
| Change config without new Pods | Not provided | Needs extra mechanism to apply changes | Can satisfy for compatible properties and beans |
| App process permissions | Can avoid API read permissions | Grows with enabled features | Depends on whether app reloads via file or API |
| Components to operate | Existing rollout workflow | Client in each app, or DiscoveryServer if chosen | Watcher, notification path, and convergence tracking |
| Running outside Kubernetes | Change URLs and file/env sources | Needs replacement profile/adapter | Needs alternate notification mechanism or rollout |
| Rollback | Restore config/image references | Must verify reload mechanism | Must reapply old version and check all replicas |

You can express the trade-off with a qualitative formula:

```text
Net feature value
  = functional benefit + reduced effort
  - access permission cost
  - operational and incident-handling cost
  - future replacement cost.
```

Do not add quantities of different units into a pseudo-precise score. Record assumptions and evidence for each term. For instance, "need to apply a new threshold within 30 seconds" is a testable hypothetical requirement; "faster refresh is better" is not yet enough criterion for a decision.

## 12. Practice Lab: Proving Which Integrations Are Truly Needed

Execute in a test namespace with a sample app already having a Deployment, Actuator health, a `payments` call path, and a way to observe non-sensitive `lesson.config-version`. The commands below guide the learner, not actions to run against a production cluster.

### Step 1 — Record baseline results with minimal components

Use Service DNS and ConfigMap `orders-runtime-r1` as in the example. The app has no Spring Cloud Kubernetes dependency in this option. Verify startup, business requests, and config version.

```bash
kubectl -n shop rollout status deployment/orders
kubectl -n shop get pods -l app=orders
kubectl -n shop get service payments
kubectl -n shop get endpointslices -l kubernetes.io/service-name=payments
```

These observation commands are run by an operator account. They do not imply the application's ServiceAccount should be granted the same permissions.

### Step 2 — Switch config version via rollout

Publish ConfigMap `r2`, update the Pod template reference, then inspect replicas. Record completion time, failed requests, and behavior while `r1`/`r2` coexist. Retain enough details to revert to `r1`; re-verify rather than only checking rollout success status.

### Step 3 — Add refresh only for a specific goal

If rollout time or cost fails requirements, test one benign property with Watcher and a protected refresh path. Measure when each replica applies the config, including replicas that missed notifications. If using volumes, verify the order of file updates and notification arrivals; do not assume wait delays always suffice.

Compare against the stated goal. Without proven benefit, there is no basis to enable this mechanism for all config—especially secrets and resources with open connections.

### Step 4 — Add discovery only when an instance list is needed

State a concrete requirement that a Service URL cannot satisfy, such as a Spring component needing instance metadata to apply a designed policy. Select an implementation, scope namespaces, grant matching permissions, and test API failures in an isolated environment. Observe both fresh startup and steady-state operation; the two cases can behave differently.

The practice report should include options, assumptions, API permissions, operational component count, config application latency, and failure outcomes. The aim is gathering evidence to decide, not installing every library feature.

## 13. Illustrative ADR for the orders Service

> **Decision:** Use Service DNS for `orders` → `payments` communication; supply non-sensitive config via versioned immutable ConfigMaps and apply via rollout. Do not yet add DiscoveryClient, Spring Cloud LoadBalancer, or Configuration Watcher.
>
> **Context:** Instance metadata is not yet required; config changes can go through releases. Need to reuse the image outside the cluster and restrict process API permissions.
>
> **Benefits:** Fewer coordination components, fewer permissions, and clear traceability of which config version each Pod received. Business logic depends only on the payment contract and validated config.
>
> **Accepted costs:** Changing config requires new Pods; rollout capacity and multi-version resource lifecycle must be managed. Still must handle the window where two versions serve concurrently.
>
> **Considered options:** DiscoveryClient for instance lookup; API-based config loading; Watcher for refresh. Not chosen because current requirements do not need their extra benefits.
>
> **Revisit conditions:** A metadata requirement emerges that Services cannot cleanly solve, or measured config application time misses targets. When revisiting, pilot each feature individually and record RBAC, API failures, Actuator protection, convergence, and rollback.
>
> **Alternative path:** Keep `PaymentGateway` and config sources behind adapters; preserve running with URLs/files outside the cluster. If piloting Watcher, keep a path back to versioned config and rollouts after verifying compatibility.

This ADR fits the example's assumptions. Another system with continuous update requirements or existing Spring Cloud components may decide differently, provided benefits and costs are demonstrated against the same criteria.

## 14. Principles for Subsequent Decisions

Choose integrations per requirement: service addresses, instance metadata, config sources, and config application timing are related yet distinct decisions. Start from a contract meeting current requirements, then expand when evidence shows what is missing.

Every added feature should have clear answers to four things: which requirement it solves; what identity and permissions it needs; what the system does when that component fails; and how to revert to a simpler option. That is how to use Spring Cloud Kubernetes purposefully while keeping platform-coupling costs manageable.
