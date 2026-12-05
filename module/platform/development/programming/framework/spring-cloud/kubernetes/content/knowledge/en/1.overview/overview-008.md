# Baseline Prerequisites Before Deploying Integrations

## Lesson Objectives

Before adding Spring Cloud Kubernetes to a Spring application, you must verify that the runtime platform, version set, networking, identity, access permissions, and operational practices are ready. Skipping these prerequisites often causes failures that surface as "discovery cannot find service", "cannot read ConfigMap", "refresh has no effect", or "Pods keep restarting". Those symptoms may come from Kubernetes, the application, dependencies, or RBAC rather than the integration library itself.

This lesson belongs to the **Overview** chapter of the **SPRING_CLOUD_KUBERNETES** module. The module focuses on integrating Spring applications with Kubernetes via DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher; while practicing RBAC, configuration updates, Pod health monitoring, and selecting only the features needed for deployment.

The goal of this lesson is to establish a pre-deployment gate. Once completed, you will be able to:

- Identify which Spring Cloud Kubernetes capabilities the application needs and which capabilities Kubernetes already provides.
- Verify compatibility across Java, Spring Boot, Spring Cloud, and Spring Cloud Kubernetes.
- Prepare namespaces, Services, ServiceAccounts, and RBAC following least-privilege principles.
- Distinguish Kubernetes DNS call paths from client-side discovery and load balancing.
- Choose how ConfigMaps and Secrets are delivered into the application, along with how configuration changes are handled.
- Design probes, logs, and operational checks to catch failures before sending real traffic to Pods.

## 1. Start from Requirements, Not from Starters

Spring Cloud Kubernetes is not mandatory for every Spring Boot application running in Kubernetes. Kubernetes already has Services, DNS, ConfigMaps, Secrets, volumes, and probe mechanisms. An application can use those capabilities without calling the Kubernetes API from inside its process.

Spring Cloud Kubernetes becomes useful when the application needs Spring Cloud-level models or behavior, such as:

| Need | Platform Capability That May Suffice | When to Consider Spring Cloud Kubernetes |
| --- | --- | --- |
| Call an internal service with a stable name | Kubernetes Service and DNS | Codebase already uses DiscoveryClient or needs instance metadata |
| Retrieve a list of instances | Kubernetes endpoints or another discovery mechanism | Application needs Spring Cloud's discovery abstraction |
| Externalize configuration outside the image | Environment variables, volumes, ConfigMap, and Secret | Want to integrate Kubernetes config sources into Spring's config system |
| Select target destinations on the app side | Kubernetes Service routing | Need Spring Cloud LoadBalancer or client-side target selection policies |
| Detect configuration changes | Deployment rollout | Have a dynamic refresh design and need Configuration Watcher |
| Check Pod health | Startup, readiness, and liveness probes | Need health contributors or signals tied to Spring integrations |

A sound decision should answer four questions:

1. What data or behavior does the application need that basic Kubernetes does not sufficiently provide?
2. Which Spring Cloud Kubernetes component satisfies that need?
3. Which Kubernetes resources does that component need to read, and with what permissions?
4. When the Kubernetes API, configuration sources, or dependent services are temporarily unavailable, what will the application do?

For example, an application that only calls the "inventory" service in the same namespace can start with a DNS address:

    http://inventory/api/stocks/SKU-001

If the requirement is simply calling a stable access point, adding a discovery client increases dependencies, configuration, and API permissions without necessarily adding corresponding value. If the application currently has a library using DiscoveryClient to retrieve instances or metadata, integrating discovery has a clearer justification.

## 2. Layered Verification Model

Before deploying, verify in order from lower layers to higher layers:

    Java runtime
        ↓
    Spring Boot and dependency management
        ↓
    Container image and process configuration
        ↓
    Namespace, Service, ConfigMap, Secret
        ↓
    ServiceAccount and RBAC
        ↓
    Networking, DNS, NetworkPolicy
        ↓
    Discovery, LoadBalancer, Configuration Watcher
        ↓
    Probes, logs, metrics, and rollout workflow

A failure in a lower layer can make an upper layer appear broken. If a container fails to start, you cannot conclude discovery is misconfigured. If the ServiceAccount lacks permission to read resources, tweaking discovery properties will not resolve a 403 error. If the application still holds a config value in a bean that does not support updates, the watcher may have sent a notification successfully while behavior stays unchanged.

