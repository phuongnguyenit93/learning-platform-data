# Application Cannot Connect to the Kubernetes API

In the **Troubleshooting** chapter of **SPRING_CLOUD_KUBERNETES**, this lesson guides you through finding why a Spring application cannot access the Kubernetes API. The goal is to pinpoint the failing layer using evidence from the right process or Pod, then fix the configuration, network path, certificate, identity, or access permissions.

A "cannot connect" message often lumps together different situations. Failure to resolve a hostname, failure to establish TCP, TLS failure, rejected tokens, and RBAC denying resource reads each require different remedies.

After this lesson, you can:

- Classify the error before changing configuration or permissions.
- Inspect the endpoint, CA, and ServiceAccount of the exact workload.
- Run a diagnostic request without printing tokens or Secret data.
- Distinguish the success of a diagnostic tool from the success of the Kubernetes client inside the application.
- Verify recovery on the exact DiscoveryClient, ConfigMap, Secret, or Configuration Watcher operation in use.

## 1. Identify Which Layer the Error Stops At

Typical access path:

```mermaid
flowchart LR
    C[Client configuration] --> D[Name resolution if using DNS]
    D --> N[Network path and TCP]
    N --> T[TLS and server identity]
    T --> A[Client authentication]
    A --> R[Operation authorization]
    R --> O[Read resources or open watch]
    O --> U[Application consumes result]
```

These layers can be affected by a proxy or service mesh. Use the diagram to choose the next check rather than treating every error as a socket issue.

| Symptom | First investigation branch |
| --- | --- |
| `UnknownHostException`, unable to resolve name | Effective hostname, DNS, and search domain |
| `Connection refused` | Address/port, whether the endpoint is listening, proxy, or forwarding path |
| Connect timeout | Route, NetworkPolicy, firewall, CNI, proxy, or control plane |
| Read timeout after connecting | API operation, proxy, overload, or client timeout |
| `SSLHandshakeException`, `PKIX path building failed` | Trust chain, CA, and actual TLS configuration |
| Hostname/SAN mismatch | Host/IP in URL and identity on the certificate |
| HTTP 401 from Kubernetes API | Missing, invalid, expired credentials, or mismatched audience |
| HTTP 403 with identified identity | Permissions on verb, API group, resource, and namespace |
| HTTP 404 | Path, resource kind, API version, or object does not exist |
| HTTP 429 or 5xx | HTTP response received; investigate rate limits, server, or intermediary layer |

An HTTP status code is only meaningful when you know which party returned it. A corporate proxy, gateway, or mesh can return 403/502 before the request reaches the API server. Cross-check the endpoint, peer, certificate, and redacted response to identify the actual responder.

HTTP 403 does not by itself prove the ServiceAccount token was accepted: a request without credentials may be handled as an anonymous identity. Determine the identity from the structured error or accessible audit logs.

## 2. Find the Exact Component Calling the API

