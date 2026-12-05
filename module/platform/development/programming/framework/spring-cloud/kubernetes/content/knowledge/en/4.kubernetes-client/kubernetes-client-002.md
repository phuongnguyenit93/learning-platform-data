# Comparing Supported Capabilities Across Clients

## Lesson Objectives

A Spring application running in Kubernetes can interact with the Kubernetes API using different clients or through a Spring Cloud Kubernetes integration layer. Each option supports a different set of capabilities, programming models, and levels of control. Choosing a client purely by library name or from an online snippet easily leads to unnecessary dependencies, overly broad RBAC permissions, and behavior that does not match what the application needs.

This lesson belongs to the **Kubernetes client** chapter of the **SPRING_CLOUD_KUBERNETES** module. The module covers integrating Spring applications with Kubernetes via DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher, while practicing RBAC authorization, configuration updates, Pod health monitoring, and selecting only the Spring Cloud Kubernetes features truly needed for deployment.

After this lesson, you will be able to:

- Distinguish Kubernetes Java client, Fabric8, and the Spring Cloud Kubernetes abstraction layer.
- Compare capabilities for reading, writing, watching, informers, discovery, and configuration.
- Evaluate dependencies, API models, async support, testability, and RBAC requirements.
- Choose a client based on requirements rather than enabling every feature.
- Build a capability matrix and verify it against the release in use.

## 1. "Client" Can Refer to Several Different Layers

In a Spring Cloud Kubernetes system, the word "client" is commonly used for at least three distinct layers:

    Spring application
        -> Spring Cloud Kubernetes abstraction
            -> client implementation
                -> Kubernetes API Server

These three layers do not share the same responsibilities:

| Layer | Responsibility | Example Questions |
| --- | --- | --- |
| Spring Cloud Kubernetes | Provides Spring application-level integrations | Is there a DiscoveryClient, config integration, or watcher? |
| Kubernetes client library | Builds requests, models resources, watches, and handles responses | Does it offer typed APIs, async, informers, or a DSL? |
| Kubernetes API Server | Authenticates, enforces RBAC, stores objects, and emits events | Is the identity allowed to get, list, or watch the resource? |

Spring Cloud Kubernetes may package or select different implementations depending on the module and release line. Therefore, "using Spring Cloud Kubernetes" alone is not enough to tell whether the code uses Fabric8 or Kubernetes Java client. Actual dependencies and modules must be checked against the project's release.

## 2. Three Options to Distinguish

### 2.1. Kubernetes Java Client

Kubernetes Java client is a Java client oriented toward the Kubernetes API with its corresponding models and API groups. It fits well when the application needs control close to the API Server:

- calling resource APIs directly;
- using typed Kubernetes models;
- performing CRUD operations;
- tracking changes with watches;
- using async or callback mechanisms depending on the API;
- handling requests, responses, and errors at a lower level.

In return, the application must design many parts itself: caching, retries, domain mapping, lifecycles, reconnect handling, and permission boundaries.

### 2.2. Fabric8 Kubernetes Client

Fabric8 provides a Java client with a DSL and fluent programming model. It is often chosen when Java teams want to manipulate resources with an expressive API that supports watches, informers, CRUD, and related utilities.

Commonly considered strengths:

- readable DSL for many resource types;
- typed resource models;
- watches and informers;
- mock server or test utilities depending on the module;
- library-level client handling mechanisms.

Development teams still need to check which resources, verbs, and API versions the client supports. A convenient DSL does not alter RBAC requirements.

### 2.3. Spring Cloud Kubernetes Integration

The Spring Cloud Kubernetes layer targets Spring application needs rather than exposing the entire Kubernetes API. It can connect Kubernetes to familiar abstractions:

- DiscoveryClient;
- ServiceInstance;
- Spring Cloud LoadBalancer;
- configuration sources from ConfigMap or Secret;
- Configuration Watcher;
- health or related information depending on the module.

This layer is suitable when the application wants Spring Cloud behavior and wants to minimize direct API-calling code. It is not always suitable for business controllers that need deep manipulation across many Kubernetes resources.

## 3. High-Level Capability Matrix

The following table is for orientation. "May" or version-dependent entries mean the capability depends on the module, version, implementation, and configuration; it is not a guarantee that every release exposes the exact same API.

