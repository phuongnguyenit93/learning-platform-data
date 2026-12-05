# Format and Meaning of Returned Discovery Data

## 1. What Questions Does Discovery Server Data Help Answer?

In the **Discovery Server** chapter of the **SPRING_CLOUD_KUBERNETES** module, what must be understood is the data describing services and instances that an application can look up over HTTP. Reading this data accurately helps the application pick call targets, cross-check namespaces and ports, and detect stale or ineligible information.

Discovery Server sits between the Kubernetes API and applications using HTTP discovery:

```text
Service, Pod, Endpoints, or EndpointSlice
                    |
           Kubernetes API + RBAC
                    |
              Discovery Server
                    |
         HTTP + discovery JSON data
                    |
      HTTP DiscoveryClient / diagnostic tools
                    |
       ServiceInstance list for the application
```

The discovery data path and the business call path are two separate connections. Successfully receiving JSON from Discovery Server only proves the application can read the catalog at that moment; it does not prove the application can connect to the backend addresses inside the JSON.

This lesson focuses on response structure, field meanings, how to read the data, and how to validate it. ConfigMap, Secret, and Configuration Watcher belong to the configuration flow; they do not automatically become business content in discovery responses. Spring Cloud LoadBalancer can use the instance list to pick targets, but the JSON itself does not contain a complete load-balancing policy.

The addresses, UUIDs, service names, and responses in this lesson are illustrative data. No output is presented as an actual call executed against a real Kubernetes cluster.

## 2. Three Query Levels and JSON Shapes

### 2.1. Pin Down the Version Before Pinning Down Paths

Two foundational queries are:

| Request | Data received | Type at JSON root |
| --- | --- | --- |
| `GET /apps` | Catalog of services, each having an instance list | Array of service objects |
| `GET /apps/orders` | Instances of the `orders` service | Array of instance objects |
| `GET /apps/orders/{instanceId}` | A specific instance in version 5.1.0 | Instance object when found |

The controller source code at tag **v5.1.0** declares the single-instance path as `/apps/{name}/{instanceId}`. Tag **v3.3.3** has both that path and `/app/{name}/{instanceId}`, where the singular path is marked deprecated. Because documentation examples may still show `/app/...`, use the contract of the exact server image being deployed. [Controller v5.1.0](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.1.0/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-discoveryserver/src/main/java/org/springframework/cloud/kubernetes/discoveryserver/DiscoveryServerController.java), [controller v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-discoveryserver/src/main/java/org/springframework/cloud/kubernetes/discoveryserver/DiscoveryServerController.java).

The hands-on section below uses the `/apps/...` path from 5.1.0 as the reference contract without requiring a project version upgrade. When applying, record the image tag or digest and keep server/client within your project's compatible version set.

### 2.2. The `/apps` Catalog Response

Suppose the server observes the `shop` namespace, and the `orders` Service has two selected HTTP endpoints. An illustrative response:

```json
[
  {
    "name": "orders",
    "serviceInstances": [
      {
        "instanceId": "7aa13dc1-78f1-4cf6-90cd-6a63c9bc0001",
        "serviceId": "orders",
        "host": "10.42.1.15",
        "port": 8080,
        "uri": "http://10.42.1.15:8080",
        "secure": false,
        "metadata": {
          "label.app": "orders",
          "annotation.owner": "checkout-team",
          "port.http": "8080",
          "k8s_namespace": "shop",
          "type": "ClusterIP"
        },
        "namespace": "shop",
        "cluster": null,
        "podMetadata": {},
        "scheme": "http"
      },
      {
        "instanceId": "7aa13dc1-78f1-4cf6-90cd-6a63c9bc0002",
        "serviceId": "orders",
        "host": "10.42.2.21",
        "port": 8080,
        "uri": "http://10.42.2.21:8080",
        "secure": false,
        "metadata": {
          "label.app": "orders",
          "annotation.owner": "checkout-team",
          "port.http": "8080",
          "k8s_namespace": "shop",
          "type": "ClusterIP"
        },
        "namespace": "shop",
        "cluster": null,
        "podMetadata": {},
        "scheme": "http"
      }
    ]
  }
]
```

