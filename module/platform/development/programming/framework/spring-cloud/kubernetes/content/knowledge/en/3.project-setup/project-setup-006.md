# Setting spring.application.name and Related Resource Names

## Lesson Objectives

The application name in Spring Boot is part of configuration and metadata, whereas Kubernetes resource names are identifiers used by the API Server, DNS, selectors, and operational components. The two groups of names are often related, yet they are not automatically identical in every situation.

This lesson belongs to the **Project Setup** chapter of the **SPRING_CLOUD_KUBERNETES** module. The module covers integrating Spring applications with Kubernetes through DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher, while practicing RBAC authorization, configuration updates, Pod health monitoring, and selecting the Spring Cloud Kubernetes features truly required for deployment.

After this lesson, you will be able to:

- Set a stable spring.application.name for a Spring Boot application.
- Distinguish application name, Service name, Deployment name, ConfigMap name, and Secret name.
- Design naming conventions that work across DNS, labels, discovery, and logs.
- Avoid coupling display names, artifact names, and Kubernetes resource names in hard-to-control ways.
- Trace from a logical service name to its associated Pods, configuration, and RBAC permissions.

## 1. Why Application Names Matter

A Spring system running on Kubernetes can use several kinds of identifiers at the same time:

| Identifier | Where It Is Used | Example |
| --- | --- | --- |
| spring.application.name | Spring-level configuration and metadata | order-service |
| Artifact name | Build and image | order-service.jar |
| Image name | Registry and Deployment | registry.example/order-service |
| Deployment name | Kubernetes controller | order-service |
| Service name | DNS and internal access endpoint | order-service |
| ConfigMap name | Kubernetes configuration source | order-service-config |
| Secret name | Sensitive data source | order-service-secret |
| Label app | Selectors and observability | order-service |
| Container name | Pod spec and logs | app |

These names can be identical for operational convenience, yet they carry different meanings. spring.application.name is the logical name of the application in the Spring ecosystem. Service name is the DNS name of a Kubernetes resource. ConfigMap name is the name of an object holding configuration. Never assume that changing one name automatically updates all the others.

A good naming convention helps answer quickly:

    which service receives the request
        → which Pods the Service selects
        → which image the Pod runs
        → what the Spring application name is
        → which ConfigMap and Secret the Pod reads
        → which ServiceAccount is used

## 2. Setting spring.application.name

### 2.1. Meaning at the Spring Level

You can set the name in a configuration file:

    spring:
      application:
        name: order-service

Or via an environment variable:

    SPRING_APPLICATION_NAME=order-service

This name is commonly used in metadata, logs, tracing, discovery abstractions, or Spring Cloud components that require an application identifier. It also helps operations teams distinguish instances running the same workload.

The name should remain stable across restarts and rollouts. If the name changes with the Pod name or image tag, looking up logs, configuration, and discovery records becomes unpredictable.

### 2.2. Logical Name vs. Display Name

The application name does not need to be the user-facing product name. For example:

- Product name: Order Management.
- Domain name: Order Management.
- spring.application.name: order-service.
- Service name: order-service.

A logical name should be short, clear, stable, and compliant with the naming rules of every platform it passes through. Long descriptions, accented characters, or marketing names belong in labels, annotations, documentation, or dashboards—not as a service ID.

### 2.3. Avoid Environment-Dependent Names

Do not change spring.application.name to order-service-dev, order-service-staging, or order-service-prod if the application is still the same logical service. Environments should be represented by namespaces, clusters, profiles, labels, or separate metadata.

Environment-dependent names can cause:

- discovery clients to look up the wrong service ID;
- dashboards to split logs into multiple artificial applications;
- ConfigMaps and Secrets to be duplicated under inconsistent rules;
- Spring Cloud LoadBalancer to fail to find instances because the logical name changed;
- watchers to route notifications to the wrong group of applications.

You may use environment suffixes in resource names if your organization mandates strict isolation, but you must clearly decide which logical name is used in code and which resource names are used in the cluster.

## 3. Kubernetes Naming Conventions