| Capability | Kubernetes Java client | Fabric8 | Spring Cloud Kubernetes |
| --- | --- | --- | --- |
| Basic resource CRUD | Yes | Yes | Usually scoped to integration |
| Typed Kubernetes models | Yes | Yes | Used indirectly via integration |
| Fluent DSL | More limited, depends on API | Core strength | Not a primary goal |
| Resource watch | Yes | Yes | Used internally for discovery, config, or watcher depending on feature |
| Informer and local cache | Can be built or use client support | Has corresponding utilities depending on version | Typically managed internally, not a general business API |
| Spring Cloud DiscoveryClient | Not provided directly | Not provided directly | Primary goal of the discovery module |
| Spring Cloud LoadBalancer | Not provided directly | Not provided directly | Can integrate with suitable module and config |
| ConfigMap, Secret as Spring properties | Implement yourself | Implement yourself or use integration | Primary goal of the config module |
| Configuration Watcher | Design yourself | Provides watch primitives | Provides watcher integration per release |
| Controller framework | Build yourself | Can be built on top of the client | Not a primary goal |
| API control | High | High | Higher-level abstraction |
| Spring code to write | More | More | Less for already supported capabilities |

Do not pick a client just because of a "Yes" in one row. Ask whether that capability matches the exact implementation, namespace, resource, verb, lifecycle, and failure behavior your application requires.

## 4. Comparison by Functional Group

### 4.1. Reading Resources

Both Kubernetes Java client and Fabric8 can read Kubernetes resources given matching dependencies and API groups. Questions to check:

- Does the resource have a typed model in the client?
- Is the API version supported?
- Can you read by name, namespace, or label selector?
- Are missing resources and Forbidden responses handled?
- Is the response mapped to a dedicated domain object?

Spring Cloud Kubernetes usually hides the request behind an integration. For example, an application can receive properties from a ConfigMap without calling the ConfigMap API itself. The benefit is less code; the limitation is depending on how the integration selects resources, keys, namespaces, and precedence.

### 4.2. Creating, Updating, and Deleting Resources

Low-level clients can usually create, update, patch, or delete resources. This group carries higher risk than read-only operations:

| Operation | Questions to Answer |
| --- | --- |
| Create | What happens if the object already exists? |
| Update | Is `resourceVersion` or optimistic concurrency required? |
| Patch | Which patch type is used and which fields are modified? |
| Delete | Does deleting the object trigger a controller to recreate a replacement? |
| Apply | Who is the field manager and could conflicts occur? |

Spring Cloud Kubernetes integration is generally not intended to turn a business application into a Kubernetes controller. If the application needs to create Deployments, modify Services, or manage CRDs, evaluate a low-level client or an operator framework directly rather than forcing discovery/config abstractions into that role.

### 4.3. Watch

Watch lets you receive resource changes instead of polling continuously. A watch can terminate due to:

- closed connection;
- timeout;
- overly old resource version;
- authentication or authorization errors;
- API Server returning an error;
- client needing to reconnect.

Kubernetes Java client and Fabric8 provide watch primitives in their own ways. Applications using watches directly must handle reconnects, duplicate events, delete events, relative ordering, and initial state.

In Spring Cloud Kubernetes integrations, watches may be used internally for discovery or configuration. Users must know whether the integration manages reconnects and caching automatically or only emits a one-off signal. Do not infer behavior merely because a dependency contains a class named Watch.

### 4.4. Informers and Caching

An informer typically combines an initial list, a watch, and a local cache. This model reduces repeated requests and delivers normalized events to subscribers. However, the cache can be stale for a window and requires resyncing.

| Approach | Advantages | Risks |
| --- | --- | --- |
| Direct read per request | Data close to API state at read time | Increases latency and API Server load |
| Raw watch | Fast notification of changes | Must handle reconnects and initial state manually |
| Informer/cache | Reduces load, provides event handlers | Has staleness lag; requires lifecycle and memory management |
| Spring integration | Minimal application code | Behavior depends on module and configuration |

If the application uses a discovery cache, decide how it behaves when the cache is empty or stale. Avoid sending requests to a deleted instance simply because the cache has not yet processed the delete event.

## 5. Comparing Models and Programming APIs