The example chose metadata prefixes to make key sources easy to identify; it is not a promise that every server returns those exact keys by default. Depending on version and serialization configuration, some optional fields may be empty, `null`, or absent.

At the outer layer:

- `name` is the discovered service name, here `orders`.
- `serviceInstances` is a list. One Service does not mean only one instance.
- Namespace information resides on the instance; the wrapper object in the example has no separate namespace field.

Spring's wrapper model is a name and a list of instances. Do not confuse it with Kubernetes's `ServiceList` that has `apiVersion`, `kind`, and `items`. [Discovery Server Service model](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.1.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/discovery/Service.java).

### 2.3. Instance List and Single Instance

`GET /apps/orders` directly returns the instance array, without wrapping it in `name` and `serviceInstances`:

```text
/apps                  -> [ { name, serviceInstances: [instance, ...] }, ... ]
/apps/orders           -> [ instance, instance, ... ]
/apps/orders/<id>      -> instance, if found per server contract
```

Therefore, a parser for `/apps` cannot be used verbatim for `/apps/orders`. For single-instance queries, handle not-found cases according to the actual HTTP status and body of the deployed version; do not assume the server always returns `404`, `null`, or `[]`.

Before decoding JSON, verify the request succeeded, Content-Type is appropriate, and the body is not an HTML page from a proxy. An error object with fields like `status`, `error`, and `path` is not an instance object merely because it is also JSON.

## 3. Dictionary of Instance Fields

The foundational fields of an instance are typically read as follows:

| Field | Typical JSON type | Usage |
| --- | --- | --- |
| `instanceId` | String | Instance identifier in discovery data; treat as an opaque value |
| `serviceId` | String | Logical service name used in discovery queries |
| `host` | String | Discovered backend address or hostname; check reachability |
| `port` | Integer | Port selected for the instance |
| `uri` | URI string | Connection target representation generated by the server |
| `secure` | Boolean | Indicator to use a secure connection per discovery rules |
| `scheme` | String | Scheme, typically `http` or `https` |