### 3.1. Resource Names and Syntax Limits

Kubernetes names often pass through DNS or DNS-label validation rules. Therefore, safe conventions typically use:

- lowercase letters;
- digits;
- hyphens;
- starting and ending with a letter or digit;
- length within the limits of the resource type;
- no spaces, underscores, or accented characters.

Valid convention examples:

    order-service
    order-service-config
    order-service-secret

Problematic examples:

    Order_Service
    order_service
    Order Café
    order.service

Exact rules can differ by resource kind and API version. When designing names used for Services, DNS, and selectors, choose the most conservative character set so names can be reused across contexts.

### 3.2. Service Name

A Service name is a stable access point within a namespace. If a Service named order-service belongs to namespace team-a, clients in the same namespace can use the corresponding logical name:

    http://order-service

Clients in another namespace can use:

    http://order-service.team-a

The Service name should reflect the service clients call, not a specific Pod. Never name a Service after a rollout hash or node name.

### 3.3. Deployment Name

A Deployment name identifies the controller managing rollouts. It can match the Service name for readability:

    Deployment: order-service
    Service: order-service

However, the two resources remain independent. A Deployment might be named order-service while the Service is named order-api if that is the chosen DNS contract. When using two different names, explicitly record the mapping in documentation and labels.

### 3.4. ConfigMap and Secret Names

ConfigMaps and Secrets typically carry suffixes describing their role:

    order-service-config
    order-service-secret
    order-service-tls

Suffixes help readers distinguish resources when inspecting a namespace. Avoid naming a Secret simply order-service if the namespace contains multiple credential types and lacks additional conventions.

Resource names do not protect data. order-service-secret still requires RBAC, secure storage mechanisms, auditing, and credential rotation procedures.

## 4. Keeping Names Consistent Through Clear Mapping

### 4.1. A Minimal Mapping

For the order-service application, you can create a table:

| Concept | Value | Role |
| --- | --- | --- |
| Spring application name | order-service | service ID and Spring metadata |
| Deployment | order-service | rollouts and replicas |
| Service | order-service | internal DNS |
| ConfigMap | order-service-config | non-sensitive configuration |
| Secret | order-service-secret | sensitive data |
| Pod label app | order-service | selectors and queries |
| Container | app | container name inside the Pod |
| ServiceAccount | order-service | workload identity |

This mapping does not force every project to use identical names, but naming must be intentional. If names differ, document the rationale and how they link together.

### 4.2. Logical Name, Resource Name, and Instance Name

Three naming levels must be distinguished:

    application name: order-service
        → resource name: order-service
            → instance: order-service-7d8f9d7c9f-x2k4m

Instance names change whenever Pods are recreated. Application names and Service names should be much more stable. Never embed an instance name inside spring.application.name.

### 4.3. Environment Names

Namespaces are typically where environments or tenants are represented:

    order-service in namespace dev
    order-service in namespace staging
    order-service in namespace production

Three Services with the same name in different namespaces remain three distinct DNS names. This keeps the service ID consistent within the application while isolating resources by namespace.

## 5. Naming in a Spring Boot Project

### 5.1. Basic Configuration

Example application.yaml:

    spring:
      application:
        name: order-service
      profiles:
        active: default

The application name should not default to a local directory name. Directory names or build module names can change for code organization reasons, whereas the service ID is a runtime contract.

### 5.2. Environment Variables in a Deployment

A Pod template can set the name explicitly:

    spec:
      containers:
        - name: app
          image: registry.example/order-service:1.0.0
          env:
            - name: SPRING_APPLICATION_NAME
              value: order-service

If the name is already packaged in application.yaml, repeating it via an environment variable creates two configuration sources. Only repeat it when you intentionally want the environment to override it and have verified precedence order.

Avoid generating the name dynamically from the Pod name unless there is a special requirement. Pod names are useful for instance metadata, not as a stable application identity.

### 5.3. Verifying the Effective Name

After the Pod starts, you can check:

- whether the Pod spec defines env SPRING_APPLICATION_NAME;
- whether startup logs safely display the application name;
- whether secured Actuator endpoints return appropriate metadata;
- which service ID discovery or load balancers use;
- which name configuration watchers route by.

