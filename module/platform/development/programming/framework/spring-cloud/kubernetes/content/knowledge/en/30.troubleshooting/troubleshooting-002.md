# 401, 403, and 404 Errors and How to Pinpoint the Root Cause

A log line saying `403 Forbidden` is not enough to conclude the application is missing RBAC. That code could come from the Kubernetes API, Spring Security, CSRF, a gateway, or a business service. Likewise, `404` could mean the wrong namespace when reading a ConfigMap, or calling the right host on the wrong management port.

In the **Troubleshooting** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson guides you through finding the root cause by identifying the request, the component returning the error, and the identity actually used. The scope covers ConfigMap/Secret, DiscoveryClient, Spring Cloud LoadBalancer, Configuration Watcher, and Spring application management endpoints.

After this lesson, you can:

- Distinguish the HTTP meaning of 401, 403, and 404 from the specific cause in each layer.
- Read logs and responses to determine whether the Kubernetes API or the application is rejecting the request.
- Check ServiceAccount, namespace, API group, resource, and verb against the real request.
- Distinguish missing HTTP permissions, CSRF errors, and unexposed/unavailable endpoints.
- Prove a fix is effective without broadening permissions beyond what is needed.

The examples use the `apps` namespace, the `order-service` application, and the `order-reader` ServiceAccount. Names and outputs are abbreviated for learning purposes. The Actuator/Security sections reference Spring Boot 3.5 and Spring Security 6.5; the Spring Cloud Kubernetes sections reference the 3.3 branch.

## 1. Start from the HTTP Meaning, but Do Not Stop at the Status Code

| Code | Core meaning | First diagnostic question |
|---|---|---|
| 401 | Request lacks valid authentication credentials for the target resource | Who is authenticating, and which credentials are sent there? |
| 403 | Server understands the request but refuses to fulfill it | Which rule rejects this request's operation? |
| 404 | Target resource not found or server does not disclose its existence | Are host, port, path, namespace, and resource right? |

Under HTTP, a 401 response pairs with a challenge via `WWW-Authenticate`; a 403 may be masked as 404 to avoid disclosing resources. Therefore, do not interpret every status code as absolute proof of identity or existence. See [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html).

An unauthenticated request may be blocked before the router checks the path. Hence, receiving 401 when calling a URL does not prove that endpoint exists.

Conversely, a system with a custom authentication entry point or error handler may respond differently from the standard pattern. Find the component actually generating the response.

### 1.1. Errors That Do Not Belong to These Three Codes

- Unresolved DNS, refused connections, and TLS handshake failures can occur before any HTTP response exists.
- A network-layer NetworkPolicy does not itself generate an HTTP 403 page; a proxy/mesh may enforce its own HTTP policies.
- Sending GET to an operation that only supports POST may return 405, not necessarily 404.
- A valid Kubernetes list with zero items is usually a successful response with an empty list, not 404.
- Finding no instances for LoadBalancer does not automatically mean the Kubernetes API returned 404.

Do not fix a connection error with RBAC, or fix a no-instances error by renaming an endpoint arbitrarily.

## 2. Identify Which Request Is Failing and Who Is Answering

There are at least three call paths to separate:

```mermaid
flowchart TD
    A[Spring Kubernetes client] --> B[Kubernetes API server]
    B --> C[ConfigMap Secret Service Endpoints or EndpointSlice]
    W[Configuration Watcher] --> G[Gateway or mesh if present]
    G --> S[Application Spring Security and Actuator]
    U[Business request] --> L[DiscoveryClient and LoadBalancer]
    L --> D[Target service]
```

For example:

| Symptom | Likely failing path | Where to check |
|---|---|---|
| Reading ConfigMap at startup, exception contains code 401 | Client → Kubernetes API | Client credentials and target API server |
| Informer watch reports cannot watch/list | Client → Kubernetes API | Identity, resource, verb, and namespace |
| Watcher sends POST refresh and gets 403 | Watcher → application/proxy | HTTP security policy, credentials, and CSRF |
| Calling via LoadBalancer gets 404 | Client → an instance/gateway | Selected instance, path, and API version |
| Probe calling health gets 404 | Kubelet → probe address | Port, path, exposure, and endpoint configuration |

A user request may receive 500 or 503 while the underlying cause is a Kubernetes API call receiving 401. Record both the **outer status code** and the **sub-hop status code**; do not collapse them into one single error.

### 2.1. Minimal Evidence to Collect

```text
Timestamp and correlation ID
Request-issuing component
HTTP method
Target host or service, port, and sanitized path
Response status code at that hop
Challenge/headers and sanitized error body if needed
Expected identity and observed receiving-side identity
Namespace, API group, resource, and verb if Kubernetes API
Pod image/version to distinguish multiple generations
```

A Kubernetes `Status` body with `reason`, `message`, and `code` is a useful clue. A proxy's default HTML page or an application JSON response points to a different layer. These are clues to cross-check with logs/audits, not definitive identification by appearance alone.

`Server`, `WWW-Authenticate`, request ID, or audit ID headers are also useful, though a proxy can add, alter, or strip them. Do not treat a single header as the sole proof.

Do not collect evidence by printing full tokens, cookies, kubeconfigs, or Secret payloads into logs/tickets. Keep necessary diagnostic metadata and sanitize anything shared.

## 3. Practical Decision Tree

```text
1. Is there a real HTTP response?
   No  → check DNS, connectivity, TLS, and routing first.
   Yes → record method, target, and status at the exact hop.

2. Who generated the response?
   Kubernetes API    → check client identity and Kubernetes request attributes.
   Application/proxy → check HTTP auth, rules, routes, and endpoints.
   Unclear           → correlate logs across hops by timestamp/request ID.

3. Which code?
   401 → were credentials sent and accepted by the receiver?
   403 → which rule denied the request, and at which layer?
   404 → which resource/path is being sought and in which scope?

4. Form one hypothesis and one discriminating check.
5. Fix the exact configuration or permission proven missing.
6. Verify both the valid path and paths that must remain denied.
```

A good check shrinks the set of possible causes. For example, an operator successfully reading a ConfigMap only proves the resource can exist under that operator's permissions; it does not prove the application's ServiceAccount can read it.

## 4. Diagnosing 401 from the Kubernetes API