### 5.1. Typed Models

Typed models let the compiler check many fields and make code more readable. However, the Kubernetes API has multiple versions, extension resources, and optional fields. Code must still handle:

- absent fields;
- resources newer than the client model;
- unknown fields;
- conversions between API versions;
- CRDs without compile-time models.

### 5.2. Fluent DSL

Fabric8's DSL can make manipulating manifests in Java clearer, yet long DSL chains still need review like infrastructure-control code. Do not build resources with a chain of fluent calls without tests covering name, namespace, selector, and owner references.

### 5.3. Low-Level HTTP or API Access

Kubernetes Java client gives more direct control over requests and responses. It fits when you need:

- specialized API endpoints;
- specific fields or query parameters;
- exact status code handling;
- integration into an internal framework.

In exchange, code carries more transport details and can couple tightly to the API client.

### 5.4. Spring Abstractions

Spring Cloud Kubernetes lets application code work with ServiceInstance, property sources, or Spring events instead of Kubernetes models everywhere. This is a strong fit when the goal is application-level behavior:

    service ID
        -> DiscoveryClient
        -> ServiceInstance
        -> LoadBalancer
        -> HTTP client

If the goal is updating a Deployment or inspecting a CRD's owner references, this abstraction may fall short.

## 6. Discovery and Which Client Fits?

Discovery in Spring Cloud Kubernetes involves two separate questions:

1. Which Kubernetes data can the underlying client read?
2. Does the integration convert that data into a DiscoveryClient and ServiceInstance?

Neither Kubernetes Java client nor Fabric8 becomes a Spring Cloud DiscoveryClient on its own. An adapter module or integration code is required.

When evaluating discovery, check:

- whether the service ID comes from the Service name, labels, or metadata;
- whether only the current namespace or cross-namespace discovery is supported;
- whether instance URIs use cluster IP, endpoints, or specific ports;
- whether only Ready Pods are included;
- whether instance metadata is preserved;
- how the cache refreshes during scaling or rollouts;
- how an empty instance list is handled.

Logical flow example:

    inventory
        -> discovery provider
        -> list of ServiceInstance
        -> Spring Cloud LoadBalancer
        -> request to inventory

The client's class name alone does not answer all of the questions above. You must inspect the discovery module and its actual configuration.

## 7. ConfigMap, Secret, and Spring Configuration

### 7.1. Direct Read vs. Integration

If using Kubernetes Java client or Fabric8 directly, the application can:

- get ConfigMap;
- get Secret;
- read keys inside data;
- map them to properties manually;
- decide precedence rules;
- handle refresh logic itself.

If using Spring Cloud Kubernetes config integration, the application lets the Spring Environment receive properties from Kubernetes sources through module-supported mechanisms. This reduces boilerplate, but you still need to understand:

- how resource names are inferred or configured;
- which namespaces are read;
- which keys are mapped;
- what priority the property source has;
- how API errors are handled;
- whether Secrets are logged or exposed safely.

### 7.2. A Secret Is Not Just a Renamed ConfigMap

Clients can read both ConfigMaps and Secrets, but the two resource types have different security purposes. Having a "get resource" capability does not make Secret handling safe. Verify:

- whether the ServiceAccount is permitted to read Secrets;
- whether permissions are overly broad across all Secrets;
- whether logs print data values;
- whether diagnostic endpoints expose properties;
- whether rotation creates new Pods or refreshes beans.

### 7.3. Configuration Updates

A client supporting ConfigMap watches does not mean every Spring bean automatically updates its values. Distinguish the steps:

    resource changed
        -> client receives event
        -> Environment or source is updated
        -> bean receives refresh
        -> new requests use new values

If any step is missing, the application keeps using old values. Spring Cloud Kubernetes can provide integration for certain steps, while the application must design bean lifecycles.

## 8. RBAC by Capability

Each client or integration needs permissions matching how it queries the API. Orientation table:

| Capability | Resources Potentially Needed | Verbs Potentially Needed |
| --- | --- | --- |
| Read ConfigMap by name | configmaps | get |
| Read Secret by name | secrets | get |
| Service discovery | services | get, list, watch depending on mode |
| Endpoint discovery | endpoints or EndpointSlice | get, list, watch depending on mode |
| Config watch | configmaps, secrets | get, list, watch depending on mode |
| Controller | managed resources | get, list, watch, create, update, patch, delete per design |