These fields belong to the ServiceInstance representation; none of them alone proves a business request will succeed. [DiscoveryClient data description](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Extended information in the Kubernetes model:

| Field | Typical JSON type | How to read |
| --- | --- | --- |
| `metadata` | Object with string values | Additional attributes; keys depend on configuration |
| `namespace` | String or absent | Instance's namespace, not the caller's namespace |
| `cluster` | String or `null` | Cluster information when provided |
| `podMetadata` | Nested object of string maps | Pod metadata when the corresponding feature is enabled and populated |

The model may define these extended fields without guaranteeing they always contain data. Consumers should distinguish "field is supported" from "value is present in a given response." [DefaultKubernetesServiceInstance model](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.1.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/discovery/DefaultKubernetesServiceInstance.java).

### 3.1. `serviceId` and `instanceId` Have Different Lifecycles

Suppose `orders` undergoes a rollout:

```text
Before: serviceId=orders, instanceId=A, host=10.42.1.15
After:  serviceId=orders, instanceId=B, host=10.42.3.44
```

The service name can stay the same while backends and identifiers change. Do not store `instanceId` in a database as a business order ID, do not parse UUIDs to infer namespaces, and do not treat the ID as an address to connect to.

Nor assert that `instanceId` always equals the Pod name or Pod UID across all clients and all Service types. When cross-checking Pods, also inspect Kubernetes state and endpoint addresses.

### 3.2. `host` Is Not Always a ClusterIP

In endpoint discovery flows for a Service with a selector, `host` can be a backend IP. Do not replace it with ClusterIP just because `metadata.type` has the value `ClusterIP`: the `type` field describes the Service type, not the type of every instance address.

With ExternalName supported and enabled in discovery, the address can be an external hostname. Therefore parsers should not require `host` to always match an IPv4 regex. Define which use cases allow DNS, IPv6, or external addresses.

## 4. Reading Port and Protocol as a Connection Contract

### 4.1. Instance Port and Service Port Can Differ

Consider the manifest snippet for Service `orders`:

```yaml
spec:
  selector:
    app: orders
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

When calling via the Service, an application uses the Service name with port 80. When calling the backend directly, the target pair may be the Pod IP with 8080. Kubernetes supports mapping `port` to `targetPort` this way. [Kubernetes Service ports](https://kubernetes.io/docs/concepts/services-networking/service/).

Thus the following JSON can match the manifest above completely:

```json
{
  "host": "10.42.1.15",
  "port": 8080,
  "uri": "http://10.42.1.15:8080",
  "secure": false,
  "scheme": "http"
}
```

This is an **excerpt of the connection field group**, not a full instance response. When reading results, always keep the `host` and `port` pair together; do not take the Pod IP from JSON and pair it with Service port 80 by guesswork.

A multi-port Service also does not mean each instance turns into a list of sockets automatically. The `port` field represents the selected port. Metadata may describe additional ports, but that is not an instruction to send business requests automatically to every port found.

If the manifest defines both `http` and `management` ports, know which port the server selects. A request to management may return health 200 even though business API paths do not exist there. Check the application's paths and responses too.

### 4.2. `secure`, `scheme`, and `uri` Must Be Read Together

For a typical HTTP backend:

```text
secure=false, scheme=http, uri=http://10.42.1.15:8080
```

For a typical HTTPS backend:

```text
secure=true, scheme=https, uri=https://orders.internal.example:8443
```

`secure: true` is information used to form the connection; it does not certify that the TLS handshake will succeed, that the certificate is unexpired, or that the certificate's subject matches the target. If calling a Pod IP while the certificate is issued only for a DNS name, valid JSON can still lead to hostname verification failure.

When validating an HTTP/HTTPS instance with a positive port, you can require `uri` to be consistent with `host`, `port`, and `scheme`. If the fields conflict, record a contract error instead of silently picking one field to "fix" the rest.

Do not apply this invariant mechanically to special cases: the 5.1.0 model handles missing ports and ExternalName specially. A consumer supporting only HTTP backends with an explicit port can reject `port <= 0` per its own policy; that is a consumer boundary, not a claim that all such responses violate the protocol. [How the model builds URI](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.1.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/discovery/DefaultKubernetesServiceInstance.java).

### 4.3. Parsing URIs with a Library

Do not split strings on `:` to read the target. Valid IPv6 URIs require square brackets around the address when written with a port, for example:

```text
http://[fd00:42::15]:8080
```

Parsers should use a URI/URL type, validate allowed schemes, and report errors informatively. If the server in the deployed version generates an invalid IPv6 URI, report a compatibility bug; do not arbitrarily re-concatenate strings and bypass the contract.

The instance's base URI also does not by default include `/api/orders`, `/actuator/health`, or Ingress paths. Business paths are constructed by the consumer according to the service's API. URL prefixes added at a gateway do not automatically appear on the backend directly.

## 5. Metadata: A JSON Object Whose Values Are Usually Strings

### 5.1. Data Types Matter

In an instance:

```json
{
  "port": 8080,
  "secure": false,
  "metadata": {
    "port.http": "8080",
    "annotation.feature-enabled": "false"
  }
}
```

- Top-level `port` is a number.
- Top-level `secure` is a Boolean.
- `metadata["port.http"]` is the string `"8080"`.
- `metadata["annotation.feature-enabled"]` is the string `"false"`, not a JSON Boolean.

If a consumer needs to use metadata as a number or Boolean, parse and validate explicitly. Do not coerce by "non-empty string means true"; that turns the string `"false"` into the wrong decision in many languages.

The `metadata` object is also not a verbatim copy of the Kubernetes resource's `metadata`. It is the dataset discovery decides to export, which may include prefixed values and framework-internal keys.

### 5.2. Prefixes Distinguish Key Sources

You can configure **Discovery Server** to make metadata naming clearer:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        metadata:
          add-labels: true
          labels-prefix: "label."
          add-annotations: true
          annotations-prefix: "annotation."
          add-ports: true
          ports-prefix: "port."
          add-pod-labels: false
          add-pod-annotations: false
```

This is how configuration is set inside the server application; if deploying with a prebuilt image, pass these properties through whatever configuration mechanism the image supports. Do not assume configuration on the HTTP client application modifies what the server exports.

With the convention above, label `app: orders` becomes key `label.app`, and annotation `owner: checkout-team` becomes `annotation.owner`. The enable/disable and prefix properties appear in the Spring Cloud Kubernetes configuration reference; the default `ports-prefix` is documented as `port.`. [Metadata properties](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

When reading an older example containing key `http` instead of `port.http`, do not immediately conclude there is a JSON bug. Compare versions and prefix settings. Also, without prefixes for labels and annotations, identical key names can cause source ambiguity; consumers should not assign business meaning to keys without a clear convention.

### 5.3. Service Metadata and Pod Metadata Differ

A label on a Service may state the service belongs to the `checkout` group; a Pod label may state the instance runs revision `v2`. Those two pieces of data have different levels of granularity.

`metadata` typically carries Service attributes and additional discovery info. `podMetadata`, when enabled and collected, is a nested structure rather than a flat JSON map. Do not treat these two objects as equivalent ways of writing the same label set.

When seeing:

```json
{
  "metadata": {"label.app": "orders"},
  "podMetadata": {}
}
```

you can only conclude the response does not carry Pod data in that object. You cannot infer that the actual Pod has no labels. Collection may not be enabled or no data may be available yet.

### 5.4. An Annotation Containing JSON Is Still a String

An annotation may contain escaped structured data:

```json
{
  "metadata": {
    "annotation.example.com/hint": "{\"team\":\"checkout\",\"tier\":2}"
  }
}
```

Here `metadata["annotation.example.com/hint"]` still has string type after the first JSON parse. Perform a second parse only if the consumer has an explicit contract for that key. Do not automatically treat every string starting with `{` as an object, and never evaluate annotation contents as expressions or code.

Metadata can expose internal names, topology, or lengthy annotations. Log only selected keys and restrict discovery API read access according to need. Keeping Secrets out of the standard payload does not guarantee an organization's annotations have not inadvertently included sensitive info.

## 6. Namespace and Identity Across Multiple Environments

The name `orders` can exist simultaneously in `shop-dev` and `shop-prod`. When server scope spans multiple namespaces, looking only at `serviceId` is insufficient to tell which environment an instance belongs to.

A service group by name can contain instances sharing the same name but differing in namespace. When inspecting data, always check `namespace` on each instance and cross-check against configured discovery scope. Do not rewrite queries to `/apps/orders.shop-prod` or append `?namespace=...` unless the API of that version defines such filtering.

With HTTP discovery, namespace scope must be set on the server. Documentation also notes that the service name list is deduplicated by name even if the same name exists in multiple namespaces. [Namespace scope and service names](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

In monitoring screens or logs, a **consumer-defined** key might look like:

```text
server-source + resolved-cluster + namespace + serviceId + instanceId
```

This is a correlation key for your own system, not a field guaranteed by the standard API. If `cluster` is `null`, retain the Discovery Server source or cluster identifier from trusted configuration; do not turn `null` into a real cluster name and do not use an unpopulated field to merge environments.

If both `namespace` and `metadata.k8s_namespace` are present, check them consistently according to your chosen contract. A consumer supporting a version with only the metadata key may use a documented fallback; when both are present and conflict, raise an error rather than silently picking whichever feels convenient.

## 7. Responses Are an Observation Snapshot, Not a Health Guarantee

Suppose events occur in sequence:

```text
T0: a Pod leaves Ready state
T1: endpoint source is updated
T2: Discovery Server receives the change
T3: consumer receives the new response
T4: consumer sends a business request
```

There is latency between milestones. An instance present at T3 can still lose connectivity at T4. Therefore, enforce request timeouts, appropriate failure handling, and cache retention limits; do not cache IP lists forever.

At the same time, a typical discovery response does not contain the following fields under this lesson's example contract:

- Measured `UP`/`DOWN` status from a business request at the moment the consumer uses it.
- `observedAt`, TTL, or Kubernetes `resourceVersion` for the entire result.
- An atomic transactional guarantee that all services in `/apps` come from the exact same instant.
- Backend access tokens or confirmation of which ConfigMap/Secret revision the application has loaded.

If a consumer needs a timestamp, it can attach `receivedAt` itself upon receiving the response. That value means "time received at client", and must not be renamed "time Pod was verified healthy."

Endpoint readiness conditions are important source data, but the instance payload does not necessarily export every Kubernetes condition. To investigate terminating or not-ready states, inspect the underlying endpoint source. EndpointSlice has conditions such as `ready`, `serving`, and `terminating`; do not infer them solely from the JSON containing an address. [Endpoint conditions in Kubernetes](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

## 8. Empty, Missing Fields, and Errors Are Distinct States

| Data or symptom | Initial interpretation | What to check next |
| --- | --- | --- |
| `/apps` returns `[]` | The catalog being read has no entries | Server scope, filters, data sources, and logs |
| An entry has `serviceInstances: []` | Service name is in catalog, but no instances returned yet | Selector, endpoints, readiness, and convergence |
| `/apps/orders` returns `[]` | No instances returned for the queried service then | Not enough to conclude the Service was deleted |
| `metadata: {}` | The map currently has no attributes | Possibly due to metadata export configuration |
| A metadata key does not exist | No data for that key | Apply defined missing-key rule |
| `cluster: null` | No cluster value in that field | Use another trusted identifier source if needed |
| Empty HTTP body | No JSON to parse | Status, query type, and version behavior |
| HTTP 401/403 | HTTP API call permission denied at some layer | Auth on server, ingress, or proxy |
| HTTP 5xx, timeout, invalid body | Data-retrieval error or intermediary service error | Do not silently convert into an empty list |

An operational policy may allow using a stale cache briefly when discovery fails. In that case, flag the data source as stale, bound cache age, and log the root error. Never turn a parse failure into "no services" and report the system as healthy.

Similarly, an HTTP 403 received by a consumer from the discovery endpoint does not by itself prove the server's ServiceAccount lacks Kubernetes permissions. Those are two different authorization hops. To conclude the server lacks RBAC, obtain server logs or evidence of Kubernetes API errors on the server side.

## 9. Reading Actual Responses with PowerShell

### 9.1. Prepare a Diagnostic Access Path

Suppose the cluster has a Service named `spring-cloud-kubernetes-discoveryserver` in the `discovery-system` namespace exposing port 80. Keep the following command running in one terminal:

```powershell
kubectl port-forward service/spring-cloud-kubernetes-discoveryserver -n discovery-system 18761:80
```

The name, namespace, and port in the command are example assumptions; replace them with the actually deployed resources. Port-forward lets you fetch the response on a development machine, but does not make Pod addresses in the JSON reachable from that machine.

In another terminal:

```powershell
$discoveryBase = 'http://127.0.0.1:18761'
curl.exe --silent --show-error --fail-with-body --max-time 10 -H 'Accept: application/json' "$discoveryBase/apps"
```

Use `curl.exe` to avoid confusion with the legacy PowerShell alias. The `--fail-with-body` flag requires a supporting curl version; you can use `Invoke-WebRequest` as in the next step if the environment lacks this flag. Do not put credentials into sample commands or shell history; if the API requires authentication, use the credential management mechanism of your practice environment.

### 9.2. Validate Shape Before Iterating

Example reading `/apps` and listing instances of `orders`:

```powershell
$response = Invoke-WebRequest `
    -Uri "$discoveryBase/apps" `
    -Headers @{ Accept = 'application/json' } `
    -TimeoutSec 10 `
    -UseBasicParsing

$contentType = [string]$response.Headers['Content-Type']
if ($contentType -notmatch '^application/json(?:\s*;|$)') {
    throw "Content-Type does not match contract: $contentType"
}
$body = [string]$response.Content
if ([string]::IsNullOrWhiteSpace($body)) {
    throw 'Empty body, cannot be treated as a JSON catalog'
}
if (-not $body.TrimStart().StartsWith('[')) {
    throw 'Expected a catalog array at the JSON root'
}
$catalog = @($body | ConvertFrom-Json -ErrorAction Stop)
$orders = @($catalog | Where-Object { $_.name -eq 'orders' })
if ($orders.Count -ne 1) {
    throw 'Did not find exactly one group named orders in the response'
}
$instances = @($orders[0].serviceInstances)
if ($instances.Count -eq 0) {
    throw 'Group orders exists, but the test case requires at least one instance'
}
$instances | Select-Object serviceId, instanceId, namespace, host, port, secure, uri
```

This is a probing step for a specific contract, not a general-purpose schema validator. In particular, `@(...)` handles results with 0, 1, or many elements in PowerShell; it does not prove each element has the right type.

If `/apps/orders` is needed, skip reading the wrapper object and iterate directly over that endpoint's instance array. Do not access `.serviceInstances` on the `/apps/orders` result.

### 9.3. Moving from List to Detail

After obtaining `$instances` from the previous step, use one read ID to illustrate a detail query:

```powershell
$serviceSegment = [uri]::EscapeDataString('orders')
$idSegment = [uri]::EscapeDataString([string]$instances[0].instanceId)
$detail = Invoke-RestMethod `
    -Uri "$discoveryBase/apps/$serviceSegment/$idSegment" `
    -Headers @{ Accept = 'application/json' } `
    -TimeoutSec 10
$detail | Select-Object serviceId, instanceId, namespace, host, port, uri
```

Taking the first element here only illustrates moving from a list to one detail record. It is not a load-balancing algorithm and does not guarantee the first element remains stable across reads.

An instance can disappear between two requests. Handle not-found cases per server contract, and optionally re-read the list with a bounded retry count. Do not keep an old ID and loop endlessly.

### 9.4. Cross-Checking When Data Looks Suspicious

When you have read permissions in the application's namespace:

```powershell
kubectl get service orders -n shop -o yaml
kubectl get pods -n shop -l app=orders -o wide
kubectl get endpointslices.discovery.k8s.io -n shop -l kubernetes.io/service-name=orders -o yaml
```

If the server uses the Endpoints source, cross-check that exact source as well:

```powershell
kubectl get endpoints orders -n shop -o yaml
```

The endpoint source must match the server's configuration. Do not treat a valid EndpointSlice as proof the server definitely read that slice; the server might be using Endpoints or lack permissions on the corresponding API group.

When cross-checking multiple slices, keep address–port relationships within each slice. Two IPs belonging to two different port groups must not be cross-combined to invent an instance that never existed.

## 10. Using Data via DiscoveryClient in a Spring Application

A Spring application can use the HTTP discovery starter `spring-cloud-starter-kubernetes-discoveryclient` and work with the `DiscoveryClient` abstraction, instead of maintaining a custom REST parser. This starter serves the HTTP Discovery Server flow. [Discovery Server documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-discoveryserver.html).

Example client property, with Service name and cluster domain matching the hypothetical deployment:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        discovery-server-url: http://spring-cloud-kubernetes-discoveryserver.discovery-system.svc.cluster.local
```

The property above specifies the server URL; it does not grant the client Kubernetes API read permissions or change the namespace scope observed by the server. In environments with a different cluster domain, proxy, or TLS, use the system's actual URL. [discovery-server-url property](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

A component that only reads discovered URIs can be written as:

```java
package example.discovery;

import java.net.URI;
import java.util.List;
import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.stereotype.Component;

@Component
public class OrdersDiscoveryView {
    private final DiscoveryClient discoveryClient;

    public OrdersDiscoveryView(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    public List<URI> currentBaseUris() {
        return discoveryClient.getInstances("orders").stream()
            .map(ServiceInstance::getUri)
            .toList();
    }
}
```

The example assumes the project is configured with compatible versions and has a discovery bean. The method only returns the current list; it does not select a backend, make HTTP calls, or perform health checks.

Using the abstraction reduces coupling to serialization details. Even so, consumers must still decide how to handle an empty list, expected namespace, unusable URIs, and request failures. If direct JSON reading is required for a polyglot tool, manage the schema as a versioned contract of its own.

## 11. Rules for Consumers Reading JSON Directly

A resilient consumer must separate three steps: fetch response, validate contract, then use data.

1. **Validate transport:** set timeouts, check HTTP status, Content-Type, and a body size limit appropriate for the number of services.
2. **Validate shape:** root is an array or object per endpoint; distinguish an instance array from a service wrapper object.
3. **Validate core types:** strings for identifiers/host, integer for port, Boolean for secure. Do not silently default to port 0 or `secure=false` merely because a required field is missing.
4. **Validate semantics:** `serviceId`, `namespace`, server source, and URI fall within the consumer's permitted scope.
5. **Controlled extensibility tolerance:** unknown fields may be ignored, but wrong types on core fields must produce an observable error.
6. **Preserve state distinctions:** zero instances, discovery read errors, and invalid payloads must each have distinct handling.

For a consumer supporting only direct HTTP/HTTPS backends, a minimal policy is: `serviceId` and `host` present, port within 1–65535, absolute URI with an allowed scheme, no userinfo, expected environment `namespace`, and no conflicts across connection fields. For ExternalName or special port models, require an explicit contract branch before accepting.

Metadata is mutable by resource owners and server configuration. Do not use an arbitrary annotation as proof of user authorization. If routing logic depends on metadata, specify the allowed keys, value types, and who is permitted to modify them.

JSON object key order carries no backend selection meaning. Instance order in an array should likewise not be promoted to priority if the server makes no ordering guarantee. When comparing two responses, compare by identity keys and meaningful field sets rather than comparing raw JSON strings.

## 12. Scenarios to Use for Verifying Parsing Logic

The following checks test your consumer; they are not requests to modify server payloads to fit a parser.

| Input scenario | Expected consumer outcome |
| --- | --- |
| Two valid instances of the same service | Keep both targets; do not drop elements by assuming there is only one |
| Same `serviceId` in different namespaces | Identify environment, filter or reject per policy |
| Instance replaced on subsequent read | Update target set, do not keep old IP indefinitely |
| Empty `metadata` or missing optional key | Handle cleanly without inventing business values |
| Unknown extension fields present | Read the supported portion of the contract |
| `secure` is string `"false"` in a contract requiring Boolean | Report type mismatch error |
| Valid empty list | Enter no-instance branch, do not report a parse error |
| HTTP error or HTML body | Enter data-retrieval error branch, do not fake `[]` |
| Invalid URI or unsupported port | Reject with reason before sending requests |
| Instance present but backend unresponsive | Record business-call error, do not conclude JSON is invalid solely because connection failed |

For a real-world check, pick one instance and cross-check all four layers: what the Service defines, what the endpoint source publishes, what Discovery Server returns, and what the calling application receives. Only when those layers agree is there complete evidence for a call path.

## 13. Boundaries with Configuration and Application Health

Within the module's scope, three questions are often conflated:

| Question | Appropriate source of evidence |
| --- | --- |
| Which targets are discovered for the service? | Discovery Server JSON or DiscoveryClient |
| Has the application received the new ConfigMap/Secret? | Configuration loading mechanism, revision, and application state |
| Can the backend handle current requests? | Appropriate readiness and actual business calls |

Configuration Watcher supports the configuration change notification flow according to the system's deployment setup. There is no basis to treat an instance still appearing in `/apps` as confirmation that a refresh succeeded. Similarly, discovery responses are not a distribution store for Secret contents to consumers.

If an application only needs to call one stable Service via DNS, reading a list of individual Pods is unnecessary. Choose HTTP Discovery Server when the architecture needs instance data over HTTP, metadata, or discovery abstraction integration. Understanding the returned data accurately helps you use only the features you need and keeps diagnostics grounded in concrete evidence.