Kubernetes does not verify property values inside the JVM on its own. Manifests only prove that a configuration source was wired into the Pod. The application needs safe logs or metrics to confirm the effective value.

## 6. Naming in Deployments and Services

Illustrative manifest:

    apiVersion: apps/v1
    kind: Deployment
    metadata:
      name: order-service
      namespace: team-a
      labels:
        app.kubernetes.io/name: order-service
        app.kubernetes.io/component: api
    spec:
      replicas: 2
      selector:
        matchLabels:
          app.kubernetes.io/name: order-service
      template:
        metadata:
          labels:
            app.kubernetes.io/name: order-service
            app.kubernetes.io/component: api
        spec:
          containers:
            - name: app
              image: registry.example/order-service:1.0.0
              ports:
                - name: http
                  containerPort: 8080

    ---

    apiVersion: v1
    kind: Service
    metadata:
      name: order-service
      namespace: team-a
      labels:
        app.kubernetes.io/name: order-service
    spec:
      selector:
        app.kubernetes.io/name: order-service
      ports:
        - name: http
          port: 80
          targetPort: http

Key points:

1. The Deployment selector must match the Pod template labels.
2. The Service selector must match the Pod template labels.
3. Service port 80 forwards to the container port named http.
4. Service name is the DNS endpoint, while Deployment name is the controller.
5. Label app.kubernetes.io/name can be used for consistent observability.

Do not include a version label in the Service selector if the Service must receive traffic from both versions during a rollout, unless your routing strategy intentionally requires it.

## 7. Labels, Annotations, and Application Names

### 7.1. Labels for Selection and Grouping

Labels should be used for attributes that need querying or selectors:

    app.kubernetes.io/name: order-service
    app.kubernetes.io/instance: order-service-production
    app.kubernetes.io/component: api
    app.kubernetes.io/part-of: commerce
    app.kubernetes.io/managed-by: platform-team

Do not put long or frequently changing data into labels. Labels are used in indexes, selectors, and dashboards, so they must stay stable.

### 7.2. Annotations for Description or Control

Annotations suit metadata not used to select backends, such as:

    metadata:
      annotations:
        owner.example/team: commerce
        owner.example/runbook: order-service

The application name can be repeated in labels or annotations so observability tools can read it easily. Any repetition must use the exact same value; otherwise, you create three conflicting sources of truth.

### 7.3. Display Names vs. Machine Names

A dashboard might display a friendly name like "Order API". Kubernetes resources and spring.application.name should keep the machine name "order-service". Mapping between the two belongs in labels, annotations, or a service catalog.

## 8. Names Related to ConfigMap and Secret

### 8.1. ConfigMaps by Application

A simple convention:

    order-service-config

When an application has multiple configuration groups, you can split them:

    order-service-app-config
    order-service-observability-config
    order-service-feature-config

Do not split ConfigMaps for every tiny property if doing so makes version tracking and RBAC overly complex. Each group should have a clear operational reason.

### 8.2. Secrets by Purpose

Secret names should state their purpose without revealing values:

    order-service-database
    order-service-payment
    order-service-tls

One Secret containing many unrelated credentials can broaden read permissions unnecessarily. One Secret for everything looks simple at first, yet makes rotation and RBAC scoping harder.

### 8.3. Linking Names via envFrom or Volumes

Example referencing a ConfigMap:

    envFrom:
      - configMapRef:
          name: order-service-config

Example referencing a Secret:

    envFrom:
      - secretRef:
          name: order-service-database

Using envFrom injects many keys into the environment at once. Watch for collisions with other properties. When only a few keys are needed, per-key references make the contract clearer:

    env:
      - name: DB_HOST
        valueFrom:
          secretKeyRef:
            name: order-service-database
            key: host

Renaming a ConfigMap or Secret without updating the Deployment reference prevents new Pods from loading the old source. Therefore, resource renames must be paired with manifest updates and rollout verification.

