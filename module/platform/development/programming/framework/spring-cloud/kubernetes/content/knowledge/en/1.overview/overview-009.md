# Learning Roadmap and Hands-On Application Model

Spring Cloud Kubernetes is a collection of integrations that help Spring applications work with Kubernetes capabilities. A good learning path does not start by enabling every starter; instead, it starts with a small application, clearly identifying which data must come from the cluster, which services must be called, which configuration needs to change, and which states need to be observed.

This lesson belongs to the **Overview** chapter of the **Spring Cloud Kubernetes** (`SPRING_CLOUD_KUBERNETES`) module. The module focuses on integrating Spring applications with Kubernetes via `DiscoveryClient`, `ConfigMap`, `Secret`, Spring Cloud LoadBalancer, and Configuration Watcher; while practicing RBAC, configuration updates, Pod health monitoring, and selecting the exact features needed for deployment.

The goal of this lesson is to turn a deployment requirement into a verifiable roadmap. After completing it, you will be able to build a `catalog-service` model calling `inventory-service`, load configuration appropriately, assign least-privilege permissions, and know when to use Kubernetes DNS instead of application-side discovery.

## 1. Start from the Problem, Not from the Library

Suppose a team is building a store system consisting of two applications:

- `catalog-service` returns the product list and needs a configurable display message, default page size, and connection details for the inventory service.
- `inventory-service` returns the remaining stock count of a product.

Both applications run in the `shop` namespace. The application needs the following capabilities:

| Need | Question to Answer | Capabilities to Evaluate |
|---|---|---|
| Load configuration | Where do values come from and do they change while the Pod runs? | Spring Boot Config Data, ConfigMap, Secret, volume, or environment variables |
| Call services | Does the application need to fetch instance lists itself? | Service DNS or `DiscoveryClient` |
| Select instances | Who selects the backend for each request? | Kubernetes Service or Spring Cloud LoadBalancer |
| Updates | After a ConfigMap changes, which beans must receive the new value? | Rollout, refresh, Configuration Watcher, or on-demand reading |
| Authorization | Which component needs to call the Kubernetes API and what permissions does it need? | ServiceAccount, Role, RoleBinding |
| Health | When should a Pod start receiving traffic? | Startup, readiness, and liveness probes |

Each question is a separate decision. `ConfigMap` solves providing configuration; it does not automatically solve whether already-created beans receive updated values. `DiscoveryClient` retrieves service info; it does not automatically turn an arbitrary HTTP client into a load-balanced client. Watcher detects changes; it does not automatically guarantee every bean updates safely.

## 2. Layered Learning Model

It is best to learn in order from the deployment foundation up to application-side integration. This order creates a clear chain of cause and effect:

```mermaid
flowchart TD
    A[Kubernetes Basics] --> B[Pod, Service, namespace]
    B --> C[ConfigMap and Secret]
    C --> D[Spring Boot reads config]
    B --> E[ServiceAccount and RBAC]
    E --> F[Spring Cloud Kubernetes reads API]
    F --> G[DiscoveryClient]
    G --> H[Spring Cloud LoadBalancer]
    D --> I[Beans and business code]
    I --> J[Watcher and update strategies]
    B --> K[Probes and Pod health]
    K --> L[Operational testing]
```

### Stage 1: Understand Kubernetes Resources

Before adding dependencies, understand the objects the application will encounter:

- **Pod** is where the Java process runs. Pods have finite lifespans and can be replaced.
- **Deployment** manages Pod replicas and rollout workflows.
- **Service** provides a stable network name and selects matching Pods via a selector.
- **ConfigMap** holds non-sensitive configuration.
- **Secret** holds data requiring stricter control, such as passwords or tokens.
- **Namespace** creates naming scope and is typically the scope of a Role.
- **ServiceAccount** is the identity a Pod uses when calling the Kubernetes API from inside the cluster.

A common mistake is confusing Service with Pod. If the goal is simply calling a stable internal service, the Service DNS name is usually enough. Only when the goal is for the application to receive an instance list and select targets itself should you evaluate client-side discovery.

