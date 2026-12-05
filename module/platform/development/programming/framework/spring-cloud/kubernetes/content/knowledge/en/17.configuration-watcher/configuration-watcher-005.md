# HTTP Notifications and Refresh Endpoint Requirements

## Objectives and Context

In the **Configuration Watcher** chapter of the **SPRING_CLOUD_KUBERNETES** module, HTTP notification is a link from a ConfigMap or Secret change to running Spring applications. This link is only useful when the Watcher locates the right instances, calls the right endpoint, and the application is capable of applying the new configuration.

After this lesson, you will be able to:

- Describe the sequence of change detection, instance discovery, and HTTP notification dispatch.
- Identify the conditions required for the refresh endpoint to exist, be exposed, and receive a `POST` from the Watcher.
- Match the address, port, and path properly when separating the business port from the management port.
- Distinguish Kubernetes API permissions, network rules, and application HTTP permissions.
- Verify changes on each Pod individually rather than relying solely on HTTP success codes.

The running example is `inventory-service`: business port `8080`, management port `8081`, Actuator base path `/manage`. The ConfigMap `inventory-config` holds a non-sensitive message and a configuration version code. The goal is for the Watcher to notify each instance so the application reloads this source.

## 1. What Does HTTP Notification Do?

In HTTP mode, Configuration Watcher uses service discovery information to find target instances and sends a `POST` to the refresh endpoint. By default, the path is `/actuator/refresh` and the port comes from discovery information. It can be reconfigured when an application uses a non-default management port or base path. See [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Overview flow:

```mermaid
sequenceDiagram
    participant API as Kubernetes API
    participant W as Configuration Watcher
    participant D as DiscoveryClient
    participant A as Pod A
    participant B as Pod B
    API-->>W: Source in watch scope changed
    W->>D: Discover instances of target application
    D-->>W: Instance address, port, and metadata
    W->>A: POST refresh endpoint
    W->>B: POST refresh endpoint
    A->>A: Reload source and process eligible beans
    B->>B: Reload source and process eligible beans
    A-->>W: HTTP response
    B-->>W: HTTP response
```

The diagram illustrates responsibilities, without promising a specific dispatch order or concurrency level across every deployment version.

Notification must not be understood as the Watcher sending a new password or the entire ConfigMap content in the request body. The application must already have its own configuration loading path, such as Config Data reading a volume or PropertySource reading the API. Notification is a request to check/reload, while data comes from the source configured in the application.

A semantically equivalent test call can take the form:

```http
POST /manage/refresh HTTP/1.1
Host: <instance-address>:8081
Content-Type: application/json

{}
```

The `{}` body illustrates a manual test call; it is not a request declaring new configuration values. Actual headers and bodies sent by the Watcher's HTTP client must be checked against the version in use.

## 2. Three Condition Groups to Verify Separately

### 2.1. Does the Watcher Emit Notifications to the Right Target?

- The source belongs to the configured namespace and watch scope.
- The ConfigMap or Secret satisfies the Watcher's source selection condition.
- The name or metadata used to identify the target application is accurate.
- Discovery finds active instances within the desired scope.

In the example, the ConfigMap and the application have different names. Therefore, an appropriate target mapping must be declared instead of expecting the Watcher to infer it from a volume name or Deployment name.

### 2.2. Can the Request Reach the Endpoint?

- The instance address is routable from the Watcher Pod.
- The callback port is the port the process actually listens on.
- The HTTP/HTTPS scheme and path match the application.
- Network configuration, proxies, service mesh, TLS, and access policies allow the request.
- Authentication, authorization, and CSRF handling match the HTTP client sending the notification.

### 2.3. Can the Endpoint Apply the Change?

- The Spring Cloud component providing the refresh endpoint is present in the application and version-compatible.
- The new configuration source can be reloaded.
- Consuming beans/clients are designed to receive changes.
- There is evidence from the serving object that the new version is in use.

A failure in the third group is not solved by opening more ports. A failure in the first group is not solved by disabling endpoint protection.

## 3. Conditions for the Refresh Endpoint to Exist

### Having Actuator Alone Is Not Enough

Spring Boot Actuator provides the management foundation; in this lesson's context, the refresh endpoint comes from Spring Cloud Context. If an application has Actuator alone, adding `refresh` to the exposure list does not create that endpoint.

The practice JVM application needs Spring Web, Actuator, and the Spring Cloud Context component. Suitable starters include `spring-boot-starter-web`, `spring-boot-starter-actuator`, and `spring-cloud-starter`, managed by a compatible Spring Boot/Spring Cloud release train. If you already use a Spring Cloud Kubernetes starter that pulls these in, inspect actual dependencies rather than adding duplicate starters.

You do not need to install DiscoveryClient inside the application itself just so it can receive a `POST` to refresh. The Watcher needs instance discovery capability; the receiving application needs the endpoint and a configuration read path. These two responsibilities can be deployed independently.

### Four Distinct Concepts: Presence, Access, Exposure, and Authorization

| Concept | Question | Example Failure |
| --- | --- | --- |
| Endpoint component | Does auto-configuration create the refresh endpoint? | Missing Spring Cloud Context |
| Endpoint enablement/access | Does endpoint/access configuration allow write operations? | Feature disabled or read-only access level |
| HTTP exposure | Is the endpoint mapped over HTTP? | Only `health` is exposed |
| Authorization | Is this caller allowed to perform the operation? | Watcher lacks appropriate identity or permission |

Property names controlling enablement/access may vary across Spring Boot generations. On versions supporting global access restrictions, a read-only limit can block write operations even if the endpoint is in the exposure list. Always read docs matching the running version. Endpoint mechanisms and exposure are described in [Spring Boot Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

Do not open `env`, `configprops`, `restart`, `shutdown`, or `*` just to get refresh working. This lesson uses the refresh strategy, not switching to shutdown as a workaround for a missing endpoint.

## 4. Application and Source Configuration in the Example

### 4.1. Startup Configuration of `inventory-service`

```yaml
spring:
  application:
    name: inventory-service
  config:
    import: "file:/etc/inventory/application.yaml"

server:
  port: 8080

management:
  server:
    port: 8081
  endpoints:
    web:
      base-path: /manage
      exposure:
        include: health,refresh
  endpoint:
    health:
      show-details: never
```

Assume no `management.server.base-path`, extra servlet context path, or custom path mapping for refresh. Then the refresh URL on each instance takes the form:

```text
http://<Pod-address>:8081/manage/refresh
```

The sample defines the path and exposure without declaring a full authentication policy yet. In the lab, choose an appropriate protection route later and test from the actual calling source. If Spring Security is already on the classpath, never assume the endpoint automatically permits the Watcher to access it.

Do not bind the management server solely to `127.0.0.1` if a Watcher in another Pod needs to call it directly. Calls from inside the container or via a forwarding tool can succeed while connections from an external Pod fail to reach the listener.

### 4.2. ConfigMap Containing Non-Sensitive Data

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: inventory-config
  namespace: training-watcher
  labels:
    spring.cloud.kubernetes.config: "true"
  annotations:
    spring.cloud.kubernetes.configmap.apps: "inventory-service"
data:
  application.yaml: |
    inventory:
      config-version: inventory-v1
      message: "Check inventory before confirming"
```

The source selection label and the target application annotation serve two different purposes. The `*.apps` annotation holds the application name the Watcher will look up via discovery; it does not change `spring.application.name` inside the application.

If the system uses metadata labels for targeting instead of names, verify version support, which labels are copied into `ServiceInstance`, and any metadata prefix. Do not add multiple targeting mechanisms simultaneously without knowing which one takes precedence.

The file is mounted via a normal directory volume, not `subPath`. Below is a Pod template snippet, not a full Deployment:

```yaml
spec:
  template:
    spec:
      containers:
        - name: inventory-service
          ports:
            - name: http
              containerPort: 8080
            - name: management
              containerPort: 8081
          volumeMounts:
            - name: inventory-config
              mountPath: /etc/inventory
              readOnly: true
      volumes:
        - name: inventory-config
          configMap:
            name: inventory-config
            items:
              - key: application.yaml
                path: application.yaml
```

`containerPort: 8081` only declares port information in the Pod specification; it does not create a listener by itself. `management.server.port` and the application process create the actual listener.

### 4.3. File-Only Reading Does Not Require the App to Call the API

Kubelet populates the volume per the Pod specification. In a file-only reading design, the application does not need ConfigMap/Secret API permissions just for that read. If no other feature requires a Kubernetes token, consider disabling automatic mounting of the application's ServiceAccount token.

The Watcher is a different component: it needs appropriate permissions to watch sources and discover instances. Do not copy the Watcher's permissions to every application merely because both participate in configuration updates.

## 5. Matching Address, Management Port, and Base Path

### 5.1. Defaults Only Work When the Application Also Uses Defaults

If discovery provides business port `8080` while refresh listens on `8081`, a default call to the discovery port will fail. If the base path is `/manage` while the Watcher calls `/actuator/refresh`, a path mismatch occurs even when networking and authentication are valid.

The URL components must be tracked clearly:

| Component | In Example | Governing Source |
| --- | --- | --- |
| Scheme | `http` | Transport config and actual listener/proxy |
| Host | Discovered instance address | Discovery and routing path |
| Port | `8081` | Management port provided to the Watcher |
| Actuator base path | `/manage` | Application config and Watcher metadata/config |
| Endpoint | `refresh` | Endpoint invoked by the refresh strategy |

Port declared on a Service, `targetPort`, listener port, and the port in `ServiceInstance` should not be assumed identical by default. Compare the final callback address observed by the Watcher with the actual socket on the Pod.

### 5.2. Providing Metadata on the Service

Watcher documentation supports the `boot.spring.io/actuator` annotation on a Service for a non-default management port or Actuator path. Example matching the application above:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: inventory-service
  namespace: training-watcher
  labels:
    app: inventory-service
  annotations:
    boot.spring.io/actuator: "http://:8081/manage"
spec:
  selector:
    app: inventory-service
  ports:
    - name: http
      port: 8080
      targetPort: 8080
```

This URI syntax with an empty host segment is metadata as defined by the Watcher, not a URL for a user to paste into a browser. The call host comes from the instance. The value represents the management base; do not append `/refresh` to the base and accidentally create a duplicated endpoint path.

In this sample, the Service exposes the business port; callbacks are configured to target each instance's management port. You are not required to turn the management port into a public Service or Ingress port just so the Watcher can call Pods directly. Verify the discovery and callback paths of your deployment. Reference [Watcher: Non-Default Management Port and Actuator Path](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html#_non_default_management_port_and_actuator_path).

### 5.3. Shared Watcher Configuration Is Another Option

If multiple applications share the same port/path convention, the corresponding properties can be configured on the Watcher itself:

```yaml
spring:
  cloud:
    kubernetes:
      configuration:
        watcher:
          actuator-port: 8081
          actuator-path: /manage
```

The YAML names above use kebab-case for `actuatorPort` and `actuatorPath` as documented. This is Watcher configuration, not configuration that creates the endpoint inside the application.

If using both Service metadata and global configuration, check precedence in your exact version and observe the final URL. When applications have differing ports/paths, per-Service metadata expresses those differences more cleanly than a single global value applied to all.

### 5.4. Listener and Path Must Match Inside the Application

When separating the management port, base path assembly is affected by `management.server.base-path`; when sharing the port, servlet context path or WebFlux base path may factor into the route. Do not edit Watcher annotations while ignoring the server's actual route. See [Spring Boot Monitoring and Management Over HTTP](https://docs.spring.io/spring-boot/reference/actuator/monitoring.html).

If you remap the refresh endpoint to another name, the Watcher does not automatically infer that new name. Check URL/strategy configurability or restore a unified endpoint contract.

## 6. Discovery Determines Which Instances Receive Notifications

The Watcher's HTTP callback needs a list of instances, not just one load-balanced VIP. A manual request to a Service may hit only one Pod; repeating it several times does not prove every replica was reached.

The name `inventory-service` in the example is used consistently across application config, Service, and target annotation. This is a convention to avoid ambiguity, not a Kubernetes requirement that every resource name be identical. If you change any of those names, check precisely which name discovery uses as the service ID.

Inspect the Service selector, published endpoints, namespace, and instance status. DiscoveryClient implementations offer options for metadata, ports, and search scope; check documentation for the exact client rather than guessing from Deployment names. See [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Spring Cloud LoadBalancer solves picking one instance for normal service calls. It does not turn a single refresh call via a Service into a broadcast to all Pods. Per-instance notification delivery must be verified on the Watcher side.

## 7. HTTP Protection: Authentication, Authorization, and CSRF

### 7.1. Kubernetes API Permissions Are Not Endpoint Permissions

A ServiceAccount allowed to `watch configmaps` holds that privilege only at the Kubernetes API. That permission is not interpreted by the application as authorization to call `POST /manage/refresh`.

Similarly, a Kubernetes token does not automatically become a bearer token accepted by Spring Security. If the application requires JWT, Basic authentication, mTLS, or proxy-asserted identity, the HTTP dispatch path must genuinely satisfy that mechanism.

Do not assume that creating a Secret with username/password or setting an arbitrary environment variable on the Watcher will make its client automatically attach an `Authorization` header. Check the HTTP client and supported integration options of the exact version. If the standard client does not meet requirements, pick a verified integration such as platform mTLS or a controlled extension component; never keep auth enabled on the server while leaving the caller unconfigured.

### 7.2. Explicitly Choose a Protection Model for the Management Path

| Model | What Must Be Configured | What Is Not Guaranteed by That Model Alone |
| --- | --- | --- |
| Management network isolation | Only allowed sources reach management port; not exposed via Ingress | Application-level identity if someone enters that network segment |
| App-level authentication/authorization | Caller has valid credentials and refresh privilege | Network path, TLS, and client's ability to send credentials properly |
| mTLS or service mesh policy | Workload identity, trust, and authorization on the exact call path | Whether beans refresh or new config reached the Pod |

Layers can be combined. In an internal-network-only lab, clearly identify which policy guards the management port. In systems requiring identity verification, test using the Watcher's actual identity; a call succeeding with a personal admin account does not prove the Watcher is authorized.

### 7.3. Why Can POST Return `403` Even After Logging In?

CSRF is a frequent culprit. Because the refresh endpoint mutates application state, it uses `POST`; Spring Security's default CSRF protection may reject requests lacking a valid token.

If the management path is a machine-to-machine call already guarded by an appropriate protection model, a narrow CSRF exception can be configured for that endpoint per security design. Never disable CSRF across the entire application just to make a callback work, especially if the application also serves browser UI sessions with cookies. See [Spring Security CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html).

An authorization contract can be stated as:

```text
POST refresh endpoint:
  - only accept callers belonging to a role authorized to refresh configuration
  - apply the authentication mechanism actually supported by the HTTP client
  - handle CSRF specifically according to the chosen machine-to-machine model
Other endpoints and browser flows:
  - retain their appropriate protection rules
```

This is a design contract, not a copy-paste Spring Security snippet valid for every version. When adding a `SecurityFilterChain`, verify all remaining application routes, because auto-configuration may yield control to your custom configuration.

CORS pertains primarily to browsers. Changing CORS does not replace authorization or CSRF handling for the Watcher, which is a machine-to-machine HTTP client.

## 8. Network and TLS Must Match the Actual Callback

### 8.1. Sample NetworkPolicy for a Single-Namespace Lab

Assume application Pods carry `app: inventory-service`, Watcher Pods carry `app: configuration-watcher`, and business clients in the lab carry `role: inventory-client`. The sample below lets the Watcher reach the management port while separately declaring business client access to `8080`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: inventory-ingress
  namespace: training-watcher
spec:
  podSelector:
    matchLabels:
      app: inventory-service
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: configuration-watcher
      ports:
        - protocol: TCP
          port: 8081
    - from:
        - podSelector:
            matchLabels:
              role: inventory-client
      ports:
        - protocol: TCP
          port: 8080
```

These labels are lab conventions and must be applied to the actual workloads. `podSelector` in the sources above matches Pods in the same namespace. If the Watcher resides in another namespace, express cross-namespace sources properly rather than copying this snippet as is.

The policy selects target Pods and restricts ingress; any other business callers not matching the rules will require additional design. This is not a complete policy for every production system. If the Watcher has restricted egress, you must also allow its outbound path, along with DNS and required Kubernetes API access.

NetworkPolicy requires a CNI plugin that enforces it. Co-existing policies are additive: another broader allow policy can produce behavior different from reading this snippet alone. NetworkPolicy controls networking; it does not check user identity or per-URL permissions. See [Kubernetes Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

Anyone allowed to create or edit Pods to attach source labels can also affect label-based boundaries. Therefore, deployment permissions and workload identity models must be evaluated alongside network policies.

### 8.2. HTTPS and Service Mesh

If the management listener uses HTTPS, the callback scheme must match and the HTTP client must trust the certificate chain. When calling a Pod address directly, a certificate issued solely for the Service DNS name may fail hostname verification against the target IP/host the client checks.

Design matching identity and call paths: proper SAN certificates, proxies, or a service mesh with appropriate identity enforcement. Do not disable certificate verification as a default fix. Mesh mTLS can also block requests even when application configuration and NetworkPolicy are both correct.

Inspect the target address on the actual dispatch path. A public URL behind an Ingress may traverse rewrites, login gates, or load balancers completely different from a direct instance callback.

## 9. Eligible Beans and Evidence of Application

### 9.1. An Illustrative Bean for Non-Sensitive Configuration

The sample below uses `@RefreshScope` so the target object can be recreated after a refresh:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Component;

@Component
@RefreshScope
public class InventoryMessage {
    private final String version;
    private final String message;

    public InventoryMessage(
            @Value("${inventory.config-version}") String version,
            @Value("${inventory.message}") String message) {
        if (version.isBlank() || message.isBlank()) {
            throw new IllegalArgumentException("Missing inventory message configuration");
        }
        this.version = version;
        this.message = message;
    }

    public Snapshot snapshot() {
        return new Snapshot(version, message);
    }

    public record Snapshot(String appliedVersion, String message) {
    }
}
```

Place the class in a Spring component-scanned package. Classes and methods requiring proxying must not be `final`. The record here is simply a non-sensitive return value, not a configuration record assumed to be rebindable.

A lab controller can read the snapshot from the exact bean used by the feature:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class InventoryConfigController {
    private final InventoryMessage inventoryMessage;
    private final String podName;

    public InventoryConfigController(
            InventoryMessage inventoryMessage,
            @Value("${HOSTNAME:local}") String podName) {
        this.inventoryMessage = inventoryMessage;
        this.podName = podName;
    }

    @GetMapping("/internal/inventory-config")
    public AppliedConfig current() {
        return new AppliedConfig(podName, inventoryMessage.snapshot());
    }

    public record AppliedConfig(String pod, InventoryMessage.Snapshot config) {
    }
}
```

In the sample, the controller sits on business port `8080` and must be protected as an internal diagnostic path. The `internal` path segment does not provide security by itself. In production, also correlate Pod UIDs to distinguish replaced instances.

Do not read the snapshot once in the controller's constructor and cache that copy forever. Nor should you attach `appliedVersion` from a separate new source unrelated to the object producing behavior; the marker must reflect the configuration actually in use.

### 9.2. HTTP Success Is Not Full Completion

The refresh endpoint may return the list of keys detected as changed. An illustrative response:

```json
["inventory.config-version", "inventory.message"]
```

The list and ordering are not a business contract an application should rely upon. A `[]` response can happen when the source did not change, a prior refresh already occurred, or the reload did not yet see fresh data. It must be interpreted alongside the version actively being served.

`@RefreshScope` recreates the target object upon access; initialization errors may surface on the next call. A plain singleton capturing `@Value` at startup does not gain the ability to update simply because the endpoint was called. Refresh scope limitations are described in [Spring Cloud Context: Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/application-context-services.html#refresh-scope).

Do not infer that a DataSource, HTTP client, or every bean in the application is safely replaced. For components that do not support refresh or applications packaged in modes incompatible with it, rolling replacement is more appropriate than merely making HTTP return `200`.

### 9.3. Fresh Data Must Arrive First or Be Re-Verified

With volumes, the HTTP signal may arrive before the file updates. The Watcher has an option to wait before notifying, yet a fixed delay does not prove every Pod has received the data.

ConfigMap volumes update via Kubernetes propagation; environment variables in a running process do not change, and `subPath` mounts do not receive automatic updates like standard directory volumes. See [Kubernetes ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

Track the applied version and have a remediation plan when targets are missed: re-check, re-invoke through a controlled procedure, or replace the Pod. Do not assume Watchers across all versions share the same retry, timeout, or durable reconciliation behavior.

## 10. Three-Layer Checks Before Automated Testing

### 10.1. Does the Endpoint Work on a Single Pod?

Assume the application already has the sample code, matching image, volume, Service, and chosen access policy. Before editing configuration, list the Pods:

```powershell
kubectl -n training-watcher get pods -l app=inventory-service
kubectl -n training-watcher get service inventory-service
kubectl -n training-watcher get endpointslices -l kubernetes.io/service-name=inventory-service
```

EndpointSlices help inspect published addresses; the actual discovery implementation may read different resources or apply filters. Do not equate the permissions of the account running `kubectl` with the Watcher's permissions.

In the first terminal, pick an observed Pod and keep port-forward running:

```powershell
$selectedPod = 'APP_POD_NAME'
kubectl -n training-watcher port-forward pod/$selectedPod 18081:8081 18080:8080
```

In the second terminal, using the lab model permitting this caller to perform the action:

```powershell
Invoke-RestMethod -Method Get -Uri 'http://127.0.0.1:18081/manage/health'
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:18081/manage/refresh' -ContentType 'application/json' -Body '{}'
Invoke-RestMethod -Method Get -Uri 'http://127.0.0.1:18080/internal/inventory-config'
```

If authentication is enabled, use the issued mechanism; the sample omits credentials and avoids placing them in shell history. Success at this step confirms the route and behavior on the selected Pod, without yet testing the network path from the Watcher.

A successful `GET health` does not prove `POST refresh` is authorized or passes CSRF. Likewise, succeeding via port-forward does not prove the management port is reachable from another Pod under network policies.

### 10.2. Can Requests From the Watcher's Network Origin Reach It?

Take the exact instance address provided by discovery, then test from the Watcher Pod or an authorized diagnostic environment sharing the same network conditions and identity. If the Watcher container includes `curl`, you can use this lab command:

```powershell
$watcherPod = 'WATCHER_POD_NAME'
$targetPodIp = 'APP_POD_IP'
kubectl -n training-watcher exec $watcherPod -- curl --silent --show-error --connect-timeout 3 --max-time 10 -X POST -H 'Content-Type: application/json' -d '{}' "http://${targetPodIp}:8081/manage/refresh"
```

These values are placeholders populated from live observation. The timeouts in the command are diagnostic choices, not the Watcher's timeout configuration. If the image has no utilities, use a diagnostic method permitted by the environment; do not install arbitrary tools into production containers.

Testing with another tool still only verifies the network layer and endpoint for that tool's request. If the tool uses different credentials or a different proxy than the Watcher's HTTP client, you cannot conclude the automated path is working yet.

### 10.3. Does the Watcher Actually Select and Call That Instance?

Cross-check the selected source, application name, instance list, callback URL, and dispatch result in Watcher logs/telemetry. When hitting `Forbidden` on the Kubernetes API, check permissions of the proper ServiceAccount; when hitting `401/403` from the application, check HTTP protection.

An illustrative API permission check, if the operator is allowed to impersonate:

```powershell
kubectl auth can-i watch configmaps -n training-watcher --as=system:serviceaccount:training-watcher:configuration-watcher
```

The ServiceAccount name must match the deployment. Lack of impersonation rights for the operator is a different error from the Watcher's permission result. Required discovery permissions also depend on the client and resources used; do not grant `cluster-admin` to skip identifying them.

## 11. End-to-End Testing Without Masking Callback Errors

Once initial manual checks pass, confirm each Pod is serving `inventory-v1`. Next:

1. Edit `data.application.yaml` in the ConfigMap to `inventory-v2` and a new message.
2. Apply the source using the chosen lab workflow.
3. Observe the Watcher detecting the change, finding instances, and sending notifications.
4. Check the snapshot endpoint and business behavior on every Pod.
5. Record un-updated instances, send errors, or apply errors; conclude within the chosen measurement deadline.

Example new content inside the `application.yaml` key:

```yaml
inventory:
  config-version: inventory-v2
  message: "Reserve stock before confirming payment"
```

During the automated test phase, do not issue additional manual refreshes before reaching a conclusion. A manual refresh can update the configuration and mask a Watcher failure. If you must intervene to diagnose, mark it explicitly as a separate run and do not use it as evidence that the automated path succeeded.

An evidence table may include:

| Instance | Observed Callback Address | Dispatch Result | Version From Active Bean | Functional Result |
| --- | --- | --- | --- | --- |
| Pod A | Record actual URL | HTTP code or connection error | `inventory-v2` or measured value | Record outcome |
| Pod B | Record actual URL | HTTP code or connection error | `inventory-v2` or measured value | Record outcome |
| Pod C | Record actual URL | HTTP code or connection error | `inventory-v2` or measured value | Record outcome |

These rows are a recording template, not a completed test report. If Pods churn during measurement, update the list and cross-check UIDs. A vanished Pod must never be silently counted as refreshed.

## 12. Reading Errors by Layer

| Symptom | Cause to Investigate | Next Action |
| --- | --- | --- |
| No notification | Wrong namespace, source selection condition, or app mapping | Check source and Watcher's target selection decision |
| No instances found | Wrong service ID, selector, metadata, or discovery scope | Compare Service and actual discovery addresses |
| Connection refused | Wrong port, no listener, or unsuitable bind address | Check management listener and callback port |
| Timeout | NetworkPolicy, egress, mesh, routing, or slow processing | Determine whether request reaches app before retrying |
| TLS error | Wrong scheme, trust, or certificate hostname | Fix TLS contract and call path; keep cert verification enabled |
| `401` | Caller unauthenticated | Inspect credentials actually sent by the client |
| `403` | Missing authority, CSRF, or proxy/mesh policy | Check cause at the rejecting layer; do not disable protections broadly |
| `404` | Wrong path/port, endpoint absent, or not exposed | Check endpoint, mapping, and final URL |
| `405` | Wrong HTTP method or route does not accept POST | Follow the proper refresh contract |
| `3xx` or login page | Hit a path with redirects or browser auth | Check final URL and machine-to-machine model |
| `415` | Content type/body rejected by receiving layer | Compare HTTP client, endpoint, and proxy |
| `429` | Rate limiting or rapid bursts of refreshes | Review load policies and bounded retries |
| `5xx` | Error reading source, binding, or processing inside app | Inspect app error and the version still being served |
| `2xx` yet stale config | Data not yet propagated, overridden source, bean/client keeps old value | Compare file/PropertySource and actual snapshot |

Status codes are diagnostic clues, not unique one-to-one mappings. Proxies or security setups can obscure routes and turn errors into different codes. In particular, a client following redirects may receive `200` with an HTML login page; inspect the actual response body rather than only the final status code.

A timeout does not prove the application failed to refresh. The request may have arrived and executed before the response was lost or timed out. Reconcile versions before retrying endlessly. Recreating beans can be resource-intensive; do not assume notifications carry an exactly-once guarantee or that initialization logic is always side-effect-free.

## 13. Short Practical Exercise

On the prepared lab environment, complete four independent scenarios:

1. **Default port and path:** identify the URL the Watcher intends to call when management metadata is unconfigured; compare with the real listener.
2. **Separate management:** configure `8081/manage`, supply appropriate metadata, and prove the Watcher sends to every instance.
3. **Endpoint protection:** test one authorized caller and one unauthorized caller under your chosen model; distinguish network, authorization, and CSRF failures.
4. **Configuration application:** publish a new marker, observe the automatic callback, and verify the marker returned by the active bean on each Pod.

Deliverables include a URL diagram, non-sensitive configurations, an evidence table, and an explanation of one simulated failure. Do not submit Secrets, bearer tokens, passwords, or full configuration dumps. If port-forward or admin credentials were used for diagnostics, note the exact conclusion scope of those tests.

An HTTP notification path is sound when the right source is selected, the right instances are discovered, callbacks reach the right endpoint under the chosen security model, and application behavior is verified after the update. If runtime changes are unnecessary, a rolling deployment may remain the simpler choice; enable Configuration Watcher only when this notification capability serves a concrete deployment requirement.
