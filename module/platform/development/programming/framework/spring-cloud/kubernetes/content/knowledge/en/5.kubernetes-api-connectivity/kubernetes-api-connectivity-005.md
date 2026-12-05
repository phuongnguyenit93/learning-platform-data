# Pod-Mounted Tokens and Expiration

## 1. What Is the Token in a Pod Used For?

A Spring application in `SPRING_CLOUD_KUBERNETES` may need to call the Kubernetes API for discovery, reading ConfigMaps, reading Secrets, or watching for changes. When running inside a Pod, the client typically authenticates using a ServiceAccount identity. Kubernetes can supply a token to the Pod via a projected volume so the client can read the token from the filesystem and send it in the `Authorization` header.

A token is not the container's own standalone identity. The token represents the ServiceAccount assigned to the Pod; actual permissions still depend on Roles, RoleBindings, ClusterRoles, or ClusterRoleBindings. Having a token only proves the client holds credentials; it does not mean the client is permitted to read every resource.

```mermaid
flowchart LR
    Pod[Pod order-service] --> SA[ServiceAccount]
    SA --> Token[Projected token file]
    Token --> Client[Kubernetes client]
    Client --> API[Kubernetes API server]
    API --> RBAC[RBAC checks subject and permissions]
    RBAC --> Result[Allow or Deny]
```

With modern tokens projected into Pods, you must pay attention to expiration, audience, rotation, and how the client reloads the file. Never treat a token as a static string generated once and stored forever inside an image or Secret.

## 2. ServiceAccount and Projected Tokens

A Pod can declare `serviceAccountName` to select an identity:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-service
  namespace: orders-test
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: orders-test
spec:
  template:
    spec:
      serviceAccountName: order-service
      automountServiceAccountToken: true
      containers:
        - name: order-service
          image: registry.example.invalid/team/order-service:replace-me
```

When automount is enabled per cluster policy, the token along with CA/namespace info can be provided inside a ServiceAccount volume. The path is usually known to in-cluster clients through environment variables or filesystem conventions; applications should not hard-code a path simply because they saw it in one specific environment.

A Pod can disable automount via `automountServiceAccountToken: false` when the application does not call the Kubernetes API. This is a good choice for reducing credentials inside containers. If you enable discovery or ConfigMap API integration while disabling automount, the client will fail to authenticate unless another credential mechanism is explicitly designed.

## 3. Token Expiration and Audience

A projected ServiceAccount token has a limited lifetime and an audience. The audience indicates which resource server the token was issued for. The Kubernetes API server verifies that the token is unexpired, matches the expected audience, and represents a valid subject before evaluating RBAC.

| Attribute | Meaning |
| --- | --- |
| Subject | ServiceAccount that the token represents |
| Namespace | Namespace scope of the ServiceAccount |
| Expiration | Time after which the token is no longer valid |
| Audience | Intended resource server receiving the token |
| RBAC | Actions the subject is permitted to perform |

Audience does not replace RBAC. A token with the right audience whose ServiceAccount lacks `get` permission on a ConfigMap still receives `403 Forbidden`. Conversely, an unexpired token with a mismatched audience can also be rejected by the API server.

Exact lifetimes depend on cluster configuration and how the token was requested. Applications should not assume a fixed duration; treat tokens as short-lived credentials and be prepared to read newly issued tokens.

## 4. Token Rotation Inside a Pod

Kubernetes can refresh a projected token before the old one expires. Volume updates typically write new content via kubelet's mount mechanism. Clients must read the token in a way that supports rotation rather than reading it once and holding the string forever in a singleton.

Rotation flow:

1. The current token is mounted into the Pod.
2. Kubelet or the projection mechanism obtains a new token before expiration.
3. Volume contents are updated according to projected volume semantics.
4. New requests retrieve the current token.
5. The Kubernetes API authenticates the new token.

Do not manually overwrite token files managed by kubelet. Applications should only read the file through a supported client or credential provider. If a client caches the token in memory for the lifetime of the process, requests may start receiving `401 Unauthorized` once the token expires.

Token rotation is different from a Pod restart. A Pod can remain `Running` while its token file updates. Therefore, readiness checks should not validate the token once at startup and assume credentials stay valid forever.

## 5. Proper Token File Handling by Clients

An in-cluster Kubernetes client typically needs the API server endpoint, CA certificate, namespace, and token. This information is usually sourced from the cluster-provided environment and filesystem. Spring Cloud Kubernetes or the underlying client implementation can auto-configure itself using in-cluster conventions.

Applications should avoid:

- Reading the token once and caching it indefinitely.
- Writing the token to logs when debugging authentication.
- Copying the token into container images or version-controlled config files.
- Using a token from a different namespace inside a Pod.
- Treating the presence of a token as proof that requests are authorized.
- Retrying infinitely when a token is expired or has the wrong audience.

If a custom client is required, use the credential provider or extension point of the version in use. Do not open token files directly inside business code when the integration already manages credentials. Custom code must include rotation tests or at least re-read tests when credentials change.

## 6. RBAC Determines Permissions After Authentication

Example Role allowing only reading a specific ConfigMap:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-settings-reader
  namespace: orders-test
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["order-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: order-settings-reader
  namespace: orders-test
subjects:
  - kind: ServiceAccount
    name: order-service
    namespace: orders-test
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: order-settings-reader
```