This is a high-level capability matrix, not a complete RBAC manifest. Clients using informers usually need list and watch. Code that only gets a single resource by name may need fewer permissions.

Permission-granting workflow:

1. Choose the capability the application actually needs.
2. Identify the API resources and namespaces.
3. Observe actual requests or check release documentation.
4. Grant the minimal verbs.
5. Test with the exact ServiceAccount.
6. Verify behavior when access is denied.

Never grant cluster-admin just because a client returns 403. A 403 error is evidence to fix the permission mapping, not a reason to open the entire cluster.

## 9. Async, Reactive, and Blocking

Clients may offer blocking APIs, async callbacks, CompletableFuture, or reactive integrations depending on the library and module. Do not choose based solely on the word "async."

Questions to check:

- does the request occupy an application thread while waiting;
- which executor runs callbacks;
- which thread processes watch events;
- does reconnect block startup;
- are timeouts configured on the client, HTTP layer, or both;
- when the API Server is slow, can thread pools saturate.

A Spring MVC app using a blocking client may work well if requests to Kubernetes are not on the hot business request path. A background watcher needs its own lifecycle and executor. A reactive app must verify whether the client integrates properly with backpressure rather than wrapping a blocking API in a scheduler and calling it reactive.

## 10. Retries, Reconnects, and API Server Errors

Every Kubernetes client encounters network errors, timeouts, 401, 403, 404, 409, and stale resource versions. Each error has a distinct meaning:

| Error | Likely Interpretation | Handling Direction |
| --- | --- | --- |
| 401 | Invalid credentials or token | Check identity and token lifecycle |
| 403 | Authenticated identity lacks permission | Fix RBAC for the target resource and verb |
| 404 | Resource does not exist or wrong namespace | Verify name, namespace, and creation timing |
| 409 | Conflict or changed resourceVersion | Re-read, merge, or conditionally retry |
| Timeout | Slow network or API Server | Bounded timeouts, backoff, and metrics |
| Watch closed | Watch connection ended | Reconnect and resync per client mechanism |

Retries should not be applied uniformly to all errors. Retrying Forbidden infinitely only generates load and masks misconfiguration. Retrying a closed watch usually requires resuming from an appropriate resource state.

## 11. Testing and Mocking

### 11.1. Unit Tests at the Mapping Layer

Logic that converts a ConfigMap or ServiceInstance into a domain object should be tested without a cluster:

- key present;
- key missing;
- empty value;
- different namespace;
- instance missing a port;
- incomplete metadata;
- errors mapped to appropriate exceptions.

### 11.2. Mock Server or Fake Client

Fabric8 and Kubernetes Java client can offer different testing utilities depending on the version. A mock server is useful for verifying HTTP requests, status codes, and resource responses. A fake client or in-memory server is useful for testing CRUD and watch flows at the library level.

Do not assume a fake client fully simulates:

- real RBAC;
- NetworkPolicy;
- API Server latency;
- admission webhooks;
- scheduler behavior;
- controller reconciliation;
- cluster eventual consistency.

### 11.3. Integration Tests

Integration tests against a real cluster or Kubernetes test environment should verify:

- ServiceAccount;
- Role and RoleBinding;
- namespace;
- ConfigMap, Secret;
- Service selectors;
- watch reconnects;
- rollouts and readiness;
- resource cleanup.

A passing unit test does not prove production Pods have proper permissions or DNS. A passing integration test should also record cluster and client versions for reproducibility.

## 12. Observing the Client in Production

The client should emit signals that help distinguish API errors from application errors:

- Kubernetes API request count by resource and verb;
- request latency;
- 401, 403, 404, 409, and 5xx error counts;
- watch reconnect count;
- cached data age;
- timestamp of the latest discovery/config update;
- number of observed instances;
- property refresh duration;
- namespace and application name, without logging Secret values.

Logs should include:

    application=order-service
    capability=config
    resource=configmaps/order-service-config
    namespace=team-a
    result=success

Do not log tokens, Secret payloads, or full API responses. On errors, record the status code, reason, and enough correlation ID context for tracing.

## 13. When to Use a Direct Client?