## 3. Verifying Versions and Dependencies

### 3.1. Components Must Be Chosen as a Cohesive Set

The application must clearly define:

- Java runtime version used at build time and runtime.
- Spring Boot version.
- Spring Cloud version compatible with Spring Boot.
- Versions of Spring Cloud Kubernetes modules.
- Version of the Kubernetes client or implementation used by the integration module.
- Versions of HTTP client libraries, Actuator, and related modules.

You should not randomly mix individual starters at their latest separate versions. Spring Cloud typically uses a BOM to manage a compatible set of versions. Dependency management must be settled before configuring features, because starter names, properties, and behavior can change across release generations.

An internal compatibility matrix should include at least these columns:

| Component | Selected Value | Verification Question |
| --- | --- | --- |
| Java | e.g., organization-standardized JDK | Does the runtime in the image match the build-time runtime? |
| Spring Boot | Application release | Is it within the compatibility range of the chosen Spring Cloud? |
| Spring Cloud | Matching release train | Does the BOM manage all required modules? |
| Spring Cloud Kubernetes | Module release | Are discovery, config, and watcher on the same compatible line? |
| Kubernetes client | Implementation used by the module | Are there dependency conflicts or multiple clients sharing the same role? |
| Actuator | Version bundled with Spring Boot | Are health and probe endpoints enabled properly? |

### 3.2. Verifying Actual Dependencies Inside the Image

Three things must be distinguished:

1. Dependencies declared in the build file.
2. Dependencies packaged into the artifact or image.
3. The corresponding features actually enabled by configuration.

Having a dependency does not mean the application is using the feature. Conversely, enabling properties while missing the corresponding module can prevent the application from starting or cause configuration to be ignored.

Before deploying, check startup logs to confirm:

- The application picks up the right profiles and configuration sources.
- Discovery, load balancer, or config client beans are created as expected.
- No warnings caused by multiple implementations providing the same abstraction.
- No missing class errors, bean conflicts, or unrecognized properties.

In production environments, record the dependency list and image digest in build metadata. When an incident happens, operations needs to know the exact image running rather than guessing from a tag that can be overwritten.

## 4. Verifying Cluster and Namespace

### 4.1. Namespace Is an Operational Boundary

Namespaces scope the names of Services, ConfigMaps, Secrets, Roles, and many other resources. The same name "inventory" in two namespaces can be two different services. Therefore, before configuring the application, verify:

- The Deployment's namespace.
- The namespaces of services the application calls.
- The namespaces of ConfigMaps and Secrets.
- Whether discovery stays in the current namespace or needs visibility into other namespaces.
- Network policies across namespaces.

For internal calls, short names are typically resolved within the current namespace:

    http://inventory

When calling across namespaces, a namespace-qualified name can be used:

    http://inventory.team-a

The fully qualified domain name also depends on the cluster domain. Do not hardcode a full domain when deployment environments may change DNS domains.

### 4.2. Services Must Have Selectors and Endpoints

A Service existing does not prove it can receive traffic. Verify:

- Does the Service's selector match labels on the Pods?
- Are the Pods in Ready state?
- Does the Service expose the right port and targetPort?
- Do Endpoints or EndpointSlices contain backend addresses?
- Does the application call the right protocol and path?

The verification flow can be traced as:

    client in Pod
        → Service DNS name
        → Service port
        → Pod targetPort
        → listening container
        → business endpoint

If the readiness probe fails, the backend may be removed from the traffic-serving path even though the container is still running. When diagnosing, inspect both Pod status and endpoint lists, not just DNS.

### 4.3. Cluster API and Access Permissions

Features that read discovery, ConfigMaps, Secrets, or watch changes via the Kubernetes API need connectivity to the API Server. Verify:

- Can the Pod resolve and connect to the Kubernetes API endpoint?
- Do NetworkPolicies or firewalls block egress?
- Are the TLS settings and CA supplied to the client valid?
- Is the ServiceAccount token mounted or provisioned per cluster policy?
- Does the API Server return 401, 403, timeouts, or TLS errors?

Do not turn every API connection error into a liveness failure. The API Server is an external dependency; restarting all Pods can amplify an outage without restoring permissions or networking.