### Stage 2: Choose How Configuration Enters the Application

There are three common paths:

1. Kubernetes injects data into environment variables.
2. Kubernetes mounts data as files, and Spring Boot reads files at startup.
3. The application or a Spring Cloud Kubernetes component reads ConfigMap/Secret via the Kubernetes API.

No single path is always best. Environment variables are simple, but changes are usually tied to container lifecycles. Files separate configuration from images, yet a file changing does not mean beans refreshed. The API enables deeper integration and change watching, but brings RBAC, API server connectivity, and operational requirements.

### Stage 3: Add Discovery and Load Balancing When Needed

If `catalog-service` calls `inventory-service` via Service DNS, Kubernetes handles backend selection via Service networking. If the application needs to filter instances by metadata, perform client-side selection, or has specific discovery needs, add `DiscoveryClient` and the corresponding load-balancing mechanism.

### Stage 4: Design Updates and Observability

Only after the startup flow works should you simulate ConfigMap changes, Secret changes, unready Pods, and lost API permissions. This is when you determine whether watcher, refresh, rollout, and probes truly fit the application lifecycle.

## 3. Hands-On Application Model

The illustrative model uses `catalog-service` as the main Spring application. It has an endpoint returning a configurable greeting and an endpoint calling `inventory-service`.

```text
namespace shop
├── catalog-service Deployment
│   ├── catalog-app ServiceAccount
│   ├── ConfigMap catalog-settings
│   └── Secret catalog-credentials
└── inventory-service Service
    └── inventory Pods
```

The startup data flow can be described as follows:

```mermaid
sequenceDiagram
    participant K as Kubernetes
    participant P as Pod catalog
    participant S as Spring Boot
    participant I as inventory-service
    K->>P: Create container with volume/env or identity
    P->>S: Start application
    S->>K: Read config source if API chosen
    K-->>S: Permitted ConfigMap/Secret
    S->>S: Bind properties and create beans
    S->>K: DiscoveryClient lookup (if enabled)
    K-->>S: ServiceInstance
    S->>I: Call inventory via DNS or selected instance
    I-->>S: Stock count
```

The important point is that configuration reading and service discovery may both use the Kubernetes API, yet they serve different purposes. Granting permissions for one path does not automatically grant permissions for the other.

## 4. Hands-On Step 1: Set Up the Service and Verify DNS

Before using `DiscoveryClient`, prove that the application can call the Service by network name. An illustrative Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: inventory-service
  namespace: shop
spec:
  selector:
    app: inventory
  ports:
    - name: http
      port: 8080
      targetPort: 8080
```

`selector` must match the backend Pod labels. `port` is the Service port; `targetPort` is the port the container listens on. When calling within the same namespace, the application can typically use `http://inventory-service:8080`. From another namespace, the full name may include the namespace and cluster DNS suffix depending on the environment.

Basic checks must answer:

- Does the Service exist in the right namespace?
- Does the selector find backend Pods?
- Are backends ready to receive traffic?
- Do application port, Service port, and container port match?
- Do network policies allow traffic between the two Pods?

If Service DNS works and the problem only requires calling a stable service, this simple model is preferable. Do not add `DiscoveryClient` solely because the application runs on Kubernetes.

## 5. Hands-On Step 2: Load ConfigMap and Secret

### 5.1. ConfigMap as a File

A ConfigMap can contain a Spring configuration file:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: shop
data:
  application.yaml: |
    training:
      catalog:
        welcome-message: "Welcome to the store"
        page-size: 20
```

A Pod can mount the ConfigMap into an external configuration directory:

```yaml
spec:
  containers:
    - name: catalog
      image: example.invalid/catalog-service:demo
      env:
        - name: SPRING_CONFIG_ADDITIONAL_LOCATION
          value: "optional:file:/etc/catalog-config/"
      volumeMounts:
        - name: catalog-settings
          mountPath: /etc/catalog-config
          readOnly: true
  volumes:
    - name: catalog-settings
      configMap:
        name: catalog-settings