A direct client fits better than a Spring abstraction layer when:

- you need to manage Kubernetes resources outside discovery/config scope;
- you need to build a controller or operator;
- you need to manipulate CRDs;
- you need to patch specific fields;
- you need custom domain-specific watch and cache handling;
- the application is a Kubernetes management tool rather than a business service.

When using a direct client, the application takes responsibility for:

- client lifecycle;
- authentication;
- RBAC;
- timeouts;
- retries;
- reconnects;
- threads or executors;
- caching;
- error mapping;
- testing and observability.

A business service that only needs to call an internal Service should not add a direct client just for name resolution. Kubernetes Services and DNS may already be enough.

## 14. When to Use Spring Cloud Kubernetes?

The Spring Cloud Kubernetes layer fits better when:

- the application already uses DiscoveryClient;
- you need ServiceInstance entries for LoadBalancer;
- you want to load ConfigMaps or Secrets into Environment;
- you want to use module-supported watcher mechanisms;
- you want to minimize Kubernetes API code in business services;
- you need integration with Spring lifecycles and abstractions.

Before choosing it, check:

1. Which module provides the capability?
2. Which client implementation gets pulled in?
3. Which resources and verbs does the capability require?
4. How are namespaces and resource names resolved?
5. What happens when the API Server is unreachable?
6. Are caching, watching, and refreshing managed automatically?
7. Can unused capabilities be disabled to reduce permissions?

## 15. Process for Building a Project Capability Matrix

Do not start with a list of every class in a dependency. Start from use cases:

| Use Case | Desired Outcome | Client or Integration Needed | Expected Permissions | How to Verify |
| --- | --- | --- | --- | --- |
| Call inventory via DNS | Successful HTTP request | Kubernetes client not strictly needed | No API reads if using DNS | Service, endpoints, smoke test |
| Retrieve instance list | ServiceInstance | Discovery integration | Service, endpoints, or EndpointSlice | Discovery count and requests |
| Read feature flag | Spring property | Config integration or volume | ConfigMap get/list/watch per mode | Safe property version check |
| Read token | Credential | Secret reference or config integration | Minimal Secret get | Ensure value is not logged |
| Refresh feature flag | Bean uses new value | Watcher and refresh lifecycle | watch on the same resource | Verify across all replicas |
| Create resource | New object | Direct client or controller | create, get, update | Integration tests and audit |

From this table, choose the implementation with the fewest unnecessary capabilities. Extra capabilities usually pull in extra dependencies, RBAC permissions, and failure modes.

## 16. How to Identify the Actual Client in a Project

When permitted to inspect a project under your team's workflow, determine:

- direct dependencies;
- transitive dependencies;
- selected Spring Cloud Kubernetes modules;
- instantiated implementation beans;
- configuration properties enabling which client;
- whether the runtime image contains the same dependencies as the build environment.

Do not infer the client from a starter name or an outdated tutorial. A release can reorganize modules, split starters, or swap the default implementation.

In this lesson, no build tools are run. When the project is inspected at the appropriate step, record the findings as a capability record containing:

    Spring Boot version
    Spring Cloud release
    Spring Cloud Kubernetes modules
    Kubernetes client implementation
    enabled capabilities
    required RBAC
    verified behavior

## 17. Comparing Sample Scenarios

### Scenario A: Calling a Service via DNS

order-service calls inventory via its Service name. There is no need to list Pods or Endpoints from inside the application. Choosing a direct client increases the operational surface area without adding value.

Capabilities needed:

- DNS;
- Service;
- readiness;
- HTTP timeouts;
- controlled retries.

### Scenario B: Code Uses DiscoveryClient

The application needs service IDs and lists of ServiceInstance objects. Spring Cloud Kubernetes discovery integration fits better than writing a custom adapter if the module already supports the requirements.

Verify:

- discovery provider;
- namespace;
- queried resources;
- caching;
- instance ports;
- behavior on an empty list.

### Scenario C: Controller Managing CRDs

The application needs to watch, reconcile, update status, and handle resourceVersion. The Spring Cloud Kubernetes discovery/config layer is not the right primary tool for this use case. A direct client or controller framework is more suitable.

### Scenario D: Dynamic ConfigMap Updates