## 5. Verifying Container Image and Application Process

A deployment-ready image must have:

- Java runtime matching architecture and version.
- Artifact matching the expected commit or build version.
- Application listening port matching the expected containerPort.
- Timezone, encoding, and locale aligned with system conventions.
- No hardcoded Secrets inside the image or build layers.
- Safe default configuration when running outside development environments.
- A startup command with clear exit codes when mandatory configuration is missing.

Do not just verify that the container is "running." A process can stay alive without listening on its port, without reaching dependencies, or while running under the wrong profile. Check startup logs, listening ports, health endpoints, and a meaningful test request.

For example, part of a Deployment configuration can name the port so both probes and Services reference it consistently:

    ports:
      - name: http
        containerPort: 8080

    readinessProbe:
      httpGet:
        path: /actuator/health/readiness
        port: http

This is only an illustrative snippet. The endpoint must be enabled in the application and must not expose sensitive information through the health endpoint.

## 6. Preparing ConfigMap and Secret

### 6.1. Defining Configuration Sources

There are three common ways to bring Kubernetes data into an application:

| Delivery Method | How the Application Receives It | Behavior When ConfigMap Changes |
| --- | --- | --- |
| Environment variables | Read via process environment properties | Typically requires creating new Pods for processes to see new values |
| Volume mount | Read mounted files | File contents may synchronize via volume mechanics; the app must reread them |
| Kubernetes API via integration component | Spring client reads resources | Depends on config, RBAC, refresh mechanism, and module version |

Before deploying, choose one source as a clear contract. Putting a key into environment variables, mounting a file, and reading the same key from the API simultaneously creates competing sources and makes the effective value hard to determine.

A ConfigMap is just data stored in Kubernetes. It does not automatically become Spring properties if the Deployment and application have not wired that resource into a configuration source.

### 6.2. Classifying Sensitive Data

ConfigMap is for non-sensitive data. Secret is for data requiring stricter access control, such as passwords or tokens. However, a Secret represented in Base64 does not mean the data is fully protected.

Before deploying, check:

- Secrets are not committed to source code or baked into images.
- RBAC allows only the exact workloads that need to read them.
- Logs do not print full Secret values.
- Diagnostic endpoints do not return credentials.
- Credential rotation procedures have a clear owner and schedule.
- The application reacts appropriately when a Secret expires or cannot be read.

For example, declarations of data source names should remain in non-sensitive configuration; Secret values remain managed separately:

    env:
      - name: SPRING_PROFILES_ACTIVE
        value: kubernetes
      - name: PAYMENT_TOKEN
        valueFrom:
          secretKeyRef:
            name: order-service-secret
            key: payment-token

This snippet only illustrates injecting one Secret key into an environment variable. It does not replace the organization's Secret management practices and does not determine whether the application refreshes tokens automatically.

### 6.3. Precedence and Mandatory Values

A property can appear in packaged files, external files, environment variables, and Kubernetes configuration sources. Build a table for critical properties:

| Property | Expected Source | Mandatory? | When Missing or Failing |
| --- | --- | --- | --- |
| Business service address | Deployment config or DNS | Yes | Fail startup or refuse traffic |
| Database password | Secret | Yes | Fail startup safely |
| Log level | ConfigMap or default | No | Use approved default value |
| Feature flags | ConfigMap | Depends on feature | Rollout or refresh per design |

Do not provide a harmless-looking default value for a property that is actually mandatory. That approach makes the Pod report Ready while every business request fails afterward.

## 7. Preparing ServiceAccount and RBAC

### 7.1. When Is RBAC Needed?

If the application only calls Services via DNS and receives configuration via environment variables or volumes, it may not need Kubernetes API read permissions. If discovery or configuration clients query the API, the ServiceAccount needs the corresponding permissions.

Main RBAC components:

- ServiceAccount is the identity used by the Pod.
- Role describes permissions within a single namespace.
- RoleBinding assigns a Role to a ServiceAccount.
- ClusterRole and ClusterRoleBinding have broader scope and should be used only when genuinely required.

A ServiceAccount in a manifest is not automatically used by a Pod unless the Pod template explicitly specifies its name:

    spec:
      template:
        spec:
          serviceAccountName: order-service

### 7.2. Least Privilege by Feature