```

This is a complete data flow:

```text
ConfigMap shop/catalog-settings
  → volume /etc/catalog-config
  → application.yaml
  → Spring Boot reads external config at startup
  → Environment
  → CatalogProperties
  → catalog-service endpoint
```

The image name in the example is a placeholder. In a real deployment, replace it with a built image and an appropriate registry.

### 5.2. Secret and Security Boundaries

A Secret can be mounted as a file or referenced in environment variables. Example mounting a Secret:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: catalog-credentials
  namespace: shop
type: Opaque
stringData:
  inventory-api-key: replace-with-securely-managed-value
```

```yaml
spec:
  containers:
    - name: catalog
      env:
        - name: INVENTORY_API_KEY_FILE
          value: /etc/catalog-secret/inventory-api-key
      volumeMounts:
        - name: catalog-credentials
          mountPath: /etc/catalog-secret
          readOnly: true
  volumes:
    - name: catalog-credentials
      secret:
        secretName: catalog-credentials
```

The application must read the exact file and pass the value to the client calling inventory. A file existing does not automatically create a Spring property. Also do not log the Secret to verify it. Base64 in the `data` field is only a representation; protection also depends on RBAC, storage policies, and how the application handles data.

### 5.3. Binding into a Bean

A configuration class can receive properties from `Environment`:

```java
@ConfigurationProperties(prefix = "training.catalog")
public class CatalogProperties {
    private String welcomeMessage = "Hello";
    private int pageSize = 10;

    public String getWelcomeMessage() {
        return welcomeMessage;
    }

    public void setWelcomeMessage(String welcomeMessage) {
        this.welcomeMessage = welcomeMessage;
    }

    public int getPageSize() {
        return pageSize;
    }

    public void setPageSize(int pageSize) {
        this.pageSize = pageSize;
    }
}
```

The properties `welcome-message` and `page-size` map via Spring Boot's relaxed binding rules to `welcomeMessage` and `pageSize`. The bean must be registered with `@EnableConfigurationProperties` or the application's corresponding scan mechanism.

When diagnosing an incorrect value, check in order:

1. Does the file or API actually contain the expected key?
2. Is Spring reading the right location and filename?
3. Does the prefix match the binding class?
4. Is another configuration source overriding it?
5. When is the bean created and does it hold a copied value?

## 6. Hands-On Step 3: Understand and Grant Least-Privilege RBAC

When the application reads resources via the Kubernetes API, the Pod's ServiceAccount must have corresponding permissions. A Role scoped to the `shop` namespace can start like this:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-app
  namespace: shop
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-config-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-config-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: catalog-app
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: catalog-config-reader
```

The Deployment must explicitly specify this identity:

```yaml
spec:
  template:
    spec:
      serviceAccountName: catalog-app
```

`get`, `list`, and `watch` have different meanings. Startup configuration might need to read a specific resource; watching mechanisms typically need `watch`, and sometimes `list` for initial state. Do not grant Secret read permissions if the configuration flow does not need to read Secrets via the API. Do not grant cluster-wide permissions when a namespaced Role suffices.

If the application only uses a ConfigMap mounted as a file, it does not need to call the API to read ConfigMaps just because the volume originates from Kubernetes. If Configuration Watcher is a separate component, evaluate the watcher's identity and permissions separately from the application's identity.

## 7. Hands-On Step 4: Intentionally Add DiscoveryClient and LoadBalancer

When needs go beyond Service DNS, application-side discovery can be introduced into the model. The conceptual flow is:

```text
Service and endpoint data
  → Kubernetes API
  → Spring Cloud Kubernetes DiscoveryClient
  → ServiceInstance
  → Spring Cloud LoadBalancer
  → HTTP client
  → inventory-service