The token for `system:serviceaccount:orders-test:order-service` can authenticate, yet only perform `get` on the resources scoped by the Role. If Spring Cloud Kubernetes needs Service discovery, analyze the additional resources and verbs required. If Configuration Watcher needs to observe ConfigMaps, it may need `watch` and an appropriate resync mechanism.

Never grant `cluster-admin` to fix a `403`. Identify which request was denied, whether the resource is namespaced or cluster-scoped, which namespace it targets, and which ServiceAccount is in use.

## 7. Tokens, Secrets, and Legacy Tokens

Do not conflate projected tokens with static Secret tokens. Clusters may support different token mechanisms, but long-lived tokens create greater exposure risk if leaked and are harder to rotate.

Static tokens stored in Secrets can outlive a Pod's lifecycle and are generally unsuitable as default application credentials. If an environment needs a token outside a Pod, use a managed issuance and storage mechanism with narrow scope, appropriate lifetime, and a clear revocation process.

Projected tokens are tied to the Pod and ServiceAccount via cluster mechanisms. When a Pod is deleted or its ServiceAccount changes, credential assumptions change as well. Never place token contents inside ConfigMaps, annotations, image layers, or error reports.

## 8. Audience and Resource Server

A token is issued for a specific audience. If a client calls the Kubernetes API using a token issued for a different resource server, the API can reject it even if the subject and expiration appear valid.

When customizing projected tokens, verify:

- the actual API server endpoint;
- the audience accepted by the API server;
- the maximum lifetime allowed by policy;
- which ServiceAccount is the subject;
- whether the client sends the right token to the right host.

Do not reuse one token across multiple resource servers just for convenience. A narrow audience reduces the chance of credential misuse across services, provided it matches the designed client and server.

## 9. Namespace File and Token File

In an in-cluster environment, clients typically need both the token and the namespace. The namespace file tells the client its default scope, though that value grants no permissions on its own. If the application is configured to read a different namespace, RBAC must permit access to that target namespace.

```text
ServiceAccount identity → token
Pod metadata            → namespace
CA certificate          → trust Kubernetes API
API server URL          → endpoint
RBAC                    → actual permissions
```

A common mistake is having a token belonging to a ServiceAccount in `orders-test` while the client is configured to read ConfigMaps in `orders-prod`. The result can be `403` or not found depending on permissions and names. Logs should record the namespace and resource type safely for diagnostics, never the token.

## 10. Spring Cloud Kubernetes and Token Lifecycle