Spring Cloud Kubernetes supports discovery implementations using Fabric8, the Kubernetes Java Client, and HTTP DiscoveryClient. With the HTTP branch, the application may call DiscoveryServer, while DiscoveryServer is the component calling the Kubernetes API. [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

For example:

```text
Direct branch:
orders → Kubernetes client in orders → Kubernetes API

Discovery over HTTP branch:
orders → DiscoveryServer → Kubernetes API

Configuration via volume branch:
Kubernetes/kubelet → mounted files → orders

Configuration update branch:
Configuration Watcher → Kubernetes API
Configuration Watcher → orders refresh endpoint
```

With the HTTP branch, adding RBAC for `orders`'s ServiceAccount does not fix permission errors on DiscoveryServer. With the watcher, separate the case where the watcher cannot read the API from the case where the watcher can read the API but cannot send refresh requests to the application.

Start with three questions:

1. Which component makes the failing request?
2. Does it run in a Pod, on a developer machine, or in an out-of-cluster system?
3. Does the feature in use actually need Kubernetes API access from that component?

An application that only reads mounted Secrets/ConfigMaps and calls Services via DNS may not need its own Kubernetes client. Do not add tokens or API permissions just to silence an error caused by an unnecessary feature being enabled.

Record the exact versions of Spring Boot, Spring Cloud, Spring Cloud Kubernetes, and client dependencies. A `NoSuchMethodError` or auto-configuration failure to create the client should be investigated in dependencies/configuration; there is no evidence yet to change networking.

## 3. Collect Minimal Evidence from the Workload

The hands-on examples use the `api-lab` namespace, the `orders` application, and a container of the same name. Only run commands against workloads within your assigned scope.

On an operator machine with kubectl, select a specific Pod:

```powershell
$ns = 'api-lab'
$podsJson = kubectl -n $ns get pods -l app=orders -o json
if ($LASTEXITCODE -ne 0) {
    throw 'Failed to read Pod list'
}

$pods = $podsJson | ConvertFrom-Json
$selectedPod = $pods.items |
    Where-Object { -not $_.metadata.deletionTimestamp } |
    Select-Object -First 1

if ($null -eq $selectedPod) {
    throw 'No matching Pod found'
}

$podName = $selectedPod.metadata.name

[pscustomobject]@{
    Namespace = $ns
    Pod = $podName
    UID = $selectedPod.metadata.uid
    Node = $selectedPod.spec.nodeName
    ServiceAccount = $selectedPod.spec.serviceAccountName
    PodAutomountSetting = $selectedPod.spec.automountServiceAccountToken
}

$selectedPod.spec.containers | Select-Object name, image
```

`PodAutomountSetting` not being set does not guarantee a token is present: check the ServiceAccount, admission, volumes, and actual container mounts.

The initial record should include:

```text
Time of failure and last healthy time:
Namespace / Pod UID / container / node:
Image and client version:
Failing feature:
Redacted host, port, and path:
Deepest exception class:
HTTP status if any:
ServiceAccount and resource scope required:
Most recent change to image, policy, token, CA, proxy, or cluster:
```

Do not collect evidence by dumping the entire environment, kubeconfig, Java system properties, or HTTP headers. Those sources can contain tokens, proxy passwords, and private keys.

Read the cause chain rather than stopping at `BeanCreationException`. For example:

```text
BeanCreationException
  → config source creation failure
  → Kubernetes client request failure
  → SSLHandshakeException
  → certificate chain verification failure
```

This error path points solely toward TLS; expanding RBAC permissions will not fix the failing layer.

## 4. Inspect the Endpoint and Client Configuration Sources

### 4.1. Which URL Is the Client Using?

Determine the effective scheme, hostname/IP, port, and base path. Check especially for:

- URL pointing to `localhost` inside the container.
- An old cluster address baked into the image or deployment configuration.
- A developer machine's kubeconfig mounted into the workload.
- JVM flags or environment variables overriding the expected configuration.
- Client routing through an unintended proxy.
- An out-of-cluster application using an address meaningful only inside the cluster.

A Pod's `localhost` is not the API server. Port 8080 or 443 is only meaningful for the actual endpoint; do not swap ports by guessing.

For Fabric8, the documentation describes a configuration source order including system properties, environment, kubeconfig, and then mounted ServiceAccount/CA data. Variables such as `KUBERNETES_MASTER` belong to Fabric8 configuration; verify against the exact version and how the application constructs the client. [Configuring Fabric8 Kubernetes Client](https://github.com/fabric8io/kubernetes-client#configuring-the-client).

The Kubernetes Java Client has its own client-building logic, including an in-cluster path. Do not assume all Fabric8 configuration variables control a different implementation. [Kubernetes Java Client ClientBuilder](https://github.com/kubernetes-client/java/blob/master/util/src/main/java/io/kubernetes/client/util/ClientBuilder.java).

When code passes configuration directly into a builder, inspect the configuration being passed. A documented auto-configuration order does not guarantee custom code uses it.

### 4.2. In-Pod and Out-of-Cluster Are Two Different Environments

Inside a Pod, Kubernetes provides the API address via service variables and ServiceAccount data at the mounted location. The DNS name `kubernetes.default.svc` is also commonly used to locate the API Service.

However, Kubernetes documentation notes that not every cluster is guaranteed to have a valid certificate for this DNS hostname; the endpoint must match the configured server identity. [Accessing the API from a Pod](https://kubernetes.io/docs/tasks/run-application/access-api-from-pod/).

On a developer machine, check the published endpoint, VPN/private network, CA, and the corresponding login mechanism. A ClusterIP or `.svc` name is not reachable by default from a laptop.

Do not copy a Pod's token to a personal machine and turn a network-path issue into a hard-to-manage credential flow. For out-of-cluster access, use the identity and kubeconfig provisioned for that environment.

### 4.3. Log Only Selected Configuration Details

If you add diagnostic logging in the application, allow only fields such as client implementation, endpoint with credentials/sensitive query parameters stripped, namespace, CA path, and credential source type.

The CA or token path helps verify configuration; token contents, keys, kubeconfig, and URLs containing user/password must never be logged.

## 5. Run a Diagnostic Request from the Right Container

### 5.1. Choose the Test Context

Prefer testing from the application container if suitable tools are already present. A debug container may share the Pod's network but not its environment, mounts, CA, or credentials. A new debug Pod may also differ in labels, ServiceAccount, node, and applied policies.

If the image lacks a shell or curl, that is a missing diagnostic tool, not proof of an API failure. Use an approved tool and clearly record which parts of the context match or differ from the application; do not arbitrarily install packages into a serving container.

Example command to open a shell:

```powershell
kubectl -n $ns exec -it $podName -c orders -- sh
```

The commands in the following steps run inside the container's Linux shell, not in PowerShell.

### 5.2. Check File Readability Without Printing Credentials

```sh
sa_dir=/var/run/secrets/kubernetes.io/serviceaccount

test -r "$sa_dir/token" && test -s "$sa_dir/token" &&
  printf 'token_file=readable_nonempty\n'

test -r "$sa_dir/ca.crt" && test -s "$sa_dir/ca.crt" &&
  printf 'ca_file=readable_nonempty\n'
```

This is the standard location. If the workload uses a projected volume or configures the client at a custom path, check the actual path the client reads.

File existence does not prove the token is still valid or the CA is right. It only rules out a class of mount, path, and permission errors.

### 5.3. Send a GET to a Known Non-Secret Resource

Preconditions for this test: ConfigMap `orders` exists in `api-lab`, the client is expected to read it, and the container has curl supporting reading headers from stdin.

The snippet below does not print the token, does not put the token in curl arguments, and discards the response body:

```sh
set +x
set -u

sa_dir=/var/run/secrets/kubernetes.io/serviceaccount
api_host=${KUBERNETES_SERVICE_HOST:-}
api_port=${KUBERNETES_SERVICE_PORT_HTTPS:-443}

if [ -z "$api_host" ]; then
  printf 'missing_api_host\n' >&2
  exit 1
fi

if [ ! -r "$sa_dir/token" ] || [ ! -s "$sa_dir/token" ]; then
  printf 'token_file_unavailable\n' >&2
  exit 1
fi

if [ ! -r "$sa_dir/ca.crt" ] || [ ! -s "$sa_dir/ca.crt" ]; then
  printf 'ca_file_unavailable\n' >&2
  exit 1
fi

case "$api_host" in
  *:*) api_host="[$api_host]" ;;
esac

api_url="https://$api_host:$api_port"
resource_path=/api/v1/namespaces/api-lab/configmaps/orders

{
  printf 'Authorization: Bearer '
  tr -d '\r\n' < "$sa_dir/token"
  printf '\n'
} | curl --disable \
    --silent --show-error \
    --cacert "$sa_dir/ca.crt" \
    --header @- \
    --connect-timeout 3 \
    --max-time 10 \
    --output /dev/null \
    --write-out 'http=%{http_code} peer=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
    "$api_url$resource_path"

probe_rc=$?
printf 'curl_exit=%s\n' "$probe_rc"
```

The timeout values are choices for this lab exercise. Do not enable shell tracing, curl verbose, or trace while passing Authorization.

Curl supports `--header @-` to read headers from stdin, along with timing metrics and response code via `--write-out`. Check the curl version in your lab tooling if an option is unsupported. [curl documentation](https://curl.se/docs/manpage.html).

The script uses the in-cluster endpoint from service variables and does not prove the Java Kubernetes client is using the same endpoint. It can also still be affected by proxy configuration in the environment; compare against the application's actual path.

### 5.4. Interpret Results Without Over-Concluding

- `http=200` for this request is evidence that the GET request succeeded in the test context.
- `http=403` directs the investigation to identity and permissions, or an intermediary returning the error.
- `http=401` requires checking credentials and the authentication mechanism.
- `http=404` requires checking namespace, object name, and path; it is not business-level success.
- `http=000` usually means no final HTTP response was received; inspect stderr and `curl_exit`.

Without `--fail` in the example, curl can exit 0 when the server returns 401 or 403. Record both the curl exit code and the HTTP code.

The timestamps are cumulative times from the start of the transfer. If routed through a proxy, the peer or TCP time may belong to the connection to the proxy. If an IP address is used, a low DNS time does not prove DNS works for the hostname the Java client uses.

A successful GET does not prove LIST/WATCH permissions exist, does not prove Secrets are readable, and does not prove a long-lived update stream works.

## 6. If the Error Is in DNS, TCP, or the Network Path

### 6.1. DNS Only Matters When the Request Uses a Hostname

Check the client's actual hostname. Inside a container with appropriate tools:

```sh
cat /etc/resolv.conf
getent hosts kubernetes.default.svc
```

If `getent` is unavailable, use an approved name-resolution tool. If the client uses a custom hostname, test that hostname; resolving `kubernetes.default.svc` does not prove another hostname works.

Cross-check nameservers, search domains, `dnsPolicy`, and `dnsConfig` on the Pod. The cluster domain does not have to be `cluster.local`; do not construct FQDNs by assuming an unverified default. [Debugging DNS Resolution in Kubernetes](https://kubernetes.io/docs/tasks/administer-cluster/dns-debugging-resolution/).

If a probe by IP succeeds while the client using a hostname reports UnknownHost, prioritize the DNS branch. If the client uses an IP, an observed CoreDNS error may be a separate issue and not necessarily the cause of that request failing.

### 6.2. The Network Path Must Go from the Exact Pod to the Exact Destination

From the operator machine:

```powershell
kubectl -n $ns get networkpolicy
kubectl -n default get service kubernetes -o wide
```

Read policies selecting the Pod by labels, egress rules, ports, and actual destinations. The API Service may expose one port and forward to another control plane port; investigate the Service and endpoint path for your environment.

There is no single IP/port allow-list manifest that fits every cluster. Whether policies apply before or after address rewriting depends on the network/Service implementation. [NetworkPolicies and address translation behavior](https://kubernetes.io/docs/concepts/services-networking/network-policies/#behavior-of-to-and-from-selectors).

Items to verify:

- Is egress from the application Pod restricted?
- If using DNS, is traffic to the DNS service permitted?
- Do firewalls, security groups, or the control plane's private network allow that access path?
- Does the CNI, kube-proxy, or its replacement forward the Service properly?
- Does a service mesh block egress, require destination rules, or intercept TLS?
- Does the error occur only on one node or one subset of Pods?

A policy allowing only business port 8080 does not automatically allow API calls over HTTPS. Conversely, opening the API path will not fix DNS if the Pod still cannot send name queries.

Comparing Pods of the same workload across different nodes can help isolate the problem. Record the exact UID, node, and time; a replaced Pod is not the same observed object.

### 6.3. Proxy and NO_PROXY

Inspect proxy settings in the process environment, JVM configuration, and actual HTTP client. Do not print full proxy values if the URL contains credentials.

If an internal request goes through an out-of-cluster proxy, you may see timeouts, CONNECT errors, HTTP 407, or the proxy's certificate. That is not the same path as a direct request.

Choose bypass entries matching the hostname/IP and format supported by the client. Different clients handle CIDRs or wildcards differently; Java's `http.nonProxyHosts` also does not share identical syntax with every `NO_PROXY` variable.

After fixing, prove the request takes the expected path. Do not set `NO_PROXY=*` application-wide as a blanket fix, because it alters other connections that genuinely need the proxy.

## 7. If the Error Is in TLS

TLS must verify the API server's identity before the token is used for Kubernetes operations. A trust or SAN error cannot be fixed by granting more permissions.

| Error | What to verify |
| --- | --- |
| CA file not found or unreadable | Mount, configuration path, and process user |
| Unable to build trust chain | Correct cluster CA, intermediates, and client trust configuration |
| Hostname/SAN mismatch | Host/IP in URL and certificate presented by the target |
| Certificate expired or not yet valid | System clock, certificate validity dates, and rotation process |
| TLS handshake aborted | Proxy/mesh, protocol, ciphers, certificate, and server side |
| Curl with `--cacert` works but Java PKIX fails | Whether the CA is actually loaded by the Java client in use |

You can check CA parsing using available tools without reading the token:

```sh
openssl x509 -in /var/run/secrets/kubernetes.io/serviceaccount/ca.crt -noout -subject -issuer -dates
```

This command only inspects the certificate in the file; it does not prove the server uses that exact chain. A bundle with multiple certificates must also be evaluated completely according to configuration.

In Java, do not equate the JVM's default truststore with a CA configured specifically for the Kubernetes client. An HTTP client initialized by custom code may not use the CA file you just checked with curl.

Do not use `trustCerts=true`, disable hostname verification, or use curl `-k` as a recovery configuration. Those changes bypass required verification and can make a broken path look like it works.

If the endpoint changed or the cluster CA rotated, fix the authoritative configuration source and re-verify after rollout or client recreation according to the application's mechanism. Do not blindly add an arbitrary certificate seen on a proxy path into the truststore to silence the error.

## 8. If the Error Is in ServiceAccount Authentication

### 8.1. Check Identity and Mount

The Pod's ServiceAccount must match the subject granted permissions. Do not just read the ServiceAccount in the source manifest; inspect the running Pod.

PowerShell example continuing the inventory section:

```powershell
$saName = $selectedPod.spec.serviceAccountName
kubectl -n $ns get serviceaccount $saName -o "custom-columns=NAME:.metadata.name,AUTOMOUNT:.automountServiceAccountToken"
```

Check the settings on the Pod, the ServiceAccount, and the actual container mounts. A declared volume that is not mounted into the application container does not provide credentials to that process.

If `automountServiceAccountToken=false` is intentional and the application does not need to call the API, the solution may be disabling the unnecessary API-calling feature. If the application does need the API, provide the right projected token/mount and client path by design; do not automatically broaden every workload.

### 8.2. An Existing Token Can Still Be Unusable

HTTP 401 causes to check:

- Client does not send the token or reads the wrong file.
- Token has expired.
- Token was issued for a different audience, such as a service outside Kubernetes.
- Issuer or verification configuration mismatch.
- Token is bound to a Pod/object that is no longer valid.
- System clock is skewed.
- A static token value overrides the rotated token file path.

Projected ServiceAccount tokens have an expiration and are rotated by kubelet before expiring. The application needs a credential mechanism compatible with those updates. [ServiceAccounts and token projection](https://kubernetes.io/docs/concepts/security/service-accounts/).

Do not fix rotation failures by creating non-expiring admin tokens. Also never send JWTs to decoding websites or paste tokens into tickets for analysis. When inspecting claims is needed, handle it in an authorized environment and share only redacted conclusions.

### 8.3. Works at Startup, Returns 401 Later

This is a notable failure pattern:

```text
Token on volume was replaced
    but client still holds the old token string
    or a static override still takes precedence
    → subsequent requests are rejected
```

Inspect the actual credential provider, file path, and client initialization code. Do not conclude a library "does not support rotation" from the dependency name alone; the specific client construction path and version determine behavior.

If restarting restores access temporarily, that supports a state or credential-caching hypothesis rather than being a long-term fix. After fixing, verify across a token rotation cycle under environment conditions or via a controlled test.

## 9. If Requests Reach the API but Permission Is Denied

### 9.1. Check All Four Dimensions

Permissions must match:

```text
Identity:  system:serviceaccount:api-lab:orders
Verb:      get / list / watch ...
API group: "" or discovery.k8s.io ...
Resource:  configmaps / services / endpointslices ...
Scope:     specific namespace or cluster
```

A GET on a named ConfigMap may succeed while an informer's initial LIST returns 403. A Role in `api-lab` may not satisfy a client configured to LIST across all namespaces.

Reference table by function:

| Actual function | Resource to check |
| --- | --- |
| Read ConfigMap via API | `configmaps`, core API group |
| Read Secret via API | `secrets`, core API group; only when this read path is intentionally enabled |
| Discovery | `services` plus `endpoints` or `endpointslices` depending on implementation |
| EndpointSlice | API group `discovery.k8s.io`, not core group |
| Read Pod health/metadata | Only check/grant `pods` if the feature actually requires it |
| Watcher or leader election | Check separately per controller and enabled feature |

Select verbs based on real requests. Do not use this table to grant all permissions to every application.

### 9.2. Verify Permissions via Impersonation When Permitted

The operator account needs impersonation rights to run these examples:

```powershell
kubectl auth can-i get configmap/orders -n api-lab --as=system:serviceaccount:api-lab:orders
kubectl auth can-i list configmaps -n api-lab --as=system:serviceaccount:api-lab:orders
kubectl auth can-i watch configmaps -n api-lab --as=system:serviceaccount:api-lab:orders

kubectl auth can-i list endpointslices.discovery.k8s.io -n api-lab --as=system:serviceaccount:api-lab:orders
```

If permissions are granted via groups, impersonation must reflect the appropriate groups and have corresponding impersonation rights. A `can-i` result is supplementary authorization evidence; it does not prove the Pod's network path or actual token is valid.

### 9.3. Permission Example for This Lesson's ConfigMap Flow Only

The manifest below is for a client needing GET/LIST/WATCH on ConfigMaps in `api-lab`; it is not a full permission set for discovery or Secret watching.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders
  namespace: api-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-config-reader
  namespace: api-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-config-reader
  namespace: api-lab
subjects:
  - kind: ServiceAccount
    name: orders
    namespace: api-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-config-reader
```

The workload must actually select `serviceAccountName: orders`. A RoleBinding to a same-named ServiceAccount in another namespace does not grant permissions to this lesson's identity.

RBAC uses Role/ClusterRole and binding objects to define permissions. When restricting LIST/WATCH with `resourceNames`, requests also require a matching field selector; do not assume every informer sends that selector automatically. [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

If the requirement is in a single namespace, prefer aligning the client configuration with that scope. Do not switch to a broad ClusterRoleBinding just to mask an unintended all-namespaces setting.

Granting `list` or `watch` on Secrets can expose secret data to the granted subject. Do not merge Secrets into a ConfigMap Role merely for convenience when fixing an error.

## 10. Curl Succeeds but the Java Application Still Fails

This is a useful result: it narrows the investigation without ruling out every difference.

| Comparison | Why it may differ |
| --- | --- |
| URL of curl vs client | Different override, kubeconfig, DNS, or base path |
| CA source | Curl was passed `--cacert`; the Java client may use a different configuration |
| Credentials | Curl reads the fresh token from file; the client may hold a static token |
| Proxy | Curl and the Java HTTP client obtain configuration or bypasses differently |
| Identity | Shell ran in a different container or used different files |
| Namespace and resource | Probe did GET on one ConfigMap; app did LIST on Service/EndpointSlice in another scope |
| Timing | Short request succeeds; watch is closed by proxy after idle timeout |
| Client configuration | Spring-created bean differs from a hand-built client in a test snippet |
| Protocol/connection pool | Different TLS, HTTP/2, stale pool, or transport settings |

Next sequence:

1. Cross-check the effective configuration with credentials redacted.
2. Use the actual client bean or failing feature's call path to perform a small appropriate operation.
3. Record request type, namespace, status, and cause chain.
4. Check sustained requests or watches if the feature needs them.
5. Verify application state after the operation.

Do not create a new client with different configuration and use its success to claim the running client is fixed. Do not close a shared client bean merely to finish a short check.

Success of `kubectl` on an admin machine has even less parity: it may use admin credentials, an out-of-cluster endpoint, and a different VPN path. `kubectl proxy` also uses the proxy's own identity; it does not directly test the ServiceAccount token the application uses.

## 11. Bounded Recovery and Post-Fix Verification

### 11.1. Retries Do Not Replace Fixing the Root Cause

Use backoff, jitter, and rate limiting for transient errors. For 429, respect the server's wait guidance if provided. Record error types with a bounded set of metric labels to spot tight retry loops.

Do not hot-retry rejected credentials or out-of-scope requests. If an error requires permission or configuration changes, report an actionable state and re-verify in a controlled manner.

Distinguish between:

- Connect timeout: connection was not established within budget.
- Read timeout: may have connected, but data did not arrive in time.
- Watch ending after the requested duration: may be normal behavior.
- Watch breaking early or looping continuously: investigate network, proxy, server, and client.
- `410 Gone` when resuming a watch: the history point is no longer served; rebuild state per the LIST–WATCH contract rather than calling it a TLS or DNS error.

Do not raise every timeout just to make errors appear less often. Know which operations must be fast, which are long-lived streams, and how intermediaries enforce timeouts.

### 11.2. Recovery Criteria on the Real Feature

After every change, verify at minimum:

1. The right Pod and right identity are using the expected endpoint.
2. TLS verifies fully, with no check-bypass configuration.
3. Required GET/LIST/WATCH operations work in the right scope.
4. The Spring feature consumes the result, not merely that errors stop appearing in logs.
5. Errors do not return when the client must open a new connection or credentials rotate.

End-to-end verification examples:

| Feature | Additional evidence needed after API becomes reachable |
| --- | --- |
| DiscoveryClient | Expected instance set retrieved for the namespace/selector |
| Spring Cloud LoadBalancer | Actual request selects and invokes a valid instance |
| ConfigMap via API | Application reads and applies a non-sensitive test value |
| Secret via API | Resource authenticates using the credential; never print the Secret |
| Configuration Watcher | Controller observes the change and target app receives and applies the update |
| Pod health/metadata | Data is retrieved by the right client with the required scope |

Being able to read a Service from the API does not prove the data path from the application to the target Pod works. An error calling a business service after discovery may belong to a different network path.

If API configuration is mandatory at startup, choose fail-fast or bounded waiting according to deployment requirements. If a valid dataset already exists, decisions on continuing to serve within a stale budget must be explicit. Do not rely on liveness probes continuously restarting all replicas as a workaround for a shared API outage.

## 12. Practice Through Discriminating Scenarios

### 12.1. Prepare the Test Environment

Use a dedicated cluster and namespace, a Spring application with a ConfigMap-reading feature through an identified client, and appropriate operator permissions.

If the test namespace and ConfigMap do not exist yet, the practitioner can prepare them:

```powershell
kubectl create namespace api-lab
kubectl -n api-lab create configmap orders --from-literal=demo.message=hello
```

Do not run creation commands again if the resources already exist or are managed by another controller. Deploy the test application using the lab image, ServiceAccount `orders`, and an appropriate Role. The application manifest depends on the chosen image and version; do not substitute a diagnostic tool image and treat it as the same environment.

For each scenario, keep a working baseline, change one factor on the test instance, collect evidence, and then revert according to the deployment source. Never test breaking certificates, permissions, or policies on out-of-scope serving workloads.

### 12.2. Scenario A: Endpoint Overridden

Evidence:

```text
Application: Connection refused to 127.0.0.1:8080
Probe from same container to in-cluster endpoint: ConfigMap GET succeeded
ServiceAccount and GET permissions: appropriate
```

The primary hypothesis is that the Java client picked a different endpoint. Check overrides, kubeconfig, fallbacks, or builder code instead of changing RBAC.

After fixing, confirm the application client's effective URL matches the chosen path and the real feature reads the ConfigMap. Do not conclude solely from deleting one environment variable; a higher-precedence source may still exist.

### 12.3. Scenario B: GET Works but LIST Gets 403

Evidence:

```text
GET /api/v1/namespaces/api-lab/configmaps/orders: 200
Client starting informer: LIST configmaps returns 403
can-i get: yes
can-i list: no
```

The network path and TLS already work for the successful request. Missing LIST permission matches the symptom, provided the denied request comes from the verified identity and scope.

Update the Role per actual need or change the read method if the design only needs GET. If the feature requires watching, check WATCH as well. Do not grant cluster-admin just to make all three checks succeed.

After fixing, make a test ConfigMap change and verify the client/application receives the update via the configured mechanism.

### 12.4. Scenario C: Curl Works, Java Reports PKIX

Evidence:

```text
Curl using mounted CA: succeeded
Java Kubernetes client: PKIX path building failed
No HTTP response on the Java operation
```

Check which CA the Java client actually loads and the HTTP client creation code. The right file may be mounted while the configuration is not applied to the bean actually in use.

Fix trust according to the expected cluster identity. The passing check must be the Java client working with TLS verification still enabled, not after enabling trust-all.

### 12.5. Scenario D: Restart Only Fixes It Temporarily

Evidence:

```text
Startup: ConfigMap read succeeded
After some time: requests return 401
Projected token still exists and is updated
Restart: works again for some time
```

Check the token reload mechanism, static overrides, and client lifecycle. Do not treat scheduled restarts as a final resolution.

After fixing, observe across a controlled rotation event or a credential cycle suited to the environment. Confirm the active client continues calling the API without needing a restart to pick up the new token.

### 12.6. Scenario E: Debug Pod Works, Application Times Out

Evidence:

```text
Debug Pod in api-lab can reach the API
orders Pod hits connect timeout
The two Pods differ in labels, node, or mesh state
```

The result does not rule out NetworkPolicy or the application's node path. Cross-check label selectors, egress, DNS, proxy, and mesh on the real workload.

A better test keeps the network context close to the application and documents differences in credentials/mounts. Never use a debug Pod's success to dismiss the entire networking branch.

## 13. Diagnostic Runbook and Result Report

A practical execution order:

1. Identify the process calling the API and the failing operation.
2. Record the endpoint, identity, scope, and redacted cause chain.
3. Run a bounded probe from an appropriate context.
4. Select the DNS/TCP, TLS, authentication, or authorization branch based on evidence.
5. Fix one specific root cause in the authoritative configuration source.
6. Re-verify using the failing client and feature.
7. Observe long enough to catch recurring errors on new connections, watches, or rotation.

Report template:

```text
Workload / namespace / Pod UID / container / node:
API-calling component and client version:
Failing feature and operation:
Verified target endpoint and namespace:
Expected identity and confirmed identity:
Cause chain or HTTP status:

Check from Pod:
    execution path and differences from application process
    curl exit / HTTP status / timings
    conclusions that can be drawn and limitations

Confirmed root cause:
Specific change:
Application client result after fix:
End-to-end feature result:
Result on new connections or across rotation:
Unverified scope:
```

A good conclusion looks like: "The Fabric8 client in Pod orders had its endpoint overridden to loopback. After fixing the override source, the client uses the TLS-verified cluster endpoint, LIST/WATCH on ConfigMaps in api-lab works, and the application received the test change."

A conclusion like "kubectl on my laptop works so the API is fine" does not explain the Pod's failure. Likewise, "granted broader permissions and the error went away" neither fully identifies the root cause nor preserves the required permission boundaries.

Self-check questions:

- Why are 401 and 403 not resolved by the same RBAC change?
- Why do you need to know whether an HTTP response came from the API server or a proxy?
- Does a successful curl GET on a ConfigMap prove an informer has WATCH permission?
- If Java reports PKIX while curl succeeds with the mounted CA, which configurations should you compare?
- Is a debug container in the same Pod guaranteed to use the same token and trust configuration as the application?
- Why can a temporary fix from restarting be a sign of a statically cached token?
- If an application only reads mounted files, what should you check before granting API permissions?