## 9. Names for DiscoveryClient and Spring Cloud LoadBalancer

### 9.1. Service ID

When code uses discovery or a load balancer, the logical service name is usually a string like order-service or inventory. This string must match the name returned by the discovery provider or a configured mapping.

Conceptual example:

    inventory service ID
        → discovery provider locates instances
        → Spring Cloud LoadBalancer selects an instance
        → HTTP client sends request

Do not use a full URL as a service ID when the abstraction expects a logical name. Conversely, when a client uses standard Service DNS, the URL must reflect the Service name and namespace.

### 9.2. Calling by DNS vs. Service ID

| Call Pattern | String Used | Resolution Source |
| --- | --- | --- |
| Standard HTTP client | http://inventory | Kubernetes DNS and Service |
| Load-balancer-integrated client | http://inventory | Discovery and LoadBalancer per configuration |
| Cross-namespace call | http://inventory.team-a | Namespace-qualified Kubernetes DNS |

The same string inventory can be handled differently depending on the client. When switching from a plain HTTP client to a LoadBalancer-enabled client, recheck dependencies, discovery providers, timeouts, and target logs.

### 9.3. Inconsistent Names Are Subtle Bugs

Example:

- spring.application.name is order-api;
- Deployment is order-service;
- Service is order;
- ConfigMap is order-config;
- code calls service ID order-service.

None of these names is inherently invalid in isolation, yet unclear mappings cause confusion in lookups, logs, and configuration. Create a mapping table and use smoke tests to verify the wiring.

## 10. Names for Configuration Watcher

Configuration Watcher needs to know which resources relate to which applications. Application names and ConfigMap names should share a stable relationship, though a watcher does not automatically infer every mapping from suffixes alone.

The design must specify:

- which ConfigMaps or Secrets the watcher monitors;
- which namespace the resources live in;
- what name identifies the target application receiving notifications;
- whether replicas share the same application name;
- where the refresh endpoint or notification channel points;
- in what order the watcher and Deployment are updated when renaming a ConfigMap.

A possible convention:

    spring.application.name = order-service
    ConfigMap = order-service-config
    Secret = order-service-secret

This convention helps readers infer the relationship, yet explicit watcher configuration is still required. The config suffix is not an automatic protocol.

## 11. Namespaces and Fully Qualified Names

### 11.1. Same Name Across Different Namespaces

Kubernetes permits identical resource names in different namespaces:

    order-service/team-a
    order-service/team-b

Service DNS includes the namespace in its fully qualified name:

    order-service.team-a.svc.cluster.local

Applications should not hardcode the fully qualified name if the cluster domain or namespace can differ across environments. Place the namespace in configuration whenever cross-namespace calls are genuinely required.

### 11.2. Knowing a Resource Name Does Not Replace Permissions

Knowing the exact ConfigMap name does not permit a Pod to read it. RBAC still determines which resources a ServiceAccount can get, list, or watch. Similarly, knowing a Service name does not guarantee NetworkPolicy permits the connection path.

When diagnosing, separate three questions:

1. Does the resource exist with that exact name and namespace?
2. Is the client resolving or accessing the right resource?
3. Does the client's identity have appropriate permissions and network access?

## 12. Naming Rules Should Be Unified from the Start

A pragmatic convention for Spring services:

| Item | Recommended Rule |
| --- | --- |
| spring.application.name | lowercase, hyphenated, stable logical service name |
| Deployment | usually matches the logical service for easy tracing |
| Service | matches the logical endpoint name unless a special mapping exists |
| ConfigMap | logical service + config suffix |
| Secret | logical service + secret purpose |
| Pod label | app.kubernetes.io/name matching application name |
| Container | role name such as app, proxy, metrics |
| Namespace | environment or organizational boundary |
| Image | registry + logical service + version or digest |

This rule set is not the only standard. What matters is that names are:

- stable;
- instance-independent;
- valid in Kubernetes syntax;
- easy to trace from logs to resources;
- not obscuring security boundaries;
- backed by clear ownership and mapping documentation.

## 13. A More Complete Manifest