```

`DiscoveryClient` returns the instance info it discovers. Spring Cloud LoadBalancer selects an instance based on its strategy and the received list. The HTTP client must be properly integrated with the load balancer; having a `DiscoveryClient` bean alone is not enough for arbitrary URLs to load balance automatically.

Example code calling by service name must match the client and starter used by the project. Dependency names, annotations, and client creation mechanisms change across Spring Boot/Spring Cloud lines; therefore, lock down a compatible version set before implementing.

The following decision table helps choose a model:

| Scenario | Suitable Starting Model | Reason |
|---|---|---|
| Call an internal Service by stable name | Kubernetes DNS | Fewer components, routing handled by Service |
| Need service list by namespace or filter | `DiscoveryClient` | Application needs discovery data |
| Need client-side instance selection | Discovery + Spring Cloud LoadBalancer | Destination selection logic lives in the application |
| Need traffic routing via external rules | Service, gateway, or suitable mesh | Avoid putting all routing inside business beans |

Discovery also brings read permissions and caching concerns. When Services, Endpoints, or readiness change, the client's list may not update immediately. Clients must still handle connection errors and stale-data windows.

## 8. Hands-On Step 5: Design Configuration Updates

Break updates into four milestones:

```text
1. ConfigMap/Secret saves the new value
2. Reader component detects or receives the new value
3. Refresh/rollout mechanism triggers
4. Bean or client actually uses the new value
```

For example, environment variables inside a container are generally fixed for the process's lifetime. Editing a ConfigMap does not alter environment variables of a running JVM. With a ConfigMap volume, file contents may be updated by kubelet after a delay; the application still needs to reread or restart for beans to receive new values. With an API watcher, check `watch` permissions, watch connectivity, notification mechanism, and how values are applied to beans.

Configuration Watcher should be viewed as a link for detecting and triggering updates. It does not turn every property into a dynamic property. A bean copying a value in its constructor still holds the old copy unless there is a strategy to recreate the bean or read values per use.

There are three practical strategies:

| Strategy | Suitable When | Risks to Control |
|---|---|---|
| Pod-replacing rollout | Config read at startup, want consistent per-Pod state | Old and new versions may coexist during rollout |
| Bean refresh | Beans and dependencies support safe updates | Pools, clients, or copied values may not update automatically |
| Read on demand | Values change frequently and read cost is acceptable | Needs caching, error handling, and consistency rules |

With rotating Secrets, trace the path from the new value to the authenticating client. Do not treat a "received event" log as proof that the next request used the new token.

## 9. Hands-On Step 6: Bring Pod Health into the Model

An application can expose health endpoints for Kubernetes to check, yet each probe answers a different question:

| Probe | Question | Action Typically Associated |
|---|---|---|
| Startup | Has the application finished starting? | Allow long startup time before evaluating other probes |
| Readiness | Is the Pod ready to receive traffic? | Add or remove Pod from serving backend set |
| Liveness | Is the process stuck and needing restart? | Restart container when failures pass threshold |

HTTP probe example:

```yaml
startupProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
  failureThreshold: 30
  periodSeconds: 10
readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: 8080
  periodSeconds: 10
livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
  periodSeconds: 20