Kubernetes handles authentication and authorization in separate stages. Requests that fail authentication may receive 401; requests denied by authorization receive 403. See [Controlling Access to the Kubernetes API](https://kubernetes.io/docs/concepts/security/controlling-access/).

### 4.1. Check Which Identity the Client Is Using

First determine:

- Does the Pod use the right `serviceAccountName`?
- Does the client load in-cluster credentials or credentials from a kubeconfig/other configuration?
- Is the token mounted at the exact path the client reads?
- Does an environment variable or packaged configuration override the client context?
- Does the client pick up refreshed credentials or hold an old copy in memory?
- Is the target API server the intended cluster?

Example commands to inspect the ServiceAccount name without printing the token:

```bash
kubectl -n apps get pod <pod-name> -o jsonpath='{.spec.serviceAccountName}'
kubectl config current-context
```

The second command shows the `kubectl` context on the operator's machine, not the Java client's context inside the Pod. It helps avoid checking the wrong cluster, but does not replace inspecting the real client configuration.

A test run under an admin account does not validate the Pod's credentials. Similarly, a freshly created test token might work while the process still holds an old token; separate the two paths.

### 4.2. Check Lifecycle and Where the Token Is Accepted

Causes to examine:

| Cause | Evidence to look for |
|---|---|
| Bearer header not sent | Client/interceptor configuration and safe receiver auth logs |
| Token expired or not yet valid by time | Expiration and relevant clocks, not just whether a token string exists |
| Mismatched audience | Issued audience vs. what the target API server accepts |
| Token from another cluster/issuer | Issuing source and the endpoint the client actually calls |
| Token statically copied | Credential read timing and the client's refresh mechanism |
| Wrong credential type used | Business-app token passed into the Kubernetes client |

Kubernetes supports multiple authentication mechanisms and rules for ServiceAccount tokens; see [Authenticating](https://kubernetes.io/docs/reference/access-authn-authz/authentication/).

If an uncredentialed request is treated as anonymous in a given configuration, the error may surface as a 403 for `system:anonymous`. Thus, seeing 403 alone is not enough to conclude the Pod's ServiceAccount was recognized properly.

If TLS has not been established yet, it is not an HTTP bearer token error. Never disable TLS verification to turn a trust failure into a different authentication problem.

### 4.3. Scoped Remediation Direction

Fix the exact credential source, updated token reading mechanism, or API endpoint. Then re-test the failing operation using the actual client.

Adding a RoleBinding does not fix an expired token. Restarting may temporarily force the client to re-read credentials, but does not resolve the cause if it keeps caching a stale copy the next time the token rotates.

## 5. Diagnosing 403 from the Kubernetes API

### 5.1. Read All Request Attributes Completely

An abbreviated response might look like:

```json
{
  "kind": "Status",
  "apiVersion": "v1",
  "status": "Failure",
  "reason": "Forbidden",
  "message": "ServiceAccount apps/order-reader cannot list configmaps in namespace apps",
  "code": 403
}
```

This is a simplified illustrative output. During real troubleshooting, extract the request attributes from the message, audit log, or appropriate client logs:

```text
user      = system:serviceaccount:apps:order-reader
namespace = apps
apiGroup  = ""                  # core API group
resource  = configmaps
verb      = list
```

A difference in even one field can completely change the outcome. `get` does not substitute for `list`; `list` does not substitute for `watch`; permissions in one namespace do not automatically apply in another.

An HTTP GET does not always map to the Kubernetes verb `get`. A GET on a collection is `list`, while an event-stream request is evaluated as `watch`. A client that only needs one ConfigMap functionally may still use list/watch depending on its implementation.

### 5.2. Check Permissions for the Exact ServiceAccount

Bash example for someone with appropriate impersonation permissions:

```bash
can_as_reader() {
  kubectl auth can-i "$@" -n apps --as=system:serviceaccount:apps:order-reader --as-group=system:authenticated --as-group=system:serviceaccounts --as-group=system:serviceaccounts:apps
}

can_as_reader get configmap/order-config
can_as_reader list configmaps
can_as_reader watch configmaps
```

The groups are included so the check evaluates group-based bindings for the ServiceAccount as well, not just the username. If your environment uses another mechanism, match the identity/groups of the real request.

`kubectl auth can-i` checks authorization for the described operation; see the [command reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

If the caller lacks permission to impersonate the user/group, the check request itself may fail. Do not interpret that failure as "the application's Role lacks permissions"; ask an operator with appropriate scope to run the check.

A `yes` result does not prove the process's token is valid, the resource exists, or the client targets the right cluster. It is only one piece of evidence for the queried authorization.

### 5.3. Cross-Check the Role and RoleBinding

Verify:

1. Is the Role in the same namespace that holds the resource?
2. Which Role/ClusterRole does the binding reference?
3. Does the subject specify the exact ServiceAccount name and its namespace?
4. Do `apiGroups`, `resources`, and `verbs` match the request?
5. Are there resource-name restrictions or other conditions preventing collection operations?
6. Is the client querying more namespaces than needed?

The following example is appropriate only after confirming the client needs get/list/watch on ConfigMaps in `apps`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-config-reader
  namespace: apps
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: order-config-reader
  namespace: apps
subjects:
  - kind: ServiceAccount
    name: order-reader
    namespace: apps
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: order-config-reader
```

The template grants no Secret read permissions or write operations. If the client actually needs only a narrower read and supports that read mode, design permissions around that need instead of keeping all three verbs by default.

A RoleBinding in a resource's namespace can reference a ServiceAccount from another namespace; in that case `subjects.namespace` must be the ServiceAccount's namespace, not automatically replaced with the RoleBinding's namespace.

Resources, subresources, Roles, and bindings are documented in [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### 5.4. Discovery May Require Different Resources Than Configuration

If the client uses EndpointSlice, permissions for core API `endpoints` do not substitute for `endpointslices` in `discovery.k8s.io`.

Example rule snippet to evaluate based on implementation:

```yaml
- apiGroups: ["discovery.k8s.io"]
  resources: ["endpointslices"]
  verbs: ["get", "list", "watch"]
```

Do not grant this rule just because you see a generic discovery error; confirm the client is calling that resource. Which namespaces discovery queries and which API it selects depend on configuration/version, as described in [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html).

If a write operation gets 403 even though authorization allows it, also consider admission policies or webhooks. In each case, look for the specific rejection details; do not blame every Forbidden on RBAC.

## 6. Diagnosing 404 from the Kubernetes API

### 6.1. Separate Missing Objects from Missing API Paths

| Form of 404 | Investigation direction |
|---|---|
| Named ConfigMap/Secret not found | Name, namespace, resource creation order, and cluster |
| Namespace does not exist | Namespace the client actually uses and deployment status |
| API group/version not served | Client/server compatibility and API discovery |
| Wrong resource or hand-built path | Actual request path and resource plural name |
| Proxy in front of API server returns 404 | Route to the API server, not just the Kubernetes object |

Example checks using operator permissions, outputting only resource names:

```bash
kubectl -n apps get configmap order-config -o name
kubectl -n apps get secret order-credentials -o name
kubectl api-resources --api-group=discovery.k8s.io
```

Existence shown here does not prove the application can read them. Combine this with the client's identity and namespace.

Do not create an empty Secret just to make a 404 disappear. That can turn a "missing source" error into "application started with invalid configuration" or defer the error to a harder-to-observe phase.

### 6.2. Check the Effective Namespace of Spring Cloud Kubernetes

The namespace source may come from per-source configuration, client configuration, the ServiceAccount file, or client defaults. See [Namespace resolution 3.3 branch](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/namespace-resolution.html).

Illustrative example of an explicit ConfigMap source:

```yaml
spring:
  cloud:
    kubernetes:
      config:
        name: order-config
        namespace: apps
```

This snippet assumes ConfigMap loading is configured properly for your version. If custom `sources` or higher-precedence overrides exist, inspect the full effective configuration of the loading path.

A Pod running in `apps` does not prove every source is read from `apps`. Legacy configuration could direct a source to another namespace.

### 6.3. Distinguish a Missing Object from a Missing Key

A ConfigMap GET that succeeds while missing a key is not the same class of error as the Kubernetes API returning 404 for the entire ConfigMap. Binding, validation, or the application can throw errors after the API already returned 200.

Similarly, when a Secret volume lacks a required source or key, the symptom may appear in Events and container preparation status before Java ever runs. Do not look only for HTTP exceptions in an application that has not started yet.

A successful but empty list also does not prove the API resource is missing. For discovery, check namespace, selectors, Service names, and readiness of the target set per design.

## 7. Diagnosing 401 at the Application or Gateway

This is a different identity domain from the Kubernetes API. A ServiceAccount token is not by default a valid bearer token for a business application or management API.

Questions to answer:

1. Does the `Authorization` header reach the right authentication component?
2. Does a proxy strip, replace, or process credentials before the application?
3. Does the token have the right issuer, signature, expiration, and audience per policy?
4. Does the application use the right authentication mechanism for that endpoint?
5. Is another filter chain/gateway intercepting the request before the intended chain?

Spring Security Resource Server verifies JWTs and maps scopes to authorities; see [JWT Resource Server](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/jwt.html). Base64-decoding a JWT payload only lets you inspect claims; it neither verifies the signature nor proves the token is trusted.

With Watcher, "allowed to read a Kubernetes Secret" and "allowed to call HTTP refresh" are two independent permissions. Configure Watcher's credential-sending mechanism according to the implementation/version capabilities. Do not invent a token property name and assume the integration works.

A valid new token where Watcher still fails can happen if the client has not fetched the refreshed token or attached it to the request. Trace Watcher's real requests, not just a manual curl command.

## 8. Diagnosing 403 at the Application: Permissions, CSRF, or Intermediary Layer?

### 8.1. Valid Token but Missing Permissions

For example, a policy requires authority `SCOPE_config.refresh`. An authenticated token that only carries a business read scope will be rejected.

Cross-check:

```text
Which permissions do the endpoint and HTTP method require?
Which claim does the converter map into authorities?
Which authorities does the authenticated identity hold (observed safely)?
Which filter chain actually matches the request?
Does the gateway/mesh enforce its own policy?
```

`hasRole` and `hasAuthority` have different semantics; a token containing a claim named "role" does not guarantee the matcher checks the right authority. Inspect the converter and actual policy.

Do not fix this by granting every scope to the client or changing every rule to `permitAll`. Grant only the exact operations and targets the caller needs.

### 8.2. POST Rejected by CSRF

If GET health works while POST refresh gets 403, one hypothesis to test is CSRF. It is not yet a conclusion: health might simply be permitted separately while refresh still lacks permissions.

Spring Security protects unsafe methods by default; a missing or invalid CSRF token can block a request before reaching the endpoint handler. See [Spring Security 6.5 CSRF](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html).

The remediation depends on the model:

| Credential model | Direction to consider |
|---|---|
| Cookies/sessions or browser-automatically-sent credentials | Keep CSRF protection and design the client to send the proper token |
| Machine client using bearer tokens in headers, not deriving identity from cookies/sessions | A narrow CSRF exception for the corresponding operation may be designed |
| Model unclear | Identify the authentication mechanism before relaxing any rule |

A CSRF exception does not replace authentication and authorization. Never disable CSRF application-wide just to let one administrative POST through.

### 8.3. Gateway or Mesh Rejects Before the Application

If no request logs appear at the application, check policies at earlier hops: mTLS identity, host, method, path, and route scope.

Missing access logs are only one clue; the application might also not have the required logging enabled or log collection might be delayed. Correlate multiple sources by request ID/timestamp and keep endpoint, method, and identity identical when testing.

CORS governs browser behavior, not a general HTTP permission grant. Preflight failures and a server-to-server POST getting 403 must be diagnosed according to the exact client type.

## 9. Diagnosing 404 at Actuator, Watcher, or Business APIs

### 9.1. Check Port, Base Path, and Endpoint Availability

Example configuration:

```yaml
server:
  port: 8080

management:
  server:
    port: 9090
  endpoints:
    web:
      base-path: /manage
      exposure:
        include:
          - health
          - refresh
```

If the refresh endpoint is available and policy permits, the expected target is port 9090 with path `/manage/refresh`. Calling `:8080/actuator/refresh` does not hit the configured management path in this example.

The YAML snippet neither creates the refresh endpoint if the Spring Cloud component providing it is absent, nor secures access on its own. Check dependencies, auto-configuration conditions, and endpoint availability/access settings for your version.

Spring Boot distinguishes endpoint availability from exposure over HTTP/JMX; see [Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html). An endpoint excluded from availability will not appear merely by adding it to the exposure list.

Besides base path, check context path, path mappings, and gateway rewrites. The request path the application receives can differ from the path the caller sends.

### 9.2. The Service Must Forward to the Right Port

If the Service only forwards 8080, a client calling that Service does not automatically reach management port 9090. Check `port`, `targetPort`, port names, and the addresses returned by discovery.

A Kubernetes Service does not create an HTTP route for `/manage/refresh`. When HTTP 404 occurs, find the downstream HTTP component or proxy generating the response.

With Watcher, verify the management port/path it resolves for each instance. The [Configuration Watcher documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html) describes calling refresh and configuring non-default management paths. Do not assume discovery info for the business port is also the right management endpoint info.

### 9.3. Check HTTP Method and Instance Versions

HTTP refresh uses POST per the corresponding integration path. Trying GET does not validate a working refresh operation; it may return 405 or be blocked earlier by security.

If only a subset of requests get 404 during a rolling update, record the chosen instance and image version. One generation may already have the new route while the older generation does not. LoadBalancer only distributes requests; it does not negotiate API versions.

If calling an instance directly succeeds while going through a gateway fails, prioritize checking gateway routes/rewrites and policies. If the same gateway path intermittently succeeds and fails, inspect the backend set and configuration consistency across replicas.

Do not use `port-forward` as full proof that all routes or NetworkPolicies on the real path are right. It only tests an alternate access path to the selected target.

## 10. Scoped Evidence-Collection Command Set

The commands below are examples for practitioners, not a requirement to run on every incident.

### 10.1. Pod, Service, and Log State

```bash
kubectl -n apps get pods -l app=order-service -o wide
kubectl -n apps get service order-service -o yaml
kubectl -n apps describe pod <pod-name>
kubectl -n apps logs <pod-name> -c order-service --since=10m --timestamps
kubectl -n apps logs <pod-name> -c order-service --previous --timestamps
```

Only use `--previous` when a prior container run is still retained by the runtime. Review outputs before sharing because manifests, Events, and logs can contain sensitive metadata or data.

When inspecting RBAC, select the relevant Role/RoleBinding rather than dumping every binding cluster-wide. When checking whether a Secret exists, prefer metadata/names without fetching the payload.

### 10.2. Test HTTP Without Printing the Body to Shared Channels

Bash example:

```bash
curl --silent --show-error --max-time 5 --cacert "$CA_CERT" --output /dev/null --write-out 'status=%{http_code}' "$ADMIN_URL/manage/health"
curl --silent --show-error --max-time 5 --cacert "$CA_CERT" --header "@$REFRESH_HEADER_FILE" --request POST --output /dev/null --write-out 'status=%{http_code}' "$ADMIN_URL/manage/refresh"
```

`ADMIN_URL` is the management origin with the right port and HTTPS; the header file is prepared by a credential tool in a test or authorized operator environment. Never place real tokens in documentation.

The examples do not follow redirects automatically to avoid masking the initial response. If redirects occur, inspect the target and how credentials are handled separately.

POST refresh is an operation that mutates configuration/resource state. Test it only when permitted within incident scope, and do not invoke it in an unbounded loop just to observe status codes.

When an error body/headers are needed to distinguish which layer generated the response, collect them in a restricted channel and sanitize before sharing. Never turn on `curl -v` or wire logging and paste raw credentials into a ticket.

### 10.3. Write a Short Hypothesis Note

```text
Symptom:
    Watcher receives 404 when sending POST refresh.

Evidence:
    Target is business port 8080.
    Application exposes management on 9090 with base path /manage.
    No corresponding request appears at the management listener.

Hypothesis:
    Watcher is using an incorrect port/path.

Check:
    Call the right management target using an authorized identity.
    Compare logs of each listener and the URL Watcher actually constructs.

Planned fix:
    Update management path configuration to match the implementation.
```

Recording hypotheses this way avoids changing RBAC, auth, and routing all at once without knowing which change fixed the root cause.

## 11. Practice Scenarios

Run these in a test namespace with synthetic credentials and dummy data. Change only one factor per round to preserve root-cause attribution.

### Scenario A: Kubernetes Client Receives 401 After Running for a While

**Setup:** test client uses finite-lifetime credentials and intentionally holds a static copy.

**Observation needed:** failure on the Kubernetes API call hop, not just an external gateway response.

**Check:** ServiceAccount, target API server, credential lifetime, credential reload behavior, and behavior after the client is properly updated.

**Expected conclusion:** prove the authentication failure stems from how credentials are used. A new RoleBinding does not fix an expired old token.

You do not need to and should not tamper with a real shared workload's token to induce this error.

### Scenario B: Can Get ConfigMap but Informer Receives 403

**Setup:** ServiceAccount has `get` permission but lacks the verbs the client actually uses for list/watch.

**Check:** Forbidden message naming the verb, `auth can-i` with matching identity/groups, and the client's real request.

**Fix:** add the exact missing verbs in the right namespace if the feature needs them, or choose a narrower read mode supported by the implementation.

**Confirmation:** informer works while Secret reads and unneeded write permissions remain ungranted.

### Scenario C: Watcher Has a Token but POST Refresh Gets 403

**Setup:** test security model distinguishes a token lacking scope from a request missing a CSRF token in a session model.

**Check:** whether authentication succeeded, which authorities are evaluated, and which component throws AccessDenied.

**Expected conclusion:** do not treat every 403 as the same bug. A scope fix differs from a CSRF fix, and both differ from Kubernetes RBAC.

Keep verifying denial for unauthorized callers after fixing the valid path.

### Scenario D: ConfigMap Exists but Client Gets 404

**Setup:** resource resides in `apps`, while the application's config source points to a different test namespace.

**Check:** namespace in the failing request, effective source namespace, and active cluster.

**Fix:** correct the source scope rather than arbitrarily duplicating the ConfigMap across every namespace to hide the error.

**Confirmation:** application reads the intended revision and does not accidentally consume another environment's configuration.

### Scenario E: Refresh 404 Due to Wrong Port/Path

**Setup:** management runs on 9090 with base path `/manage`, while the caller uses the default path on 8080.

**Check:** final URL built by the caller, Service targetPort, receiving listener, and endpoint exposure.

**Fix:** update the target configuration while keeping authentication and authorization policies intact.

**Confirmation:** authorized POST reaches the real endpoint, unauthorized callers remain blocked, and post-refresh revision/behavior is observed per the application's mechanism.

## 12. Evaluate the Fix and Close the Incident

Do not look only at 2xx codes. Confirm the original task achieved its goal:

| Task | Post-fix evidence |
|---|---|
| ConfigMap/Secret loading | Right source, right namespace, and valid effective configuration |
| Discovery | Instance set matches the expected scope and state |
| LoadBalancer | Selects the right target type, calls the right route, and handles errors per policy |
| Watcher refresh | Right instance receives and applies the required revision |
| Probes | Right port/path, sufficient health signal without leaking data |

Keep negative checks too: unprivileged users remain rejected, out-of-scope namespaces are not opened, unrelated Secrets are not read, and sensitive endpoints are not unintentionally exposed.

Record the root cause specifically:

```text
Insufficient: 403 due to misconfiguration.

Clear enough:
ServiceAccount apps/order-reader only had get configmaps.
Client uses list to initialize watch in apps.
Added list/watch required by the feature and verified other permission boundaries.
```

Avoid fixes that strip away protections: granting `cluster-admin`, opening all namespaces, permitting all requests, or disabling TLS/CSRF indiscriminately. Pick the minimal change supported by evidence.

If the application only needs to read mounted files or call via Kubernetes Service/DNS, re-evaluate whether enabling API discovery, Secret API, or Watcher is truly necessary. Removing unneeded features eliminates both failure paths and permissions to manage.

A complete diagnosis connects four points: the actual request, the component returning the error, the applied identity/rule, and post-fix evidence. Codes 401, 403, and 404 are starting points to trace that chain, not root-cause names.