The example below illustrates how to keep names consistent:

    apiVersion: v1
    kind: ConfigMap
    metadata:
      name: order-service-config
      namespace: team-a
      labels:
        app.kubernetes.io/name: order-service
    data:
      application.yaml: |
        spring:
          application:
            name: order-service
        orders:
          max-items: 20

    ---

    apiVersion: apps/v1
    kind: Deployment
    metadata:
      name: order-service
      namespace: team-a
      labels:
        app.kubernetes.io/name: order-service
    spec:
      replicas: 2
      selector:
        matchLabels:
          app.kubernetes.io/name: order-service
      template:
        metadata:
          labels:
            app.kubernetes.io/name: order-service
        spec:
          containers:
            - name: app
              image: registry.example/order-service:1.0.0
              env:
                - name: SPRING_CONFIG_ADDITIONAL_LOCATION
                  value: file:/etc/order-service/
              volumeMounts:
                - name: application-config
                  mountPath: /etc/order-service
                  readOnly: true
          volumes:
            - name: application-config
              configMap:
                name: order-service-config

    ---

    apiVersion: v1
    kind: Service
    metadata:
      name: order-service
      namespace: team-a
    spec:
      selector:
        app.kubernetes.io/name: order-service
      ports:
        - name: http
          port: 80
          targetPort: 8080

This manifest demonstrates direct mapping:

- application name is order-service;
- ConfigMap name is order-service-config;
- Deployment and Service share the logical name;
- label selectors use the application name;
- the ConfigMap is mounted into the container;
- Spring is instructed to add an extra file location.

This remains a skeleton example. Verify how your Spring Boot version handles file locations, profiles, config source ordering, and file updates. Do not treat mounting a ConfigMap as proof that all beans have reloaded.

## 14. Renaming Safely

Renaming a resource is a contract change, not a one-line edit:

    old name
      → referencing manifests
      → client service calls
      → DNS
      → RBAC or watchers
      → dashboards and runbooks

Before renaming:

1. List all places using the old name within the project and provided manifests.
2. Identify which clients call the Service via DNS or service ID.
3. Check which ConfigMaps, Secrets, and watchers reference the name.
4. Decide whether an alias or forwarding Service is needed during transition.
5. Roll out in order so no endpoint gap occurs.
6. Verify discovery, requests, logs, and rollback.

When renaming a Service in a system with clients calling the old DNS name, deleting the old Service before clients update causes downtime. If you only want to change a display name, use labels or annotations instead of changing the service ID.

## 15. Observing Effective Names

When a request fails to reach a service, trace along the chain:

    name in code
        → HTTP client configuration
        → service ID or DNS
        → Service name and namespace
        → selector
        → Pod labels
        → spring.application.name inside the process

Practical questions:

- Is code calling inventory or inventory.team-a?
- Is the client using LoadBalancer or plain DNS?
- Does the Service have the right name and namespace?
- Does the selector match Pods of that workload?
- Do the Pods carry the right labels?
- Is spring.application.name in logs equal to order-service?
- Do the ConfigMap and Secret have the right suffixes?

Names can be inspected in manifests and operational outputs. Never use a Pod name as a substitute for the application name.

## 16. Names in Logs, Metrics, and Traces

A request spanning multiple replicas needs consistent metadata:

- application name;
- namespace;
- deployment or workload;
- Pod name;
- container name;
- version or image digest;
- trace ID or correlation ID.

Application name should be the stable grouping field for dashboards. Pod name should be the instance field for investigating a specific replica. Version should represent the release rather than being mixed into the application name.

Example log metadata format:

    application=order-service
    namespace=team-a
    pod=order-service-7d8f9d7c9f-x2k4m
    version=1.0.0

Never dump Secrets, tokens, or the entire environment into logs just to verify a name.

## 17. Common Misconceptions

**"spring.application.name automatically creates a Kubernetes Service."** It is a Spring configuration property and does not create Kubernetes resources. A Service must be declared via manifests, charts, or deployment tools.

**"Deployment and Service names must be identical."** Not mandatory, though matching names make tracing easier. If they differ, maintain a clear mapping.