There is no universal permission list valid across all versions and implementations. Required permissions depend on enabled components, accessed resources, and operations the client performs.

| Feature | Resources Likely Needed | Verbs Likely Needed |
| --- | --- | --- |
| Read ConfigMap by name | configmaps | get |
| Find multiple services or instances | services, endpoints, or EndpointSlice | get, list, watch depending on implementation |
| Read Secret | secrets | get, possibly list or watch |
| Watch changes | watched resources | get, list, watch depending on how watcher works |

This table is only a starting point. Cross-check with documentation and behavior of the release in use, then test with a concrete identity. Never grant cluster-admin as a quick fix for Forbidden errors.

Example Role restricted to reading a specifically named ConfigMap:

    apiVersion: rbac.authorization.k8s.io/v1
    kind: Role
    metadata:
      name: order-config-reader
      namespace: team-a
    rules:
      - apiGroups: [""]
        resources: ["configmaps"]
        resourceNames: ["order-service-config"]
        verbs: ["get"]

The Role above is not sufficient for every discovery client or watcher. If a client uses list/watch to build a cache, `get` permission on a single named resource will not satisfy that query pattern.

### 7.3. Verifying Permissions with the Exact Identity

Permission checks must use the exact namespace and ServiceAccount of the Pod. Permissions granted to another account do not help the running application.

Questions to confirm:

- Does the Deployment actually use the intended ServiceAccount?
- Does the RoleBinding point to the right namespace and right ServiceAccount?
- Does the rule specify the right apiGroup, resource, and verb?
- Does the client need to read Secrets while the Role only grants ConfigMaps?
- Does the client need watch while the rule only grants get?
- Are cross-namespace permissions granted explicitly and approved for security?

Verification results should be recorded as operational evidence, such as "ServiceAccount X is permitted to get ConfigMap Y in namespace Z", rather than merely writing "RBAC is enabled".

## 8. Verifying Networking, DNS, and NetworkPolicy

### 8.1. Three Distinct Connection Paths

In an application integrating Spring Cloud Kubernetes, at least three connection paths may exist:

    order-service → inventory Service → inventory Pods

    order-service → Kubernetes API Server

    order-service → Configuration Watcher notification receiver endpoint

Each path has its own DNS, ports, TLS, NetworkPolicy, and timeouts. One path working does not prove the other two paths work.

For example, the application might be able to call inventory while failing to reach the API Server. In that case, business calls through the Service still succeed, while discovery or API-based ConfigMap reads fail. The design must state explicitly whether the application is permitted to continue serving from cached data or must become Not Ready.

### 8.2. Timeouts and Retries

Both the Kubernetes API and business services run over distributed networks. Clients must have finite timeouts. Retries must be bounded, use backoff, and account for operation idempotency.

Do not retry indefinitely when:

- The API Server returns Forbidden due to missing permissions.
- TLS is misconfigured or the CA is invalid.
- A mandatory property does not exist.
- A business request has side effects without an idempotency key.

Timeouts and retries do not replace fixing DNS, ports, permissions, or NetworkPolicies. They only bound behavior when transient failures can occur.

## 9. Preparing DiscoveryClient and Spring Cloud LoadBalancer

### 9.1. DiscoveryClient Needs an Instance Contract

Before using DiscoveryClient, define:

- The logical service names the application will look up.
- Whether instances come from Service, Endpoint, EndpointSlice, or another source.
- Which metadata fields are mandatory.
- Namespace scope.
- How to handle an empty or stale instance list.

An instance list is a snapshot at a point in time. After the client receives an address, that Pod may be deleted or become Not Ready. Calling code still needs timeouts, connection error handling, and an appropriate retry strategy.

### 9.2. Where Does Load Balancing Happen?

Kubernetes Service and Spring Cloud LoadBalancer can participate at different points along the request path:

| Call Style | Component Choosing Backend | Consequences to Verify |
| --- | --- | --- |
| Standard HTTP client calling Service name | Kubernetes DNS and dataplane | Service selector, ports, and readiness must be right |
| Client using logical service name with LoadBalancer | LoadBalancer chooses from instance list per config | Discovery, cache, timeouts, and fallbacks must be right |
| Client calling specific endpoint | Application chooses address itself | Easily coupled to Pod lifecycle; use only with clear reason |

