# Distinguishing Network, Authentication, and Authorization Errors

When a Spring application fails to call the Kubernetes API, seeing a generic exception such as connection refused or access denied is not enough to know where to fix it. The failure may occur before the request reaches the API server, during the TLS handshake, while the API server verifies identity, or after identity is verified when RBAC denies the operation.

Distinguishing the right failure layer prevents wrong fixes: granting more permissions when DNS is broken, retrying infinitely when a token is expired, disabling TLS verification when the CA is wrong, or opening network policies when the ServiceAccount is merely missing the `get` verb. With Spring Cloud Kubernetes, the same application can encounter different failure layers when discovery, ConfigMap/Secret integration, or watchers use separate call paths.

This lesson belongs to the **Kubernetes API Connectivity** chapter of the **SPRING_CLOUD_KUBERNETES** module. The goal is to trace a request's path, identify network errors, TLS errors, authentication errors, authorization errors, and related API errors, and then select the right checks and fixes.

## 1. Path of a Request to the Kubernetes API

A request from a Pod to the Kubernetes API server typically passes through these layers:

~~~text
Spring Application
      |
      v
Kubernetes Client
      |
      v
DNS / Hostname
      |
      v
Route, Proxy, NetworkPolicy, TCP
      |
      v
TLS Handshake & CA/Hostname Verification
      |
      v
HTTP Request with Credentials
      |
      v
API Server Verifies Authentication
      |
      v
RBAC and Admission Check Authorization
      |
      v
API Group/Resource/Version Processes Request
      |
      v
Response or Event Returned to Client
~~~

Each layer shows different symptoms:

| Layer | Question | Common Symptoms |
| --- | --- | --- |
| DNS | Does the hostname resolve? | UnknownHost, NXDOMAIN, resolver timeout |
| Route/TCP | Can a connection open to host/port? | Connection refused, timeout, reset |
| TLS | Does the client trust and verify the server? | Certificate unknown, hostname mismatch, handshake failure |
| Authentication | Does the API server recognize the credentials? | HTTP 401 Unauthorized |
| Authorization | Is the identity permitted to perform the action? | HTTP 403 Forbidden |
| API semantics | Are the resource/path/version/schema valid? | 404, 405, 409, 410, 422 |
| Throttling/server | Is the API server throttling or failing? | 429, 5xx |

Not every exception preserves an HTTP status. If the error occurs before an HTTP response arrives, the client typically returns only a transport or TLS error. When a status code is present, use it alongside the request path, resource, verb, and identity to diagnose.

## 2. Distinguishing Unreachable from Rejected

Two messages containing "connection" have different root causes:

- Connection refused: the host/port is reachable at the TCP level, but no process is accepting connections or the connection is actively rejected along the path.
- Connection timeout: no TCP response is received within the time limit; may be caused by routes, NetworkPolicy, firewalls, proxies, or an overloaded server.
- Connection reset: an established connection is closed abruptly by the peer or an intermediate device.
- Unknown host: DNS cannot resolve the hostname.
- HTTP 401/403: the request traveled far enough to receive an HTTP response from the API server or a responding proxy.

A DNS error cannot be fixed by granting a Role. A 403 error cannot be fixed by increasing the connection pool size. Determine whether the request reached the HTTP layer before modifying permission configs.

Summary table:

| Observation | Did the Request Reach the API Server? | First Area to Check |
| --- | --- | --- |
| Unknown host | No | DNS, hostname, search domain |
| TCP timeout | Uncertain | Route, NetworkPolicy, firewall, proxy |
| TLS handshake failure | Reached endpoint, no complete HTTP request yet | CA, hostname, SNI, system time |
| 401 Unauthorized | Received HTTP response | Token, credential provider, expiration |
| 403 Forbidden | Received HTTP response and identity recognized | Role, RoleBinding, resource, verb, namespace |
| 404 Not Found | Received HTTP response | API path, group/version, resource, namespace |
| 429 Too Many Requests | Received HTTP response | Throttling, Retry-After, request rate |
| 5xx | Received HTTP or proxy response | API server, proxy, outage, load |

## 3. DNS and Hostname Errors

The Kubernetes client needs the API server hostname or address. In an in-cluster environment, the client may use an address supplied via environment variables or library configuration. If the hostname is wrong, the request cannot reach TLS or authentication.

Common causes:

- Using a Service name in the wrong namespace.
- Using a cluster domain suffix that does not match the environment.
- Proxy configuration altering the DNS path.
- Pod using a non-default DNS policy.
- CoreDNS or resolver failures.
- API server hostname only resolvable from a specific network segment.
- Environment values overridden by a profile or command-line argument.

