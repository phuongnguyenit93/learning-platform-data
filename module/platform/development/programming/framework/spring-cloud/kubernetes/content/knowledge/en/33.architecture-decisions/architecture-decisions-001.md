# When to Use Spring Cloud Kubernetes in an Application

In the **Architecture Decisions** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson helps you decide when to introduce DiscoveryClient, ConfigMap/Secret PropertySource, Spring Cloud LoadBalancer, or Configuration Watcher into a Spring application.

Use Spring Cloud Kubernetes when you have a specific requirement to integrate Kubernetes information or changes into Spring's mechanisms, and that benefit justifies the additional dependencies, permissions, and operational work. Simply deploying an application to Kubernetes does not by itself create that requirement.

After this lesson, you will be able to describe the need, select each required feature, compare it against existing platform capabilities, and write an architecture decision with verifiable criteria. The scenarios and targets in this lesson are design examples, not benchmark results or product performance guarantees.

## 1. Distinguishing the Runtime Environment from Integration Capabilities

Kubernetes provides resources and mechanisms for deployment: Pods, Services, DNS, ConfigMaps, Secrets, probes, and controllers. Spring Boot can run on that platform without Spring Cloud Kubernetes.

Spring Cloud Kubernetes provides implementations of Spring Cloud interfaces and integrations with Kubernetes. Its value lies in whether your application needs those integration capabilities, rather than merely needing a place to run containers. The project documentation also notes that it is not a prerequisite for deploying Spring Boot applications to Kubernetes. [Spring Cloud Kubernetes Scope](https://docs.spring.io/spring-cloud-kubernetes/reference/index.html)

| Need | Platform capability that can fulfill it | When integrating into Spring becomes useful |
| --- | --- | --- |
| Call a service at a stable address | Service and DNS | Application code needs the instance list or metadata to decide the target |
| Receive configuration at startup | Environment variables, mounted files, Spring Boot Config Data | Need to fetch ConfigMaps/Secrets as a PropertySource via the Kubernetes provider |
| Update configuration | Replace source and roll out via deployment process | Need refresh notifications and updating supported beans at runtime |
| Distribute connections to backends | Service and the deployed network layer | Need client-side instance selection according to a defined policy |
| Check Pod serving readiness | Probes and Spring Boot Actuator | Only add Kubernetes integration if there is specific information genuinely needed |

Do not assume that having many microservices in a project means enabling all of Spring Cloud Kubernetes. A large system can still communicate over Service DNS; conversely, a small service might need ConfigMap PropertySource for a clear configuration requirement.

The unit of decision-making should be **each individual capability**, not a single global on/off toggle for the entire library suite.

## 2. Defining a Baseline Option for Comparison

Before adding an integration, describe the baseline option where the application uses Service DNS and configuration injected at deployment time.

For example, `orders-api` calling `catalog` in the `shop` namespace:

```yaml
clients:
  catalog-base-url: "http://catalog.shop.svc.cluster.local:8080"
```

A standard HTTP client can call this address. There is no need to turn that hostname into a service ID handled by `@LoadBalanced` if the only requirement is calling a known Service.

`cluster.local` is an example domain; use your actual cluster domain. Within the same namespace, you can use the short name, while when distinguishing namespaces, use the appropriate qualified name or FQDN. [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)

If a Secret has already been mounted as files under `/etc/orders-secrets/`, Spring Boot can import it:

```yaml
spring:
  config:
    import: "configtree:/etc/orders-secrets/"
```

This example assumes the directory already exists and the process can read it. Filenames such as `db.password` create corresponding properties; a file containing an entire YAML document requires an appropriate file import method instead. This is Spring Boot's Config Data capability and does not itself require the Kubernetes provider. [Spring Boot Configuration Trees](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.files.configtree)

With this approach, the JVM does not need API permissions to read Secrets just to read mounted files. Kubernetes still carries operational dependencies in the infrastructure providing data, DNS, and networking; what is reduced is the application making API calls itself for that work.

The baseline option should be evaluated against actual requirements:

- Is the service address sufficiently clear and stable?
- Can configuration be updated via rollout within the allowed time window?
- What process provisions and rotates credentials?
- Do probes accurately reflect the application's ability to serve traffic?
- Can the operations team observe and recover when a component fails?

If the baseline option satisfies the contract, it is a complete architectural choice. If a capability is missing, identify the exact gap before choosing an integration.

## 3. When DiscoveryClient Adds Value

### 3.1. The application needs visibility into instances or metadata

DiscoveryClient is suitable when application code needs to work with the `ServiceInstance` model, enumerate targets, or use Kubernetes metadata to serve an explicit decision.

For example:

- An orchestration component needs to retrieve the set of instances of a service to perform an operation against each instance.
- An application has a custom target selection policy that requires namespace information or configured metadata.
- A system already uses Spring Cloud abstractions and needs an implementation that pulls service data from Kubernetes.

Spring Cloud Kubernetes can return instance information along with metadata, while also supporting namespace scoping and service filtering. Check which metadata is actually enabled, whether it belongs to the Service or the Pod, and where it is used. [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html)

Having metadata does not mean you already have a complete routing policy. If you want to select targets by shard, version, or business attributes, you must define the algorithm, handle cases with no matching targets, and test that behavior. A label selector on a Service does not automatically produce every kind of instance filtering the application might want.

### 3.2. A fixed service name may not need DiscoveryClient yet

If the requirement is "orders calls catalog in namespace shop", Service DNS is already a platform-level discovery mechanism. Calling through a resolvable name does not require the JVM to list Pods. [Kubernetes Native Service Discovery](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-kubernetes-native.html)

Similarly, calling a service in another namespace can use a sufficiently explicit DNS name. Do not enable all-namespace discovery just to avoid declaring the target name.

Also pay attention to naming: multiple namespaces can have Services with the same name. When an application only uses a short service ID, clarify the search scope and how duplicate names are handled.

### 3.3. Deciding where Kubernetes read permissions live

With a direct client, the application needs credentials and read permissions for the resources the implementation uses. The chosen scope also affects the volume of data to watch and cache.

Another option is the HTTP DiscoveryClient using Spring Cloud Kubernetes Discovery Server. In that setup, the server reads from Kubernetes and serves data over HTTP to clients. This layout shifts where permissions reside and adds a service to operate; it does not eliminate the discovery dependency. [Spring Cloud Kubernetes Discovery Server](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-discoveryserver.html)

Therefore, do not equate every use of Spring Cloud Kubernetes with requiring every JVM to hold the same set of API permissions.

## 4. When to Consider Spring Cloud LoadBalancer

### 4.1. First identify which layer selects the backend

Calling a Service, selecting a Pod on the client, and routing at another network layer are mechanisms that can coexist in the same system. Map out the actual request path:

```mermaid
flowchart TD
    Q["Request to call catalog"] --> A["HTTP client calls Service DNS"]
    A --> S["Service / network layer"]
    S --> P["Target Pod"]

    Q --> B["Client with instance selection policy"]
    D["DiscoveryClient and instance set"] --> B
    B --> P
```

The two paths illustrate different placements of responsibility. In environments with a proxy or service mesh, add that component to the diagram and determine which address it sees.

A standard Service provides a stable access address; backend distribution at the network layer is not a guarantee that every HTTP request will be split evenly. Connection pools, long-lived connections, and the protocol in use can affect the observed distribution. [Virtual IPs and Service Proxies](https://kubernetes.io/docs/reference/networking/virtual-ips/)

If you observe one Pod receiving many requests, measure how connections are created and reused before concluding that you need client-side load balancing.

### 4.2. Choose the right mode if there is a client-side requirement

Spring Cloud Kubernetes LoadBalancer has two modes to distinguish:

| Mode | Target selected at the integration layer | What to evaluate |
| --- | --- | --- |
| `POD` | Instance retrieved via DiscoveryClient | Freshness of the instance set, readiness, address/port, target selection policy |
| `SERVICE` | Kubernetes Service resolved by configuration | Namespace, port, Service name, and how the underlying layer continues selecting backends |

Do not assume `SERVICE` mode gives the application the ability to pick a specific Pod. Conversely, when choosing `POD` mode, verify the path to the Pod against TLS, network policies, and any proxies in place. [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html)

Choosing this feature makes sense when the requirement genuinely sits on the client side—for example, needing a Spring Cloud implementation aligned with a designed instance selection policy. It does not replace timeouts, circuit breakers, or handling operation idempotency.

### 4.3. Avoid uncoordinated policies across layers

If both the client and a proxy retry, calculate the total retry budget. For example, assuming each layer has at most three attempts and both exhaust their budget, a single client operation can generate up to nine downstream calls. This is a calculation from a design assumption, not a default value of Spring Cloud Kubernetes.

Before enabling load balancing or retries at another layer, lock down:

- Which layer is responsible for selecting the target?
- What are the total timeout and maximum number of attempts?
- Which requests are safe to retry?
- Which metrics and traces show which targets a request passed through?

## 5. When ConfigMap or Secret PropertySource Is the Right Choice

### 5.1. The requirement is integrating sources into Spring configuration

ConfigMap/Secret PropertySource is worth considering when the application needs the Kubernetes provider to load data into Spring properties, with defined rules for source names, namespaces, profiles, or multiple sources.

For example, an application that only needs the `orders-policy` ConfigMap source:

```yaml
spring:
  application:
    name: orders-api
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      discovery:
        enabled: false
      config:
        enabled: true
        name: orders-policy
        namespace: shop
      secrets:
        enabled: false
```

This is a sketch for an approach using only ConfigMap PropertySource, not a complete deployment configuration. You still need the right starter, compatible versions, credentials, permissions, and provider failure policies. Do not copy disabling discovery if the real application actually needs that feature.

`kubernetes:` is the import location provided by the integration; `configtree:` is Boot's way of reading a directory tree of files. The two prefixes represent two different data-retrieval paths. With Kubernetes PropertySource, you must also check precedence when imported sources, environment variables, and command-line arguments define the same key. [Kubernetes PropertySource and Config Data](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html)

### 5.2. The requirement is simply injecting values into the container

If the environment already supplies configuration via environment variables or volumes and that meets the requirement, adding an API client to the JVM needs its own justification.

The question should be: "What behavior is the application missing if it continues using the current data-injection approach?" Answers such as "we want the same PropertySource API in Spring" or "we need a specific set of dynamic sources" can point toward an integration approach. The answer "the ConfigMap is in Kubernetes" is not enough to determine it must be read via the API.

ConfigMaps in environment variables and ConfigMaps in volumes have different update behaviors. Environment variables of a running process do not change on their own; volumes are updated by Kubernetes's mechanism, but the application still needs a way to re-read and re-apply the data. [Ways to Use a ConfigMap](https://kubernetes.io/docs/concepts/configuration/configmap/)

### 5.3. Secrets require a separate decision

Do not enable reading Secrets via the API just because ConfigMaps are enabled. Determine each Secret delivery path individually: volume, environment variable, provider API, or your organization's secret management mechanism.

When reading via the API, `list secrets` can expose Secret data within the granted scope. An application-side label filter is not an authorization boundary. The read mode and client version can determine whether named `get`, `list`, or watch is required; do not assume declaring source names always suffices to use a Role with only `get`. [Secret PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/secrets-propertysource.html)

Mounting a Secret does not automatically handle swapping credentials in a connection pool, nor does an API PropertySource guarantee the new credentials are used safely. A rotation procedure must account for the overlap period when both old and new credentials are valid and the behavior of the resources using them. [Secrets Good Practices](https://kubernetes.io/docs/concepts/security/secrets-good-practices/)

## 6. When Configuration Watcher Adds Value

Watcher is suitable when configuration must be updated while the application is running, the target properties support updates, and the current rollout process cannot meet the operational contract.

For example, a processing rule can change between two requests; the operations team wants replicas to converge on the new configuration within a measurable time window. In that case, you can consider Watcher sending HTTP refresh notifications or using Spring Cloud Bus by design.

Watcher adds components that must be managed: the controller, watch permissions, namespace scope, target application selection, notification delivery path, and receiver refresh capability. HTTP requires a management endpoint callable by the controller; Bus requires the corresponding messaging infrastructure. [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html)

Distinguish these milestones:

1. The ConfigMap/Secret on the API server has changed.
2. The application has observed the new source data.
3. The bean or client using it has received the new value.
4. Business behavior across replicas reflects the change.

Refresh Scope or rebinding mechanisms only apply to supported cases; they do not turn every singleton and stateful resource into an object safe to update dynamically. [Refresh Scope and Configuration Updates](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#_refresh_scope)

Therefore, before choosing Watcher, answer:

- Which properties can change in place, and which require a rollout?
- Who validates changes before they are broadcast?
- If a replica misses a notification, how is that detected and recovered?
- Can the system tolerate a window where replicas use two different versions?
- Do configuration versions need to be tracked in metrics or a diagnostic endpoint?

If the requirement is that all replicas switch to a policy at the exact same instant, do not treat refresh fan-out as proof of atomicity. You must design a protocol or versioning approach that satisfies that requirement.

High change frequency is only a fact; it does not by itself prove refresh is appropriate. Conversely, a rare change with a very tight time budget still needs to be analyzed for impact and recovery.

## 7. Pod Health Tracking Is an Independent Decision Axis

Spring Boot Actuator and Kubernetes probes can provide liveness/readiness without enabling DiscoveryClient or the ConfigMap API.

Liveness answers whether the application is alive; readiness governs whether it receives traffic. Do not use temporary unavailability of the Kubernetes API as a reason to automatically restart a JVM that can still serve with already-loaded data, unless the application contract truly requires that behavior. [Actuator and Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes)

If using instance-based discovery, check how Ready and non-Ready instances enter or leave the target set, along with client-side update latency. "Having discovery data" and "being able to serve business requests" are two different pieces of evidence.

Similarly, a Running Pod does not prove it has received new configuration. Readiness only reflects the designed checks and does not automatically verify that every bean holds the right configuration version. [Pod Lifecycle and Probes](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#container-probes)

This is why decisions around discovery, refresh, and health need to be connected, yet should not be collapsed into a single enable-everything switch.

## 8. Evaluating the Associated Costs of Each Feature

### 8.1. Startup and runtime dependencies

With API-reading approaches, errors in credentials, permissions, timeouts, or missing config sources can affect startup. With discovery, cached data may continue to be used in some situations, but it can also become stale. Exact behavior depends on the version, client, mode, and configuration.

Do not assume "if the API server fails, all business requests fail immediately", and do not assume caching allows running indefinitely. Test separately:

- An already-running process losing the ability to update sources.
- A new Pod needing to start while the API is failing.
- An old backend being removed while the client still holds stale data.
- API connectivity recovering and components resynchronizing.

The baseline option using Service DNS or mounts also carries infrastructure dependencies. Comparisons must be based on actual execution paths, without attributing absolute independence to any single approach.

### 8.2. Identity, permissions, and blast radius

Tabulate the resource, verb, and namespace for every component directly using the API. Discovery, configuration, and Watcher have different needs; avoid using one broad ServiceAccount for every workload just to reduce manifest count. [Permissions by Component](https://docs.spring.io/spring-cloud-kubernetes/reference/security-service-accounts.html)

RBAC is additive across granted permissions. Negative test cases help uncover other RoleBindings or ClusterRoleBindings that widened permissions beyond the design. Source-selection rules in code do not replace API server authorization checks. [RBAC in Kubernetes](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)

When an application only reads files or uses DNS, evaluate disabling automatic ServiceAccount token mounting if no remaining component needs that token. This is a decision based on the entire Pod and the identity mechanism in use, not a mandatory step for every application. [ServiceAccount](https://kubernetes.io/docs/concepts/security/service-accounts/)

### 8.3. Operational and compatibility costs

Costs that require clear ownership include:

| Cost area | Questions to answer |
| --- | --- |
| Dependencies | Who manages the BOM, starters, and upgrade plan? |
| API/cache | How large is the watch scope, how many replicas exist, and what data must be cached? |
| Controller | Who operates Watcher/Discovery Server and tests recovery? |
| Endpoint protection | Who manages credentials, HTTP permissions, and management network paths? |
| Diagnostics | How do you distinguish misconfiguration, RBAC errors, and unconverged data? |
| Rollback | Which artifacts and configuration versions must be rolled back together? |

Select the Spring Cloud release train matching the supported Spring Boot version and let the BOM manage dependencies. Do not disable compatibility checks as a substitute for determining the right version set. [Spring Boot and Spring Cloud Compatibility](https://spring.io/projects/spring-cloud/)

If native image or AOT is a mandatory requirement, check early. The Spring Cloud Kubernetes 5.1 reference documentation notes that Spring Boot AOT transformations/native images are not yet supported; do not infer from JVM test results that the same configuration will work for that target. [Support Scope in 5.1 Documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/index.html#_aot_and_native_image_support)

## 9. Feature Selection Matrix by Requirement

The following table is a starting point for evaluation, not a formula replacing verification:

| Identified requirement | First option to evaluate | Condition to additionally choose Spring Cloud Kubernetes |
| --- | --- | --- |
| Call a Service with a known name | DNS and a standard HTTP client | Need instance data or discovery abstraction to drive specific behavior |
| Read ConfigMap at startup | Environment variables/files or policy-approved API provider | Kubernetes PropertySource provides clear benefits in source selection and usage |
| Use mounted Secrets | Config Data or supported file-reading mechanism | Dedicated requirement for the Secret API, permissions, and rotation workflow |
| Select backends in client code | Define policy and current routing layer | DiscoveryClient/LoadBalancer fits that policy and has been tested |
| Change config without rollout | Classify safely changeable properties | Watcher with refresh achieves target convergence time and recovery |
| Check Pod health | Actuator and probes | Only add integration if specific Kubernetes information is needed |
| Call across multiple namespaces | Explicit DNS names or explicit namespace set | Need dynamic discovery and can control name collisions/permission scope |

You do not have to choose one uniform approach for every application. One workload can use ConfigMap PropertySource while service communication stays on DNS and Secrets remain mounted.

Feature-specific starters help express this decision. Choose either the Fabric8 or Kubernetes Java Client family appropriately; do not mix the two starter families, and only use the `all` starter when you have justification for the full feature set it pulls in. [Feature-Specific Starters](https://docs.spring.io/spring-cloud-kubernetes/reference/getting-started.html)

## 10. Three Decision Scenarios

### Scenario A: CRUD service with deployment-time configuration

`orders-api` calls two known Services. Configuration changes only with releases; Secrets are mounted and the rollout process meets requirements.

A well-founded choice is using Service DNS, Config Data for files, and Actuator/probes. There is no requirement to list instances or refresh in place to justify the corresponding integrations.

Evidence to gather includes calling services during scaling or Pod replacement, starting up with required data, and rolling out configuration within the allowed time. If these checks pass, not adding Spring Cloud Kubernetes does not leave the architecture missing a mandatory component.

### Scenario B: need to update a parameter group while serving

A task-processing application wants to change processing limits between requests. For instance, the product team sets a target that all replicas receive the new configuration version within 60 seconds under described operating conditions.

You can evaluate ConfigMap PropertySource combined with Watcher and refresh-capable beans. Communication to other services can still use Service DNS.

The 60-second mark is a scenario requirement, not a Watcher guarantee. The PoC must measure per replica, detect missed replicas, and confirm the change does not break in-flight tasks. If it falls short, revisit the requirement or rollout strategy rather than merely increasing retries.

### Scenario C: need to apply an in-JVM instance selection policy

A component must choose a target based on data the application uses for orchestration, and the team has determined that policy belongs on the client side.

You can evaluate DiscoveryClient and the appropriate LoadBalancer, along with custom policy handling if needed. Verify actual metadata, namespace set, ports, readiness, and the no-matching-target case.

The deciding evidence is that the target selection policy works properly during scaling, Pod churn, or delayed discovery data. Simply receiving an instance list does not complete the requirement.

In all three scenarios, the decision can change when constraints change. For example, a mandatory native image target or a policy forbidding API credentials for applications can alter the set of options to evaluate.

## 11. Writing an ADR So the Decision Can Be Revisited

An ADR is an Architecture Decision Record. A useful ADR states the problem, options, rationale, consequences, and revisit criteria; it does not just list dependency names.

Example for Scenario B:

```text
ADR-012: Updating the task processing parameter group

Context
- The application has multiple replicas and a parameter group changes between requests.
- Design goal: replicas receive the new valid configuration within 60 seconds.
- Current service communication via Service DNS meets requirements.

Proposed decision
- Evaluate ConfigMap PropertySource and Configuration Watcher.
- Use a refresh-capable bean mechanism for only the allowed property group.
- Continue providing Secrets via the current path.
- Keep routing via Service DNS.

Rationale
- The new requirement is runtime configuration updates.
- There is no requirement for in-JVM instance selection yet.

Acceptance criteria
- PoC measures convergence per replica within the test scope.
- Notification loss or connection loss cases are detected and recovered.
- API credentials, controller permissions, and management endpoints are clearly scoped.
- Data validation before application and a rollback path to the previous configuration version are in place.

Consequences
- Adds a controller and operational on-call responsibility.
- Accepts a window where replicas use two versions during convergence.
- Separately monitors configuration versions and serving health.

Revisit when
- Properties require atomic changes across all replicas.
- The deployment target or version set does not support the chosen mechanism.
- Operational costs or measured results fail to meet the contract.
```

The "Proposed" status should be updated based on empirical evidence. Do not mark an ADR as accepted while its conditions remain assumptions.

API permissions and administrative HTTP permissions must be assessed separately. A ServiceAccount that can read a ConfigMap does not mean it is authenticated to call the application's refresh endpoint; exposing an endpoint also does not replace caller access control. [Accessing and Securing Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)

## 12. Small-Scale Experimentation Before Finalizing Architecture

You do not need to deploy the entire platform to test one feature. Pick a representative application and a bounded set of requirements.

| Hypothesis to validate | Meaningful experiment |
| --- | --- |
| DNS suffices for current communication | Scale/replace target Pods and measure client behavior with the active connection pool |
| Discovery provides the exact data needed | Check instances, metadata, namespaces, readiness, and change latency |
| PropertySource enables proper config management | Create conflicting test keys to verify effective source precedence and validation |
| Permissions match the design | Include allowed cases and cases that must be denied for each identity |
| Refresh meets the target | Read version and behavior per replica, keeping UID/process identity clear |
| Recovery works when a source fails | Test API/controller loss, recovery, and rollback to the prior config version |
| Feature does not break Pod health | Observe readiness, restarts, and business operations under failure scenarios |

Document input conditions, versions, expected outcomes, observed outcomes, and test limitations. When simulating failures, isolate the test environment and never display real Secret values.

For volume-based updates, account for projection latency and how the application re-applies data. `subPath` mounts do not have the same automatic update behavior as standard Secret mounts; verify the exact delivery path chosen. [Updating Secrets via Volumes](https://kubernetes.io/docs/concepts/configuration/secret/#using-secrets-as-files-from-a-pod)

PoC results should answer "what requirement does this feature help meet, and at what cost". Generic indicators like the application starting up or an API returning 200 are not enough to substitute for that answer.

## 13. Architecture Decision Exercises

For each of the following requirements, write a short decision covering the baseline option, proposed features, required permissions, and acceptance tests:

1. An application calls a fixed Service and only changes configuration during releases.
2. An application needs to change a parameter group while running across six replicas.
3. A component needs an instance list and metadata to select targets via a custom policy.
4. An application is required to build a native image and must not read the Kubernetes API itself.
5. The system already has a routing layer with retries, while the application team wants to add LoadBalancer inside the JVM.

Do not merely answer "yes" or "no". State the part of the requirement driving the decision, assumptions to verify, and conditions that would change the decision.

A decision to use Spring Cloud Kubernetes is well-founded when you have identified:

- The specific integration capability needed in Spring.
- The limitations of the baseline option for that requirement.
- The exact set of features and dependencies genuinely required.
- The data scope, identities, and permissions of each component.
- Behavior when sources fail, data is delayed, or replicas are not yet updated.
- Operational ownership, how results are measured, and the rollback procedure.
- Supported version/target compatibility and conditions to revisit the decision.