You should not assert that enabling LoadBalancer always sends requests directly to Pods. The actual destination depends on the discovery provider and configuration. Inspect client logs or metrics, then verify with safe test requests.

### 9.3. Readiness Conditions for Discovery

A minimal verification test must prove:

1. The Pod has the right identity.
2. The client can reach the API or discovery source.
3. Read permissions cover the right resources.
4. The logical service name returns a valid list.
5. The client handles an empty list cleanly.
6. Requests have timeouts and do not leak sensitive data into logs.

## 10. Preparing Configuration Watcher and Configuration Updates

### 10.1. Breaking Change Events into Steps

Modifying a ConfigMap or Secret is only the first step. A complete update workflow may look like:

    Kubernetes resource changes
        → watcher detects change
        → watcher identifies target applications
        → application receives signal
        → Environment or source is reloaded
        → refreshable beans receive new values
        → metrics and logs confirm result

If even one step is left undesigned, the application may keep old values without emitting clear errors.

### 10.2. Conditions to Verify

- Watcher monitors the right namespaces and resources.
- Watcher has list/watch permissions or equivalents required by its implementation.
- Target applications expose the right notification endpoint or channel.
- Connections from watcher to applications are restricted and secured.
- Applications do not use immutable beans for values requiring dynamic refresh.
- Replicas can receive notifications, or a rollout mechanism exists as an alternative.
- Secret changes are not logged or emitted into unnecessary events.

Refresh endpoints can alter application behavior. Do not expose this endpoint publicly just for quick testing. Use NetworkPolicies, authentication, authorization, and route scoping aligned with system design.

### 10.3. Choosing Refresh vs. Rollout

| Change Type | Usually Easier-to-Control Approach | Reason |
| --- | --- | --- |
| Log levels or feature flags designed to be dynamic | Verified refresh | No image change needed, short apply time |
| Process environment variables | Rollout or new Pods | Process received values at startup |
| Database passwords | Refresh if pool safely supports it, else rollout | Old connections may keep holding old credentials |
| Library configuration read once | Component restart or rollout | Reloading properties does not automatically recreate all objects |
| Changes needing synchronization across replicas | Monitored rollout | Easy to identify version and roll back |

When high reliability is needed, a controlled rollout is usually easier to observe than dynamic refresh. Refresh should only be used for properties and beans whose lifecycle has been verified.

## 11. Designing Probes and Health Signals

### 11.1. Distinguishing Startup, Readiness, and Liveness

| Probe | Question | Action Typically Tied to Failure |
| --- | --- | --- |
| Startup | Has the application completed its startup phase? | Defer liveness/readiness evaluation or restart per threshold |
| Readiness | Is the Pod ready to receive traffic? | Remove Pod from serving backends |
| Liveness | Does the process need to be restarted? | Restart container |

Readiness serves routing decisions. Liveness serves restart decisions. Do not use liveness to reflect every external dependency, as a temporary API error can trigger a massive restart loop.

### 11.2. Probes Must Reflect Serving Capability

A readiness endpoint may check a database or dependent service if the business truly cannot operate without that dependency. However, putting too many dependencies into readiness can remove all replicas at once when an external system experiences an issue.

A liveness endpoint should check for stuck or unrecoverable states of the process itself. If the Kubernetes API is temporarily unreachable while the application can still serve requests from already-loaded data, do not automatically fail liveness because of that API.

Illustrative probe configuration example:

    startupProbe:
      httpGet:
        path: /actuator/health
        port: http
      failureThreshold: 30
      periodSeconds: 10

    readinessProbe:
      httpGet:
        path: /actuator/health/readiness
        port: http
      periodSeconds: 5

    livenessProbe:
      httpGet:
        path: /actuator/health/liveness
        port: http
      periodSeconds: 10

Thresholds must be based on actual startup times and application behavior. Do not copy sample numbers directly into production.

### 11.3. Health Does Not Replace Business Verification

Probes succeeding only prove the configured checks passed. After a Pod becomes Ready, run safe smoke tests:

- DNS and Service connectivity.
- A business endpoint that creates no side effects or uses isolated test data.
- Discovery returning expected results.
- Mandatory configuration having valid values.
- No Forbidden, timeout, or TLS errors in logs.