Business DNS and Service discovery must also be kept distinct. A hostname like `catalog-api` used to call an application Service is not the Kubernetes API server hostname. An application might be able to reach `catalog-api` yet fail to reach the API server, or vice versa.

When diagnosing from a Pod, use tools already present in the image or an ephemeral diagnostic container per platform policy. Check hostname and port first; there is no need to send Secrets to test DNS.

How to interpret results:

- Hostname resolves to an address: confirms DNS only.
- TCP opens: confirms route/port at the transport layer only.
- TLS succeeds: confirms endpoint and trust chain only.
- HTTP 401/403: reached the API access layer.

Do not conclude "DNS works" just because another hostname in the cluster resolves. The API server, business Services, and external endpoints may use different resolver paths or policies.

## 4. TCP, Routing, and NetworkPolicy Errors

After DNS comes connecting to the host and port. Errors at this layer usually have no HTTP status:

~~~text
DNS succeeds
    |
    v
No response to TCP SYN -> timeout
Immediate TCP RST -> refused/reset
TCP handshake succeeds
    |
    v
TLS or HTTP begins next
~~~

Possible causes include:

- A NetworkPolicy blocks egress from the namespace or Pod.
- An egress gateway or proxy requires separate configuration.
- A firewall blocks the API server port.
- The route from the node to the control plane is broken.
- The API server endpoint is not listening on the configured address.
- A proxy closes idle connections or limits requests.
- The API server is overloaded and slow to accept connections.

A NetworkPolicy does not grant Kubernetes API permissions. It only governs whether traffic is allowed along the network path. Having egress to the API server does not mean the ServiceAccount is permitted to `get` ConfigMaps.

When NetworkPolicies match labels, check the actual Pod labels and namespace selectors. Never open cluster-wide egress if only one API endpoint is needed. If the cluster uses a private endpoint or proxy, document the expected route in the deployment contract.

Timeouts should be bounded. Timeouts that are too short amplify retries; timeouts that are too long tie up connections and threads when the API server is unreachable. Coordinate connect timeout, read timeout, retry budget, and termination grace period.

## 5. TLS and Certificate Errors

If TCP succeeds but the TLS handshake fails, the HTTP request has not been sent or processed by the API server. Common errors:

- The client does not trust the API server's CA.
- The CA file is not mounted or the path is wrong.
- The hostname in the certificate does not match the hostname the client calls.
- A proxy replaces the certificate, and the proxy's CA is not trusted.
- SNI is incorrect due to endpoint or proxy configuration.
- System clock skew makes the certificate appear not yet valid or expired.
- TLS protocol/cipher does not satisfy server policy.
- The client retains an old SSL context after CA rotation.

Do not set trust-all or disable hostname verification to make errors vanish. That can turn a connectivity error into a spoofed API server vulnerability. Check the CA chain, hostname, proxy, system time, and client configuration instead.

A Kubernetes client may obtain its CA from a projected volume, kubeconfig, or application config. When the CA file updates, the process may not auto-reload it. Reload capability depends on the library and transport. If reload is unsupported, restart or recreate the client using a safe lifecycle.

Distinguishing symptoms:

| Symptom | Likely Indicates |
| --- | --- |
| Unknown CA | Missing truststore or CA bundle |
| Certificate expired | Certificate validity or system clock |
| Hostname mismatch | Calling an endpoint absent from SAN |
| Connection closed during handshake | Proxy, TLS policy, or server |
| HTTP 401/403 | TLS succeeded well enough to send an HTTP request |

## 6. Authentication: Who Does the API Server Recognize?

Authentication answers "which identity did the request come from?". Credentials can be a ServiceAccount token, kubeconfig credentials, client certificate, OIDC, or another provider depending on the cluster.

If credentials are invalid or missing, the API server typically returns `401 Unauthorized`. Causes include:

- Token missing, wrong path, or unread.
- Token expired.
- Client failed to reload a projected token after rotation.
- Kubeconfig using the wrong context.
- Client certificate expired.
- OIDC provider rejected the token.
- Proxy stripped the `Authorization` header.
- Clock skew makes the token appear not yet valid or expired.
- Application accidentally using credentials from another environment.

`401` differs from `403`:

- `401`: the API server could not recognize a valid identity.
- `403`: the identity was recognized, but it is not permitted to perform the action.

Do not solve `401` by adding a RoleBinding. RoleBindings only take effect after authentication succeeds. Conversely, swapping tokens when facing a `403` will not fix permissions if the token still represents the same ServiceAccount.

When logging authentication errors, record only status, safe resource info, namespace, and request ID. Never log tokens, `Authorization` headers, kubeconfig contents, or private keys.