Spring Cloud Kubernetes can automatically use the client implementation's in-cluster configuration. When an application uses DiscoveryClient, ConfigMap, Secret, or Configuration Watcher, the token lifecycle becomes a runtime dependency of the integration.

Before selecting a starter, check:

| Question | Significance |
| --- | --- |
| Which client does the starter use? | How tokens are read and whether rotation is supported |
| Does the client support in-cluster mode? | How endpoint, CA, and namespace are obtained |
| Where does the watcher run? | Which ServiceAccount needs watch permissions |
| How are expired tokens handled? | Re-read, refresh, or restart |
| How is the local profile set up? | Avoid forcing local runs to expect Pod tokens |
| Which properties does this version support? | Prevent configuration from being silently ignored |

Do not copy token properties from another release. If a custom credential provider is needed, use the extension point documented for your exact version. Verify startup conditions and run integration tests in a test cluster.

## 11. Disabling Automount When the API Is Not Needed

An application that only calls Service DNS and does not read the Kubernetes API can disable token automount:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: static-client
  namespace: orders-test
spec:
  template:
    spec:
      automountServiceAccountToken: false
      containers:
        - name: static-client
          image: registry.example.invalid/team/static-client:replace-me
```

This is a requirement-driven choice. If you later add DiscoveryClient or ConfigMap API integration, re-enable credentials and grant the matching RBAC. Do not leave automount enabled on every Pod out of habit, and do not disable it without checking the starter in use.

## 12. Testing Tokens and Permissions

Unit tests do not need real tokens. You can mock abstractions to test behavior when the client returns `401`, `403`, timeouts, or empty lists. Integration tests in an isolated namespace should verify real identities and permissions.

```text
kubectl auth can-i get configmap/order-settings \
  --as=system:serviceaccount:orders-test:order-service \
  -n orders-test
```

Tests should cover:

- The Pod uses the exact `serviceAccountName`.
- The client calls the right API server and namespace.
- An unexpired token is accepted.
- Missing permissions return a clear error.
- Token rotation does not leave new requests using old tokens indefinitely.
- Shutdown closes watchers and connections.
- Error logs contain no tokens or Secrets.

Never put production tokens into CI logs for testing. Use a dedicated ServiceAccount and Role in a test namespace. Clean up test resources after the run so old tokens, RoleBindings, and Pods do not affect subsequent runs.

## 13. Handling Authentication Errors

| Error | Possibilities to Check |
| --- | --- |
| `401 Unauthorized` | Expired token, wrong audience, wrong issuer, or client failed to read new token |
| `403 Forbidden` | Valid subject, but RBAC denies the resource/verb |
| TLS handshake error | CA, hostname, truststore, or proxy |
| Connection timeout | API server URL, network policy, proxy, and timeouts |
| Resource not found | Namespace, resource name, or API group |
| Empty discovery | `list`/`watch` permissions, selectors, readiness, and namespace |

Do not use infinite retries to mask `401` or `403`. Authentication errors require refreshing credentials or fixing identity; authorization errors require fixing RBAC. Retries may suit transient network glitches, provided they have backoff and limits.

## 14. Token Rotation and Connection Pools

Token rotation is not just about re-reading a file. A client may retain connection pools or cached request headers in pre-built objects. When a new token appears, new requests must use the updated credentials according to the client's contract.

Verify in integration tests:

1. Identify how the client loads the token.
2. Simulate a token file update or use a supported test mechanism.
3. Send requests after the change.
4. Confirm the header carries the current credentials.
5. Verify connection reuse does not retain stale authorization headers contrary to design.

If the client version does not support rotation as required, periodic Pod restarts or switching to a supported implementation may be necessary. Never manually edit mounted files to force rotation, as kubelet owns projected volume management.

## 15. Protecting Logs and Diagnostics

Logs may record:

- ServiceAccount name at the necessary level.
- Namespace and resource type.
- HTTP status codes.
- Request correlation IDs.
- Retry timestamps and total attempt counts.

Logs must not record:

- Token contents.
- `Authorization` headers.
- Secret values.
- Entire ConfigMap or Secret responses.
- Certificate private keys.

In debug environments, verify redaction through tests or config reviews. An HTTP client exception can include request headers; never return raw exceptions directly in API responses.

## 16. Release-Specific Limitations

Token lifecycle capabilities can vary between versions as starters, client implementations, and auto-configurations evolve. Before upgrading, verify:

| Item | Action Required |
| --- | --- |
| Starter | Confirm artifact and client module |
| Properties | Cross-check configuration reference |
| In-cluster mode | Verify how token, CA, and namespace are loaded |
| Rotation | Confirm the client picks up refreshed credentials |
| Audience | Check API server and token request settings |
| RBAC | Update required resources and verbs |
| Watcher | Test reconnect and shutdown |
| Tests | Re-run `401`, `403`, timeout, and rollout scenarios |

Do not treat a property from an old blog post as a contract. If custom code accesses internal classes to read tokens, replace it with a supported extension point or custom adapter.

## 17. Safe Design Workflow

```mermaid
flowchart LR
    Need[API Call Need] --> SA[Select ServiceAccount]
    SA --> Token[Projected Token]
    Token --> Client[Right Client Version]
    Client --> Auth[Authentication & Audience]
    Auth --> RBAC[Minimal RBAC]
    RBAC --> Test[Integration Test]
    Test --> Runtime[Monitor Rotation & Errors]