**"Renaming a Pod renames the application."** Pod names are instance identifiers generated by controllers. Application identity should stay stable independently of Pods.

**"ConfigMap order-service-config is guaranteed to be used by order-service."** Inspect the Pod spec, volumes, or config client. Similar names only establish a convention, not an automatic binding.

**"Including the environment name in spring.application.name makes management easier."** That can cause discovery, logs, and dashboards to split one service into multiple identities. Namespaces or metadata are usually better for representing environments.

**"A Secret name alone protects credentials."** Names are only identifiers. Protection depends on RBAC, storage security, auditing, rotation, and log hygiene.

**"LoadBalancer always resolves Service names using DNS."** Resolution depends on the client, discovery provider, and configuration. Always verify the actual resolution path.

**"Only application.yaml needs to be changed."** If the name is referenced in Services, ConfigMaps, watchers, client code, or dashboards, every related mapping must be updated.

## 18. Naming Setup Checklist

### Spring Application

- [ ] spring.application.name is set explicitly and remains stable.
- [ ] Name uses lowercase letters and hyphens.
- [ ] Name does not depend on Pod, node, or image tag.
- [ ] Configuration source for application name is not unintentionally overridden.
- [ ] Logs or metrics safely include the application name.

### Kubernetes

- [ ] Deployment name and Service name have a clear mapping.
- [ ] ConfigMap names include purpose-describing suffixes.
- [ ] Secret names state clear purpose without exposing data.
- [ ] Pod labels match the Deployment selector.
- [ ] Service selector matches Pod labels.
- [ ] Namespace is documented in manifests and documentation.

### Spring Cloud Kubernetes

- [ ] Service ID in discovery matches the chosen mapping.
- [ ] Clients clearly know whether they use DNS or LoadBalancer.
- [ ] Config client references the right ConfigMap or Secret.
- [ ] Watcher monitors the right resources and target applications.
- [ ] RBAC grants the right ServiceAccount access to the exact resource names needed.

### Operations

- [ ] Dashboards group by application name and break down by namespace and version.
- [ ] Runbooks include the mapping from logical names to resources.
- [ ] Renaming procedures include client verification and rollback.
- [ ] Secret values are never logged during troubleshooting.

## 19. Self-Check for Understanding

**Question 1: Is spring.application.name a mandatory name for the Kubernetes Service?**

No. It is a Spring-level logical name. You can give the Service the same name for easier tracing, but the Kubernetes Service must still be declared with its own selector.

**Question 2: Why shouldn't you use the Pod name as spring.application.name?**

Because Pod names change whenever replicas are replaced or rolled out. The application name must stay stable so discovery, logs, metrics, and configuration identify the same service.

**Question 3: Can the Service name and Deployment name be different?**

Yes. The two resources have different responsibilities. Document which Service points to which Deployment labels and which name clients use to call it.

**Question 4: What must be checked when renaming a ConfigMap?**

Check volumes, env vars, config clients, watchers, RBAC, rollouts, and any runbooks or automation referencing the old name. A new name does not automatically update old references.

**Question 5: How do you represent environments without changing application identity?**

Use namespaces, clusters, profiles, labels, annotations, or deployment metadata. Keep the application name stable if it remains the same logical service.

**Question 6: Why must service ID be distinguished from DNS name?**

Because a standard HTTP client and a client with discovery/load balancing may interpret the exact same string differently. Distinguishing both helps choose the right configuration, dependencies, and verification steps.

## Conclusion

spring.application.name anchors identity at the Spring level, while Deployment, Service, ConfigMap, Secret, and label names form the identifier network at the Kubernetes level. Names can be designed consistently like order-service, yet similarity is only valuable when the mappings between them are explicitly declared and verified.

Choose a stable logical name, use namespaces to separate environments, use suffixes to describe configuration types, keep selectors aligned with labels, and trace the full path from service ID to Pod. When names are well organized, DiscoveryClient, Spring Cloud LoadBalancer, ConfigMap, Secret, and Configuration Watcher become far easier to configure, observe, and operate.