## 7. Authorization and RBAC: What Is the Identity Allowed to Do?

Authorization answers "what actions on which resources within which scope may this authenticated identity perform?". Kubernetes RBAC typically evaluates:

- Subject: ServiceAccount, user, or group.
- Verb: `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`.
- Resource: `configmaps`, `secrets`, `services`, `endpointslices`, and others.
- API group.
- Namespace.
- Resource name in certain rules.

For example, an application reading a known ConfigMap:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-config-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["order-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: order-config-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: order-api
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: order-config-reader
~~~

The Pod must use the exact ServiceAccount:

~~~yaml
spec:
  serviceAccountName: order-api
~~~

If the Pod omits `serviceAccountName`, it may fall back to the namespace's `default` ServiceAccount. A RoleBinding for `order-api` will not apply to a Pod running as `default`.

A discovery application or informer may need `list`/`watch` rather than only `get`. A client reading Secrets needs the `secrets` resource, not `configmaps`. A client reading EndpointSlices needs the exact API group/resource for EndpointSlice. Permissions must be derived from actual requests.

## 8. Wrong Namespace Can Also Produce 403 or 404

Namespace is part of both the request path and the RBAC scope. Situations that can occur:

- The resource exists in namespace `shop`, yet the client calls namespace `default`.
- A ServiceAccount in namespace A does not automatically have a Role in namespace B.
- A RoleBinding in namespace B points to a subject in the wrong namespace.
- A ClusterRoleBinding grants broad rights, yet the client still calls the wrong resource name.
- The ConfigMap was created in `staging`, while the Pod runs in the production namespace.
- A profile sets a different namespace from the Downward API.

The error can be `404` if the resource does not exist in the called namespace, or `403` if the identity is not permitted to `list`/`get` in that namespace. Log the actual target namespace safely and verify it against Pod metadata or selected configuration.

Never take a namespace from user HTTP input and pass it directly into a Kubernetes client. If a platform spans multiple namespaces, use an allowlist and reviewed RBAC.

## 9. API Path, Group/Version, and Resource Not Found

After authentication and authorization, a request can fail because of the API path or version:

- Using the core API path for a resource belonging to a named API group.
- Client calling an unserved version.
- Resource disabled or not installed.
- CRD/operator not yet present.
- Subresources such as `status` or `scale` called on the wrong path.
- Client using the wrong plural/singular name.
- Resource exists, but not in that namespace.

`404` does not always mean "the object does not exist." The API group/version might not be served. Inspect the response body, path, and API discovery.

A minimal preflight should check the required group/version/resource rather than listing the entire cluster:

~~~text
API server version
API group/version
Resource discovery
Namespace scope
Resource name if needed
~~~

If the client reads Services and EndpointSlices, check both resources. If the client only uses Service DNS, there is no need to read EndpointSlices just to confirm a business HTTP path.

## 10. 401, 403, and 404 in One Diagnostic Table

| Status | Primary Meaning | Check | Avoid |
| --- | --- | --- | --- |
| 401 | Credentials not accepted | Token, cert, provider, expiry, proxy headers | Adding RoleBindings |
| 403 | Valid identity, missing permissions | ServiceAccount, Role, RoleBinding, verb/resource/namespace | Granting cluster-admin immediately |
| 404 | Path/resource/version missing in call context | API discovery, group/version, namespace, name | Swapping tokens at random |
| 405 | Method not supported on path | Exact verb and endpoint | Retrying the same request |
| 409 | Conflict or object state changed | `resourceVersion`, optimistic concurrency | Blindly overwriting |
| 410 | `ResourceVersion`/watch too old | Re-list and watch from new version | Retrying the same watch infinitely |
| 422 | Schema/validation rejected | Body, CRD schema, admission | Bypassing validation |
| 429 | Throttled | Request rate, `Retry-After`, quota | Raising immediate retries |
| 5xx | Server/proxy error or overload | API server, proxy, platform status | Infinite retries |

Status codes must be read alongside the request context. A proxy can return `401`/`403` before the API server ever receives the request, so when diagnosing OIDC or gateways, verify where the response originated.

## 11. Spring Cloud Kubernetes and Different Call Paths

A Spring application can use multiple connection paths:

| Feature | Call Path | Errors to Distinguish |
| --- | --- | --- |
| Calling internal Services | DNS/Service to application Pod | DNS, TCP, readiness, business HTTP |
| Direct discovery | Kubernetes client to API server | DNS/TLS/401/403/API discovery |
| ConfigMap/Secret via API | Kubernetes client to API server | Auth, RBAC, namespace, resource |
| ConfigMap/Secret via env/volume | Kubelet injects into Pod | Key/resource/Pod creation/reload |
| Configuration Watcher | Watcher to API + signal to app | Watcher RBAC, network, callback, refresh |
| Spring Cloud LoadBalancer | Client picks endpoint then calls | Discovery source, timeout, endpoint health |

Do not change Kubernetes API RBAC when the actual error is `catalog-api` returning HTTP 500. Do not change a Service selector when `DiscoveryClient` receives `403` from the API server. Separating call paths ensures you collect the right diagnostic data.

If a starter creates the client at startup, errors may occur before Actuator readiness opens. If the integration is optional, the application may start up while discovery/config features remain inactive. Know the configured behavior in your profile and release train.

## 12. Diagnostic Workflow from Inside a Pod

When a Pod cannot access the Kubernetes API, proceed from the lowest layer upward:

1. Identify the active application profile and API server hostname in use.
2. Check DNS resolution for that hostname.
3. Check routing/TCP to the API server port.
4. Check CA, hostname, and TLS handshake.
5. Verify credentials exist and are valid without printing values.
6. Issue a minimal read request using the Pod's exact identity.
7. Analyze `401`/`403`/`404`/`429`/`5xx`.
8. Check API group/version/resource.
9. Check cache/watch/retry if basic requests succeed.
10. Verify readiness and shutdown after fixing.

Decision tree:

~~~text
Is there an HTTP response?
  |
  +-- No --> DNS -> TCP -> TLS
  |
  +-- Yes
       |
       +-- 401 --> authentication
       +-- 403 --> RBAC/authorization
       +-- 404 --> path/version/namespace/resource
       +-- 429 --> throttling/backoff
       +-- 5xx --> API server/proxy/platform
       +-- 2xx --> check response/schema/cache/watch
~~~

Tests must use the workload's exact ServiceAccount, namespace, network policy, and image. A command run from a laptop with admin rights only inspects the cluster from a completely different vantage point.

## 13. Safe Logs and Metrics

Useful diagnostic logs may include:

- Application name.
- Pod name and namespace.
- Redacted API server host or non-sensitive hostname.
- API group/resource/verb.
- HTTP status.
- Request duration.
- Retry attempt and backoff reason.
- Client library version.
- Request correlation ID.

Logs must not include:

- Tokens or `Authorization` headers.
- Private keys or client certificate contents.
- Secret values.
- Complete kubeconfigs.
- URLs containing credentials in query strings.
- ConfigMap/Secret bodies if they contain sensitive data.

Metrics can be split by status code, group, resource, and verb with bounded cardinality. Never use user-supplied resource names as unbounded metric labels. For `403`, metrics reveal spikes after a rollout; safe logs pinpoint namespace/verb; platform audit logs confirm the actual request.

## 14. Retrying the Right Error Class

Retries are only appropriate for transient failures or safely repeatable operations:

| Error | Default Retry Guidance |
| --- | --- |
| Temporary DNS timeout | Yes, with backoff and limit |
| Connection reset | Possible, depending on request idempotency |
| TLS certificate error | No; fix configuration |
| 401 | No infinite loops; refresh credentials if supported |
| 403 | No; fix authorization |
| 404 wrong API path | No; fix group/version/resource |
| 404 object temporarily deleted | Depends on business logic |
| 409 conflict | Re-read and handle concurrency |
| 410 stale watch | Re-list then start a new watch |
| 429 | Retry with backoff / `Retry-After` |
| 5xx | With backoff, budget, and circuit-breaker behavior |

Retrying `403` inflates logs and load without changing permissions. Retrying TLS delays failure and masks certificate issues. Retrying a `404` API path is pointless. Infinitely retrying `401` can trigger a tight loop when a token is revoked.

A discovery client should maintain a shared retry budget so individual layers do not multiply retries into dozens of requests. Document request timeouts, retry counts, backoff, and total allowed duration.

## 15. Connectivity Preflight Checks

A minimal workload preflight can check:

~~~text
1. API server DNS
2. Endpoint TCP/TLS
3. Authentication with the real ServiceAccount
4. Authorization to get required resources
5. API group/version/resource discovery
6. Needed ConfigMap/Service/EndpointSlice
7. Watch if production features require watching
~~~

Results should classify by error code and fail with actionable messages:

- `NETWORK_UNREACHABLE`
- `TLS_UNTRUSTED`
- `AUTHENTICATION_FAILED`
- `AUTHORIZATION_DENIED`
- `API_RESOURCE_UNAVAILABLE`
- `API_THROTTLED`
- `API_SERVER_ERROR`

Do not have preflight read all Secrets or list the entire cluster just to prove connectivity. Pick non-sensitive resources and the smallest verb. If Secret access checks are mandatory, verify only permissions and key metadata—never print values.

Preflight can run at startup, though readiness impact must be weighed. If the API server is temporarily slow, failing startup can trigger a rollout storm. Use timeouts, backoff, and limits on concurrent replica startups.

## 16. Example Analysis of a 403 Error

Suppose the application receives:

~~~text
HTTP 403 Forbidden
resource: configmaps
namespace: shop
verb: get
name: order-settings
~~~

Inspection order:

1. Which ServiceAccount is the Pod using?
2. Does that ServiceAccount have a RoleBinding in the `shop` namespace?
3. Does the Role include core `apiGroups`, resource `configmaps`, and verb `get`?
4. If `resourceNames` is specified, does the name match `order-settings`?
5. Is the application actually calling `shop` or a different namespace?
6. Is an admission webhook or proxy altering the request?
7. Is the API caller the application itself or a separate watcher?

Do not start with a ClusterRole. If the RoleBinding is missing, fix the RoleBinding; if the Pod uses the wrong ServiceAccount, fix the Deployment; if the client calls `list`/`watch`, update permissions for the actual operation and review scope.

## 17. Example Analysis of a TLS Error

Suppose logs show:

~~~text
SSLHandshakeException:
unable to find valid certification path
~~~

Inspection order:

1. Actual API server hostname.
2. Certificate chain presented by the server.
3. CA file or truststore read by the client.
4. Mount path and file read permissions.
5. Whether a proxy replaces the certificate.
6. System clock on the node/container.
7. Whether the client retains an old SSL context after CA rotation.
8. Whether trust-all or disabled hostname verification exists.

If the CA file is mounted properly but the process initialized its SSL context before the file updated, a restart/reload lifecycle may be necessary. Do not fix this by switching to HTTP or disabling verification.

## 18. Versions and Connection Errors

Dependency mismatches can produce errors that look like connectivity failures. For example:

- The client defaults to a different endpoint or auth provider after an upgrade.
- An old property is ignored, leaving the hostname empty or wrong.
- The HTTP transport changes default proxy or timeout settings.
- The watch implementation changes path or `resourceVersion`.
- Resource models fail to deserialize response fields.
- Spring auto-configuration unexpectedly enables a client.

Therefore, when errors appear after upgrading dependencies, compare:

- Active profile.
- Effective properties.
- API server host/port.
- Client library version.
- Request path/group/version.
- TLS settings.
- ServiceAccount.
- Lowest-level HTTP status or exception.

Do not blame every post-upgrade error on RBAC. A renamed property can make the client target the wrong endpoint, causing DNS/TLS failures before RBAC is ever evaluated.

## 19. Error-Distinction Checklist

Before applying a fix, answer:

- Did the request receive an HTTP response?
- Does the hostname resolve from the exact Pod?
- Can TCP connect to the exact port?
- Does TLS verify both the CA and hostname?
- Which credentials are being used?
- Did the API server return `401` or `403`?
- Which ServiceAccount did the request use?
- What are the verb/resource/group/version/namespace?
- Is the resource served by API discovery?
- Did the error occur in the application, watcher, or discovery server?
- Do retries amplify load?
- Do logs/metrics leak credentials?
- After the fix, what evidence confirms the right layer was resolved?

## 20. Self-Check

1. Why cannot a `403` error be fixed by increasing the connection pool?
2. What is the difference between `401 Unauthorized` and `403 Forbidden`?
3. When does a `404` indicate the wrong namespace versus an unserved API group/version?
4. Why does a successful TCP connection not prove the Kubernetes client works?
5. What causes TLS handshake failures?
6. Why do NetworkPolicy and RBAC address two different layers?
7. If a Pod uses the `default` ServiceAccount, does a RoleBinding for a custom ServiceAccount take effect?
8. Why is retrying TLS errors or `403` infinitely a dangerous design?
9. Which permissions and identity should a preflight use to be representative?
10. When Spring Cloud Kubernetes discovery gets `403`, which component must you check as the actual API caller?
11. How do you verify Secret access without logging Secret values?
12. What evidence shows the error was fixed at the right layer rather than merely disappearing temporarily?

A Kubernetes API request must pass through networking, TLS, authentication, authorization, and API semantics in strict order. Classify errors from the lowest layer to the highest, use status codes and request context to verify, and then fix the right DNS/route, CA, credentials, RBAC, or API version. With Spring Cloud Kubernetes, understanding the call paths of discovery, config, and watchers speeds up diagnosis without over-provisioning permissions or retries.