## 12. Observability and Failure Handling Plan

Before deploying, agree on the signals to observe:

| Signal | Purpose |
| --- | --- |
| Kubernetes API error codes | Distinguish missing permissions, not found, timeouts, and TLS errors |
| Configuration load timestamp | Know which sources the application received |
| Non-sensitive config version ID | Compare replicas without logging Secrets |
| Discovery instance count | Detect empty caches or stale data |
| Downstream call latency and errors | Detect timeouts or unready backends |
| Restart count and probe failure reasons | Distinguish process bugs from dependency failures |
| Rollout results | Know whether the new version reached Ready and can roll back |

Good logs never print full credentials. You can log source names, success status, namespace, instance counts, and a checksum or version identifier designed not to leak data.

Quick troubleshooting table:

| Symptom | First Cause Group to Check |
| --- | --- |
| 403 when reading ConfigMap | ServiceAccount, RoleBinding, resources, and verbs |
| Discovery returns empty list | Namespace, service name, selector, readiness, and list/watch permissions |
| Service call times out | DNS, ports, NetworkPolicy, endpoints, and client timeouts |
| ConfigMap edited but bean unchanged | Configuration source, watcher, refresh signal, and bean lifecycle |
| Pod becomes Ready then restarts | Overly aggressive liveness, slow startup, or actual process crash |
| Only some replicas have new value | Notification scope, caches, rollout, and load timing |

## 13. Controlled Deployment Sequence

A sensible sequence for a test environment is:

1. Lock down the version set and image digest.
2. Create the namespace and non-sensitive resources.
3. Create the minimal ServiceAccount, Role, and RoleBinding.
4. Verify Service, selector, ports, and endpoints.
5. Deploy the application with minimal static configuration.
6. Verify startup, readiness, liveness, and logs.
7. Enable a single integration feature, such as reading a ConfigMap.
8. Verify permissions, received data, and behavior when the API temporarily fails.
9. Add discovery or LoadBalancer if application requirements demand it.
10. Add watcher and refresh after configuration sources are stable.
11. Perform a controlled configuration change on one replica or a test environment.
12. Verify all replicas, rollback, and recovery capabilities.

Enabling capabilities one at a time links cause to effect. If you add discovery, config, watcher, and load balancer all at once, a startup or request failure becomes difficult to trace back to the responsible component.

## 14. Checklist Before Serving Real Traffic

### 14.1. Application and Dependencies

- [ ] Java runtime in the image matches the tested runtime.
- [ ] Spring Boot, Spring Cloud, and Spring Cloud Kubernetes belong to a compatible set.
- [ ] Dependencies do not have multiple competing implementations for the same role.
- [ ] Image is identified by version and digest.
- [ ] Mandatory properties have fail-fast rules or approved fallbacks.

### 14.2. Kubernetes and Networking

- [ ] Deployment namespace and dependency namespaces are identified.
- [ ] Services have accurate selectors, ports, and endpoints.
- [ ] DNS resolves target Service names.
- [ ] NetworkPolicies permit the exact required paths.
- [ ] Pods can connect to the Kubernetes API if features require API access.
- [ ] Timeouts and retries are bounded.

### 14.3. Configuration and Security

- [ ] Each critical property has one clear primary source.
- [ ] ConfigMaps contain no secret data.
- [ ] Secrets are absent from source code, images, and logs.
- [ ] ServiceAccount is specified in the Pod template.
- [ ] RoleBinding assigns the right identity.
- [ ] Permissions cover only needed resources and verbs.

### 14.4. Discovery, Watcher, and Operations

- [ ] Logical service names, namespaces, and instance sources are defined.
- [ ] Clients handle empty lists, stale instances, and timeouts.
- [ ] Watcher monitors only needed resources.
- [ ] Refresh notification channel is secured.
- [ ] Beans needing updates have been tested for refresh support.
- [ ] Startup, readiness, and liveness have distinct purposes.
- [ ] Smoke tests, metrics, logs, and a rollback plan exist.

## 15. Illustrative Scenario: order-service and inventory

Suppose "order-service" needs to call "inventory", read order limits from a ConfigMap, and use a Secret for a payment token.

### Minimal Platform Approach