```

Practical workflow:

1. Determine whether the Pod genuinely needs the Kubernetes API.
2. Assign a dedicated ServiceAccount to the workload if needed.
3. Enable automount only when credentials are required.
4. Pick the starter and client implementation matching your version.
5. Define namespace, endpoint, CA, and audience.
6. Grant minimal Role/RoleBinding permissions.
7. Test token expiration, rotation, `401`, and `403`.
8. Verify log redaction and graceful shutdown.
9. Roll out in a test namespace first.

## 18. Self-Check

### Who does the token inside a Pod represent?

The token represents the ServiceAccount attached to the Pod. The token's permissions are determined by RBAC.

### Does an unexpired token guarantee a ConfigMap call will succeed?

No. An unexpired token with the wrong audience, wrong endpoint, or missing RBAC can still be rejected.

### Should tokens be stored inside container images?

No. Tokens must be dynamically provisioned, time-bound, and managed by the Pod/client credential lifecycle.

### Does changing a ConfigMap change the token?

No. ConfigMaps and ServiceAccount tokens are separate mechanisms. Tokens are projected and rotated according to credential lifecycle rules.

### When should automount be disabled?

When the Pod does not need to call the Kubernetes API. If using discovery, ConfigMap API, Secret API, or watchers, re-evaluate credential needs.

### Why is `403` not an expired token error?

`403` generally indicates the subject authenticated successfully but lacks permission for the operation. Expired or invalid tokens usually fall under authentication errors such as `401`, though exact details depend on the API gateway and client.

### What must a client do during token rotation?

The client must use a credential mechanism capable of reading the active token or follow an appropriate refresh/restart strategy. Never hold old tokens indefinitely in memory.

## Conclusion

A Pod-mounted token is a ServiceAccount credential, not unrestricted access to Kubernetes. Projected tokens have expiration times, audiences, and rotation lifecycles; clients must respect that lifecycle instead of treating tokens as static strings.

A secure design combines dedicated ServiceAccounts, intentional automounting, properly versioned clients, matching audiences, least-privilege RBAC, and tests covering `401`, `403`, timeouts, and rotation. When a `SPRING_CLOUD_KUBERNETES` application uses discovery, ConfigMap, Secret, or watchers, inspect both how the client reads tokens and how the Pod is authorized. Doing so keeps Kubernetes API connectivity resilient and minimizes credential risk.