```

This is a skeleton example; endpoints, ports, and health indicator groups must match application configuration. Do not let liveness fail merely because a dependent service is temporarily disrupted if restarting does not fix the root cause. Readiness may be more appropriate for deciding to pause receiving traffic.

When combining readiness with discovery, remember that Kubernetes updates backend state and discovery clients update caches via mechanisms with different latencies. Applications should have timeouts, bounded retries, and handling for targets that have disappeared.

## 10. A Complete Lab

The lab can be divided into the following checkpoints:

### Checkpoint A: Run a Minimal Application

Deploy `catalog-service` and `inventory-service` in the same namespace. Call `inventory-service` via Service DNS. Verify responses, ports, and selectors before adding Spring Cloud Kubernetes integrations.

### Checkpoint B: Read Non-Sensitive Configuration

Create `catalog-settings`, mount it as `application.yaml`, bind into `CatalogProperties`, and verify the endpoint returns the right `welcome-message`. Change the ConfigMap to observe that volume files, beans, and responses can update at different times.

### Checkpoint C: Handle Secrets

Put the API key into a Secret, mount it into the container or read via the chosen mechanism. Test authenticated requests without printing secret values. Verify the Pod cannot read Secrets outside its granted scope.

### Checkpoint D: Verify RBAC

Attach a minimal ServiceAccount to the Pod. Try separating `get`, `list`, and `watch` permissions to match the chosen reading mechanism. Distinguish `Forbidden` errors from missing-file errors and binding errors.

### Checkpoint E: Decide on Discovery

Run the same call via Service DNS. Then evaluate client-side discovery against concrete criteria, such as needing instances by label or needing in-app target selection. Record the newly added API permissions and load-balancing components.

### Checkpoint F: Simulate Changes and Failing Pods

Change a non-sensitive property, make one Pod unready, and check responses during rollout. Separately observe milestones: resource changes, application detects, beans apply, and traffic shifts to ready backends.

## 11. Failure Matrix by Path

When a lab fails, find the first stage lacking evidence of success:

| Symptom | Suspected Stage | Next Checks |
|---|---|---|
| Pod fails to start due to missing config | Location or name of config source | Volume, key, path, profile, startup logs |
| File has content but bean uses default | Spring reading or binding | Filename, prefix, `ConfigurationProperties` registration, overriding sources |
| API returns `Forbidden` | ServiceAccount/RBAC | `serviceAccountName`, namespace, RoleBinding, and verbs |
| Secret is not read | Secret source or separate permissions | Secret name, key, mount path, Secret read permissions |
| Discovery returns no instances | Discovery source or backend data | Service, endpoints, namespace, selector, and API permissions |
| Discovery returns instances but calls fail | Address, port, or cache | Port mapping, readiness, network policy, timeouts |
| ConfigMap changed but response unchanged | Update strategy | Env/file/API, watcher, refresh, rollout, and bean lifecycle |
| Probe fails while app is still starting | Probe design | Startup delay, failure threshold, endpoints, and dependencies |

Do not fix RBAC when the application is reading files; likewise, do not add a watcher when the issue is the Deployment referencing the wrong ConfigMap. Categorizing failures by path keeps changes small and verifiable.

## 12. Principles for Selecting Features in Real Deployments

Before putting a component into an image or manifest, write down four clear answers:

1. Is the data source a ConfigMap, Secret, Service, Endpoint, or other information?
2. Who reads the data: kubelet, Spring Boot, Kubernetes client, or a separate watcher?
3. Which beans or components consume the data?
4. When data changes, does the application need refresh, rollout, or staying immutable until the next deployment?

Then compare against the minimal model:

```text
Only need configuration at startup
  → ConfigMap/Secret as files or environment variables

Need to read configuration via API
  → Spring Cloud Kubernetes configuration + matching RBAC

Only need to call a stable Service
  → Kubernetes DNS

Need instance data on the application side
  → DiscoveryClient

Need client-side instance selection
  → DiscoveryClient + Spring Cloud LoadBalancer

Need change detection
  → Watcher or suitable monitoring mechanism + clear apply strategy
```

A good design must also define permissions per component. Application Pods, watchers, and deployment tools may need different ServiceAccounts. Scoping by namespace and resource makes errors easier to isolate, limits impact if credentials leak, and makes manifests easier to review.

## 13. Expected Outcomes After the Roadmap

You have completed the hands-on exercises when you can explain with diagrams and verify via logs or cluster state the following flows:

- How ConfigMaps or Secrets flow into files, environment variables, or API clients.
- How configuration data becomes Spring properties and binds to beans at runtime.
- How calling a Service via DNS differs from discovery with `DiscoveryClient`.
- Where Spring Cloud LoadBalancer selects instances and which integrated clients are required.
- How RBAC grants permissions to the right ServiceAccount and why each verb is needed.
- How configuration changes are detected, triggered, and applied.
- How readiness, liveness, and startup probes affect traffic and Pod lifecycles.

Once you can answer these questions, you can select Spring Cloud Kubernetes features based on concrete deployment needs. The module's value lies in connecting Kubernetes resources, Spring lifecycles, and operational behavior into a model that is observable, least-privilege, and verifiable step by step.