If a rollout is acceptable, using volumes or environment variables per deployment policy can be simpler than a watcher. If dynamic refresh is needed, you must inspect client watches, RBAC, event routing, and bean lifecycles.

## 18. Common Misconceptions

**"Kubernetes Java client and Fabric8 are two names for the same API."** They are different libraries with different models, DSLs, lifecycles, and programming APIs.

**"Having Fabric8 automatically gives you a DiscoveryClient."** A Kubernetes client provides API operations. DiscoveryClient is a Spring abstraction that requires an integration or adapter.

**"Spring Cloud Kubernetes supports every Kubernetes resource."** Integrations typically focus on discovery, config, load balancing, watchers, and health by module. Deep CRUD or controller logic may fall outside scope.

**"If the client supports watch, the application already reloads."** Watching only receives changes. You still need to wire events to configuration sources and bean lifecycles.

**"Get permission is enough for an informer."** Informers usually require an initial list and watch. Actual permissions depend on how the implementation operates.

**"Retrying 403 will resolve the error."** 403 is a permission error that requires fixing RBAC. Retrying only increases request volume.

**"A fake client simulates a real cluster."** A fake client does not replace testing RBAC, networking, webhooks, the scheduler, and eventual consistency.

**"Adding every module avoids having to choose."** Extra modules expand dependencies, permissions, and failure paths to monitor. Choose based on a capability matrix.

## 19. Client Selection Checklist

### Requirements

- [ ] Does the application truly need to call the Kubernetes API?
- [ ] Is the need DNS, discovery, config, watcher, or resource CRUD?
- [ ] Are CRDs, controllers, or reconciliation loops needed?

### Capabilities

- [ ] Does the client support the required resources and API versions?
- [ ] Does it provide suitable typed models, watch, informer, async, or patch support?
- [ ] Does the Spring integration offer the desired abstraction?
- [ ] Are caching and reconnects managed in an acceptable way?

### Security and Operations

- [ ] Which ServiceAccount is used?
- [ ] What are the RBAC resources and verbs?
- [ ] Can permissions be scoped to a namespace or resource name?
- [ ] Do logs avoid Secrets and tokens?
- [ ] Are there metrics for API errors, latency, and reconnects?

### Testing

- [ ] Are there unit tests for mapping and error handling?
- [ ] Are there appropriate mocks or integration tests?
- [ ] Is behavior tested for slow APIs, 403 responses, missing resources, and watch reconnects?
- [ ] Are the verified implementation and release documented?

## 20. Self-Check Questions

**Question 1: Does Kubernetes Java client or Fabric8 automatically provide Spring Cloud's DiscoveryClient?**

No. They are clients for interacting with the Kubernetes API. DiscoveryClient requires a Spring Cloud-level integration or adapter.

**Question 2: When is the Spring Cloud Kubernetes layer a better fit than a direct client?**

When the application needs discovery, ServiceInstance, load balancing, ConfigMap or Secret integration, and wants to use Spring abstractions instead of managing API requests directly.

**Question 3: When is a direct client a better fit?**

When you need deep resource CRUD or patching, CRD manipulation, building controllers, domain-specific watch/cache handling, or managing Kubernetes resources directly.

**Question 4: Why must you verify the actual client implementation per release?**

Because modules, starters, default implementations, and capabilities can change across versions. An integration name alone is not enough to conclude dependencies and behavior.

**Question 5: Does a watch guarantee that Spring beans use the new value?**

No. A watch only receives changes. You also need source reloading, event routing, and refresh-aware bean lifecycles.

**Question 6: Why does a capability matrix help reduce risk?**

It connects use cases to resources, verbs, dependencies, failure behaviors, and verification steps. This helps projects avoid enabling unnecessary capabilities and permissions.

## Conclusion

Kubernetes Java client and Fabric8 provide low- to mid-level API interaction, whereas Spring Cloud Kubernetes focuses on bridging Kubernetes capabilities into Spring abstractions. There is no single best client for every use case. The right choice depends on whether the application needs DNS, discovery, config, watching, or direct resource control.

Build a capability matrix before choosing dependencies: specify resources, verbs, namespaces, caching, watches, retries, tests, and observability signals. Then verify the actual implementation for the release in use. The right client is the one that fulfills the application contract with least privilege and explainable failure behavior.