- Call "http://inventory" via Kubernetes Service.
- Supply order limits via a ConfigMap mounted as a file or environment variable.
- Supply payment token via a Secret.
- Use rollouts when configuration changes.
- Use Actuator readiness and liveness for probes.

This approach may not require the application to read the Kubernetes API. Workload RBAC permissions can be reduced substantially.

### Spring Cloud Kubernetes Integrated Approach

- Use DiscoveryClient because code needs instance lists and metadata.
- Use Spring Cloud LoadBalancer to select targets via client-side policy.
- Read Kubernetes configuration sources via the chosen mechanism.
- Use Configuration Watcher when feature flags require dynamic updates.
- Grant exact permissions for discovery, ConfigMap, Secret, or watcher.

This approach offers more capabilities but also imposes more prerequisites. Every connection path and behavior when the Kubernetes API is unavailable must be tested.

### Decision Questions

1. If Service and DNS already satisfy calling inventory, is instance metadata truly needed?
2. If the token only rotates during rollouts, does dynamic refresh increase risk?
3. If discovery cannot reach the API for 30 seconds, should order-service keep using its cache or become Not Ready?
4. If watcher sends a notification but one replica fails to refresh, can the system detect the version drift?
5. Does the current Role grant broader permissions than actually needed?

Answers should live in deployment designs, runbooks, and automated checks. They should not exist solely in one team member's memory.

## 16. Common Mistakes

**Adding every starter for "full features".** More dependencies enlarge the configuration and permission surface. Choose according to defined requirements.

**Using Pod IPs in configuration.** Pods have transient lifecycles. Use Services or discovery according to actual needs.

**Granting cluster-admin to silence 403 errors.** This hides root causes and widens risk exposure. Identify exact resources and verbs required.

**Treating a ConfigMap edit as meaning the app has updated.** You must verify watcher, source reload, bean refresh, and all replicas applied the change.

**Using liveness to check every dependency.** Temporary dependency failures can trigger mass restarts. Distinguish readiness from liveness.

**Logging full configuration to debug.** This can leak Secrets. Log status, source names, and safe version identifiers.

**Checking only Pod Running.** Running only describes that the container is alive. Check Ready, endpoints, safe test requests, and application signals.

**Relying on mutable image tags.** Use versions and digests for traceability and rollback capability.

## 17. Self-Check Your Understanding

**Question 1: Does every Spring Boot application in Kubernetes need Spring Cloud Kubernetes?**

No. If Services, DNS, ConfigMaps, Secrets, volumes, and rollouts already meet requirements, there is no need to add integrations just because the app runs in Kubernetes.

**Question 2: Is a ServiceAccount with a Role to read ConfigMaps enough for every discovery client?**

No. Discovery may need to read Services, Endpoints, or EndpointSlices using get, list, or watch depending on the implementation. Permissions must be determined from the actual client.

**Question 3: Does editing a ConfigMap immediately change a Pod's environment variables?**

Normally no. Environment variables are created when the process starts; picking up new values usually requires creating new Pods or rolling out. File mounts and API integration mechanisms behave differently.

**Question 4: Should liveness fail when the Kubernetes API is temporarily unreachable?**

Not automatically. Ask whether restarting the process fixes that failure. If the application can still serve safely from loaded data, liveness should not turn an API outage into a restart loop.

**Question 5: Why check namespaces before checking discovery?**

Because the same service name can point to a different resource in another namespace, and permissions and network policies are often namespace-scoped. The wrong namespace can make discovery return empty even when the service exists.

**Question 6: When is rollout more suitable than refresh?**

When configuration lives in environment variables, libraries read values once, changes affect connection pools, or clear synchronization across replicas is required. Refresh is only suitable when bean lifecycles and update workflows have been verified.

## Conclusion

Baseline prerequisites before deploying Spring Cloud Kubernetes include a consistent version set, traceable images, accurate namespaces and Services, clear network paths, a ServiceAccount with least-privilege RBAC, well-defined configuration sources, and appropriate probes and observability signals.

DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher can all be valuable, yet each feature brings dependencies, permissions, network paths, and failure behaviors. Start deploying from the smallest capability that meets requirements, verify each layer with concrete evidence, and only then expand integrations. A production-ready system is not merely Pods starting successfully; it is a system where the team can explain where data comes from, where requests travel, which permissions are used, and how it recovers when a component is temporarily unavailable.